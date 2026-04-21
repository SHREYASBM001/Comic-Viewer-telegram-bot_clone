"""
Configuration for the Telegram Comic Reader application
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Telegram Bot Credentials
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '8551234060:AAH95cnYLFaRNRcb1td6OECd4j0G6eyu1DI')
TELEGRAM_WEBHOOK_URL = os.environ.get('TELEGRAM_WEBHOOK_URL', 'https://yourdomain.com/webhook')

# Web App Config
WEB_APP_URL = os.environ.get('WEB_APP_URL', 'http://localhost:5000/comic')
SERVER_PORT = int(os.environ.get('SERVER_PORT', 5000))
SERVER_HOST = os.environ.get('SERVER_HOST', '0.0.0.0')

# File Handling
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'temp_comics')
ALLOWED_EXTENSIONS = {'cbz', 'cbr', 'zip', 'rar', 'pdf'}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB limit from Telegram
TEMP_FILE_CLEANUP_INTERVAL = timedelta(hours=24)

# Database
DATABASE_PATH = os.path.join(os.path.dirname(__file__), 'comics.db')

# Image Formats
SUPPORTED_IMAGE_FORMATS = {'jpg', 'jpeg', 'png', 'webp', 'gif'}

# Session Management
SESSION_TIMEOUT = timedelta(hours=2)

# Create upload folder if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
