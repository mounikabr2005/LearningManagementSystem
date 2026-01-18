from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from models.database import get_db_connection
import os
import sys
sys.path.append('..')
from utils.peer_review_helper import assign_peer_reviews, get_my_peer_reviews

bp = Blueprint('instructor', __name__, url_prefix='/instructor')

def instructor_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session['role'] != 'instructor':
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@bp.route('/dashboard')
@instructor_required
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM courses WHERE instructor_id = %s', (session['user_id'],))
    courses = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('instructor/dashboard.html', courses=courses)

@bp.route('/create-course', methods=['GET', 'POST'])
@instructor_required
def create_course():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('INSERT INTO courses (title, description, instructor_id) VALUES (%s, %s, %s)',
                      (title, description, session['user_id']))
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Course created successfully', 'success')
        return redirect(url_for('instructor.dashboard'))
    
    return render_template('instructor/create_course.html')

@bp.route('/course/<int:course_id>')
@instructor_required
def view_course(course_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get course details
    cursor.execute('SELECT * FROM courses WHERE id = %s AND instructor_id = %s', 
                  (course_id, session['user_id']))
    course = cursor.fetchone()
    
    if not course:
        flash('Course not found or access denied', 'error')
        return redirect(url_for('instructor.dashboard'))
    
    # Get all materials
    cursor.execute('SELECT * FROM materials WHERE course_id = %s ORDER BY uploaded_at DESC', 
                  (course_id,))
    materials = cursor.fetchall()
    
    # Get all assignments
    cursor.execute('SELECT * FROM assignments WHERE course_id = %s ORDER BY created_at DESC', 
                  (course_id,))
    assignments = cursor.fetchall()
    
    # Get submission count for each assignment
    for assignment in assignments:
        cursor.execute('SELECT COUNT(*) as count FROM submissions WHERE assignment_id = %s', 
                      (assignment['id'],))
        assignment['submission_count'] = cursor.fetchone()['count']
    
    cursor.close()
    conn.close()
    
    return render_template('instructor/view_course.html', 
                         course=course, 
                         materials=materials, 
                         assignments=assignments)

@bp.route('/add-materials/<int:course_id>', methods=['GET', 'POST'])
@instructor_required
def add_materials(course_id):
    if request.method == 'POST':
        title = request.form['title']
        material_type = request.form['material_type']
        file = request.files['file']
        
        if file:
            filename = secure_filename(file.filename)
            # Create full path for saving
            save_path = os.path.join('static', 'uploads', 'materials', filename)
            file.save(save_path)
            
            # Store relative path in database (for URL generation)
            filepath = os.path.join('uploads', 'materials', filename).replace('\\', '/')
            
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('INSERT INTO materials (course_id, title, file_path, material_type) VALUES (%s, %s, %s, %s)',
                          (course_id, title, filepath, material_type))
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Material added successfully', 'success')
            return redirect(url_for('instructor.view_course', course_id=course_id))
    
    return render_template('instructor/add_materials.html', course_id=course_id)

@bp.route('/edit-material/<int:material_id>', methods=['GET', 'POST'])
@instructor_required
def edit_material(material_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get material details
    cursor.execute('''
        SELECT m.*, c.instructor_id 
        FROM materials m 
        JOIN courses c ON m.course_id = c.id 
        WHERE m.id = %s
    ''', (material_id,))
    material = cursor.fetchone()
    
    if not material or material['instructor_id'] != session['user_id']:
        flash('Material not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('instructor.dashboard'))
    
    if request.method == 'POST':
        title = request.form['title']
        material_type = request.form['material_type']
        file = request.files.get('file')
        
        if file and file.filename:
            # Delete old file
            old_file_path = os.path.join('static', material['file_path'])
            if os.path.exists(old_file_path):
                os.remove(old_file_path)
            
            # Save new file
            filename = secure_filename(file.filename)
            save_path = os.path.join('static', 'uploads', 'materials', filename)
            file.save(save_path)
            filepath = os.path.join('uploads', 'materials', filename).replace('\\', '/')
            
            cursor.execute('UPDATE materials SET title = %s, material_type = %s, file_path = %s WHERE id = %s',
                          (title, material_type, filepath, material_id))
        else:
            cursor.execute('UPDATE materials SET title = %s, material_type = %s WHERE id = %s',
                          (title, material_type, material_id))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Material updated successfully', 'success')
        return redirect(url_for('instructor.view_course', course_id=material['course_id']))
    
    cursor.close()
    conn.close()
    return render_template('instructor/edit_material.html', material=material)

@bp.route('/delete-material/<int:material_id>', methods=['POST'])
@instructor_required
def delete_material(material_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get material details
    cursor.execute('''
        SELECT m.*, c.instructor_id 
        FROM materials m 
        JOIN courses c ON m.course_id = c.id 
        WHERE m.id = %s
    ''', (material_id,))
    material = cursor.fetchone()
    
    if not material or material['instructor_id'] != session['user_id']:
        flash('Material not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('instructor.dashboard'))
    
    course_id = material['course_id']
    
    # Delete file from filesystem
    file_path = os.path.join('static', material['file_path'])
    if os.path.exists(file_path):
        os.remove(file_path)
    
    # Delete from database
    cursor.execute('DELETE FROM materials WHERE id = %s', (material_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Material deleted successfully', 'success')
    return redirect(url_for('instructor.view_course', course_id=course_id))

@bp.route('/create-assignment/<int:course_id>', methods=['GET', 'POST'])
@instructor_required
def create_assignment(course_id):
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        max_score = request.form['max_score']
        due_date = request.form['due_date']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('INSERT INTO assignments (course_id, title, description, max_score, due_date) VALUES (%s, %s, %s, %s, %s)',
                      (course_id, title, description, max_score, due_date))
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Assignment created successfully', 'success')
        return redirect(url_for('instructor.view_course', course_id=course_id))
    
    return render_template('instructor/create_assignment.html', course_id=course_id)

@bp.route('/edit-assignment/<int:assignment_id>', methods=['GET', 'POST'])
@instructor_required
def edit_assignment(assignment_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get assignment details
    cursor.execute('''
        SELECT a.*, c.instructor_id 
        FROM assignments a 
        JOIN courses c ON a.course_id = c.id 
        WHERE a.id = %s
    ''', (assignment_id,))
    assignment = cursor.fetchone()
    
    if not assignment or assignment['instructor_id'] != session['user_id']:
        flash('Assignment not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('instructor.dashboard'))
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        max_score = request.form['max_score']
        due_date = request.form['due_date']
        
        cursor.execute('''
            UPDATE assignments 
            SET title = %s, description = %s, max_score = %s, due_date = %s 
            WHERE id = %s
        ''', (title, description, max_score, due_date, assignment_id))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Assignment updated successfully', 'success')
        return redirect(url_for('instructor.view_course', course_id=assignment['course_id']))
    
    cursor.close()
    conn.close()
    return render_template('instructor/edit_assignment.html', assignment=assignment)

@bp.route('/delete-assignment/<int:assignment_id>', methods=['POST'])
@instructor_required
def delete_assignment(assignment_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get assignment details
    cursor.execute('''
        SELECT a.*, c.instructor_id 
        FROM assignments a 
        JOIN courses c ON a.course_id = c.id 
        WHERE a.id = %s
    ''', (assignment_id,))
    assignment = cursor.fetchone()
    
    if not assignment or assignment['instructor_id'] != session['user_id']:
        flash('Assignment not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('instructor.dashboard'))
    
    course_id = assignment['course_id']
    
    # Delete related submissions first
    cursor.execute('DELETE FROM submissions WHERE assignment_id = %s', (assignment_id,))
    cursor.execute('DELETE FROM assignments WHERE id = %s', (assignment_id,))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Assignment deleted successfully', 'success')
    return redirect(url_for('instructor.view_course', course_id=course_id))

@bp.route('/validate-assignments/<int:course_id>')
@instructor_required
def validate_assignments(course_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT s.*, a.title as assignment_title, u.username, a.max_score
        FROM submissions s
        JOIN assignments a ON s.assignment_id = a.id
        JOIN users u ON s.student_id = u.id
        WHERE a.course_id = %s
        ORDER BY s.submitted_at DESC
    ''', (course_id,))
    submissions = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('instructor/validate_assignment.html', submissions=submissions, course_id=course_id)

@bp.route('/grade-submission/<int:submission_id>', methods=['POST'])
@instructor_required
def grade_submission(submission_id):
    score = request.form['score']
    feedback = request.form['feedback']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE submissions SET score = %s, feedback = %s WHERE id = %s',
                  (score, feedback, submission_id))
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Assignment graded successfully', 'success')
    return redirect(request.referrer)

# Add this import at the top

# Add these routes

@bp.route('/enable-peer-review/<int:assignment_id>', methods=['POST'])
@instructor_required
def enable_peer_review(assignment_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Verify instructor owns this assignment
    cursor.execute('''
        SELECT a.*, c.instructor_id
        FROM assignments a
        JOIN courses c ON a.course_id = c.id
        WHERE a.id = %s
    ''', (assignment_id,))
    
    assignment = cursor.fetchone()
    
    if not assignment or assignment['instructor_id'] != session['user_id']:
        flash('Assignment not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('instructor.dashboard'))
    
    cursor.close()
    conn.close()
    
    # Assign peer reviews
    success, message = assign_peer_reviews(assignment_id)
    
    if success:
        flash(message, 'success')
    else:
        flash(message, 'error')
    
    return redirect(url_for('instructor.view_course', course_id=assignment['course_id']))

@bp.route('/view-peer-reviews/<int:assignment_id>')
@instructor_required
def view_peer_reviews(assignment_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Verify instructor owns this assignment
    cursor.execute('''
        SELECT a.*, c.instructor_id, c.title as course_title
        FROM assignments a
        JOIN courses c ON a.course_id = c.id
        WHERE a.id = %s
    ''', (assignment_id,))
    
    assignment = cursor.fetchone()
    
    if not assignment or assignment['instructor_id'] != session['user_id']:
        flash('Assignment not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('instructor.dashboard'))
    
    # Get all submissions with their peer reviews
    cursor.execute('''
        SELECT s.*, u.username as student_name
        FROM submissions s
        JOIN users u ON s.student_id = u.id
        WHERE s.assignment_id = %s
        ORDER BY s.submitted_at DESC
    ''', (assignment_id,))
    
    submissions = cursor.fetchall()
    
    # Get peer reviews for each submission
    for submission in submissions:
        submission['peer_reviews'] = get_my_peer_reviews(submission['id'])
        
        # Calculate average rating
        if submission['peer_reviews']:
            total_rating = sum([r['rating'] for r in submission['peer_reviews'] if r['rating']])
            submission['avg_rating'] = round(total_rating / len(submission['peer_reviews']), 1) if total_rating > 0 else 0
        else:
            submission['avg_rating'] = 0
    
    cursor.close()
    conn.close()
    
    return render_template('instructor/view_peer_reviews.html', 
                          assignment=assignment, 
                          submissions=submissions)