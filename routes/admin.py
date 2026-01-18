from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
from models.database import get_db_connection
import sys
sys.path.append('..')
from utils.settings_helper import get_all_settings, update_multiple_settings
bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session['role'] != 'admin':
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@bp.route('/dashboard')
@admin_required
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get statistics
    cursor.execute('SELECT COUNT(*) as total FROM users WHERE role = "student"')
    total_students = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM users WHERE role = "instructor"')
    total_instructors = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM courses')
    total_courses = cursor.fetchone()['total']
    
    cursor.execute('SELECT COUNT(*) as total FROM assignments')
    total_assignments = cursor.fetchone()['total']
    
    cursor.close()
    conn.close()
    
    stats = {
        'students': total_students,
        'instructors': total_instructors,
        'courses': total_courses,
        'assignments': total_assignments
    }
    
    return render_template('admin/dashboard.html', stats=stats)

# ============ USER MANAGEMENT ============

@bp.route('/users')
@admin_required
def manage_users():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT id, username, email, role, created_at FROM users ORDER BY created_at DESC')
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/manage_users.html', users=users)

@bp.route('/users/add', methods=['GET', 'POST'])
@admin_required
def add_user():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        
        hashed_password = generate_password_hash(password)
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('INSERT INTO users (username, email, password, role) VALUES (%s, %s, %s, %s)',
                          (username, email, hashed_password, role))
            conn.commit()
            cursor.close()
            conn.close()
            
            flash(f'User {username} created successfully!', 'success')
            return redirect(url_for('admin.manage_users'))
        except Exception as e:
            flash(f'Error creating user: {str(e)}', 'error')
    
    return render_template('admin/add_user.html')

@bp.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@admin_required
def edit_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        role = request.form['role']
        new_password = request.form.get('new_password')
        
        try:
            if new_password:
                hashed_password = generate_password_hash(new_password)
                cursor.execute('UPDATE users SET username = %s, email = %s, role = %s, password = %s WHERE id = %s',
                              (username, email, role, hashed_password, user_id))
            else:
                cursor.execute('UPDATE users SET username = %s, email = %s, role = %s WHERE id = %s',
                              (username, email, role, user_id))
            
            conn.commit()
            flash('User updated successfully!', 'success')
            return redirect(url_for('admin.manage_users'))
        except Exception as e:
            flash(f'Error updating user: {str(e)}', 'error')
        finally:
            cursor.close()
            conn.close()
    
    cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    
    return render_template('admin/edit_user.html', user=user)

@bp.route('/users/delete/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM users WHERE id = %s', (user_id,))
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('User deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting user: {str(e)}', 'error')
    
    return redirect(url_for('admin.manage_users'))

# ============ COURSE MANAGEMENT ============

@bp.route('/courses')
@admin_required
def manage_courses():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('''
        SELECT c.*, u.username as instructor_name 
        FROM courses c 
        JOIN users u ON c.instructor_id = u.id 
        ORDER BY c.created_at DESC
    ''')
    courses = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('admin/manage_courses.html', courses=courses)

@bp.route('/courses/delete/<int:course_id>', methods=['POST'])
@admin_required
def delete_course(course_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Delete related records first
        cursor.execute('DELETE FROM materials WHERE course_id = %s', (course_id,))
        cursor.execute('DELETE FROM enrollments WHERE course_id = %s', (course_id,))
        cursor.execute('DELETE FROM assignments WHERE course_id = %s', (course_id,))
        cursor.execute('DELETE FROM courses WHERE id = %s', (course_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Course deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting course: {str(e)}', 'error')
    
    return redirect(url_for('admin.manage_courses'))

# ============ SYSTEM SETTINGS ============

# Replace the existing settings route with this:

@bp.route('/settings', methods=['GET', 'POST'])
@admin_required
def settings():
    if request.method == 'POST':
        # Get form data
        settings_to_update = {
            'site_name': request.form.get('site_name'),
            'max_file_size': request.form.get('max_file_size'),
            'allow_registration': '1' if request.form.get('allow_registration') else '0',
            'email_notifications': '1' if request.form.get('email_notifications') else '0',
            'peer_review_enabled': '1' if request.form.get('peer_review_enabled') else '0',
            'min_peer_reviewers': request.form.get('min_peer_reviewers', '3')
        }
        
        # Validate max_file_size
        try:
            max_size = int(settings_to_update['max_file_size'])
            if max_size < 1 or max_size > 500:
                flash('Max file size must be between 1 and 500 MB', 'error')
                return redirect(url_for('admin.settings'))
        except ValueError:
            flash('Invalid file size value', 'error')
            return redirect(url_for('admin.settings'))
        
        # Validate min_peer_reviewers
        try:
            min_reviewers = int(settings_to_update['min_peer_reviewers'])
            if min_reviewers < 1 or min_reviewers > 10:
                flash('Minimum peer reviewers must be between 1 and 10', 'error')
                return redirect(url_for('admin.settings'))
        except ValueError:
            flash('Invalid peer reviewer value', 'error')
            return redirect(url_for('admin.settings'))
        
        # Update settings
        try:
            update_multiple_settings(settings_to_update)
            
            # Update Flask config for max file size
            from flask import current_app
            current_app.config['MAX_CONTENT_LENGTH'] = max_size * 1024 * 1024
            
            flash('Settings updated successfully!', 'success')
        except Exception as e:
            flash(f'Error updating settings: {str(e)}', 'error')
        
        return redirect(url_for('admin.settings'))
    
    # GET request - load current settings
    current_settings = get_all_settings()
    return render_template('admin/settings.html', settings=current_settings)
# ============ SUPPORT TICKETS ============

@bp.route('/support')
@admin_required
def support():
    # This is a placeholder - you can extend with a support ticket system
    return render_template('admin/support.html')

# ============ REPORTS ============

@bp.route('/reports')
@admin_required
def reports():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get enrollment statistics
    cursor.execute('''
        SELECT c.title, COUNT(e.id) as enrollments
        FROM courses c
        LEFT JOIN enrollments e ON c.id = e.course_id
        GROUP BY c.id, c.title
        ORDER BY enrollments DESC
    ''')
    course_enrollments = cursor.fetchall()
    
    # Get submission statistics
    cursor.execute('''
        SELECT u.username, COUNT(s.id) as submissions
        FROM users u
        LEFT JOIN submissions s ON u.id = s.student_id
        WHERE u.role = 'student'
        GROUP BY u.id, u.username
        ORDER BY submissions DESC
        LIMIT 10
    ''')
    top_students = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin/reports.html', 
                          course_enrollments=course_enrollments,
                          top_students=top_students)