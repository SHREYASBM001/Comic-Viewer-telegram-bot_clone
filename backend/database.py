"""
Database operations for session and comic management
"""
import sqlite3
import json
import os
from datetime import datetime, timedelta
from config import DATABASE_PATH, SESSION_TIMEOUT


def init_db():
    """Initialize database tables"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    # Comics sessions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS comic_sessions (
            session_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            extract_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            total_pages INTEGER NOT NULL,
            current_page INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_accessed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            image_paths TEXT NOT NULL
        )
    ''')
    
    # User sessions table for tracking active readers
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_sessions (
            user_id INTEGER PRIMARY KEY,
            current_session_id TEXT,
            last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()


def create_comic_session(session_id, user_id, extract_id, filename, total_pages, image_paths):
    """Create a new comic reading session"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            INSERT INTO comic_sessions 
            (session_id, user_id, extract_id, filename, total_pages, image_paths)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session_id, user_id, extract_id, filename, total_pages, json.dumps(image_paths)))
        
        cursor.execute('''
            INSERT OR REPLACE INTO user_sessions (user_id, current_session_id)
            VALUES (?, ?)
        ''', (user_id, session_id))
        
        conn.commit()
        return True
    except Exception as e:
        print(f"Database error: {str(e)}")
        return False
    finally:
        conn.close()


def get_comic_session(session_id):
    """Retrieve comic session details"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('SELECT * FROM comic_sessions WHERE session_id = ?', (session_id,))
        row = cursor.fetchone()
        
        if row:
            return {
                'session_id': row[0],
                'user_id': row[1],
                'extract_id': row[2],
                'filename': row[3],
                'total_pages': row[4],
                'current_page': row[5],
                'created_at': row[6],
                'last_accessed': row[7],
                'image_paths': json.loads(row[8])
            }
        return None
    finally:
        conn.close()


def update_page_position(session_id, page_number):
    """Update current page position for a session"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('''
            UPDATE comic_sessions 
            SET current_page = ?, last_accessed = CURRENT_TIMESTAMP
            WHERE session_id = ?
        ''', (page_number, session_id))
        conn.commit()
        return True
    except Exception as e:
        print(f"Database error: {str(e)}")
        return False
    finally:
        conn.close()


def delete_comic_session(session_id):
    """Delete a comic session"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cursor.execute('DELETE FROM comic_sessions WHERE session_id = ?', (session_id,))
        conn.commit()
        return True
    except Exception as e:
        print(f"Database error: {str(e)}")
        return False
    finally:
        conn.close()


def cleanup_expired_sessions(max_age=None):
    """Remove expired sessions and cleanup associated files"""
    if max_age is None:
        max_age = SESSION_TIMEOUT
    
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    try:
        cutoff_time = (datetime.now() - max_age).isoformat()
        cursor.execute('''
            SELECT session_id, extract_id FROM comic_sessions 
            WHERE last_accessed < ?
        ''', (cutoff_time,))
        
        expired_sessions = cursor.fetchall()
        
        for session_id, extract_id in expired_sessions:
            # Import utils here to avoid circular imports
            from utils import cleanup_extraction
            cleanup_extraction(extract_id)
            cursor.execute('DELETE FROM comic_sessions WHERE session_id = ?', (session_id,))
        
        conn.commit()
        return len(expired_sessions)
    except Exception as e:
        print(f"Cleanup error: {str(e)}")
        return 0
    finally:
        conn.close()


def validate_session(session_id, user_id):
    """Validate that a session belongs to the requesting user"""
    session = get_comic_session(session_id)
    if session and session['user_id'] == user_id:
        return True
    return False
