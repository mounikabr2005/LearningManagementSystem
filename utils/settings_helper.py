from models.database import get_db_connection

def get_setting(key, default=None):
    """Get a single setting value"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('SELECT setting_value FROM system_settings WHERE setting_key = %s', (key,))
    result = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    if result:
        return result['setting_value']
    return default

def get_all_settings():
    """Get all settings as a dictionary"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute('SELECT * FROM system_settings ORDER BY setting_key')
    settings = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    # Convert to dictionary
    settings_dict = {}
    for setting in settings:
        settings_dict[setting['setting_key']] = {
            'value': setting['setting_value'],
            'description': setting['description']
        }
    
    return settings_dict

def update_setting(key, value):
    """Update a setting value"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE system_settings 
        SET setting_value = %s 
        WHERE setting_key = %s
    ''', (value, key))
    
    conn.commit()
    affected = cursor.rowcount
    
    cursor.close()
    conn.close()
    
    return affected > 0

def update_multiple_settings(settings_dict):
    """Update multiple settings at once"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    for key, value in settings_dict.items():
        cursor.execute('''
            UPDATE system_settings 
            SET setting_value = %s 
            WHERE setting_key = %s
        ''', (value, key))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return True