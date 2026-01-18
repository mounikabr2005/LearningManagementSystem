import random
from models.database import get_db_connection

def assign_peer_reviews(assignment_id):
    """
    Automatically assign 3 random peers to review each submission
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get all students who submitted this assignment
    cursor.execute('''
        SELECT DISTINCT student_id 
        FROM submissions 
        WHERE assignment_id = %s
    ''', (assignment_id,))
    
    students = [row['student_id'] for row in cursor.fetchall()]
    
    # Need at least 4 students to do peer review (1 submitter + 3 reviewers)
    if len(students) < 4:
        cursor.close()
        conn.close()
        return False, "Need at least 4 students with submissions for peer review"
    
    # Clear existing assignments for this assignment
    cursor.execute('DELETE FROM peer_review_assignments WHERE assignment_id = %s', (assignment_id,))
    
    # Assign 3 random peers to each student
    for student_id in students:
        # Get other students (excluding the current student)
        other_students = [s for s in students if s != student_id]
        
        # Randomly select 3 peers
        if len(other_students) >= 3:
            selected_peers = random.sample(other_students, 3)
        else:
            selected_peers = other_students  # If less than 3, assign all available
        
        # Insert peer assignments
        for peer_id in selected_peers:
            try:
                cursor.execute('''
                    INSERT INTO peer_review_assignments (assignment_id, student_id, peer_student_id)
                    VALUES (%s, %s, %s)
                ''', (assignment_id, student_id, peer_id))
            except:
                pass  # Skip if already exists
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return True, "Peer review assignments created successfully"

def get_assigned_peer_reviews(student_id, assignment_id):
    """
    Get submissions that a student needs to review
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT s.*, u.username as submitter_name, a.title as assignment_title,
               pr.id as review_id, pr.rating, pr.comments, pr.reviewed_at
        FROM peer_review_assignments pra
        JOIN submissions s ON s.assignment_id = pra.assignment_id AND s.student_id = pra.peer_student_id
        JOIN users u ON s.student_id = u.id
        JOIN assignments a ON pra.assignment_id = a.id
        LEFT JOIN peer_reviews pr ON pr.submission_id = s.id AND pr.reviewer_id = %s
        WHERE pra.student_id = %s AND pra.assignment_id = %s
    ''', (student_id, student_id, assignment_id))
    
    reviews = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return reviews

def get_my_peer_reviews(submission_id):
    """
    Get all peer reviews for a specific submission
    """
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('''
        SELECT pr.*, u.username as reviewer_name
        FROM peer_reviews pr
        JOIN users u ON pr.reviewer_id = u.id
        WHERE pr.submission_id = %s
        ORDER BY pr.reviewed_at DESC
    ''', (submission_id,))
    
    reviews = cursor.fetchall()
    cursor.close()
    conn.close()
    
    return reviews