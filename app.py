from flask import Flask, render_template, session, redirect, url_for
from config import Config
import os
import sys

app = Flask(__name__)
app.config.from_object(Config)

# Create upload directories
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'materials'), exist_ok=True)
os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'assignments'), exist_ok=True)

# Import routes
from routes import auth, instructor, student, admin

# Register blueprints
app.register_blueprint(auth.bp)
app.register_blueprint(instructor.bp)
app.register_blueprint(student.bp)
app.register_blueprint(admin.bp)

# Load dynamic settings from database
def load_dynamic_settings():
    """Load settings from database and update Flask config"""
    try:
        sys.path.append('.')
        from utils.settings_helper import get_setting
        
        # Update max file size from database
        max_size = get_setting('max_file_size', '50')
        app.config['MAX_CONTENT_LENGTH'] = int(max_size) * 1024 * 1024
        
        print(f"✓ Loaded settings: Max file size = {max_size} MB")
    except Exception as e:
        print(f"⚠ Could not load dynamic settings: {e}")
        print("⚠ Using default settings")

# Load settings on startup
with app.app_context():
    load_dynamic_settings()

@app.route('/')
def index():
    if 'user_id' in session:
        if session['role'] == 'instructor':
            return redirect(url_for('instructor.dashboard'))
        elif session['role'] == 'student':
            return redirect(url_for('student.dashboard'))
        elif session['role'] == 'admin':
            return redirect(url_for('admin.dashboard'))
    return redirect(url_for('auth.login'))

if __name__ == '__main__':
    app.run(debug=True)