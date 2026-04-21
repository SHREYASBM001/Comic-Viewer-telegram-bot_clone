#!/usr/bin/env python3
"""
Development utility script for Telegram Comic Reader
"""
import os
import sys
import sqlite3
import shutil
import argparse
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent
BACKEND_DIR = PROJECT_ROOT / 'backend'
TEMP_COMICS_DIR = BACKEND_DIR / 'temp_comics'
DATABASE_FILE = BACKEND_DIR / 'comics.db'


def clean_temp_files():
    """Delete all temporary comic extraction files"""
    if TEMP_COMICS_DIR.exists():
        file_count = len(list(TEMP_COMICS_DIR.glob('**/*')))
        shutil.rmtree(TEMP_COMICS_DIR)
        TEMP_COMICS_DIR.mkdir(exist_ok=True)
        print(f"✅ Cleaned {file_count} files from temp_comics/")
    else:
        print("ℹ️  No temp_comics directory found")


def reset_database():
    """Reset the database (delete and recreate)"""
    if DATABASE_FILE.exists():
        DATABASE_FILE.unlink()
        print(f"✅ Deleted database: {DATABASE_FILE}")
    
    # Reinitialize
    sys.path.insert(0, str(BACKEND_DIR))
    from database import init_db
    init_db()
    print("✅ Database reinitialized")


def list_sessions():
    """List all active sessions in database"""
    if not DATABASE_FILE.exists():
        print("❌ Database doesn't exist")
        return
    
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM comic_sessions ORDER BY created_at DESC')
        sessions = cursor.fetchall()
        
        if not sessions:
            print("No active sessions")
            return
        
        print(f"\n{'Session ID':<37} {'User':<12} {'Pages':<8} {'Current':<8} {'Created':<19}")
        print("-" * 90)
        
        for row in sessions:
            session_id = row[0][:8] + '...'
            user_id = row[1]
            total_pages = row[4]
            current_page = row[5]
            created_at = row[6]
            print(f"{session_id:<37} {user_id:<12} {total_pages:<8} {current_page:<8} {created_at:<19}")
        
        print(f"\nTotal sessions: {len(sessions)}")
        
    except Exception as e:
        print(f"❌ Error reading database: {e}")
    finally:
        conn.close()


def delete_session(session_id):
    """Delete a specific session"""
    if not DATABASE_FILE.exists():
        print("❌ Database doesn't exist")
        return
    
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        
        # Get session details first
        cursor.execute('SELECT extract_id FROM comic_sessions WHERE session_id LIKE ?', 
                      (session_id + '%',))
        result = cursor.fetchone()
        
        if not result:
            print(f"❌ Session not found: {session_id}")
            conn.close()
            return
        
        extract_id = result[0]
        
        # Delete from database
        cursor.execute('DELETE FROM comic_sessions WHERE session_id LIKE ?', 
                      (session_id + '%',))
        conn.commit()
        
        # Delete from filesystem
        extract_dir = TEMP_COMICS_DIR / extract_id
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
            print(f"✅ Deleted extraction folder")
        
        print(f"✅ Deleted session: {session_id}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        conn.close()


def disk_usage():
    """Show disk usage of temporary files"""
    total_size = 0
    file_count = 0
    
    if TEMP_COMICS_DIR.exists():
        for file in TEMP_COMICS_DIR.rglob('*'):
            if file.is_file():
                total_size += file.stat().st_size
                file_count += 1
    
    size_mb = total_size / (1024 * 1024)
    print(f"📊 Disk Usage:")
    print(f"   Temp files: {file_count} files, {size_mb:.2f} MB")
    
    if DATABASE_FILE.exists():
        db_size = DATABASE_FILE.stat().st_size / 1024
        print(f"   Database: {db_size:.2f} KB")


def health_check():
    """Check if application is properly set up"""
    print("🔍 Health Check:")
    
    checks = []
    
    # Check Python version
    if sys.version_info >= (3, 8):
        checks.append(('✅ Python version', '3.8+'))
    else:
        checks.append(('❌ Python version', f'{sys.version_info.major}.{sys.version_info.minor}'))
    
    # Check .env
    env_file = PROJECT_ROOT / '.env'
    if env_file.exists():
        checks.append(('✅ .env file', 'Found'))
    else:
        checks.append(('❌ .env file', 'Not found'))
    
    # Check requirements installed
    try:
        import flask
        import telegram
        checks.append(('✅ Dependencies', 'Installed'))
    except ImportError as e:
        checks.append(('❌ Dependencies', f'Missing: {e}'))
    
    # Check directory structure
    backend_ok = BACKEND_DIR.exists()
    checks.append(('✅' if backend_ok else '❌', 'backend/ folder', 'Found' if backend_ok else 'Missing'))
    
    # Check temp folder exists
    temp_ok = TEMP_COMICS_DIR.exists()
    checks.append(('✅' if temp_ok else '❌', 'temp_comics/ folder', 'Found' if temp_ok else 'Missing'))
    
    for check in checks:
        if len(check) == 3:
            print(f"   {check[0]} {check[1]}: {check[2]}")
        else:
            print(f"   {check[0]}: {check[1]}")


def main():
    parser = argparse.ArgumentParser(
        description='Telegram Comic Reader - Development utilities'
    )
    parser.add_argument('command', nargs='?', 
                       choices=['clean', 'reset', 'sessions', 'delete', 'disk', 'health'],
                       help='Command to run')
    parser.add_argument('--session', help='Session ID (for delete command)')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    if args.command == 'clean':
        clean_temp_files()
    elif args.command == 'reset':
        confirm = input("⚠️  This will delete all sessions and files. Continue? (yes/no): ")
        if confirm.lower() == 'yes':
            clean_temp_files()
            reset_database()
        else:
            print("Cancelled")
    elif args.command == 'sessions':
        list_sessions()
    elif args.command == 'delete':
        if not args.session:
            print("❌ Please provide --session ID")
        else:
            delete_session(args.session)
    elif args.command == 'disk':
        disk_usage()
    elif args.command == 'health':
        health_check()


if __name__ == '__main__':
    main()
