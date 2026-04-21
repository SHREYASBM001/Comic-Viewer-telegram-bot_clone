#!/usr/bin/env python3
"""
Telegram Comic Reader - Combined Server and Bot Launcher
Run both Flask server and Telegram bot in a single process
"""
import os
import sys
import time
import threading
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

def run_flask():
    """Run Flask server"""
    from app import app
    print("🌐 Starting Flask server on port 5000...")
    app.run(host='0.0.0.0', port=5000, debug=False)


def run_bot():
    """Run Telegram bot"""
    # Give Flask time to start
    time.sleep(2)
    print("🤖 Starting Telegram bot...")
    try:
        from bot import main
        main()
    except KeyboardInterrupt:
        print("Bot stopped")


def check_env():
    """Check if .env is configured"""
    if not os.path.exists('.env'):
        print("❌ .env file not found!")
        print("   Please copy .env.example to .env and configure it:")
        print("   1. copy .env.example .env")
        print("   2. Edit .env with your TELEGRAM_BOT_TOKEN")
        sys.exit(1)
    
    from dotenv import load_dotenv
    load_dotenv()
    
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token or token == 'YOUR_BOT_TOKEN_HERE':
        print("❌ TELEGRAM_BOT_TOKEN not set in .env!")
        sys.exit(1)


if __name__ == '__main__':
    check_env()
    
    print("=" * 50)
    print("🎬 Telegram Comic Reader - Starting")
    print("=" * 50)
    
    os.chdir(os.path.join(os.path.dirname(__file__), 'backend'))
    
    # Start Flask in main thread
    flask_thread = threading.Thread(target=run_flask, daemon=False)
    flask_thread.start()
    
    # Start bot in separate thread
    bot_thread = threading.Thread(target=run_bot, daemon=False)
    bot_thread.start()
    
    try:
        flask_thread.join()
    except KeyboardInterrupt:
        print("\n👋 Shutting down...")
        sys.exit(0)
