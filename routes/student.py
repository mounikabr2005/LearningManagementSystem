from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from models.database import get_db_connection
import os
import sys
sys.path.append('..')
from utils.peer_review_helper import get_assigned_peer_reviews, get_my_peer_reviews

bp = Blueprint('student', __name__, url_prefix='/student')

def student_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session['role'] != 'student':
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@bp.route('/dashboard')
@student_required
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT c.* FROM courses c
        JOIN enrollments e ON c.id = e.course_id
        WHERE e.student_id = %s
    ''', (session['user_id'],))
    courses = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/dashboard.html', courses=courses)

@bp.route('/courses')
@student_required
def courses():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT c.*, u.username as instructor FROM courses c JOIN users u ON c.instructor_id = u.id')
    all_courses = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/courses.html', courses=all_courses)

@bp.route('/enroll/<int:course_id>')
@student_required
def enroll(course_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO enrollments (student_id, course_id) VALUES (%s, %s)',
                  (session['user_id'], course_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash('Enrolled successfully', 'success')
    return redirect(url_for('student.dashboard'))

@bp.route('/materials/<int:course_id>')
@student_required
def materials(course_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM materials WHERE course_id = %s', (course_id,))
    materials = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('student/materials.html', materials=materials, course_id=course_id)

@bp.route('/assignments/<int:course_id>')
@student_required
def assignments(course_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get all assignments for this course
    cursor.execute('SELECT * FROM assignments WHERE course_id = %s', (course_id,))
    assignments = cursor.fetchall()
    
    # Check if student has already submitted
    for assignment in assignments:
        cursor.execute('''
            SELECT * FROM submissions 
            WHERE assignment_id = %s AND student_id = %s
        ''', (assignment['id'], session['user_id']))
        submission = cursor.fetchone()
        assignment['submitted'] = submission is not None
        assignment['submission'] = submission
    
    cursor.close()
    conn.close()
    
    return render_template('student/assignments.html', assignments=assignments, course_id=course_id)

@bp.route('/submit-assignment/<int:assignment_id>', methods=['GET', 'POST'])
@student_required
def submit_assignment(assignment_id):
    if request.method == 'POST':
        file = request.files['file']
        
        if file:
            filename = secure_filename(file.filename)
            # Create full path for saving
            save_path = os.path.join('static', 'uploads', 'assignments', filename)
            file.save(save_path)
            
            # Store relative path in database (for URL generation)
            filepath = os.path.join('uploads', 'assignments', filename).replace('\\', '/')
            
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('INSERT INTO submissions (assignment_id, student_id, file_path) VALUES (%s, %s, %s)',
                          (assignment_id, session['user_id'], filepath))
            conn.commit()
            cursor.close()
            conn.close()
            
            flash('Assignment submitted successfully', 'success')
            return redirect(url_for('student.dashboard'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT * FROM assignments WHERE id = %s', (assignment_id,))
    assignment = cursor.fetchone()
    cursor.close()
    conn.close()
    
    return render_template('student/submit_assignment.html', assignment=assignment)
# Add this import at the top


# Add these routes before the closing of the file

@bp.route('/peer-reviews/<int:course_id>')
@student_required
def peer_reviews(course_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get all assignments for this course
    cursor.execute('''
        SELECT a.* 
        FROM assignments a
        WHERE a.course_id = %s
        ORDER BY a.due_date DESC
    ''', (course_id,))
    assignments = cursor.fetchall()
    
    # For each assignment, check if student has peer reviews assigned
    for assignment in assignments:
        assigned_reviews = get_assigned_peer_reviews(session['user_id'], assignment['id'])
        assignment['peer_reviews'] = assigned_reviews
        assignment['pending_reviews'] = len([r for r in assigned_reviews if r['review_id'] is None])
        assignment['completed_reviews'] = len([r for r in assigned_reviews if r['review_id'] is not None])
    
    cursor.close()
    conn.close()
    
    return render_template('student/peer_reviews.html', assignments=assignments, course_id=course_id)

@bp.route('/submit-peer-review/<int:submission_id>', methods=['GET', 'POST'])
@student_required
def submit_peer_review(submission_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get submission details
    cursor.execute('''
        SELECT s.*, u.username as submitter_name, a.title as assignment_title, a.description,
               c.id as course_id
        FROM submissions s
        JOIN users u ON s.student_id = u.id
        JOIN assignments a ON s.assignment_id = a.id
        JOIN courses c ON a.course_id = c.id
        WHERE s.id = %s
    ''', (submission_id,))
    submission = cursor.fetchone()
    
    if not submission:
        flash('Submission not found', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('student.dashboard'))
    
    # Verify this student is assigned to review this submission
    cursor.execute('''
        SELECT * FROM peer_review_assignments
        WHERE assignment_id = %s AND student_id = %s AND peer_student_id = %s
    ''', (submission['assignment_id'], session['user_id'], submission['student_id']))
    
    if not cursor.fetchone():
        flash('You are not assigned to review this submission', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('student.dashboard'))
    
    # Check if already reviewed
    cursor.execute('''
        SELECT * FROM peer_reviews
        WHERE submission_id = %s AND reviewer_id = %s
    ''', (submission_id, session['user_id']))
    
    existing_review = cursor.fetchone()
    
    if request.method == 'POST':
        rating = request.form['rating']
        comments = request.form['comments']
        
        if existing_review:
            # Update existing review
            cursor.execute('''
                UPDATE peer_reviews
                SET rating = %s, comments = %s, reviewed_at = CURRENT_TIMESTAMP
                WHERE submission_id = %s AND reviewer_id = %s
            ''', (rating, comments, submission_id, session['user_id']))
            flash('Peer review updated successfully', 'success')
        else:
            # Insert new review
            cursor.execute('''
                INSERT INTO peer_reviews (submission_id, reviewer_id, rating, comments)
                VALUES (%s, %s, %s, %s)
            ''', (submission_id, session['user_id'], rating, comments))
            flash('Peer review submitted successfully', 'success')
        
        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('student.peer_reviews', course_id=submission['course_id']))
    
    cursor.close()
    conn.close()
    return render_template('student/submit_peer_review.html', 
                          submission=submission, 
                          existing_review=existing_review)

@bp.route('/my-submission-reviews/<int:submission_id>')
@student_required
def my_submission_reviews(submission_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Verify this is the student's submission
    cursor.execute('''
        SELECT s.*, a.title as assignment_title, c.id as course_id
        FROM submissions s
        JOIN assignments a ON s.assignment_id = a.id
        JOIN courses c ON a.course_id = c.id
        WHERE s.id = %s AND s.student_id = %s
    ''', (submission_id, session['user_id']))
    
    submission = cursor.fetchone()
    
    if not submission:
        flash('Submission not found or access denied', 'error')
        cursor.close()
        conn.close()
        return redirect(url_for('student.dashboard'))
    
    # Get all peer reviews for this submission
    reviews = get_my_peer_reviews(submission_id)
    
    cursor.close()
    conn.close()
    
    return render_template('student/my_submission_reviews.html', 
                          submission=submission, 
                          reviews=reviews)