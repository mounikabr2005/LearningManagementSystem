from werkzeug.security import generate_password_hash
import mysql.connector

# Database connection
conn = mysql.connector.connect(
    host='localhost',
    user='root',
    password='Mi@2015*',  # Add your MySQL password
    database='lms_db'
)

cursor = conn.cursor()

# First, modify the role enum to include admin
try:
    cursor.execute("ALTER TABLE users MODIFY role ENUM('instructor', 'student', 'admin') NOT NULL")
    conn.commit()
    print("✓ User roles updated to include admin")
except Exception as e:
    print(f"Role already updated or error: {e}")

# Create admin
admin_password = generate_password_hash('admin123')
try:
    cursor.execute(
        'INSERT INTO users (username, password, email, role) VALUES (%s, %s, %s, %s)',
        ('admin', admin_password, 'admin@lms.com', 'admin')
    )
    print("✓ Admin created: admin / admin123")
except Exception as e:
    print(f"Admin already exists or error: {e}")

# Create instructor
instructor_password = generate_password_hash('instructor123')
try:
    cursor.execute(
        'INSERT INTO users (username, password, email, role) VALUES (%s, %s, %s, %s)',
        ('instructor1', instructor_password, 'instructor@lms.com', 'instructor')
    )
    print("✓ Instructor created: instructor1 / instructor123")
except Exception as e:
    print(f"Instructor already exists or error: {e}")

# Create student
student_password = generate_password_hash('student123')
try:
    cursor.execute(
        'INSERT INTO users (username, password, email, role) VALUES (%s, %s, %s, %s)',
        ('student1', student_password, 'student@lms.com', 'student')
    )
    print("✓ Student created: student1 / student123")
except Exception as e:
    print(f"Student already exists or error: {e}")

conn.commit()
cursor.close()
conn.close()

print("\n✓ Setup complete!")
print("\nLogin Credentials:")
print("Admin: admin / admin123")
print("Instructor: instructor1 / instructor123")
print("Student: student1 / student123")