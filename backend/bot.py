"""
Telegram Bot for Comic Reader
Handles file uploads and generates Web App links
"""
import os
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import (
    Application, CommandHandler, MessageHandler, 
    filters, ContextTypes, ConversationHandler
)
from telegram.error import TelegramError
import requests

from config import (
    TELEGRAM_BOT_TOKEN, WEB_APP_URL, MAX_FILE_SIZE, ALLOWED_EXTENSIONS
)

# Enable logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# States for conversation
AWAITING_COMIC = 1


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    user = update.effective_user
    welcome_text = (
        f"👋 Hi {user.first_name}!\n\n"
        f"I'm your Comic Reader bot. Send me a comic file and I'll help you read it "
        f"right here in Telegram using the Web App!\n\n"
        f"📁 Supported formats: CBZ, CBR, ZIP, RAR, PDF\n"
        f"📦 Max file size: 20MB\n\n"
        f"Simply send a file and tap the button to start reading! 📖"
    )
    await update.message.reply_text(welcome_text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command handler"""
    help_text = (
        "📖 How to use Comic Reader Bot:\n\n"
        "1️⃣ Send me a comic file (CBZ, CBR, ZIP, RAR, or PDF)\n"
        "2️⃣ Tap the '📖 Open Comic Reader' button\n"
        "3️⃣ Start reading! Use:\n"
        "   • Swipe to change pages\n"
        "   • Tap left/right edges to turn pages\n"
        "   • Pinch to zoom\n"
        "   • Double tap to zoom\n"
        "   • Drag to pan while zoomed\n\n"
        "ℹ️ Your files are private and deleted after 24 hours\n"
        "💡 For best experience, use on mobile in Telegram app"
    )
    await update.message.reply_text(help_text)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle document/file uploads"""
    message = update.message
    document = message.document
    user = update.effective_user
    
    # Check file size
    if document.file_size and document.file_size > MAX_FILE_SIZE:
        await message.reply_text(
            f"❌ File too large!\n\n"
            f"File size: {document.file_size / 1024 / 1024:.1f}MB\n"
            f"Maximum: {MAX_FILE_SIZE / 1024 / 1024:.0f}MB"
        )
        return
    
    # Check file extension
    filename = document.file_name
    if not filename:
        await message.reply_text("❌ File has no name. Please try another file.")
        return
    
    file_ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    if file_ext not in ALLOWED_EXTENSIONS:
        await message.reply_text(
            f"❌ Unsupported file format: .{file_ext}\n\n"
            f"Supported formats: {', '.join(ALLOWED_EXTENSIONS).upper()}"
        )
        return
    
    # Acknowledge upload
    status_msg = await message.reply_text(
        f"📥 Received: {filename}\n"
        f"Processing your comic... ⏳"
    )
    
    try:
        # Download file from Telegram
        logger.info(f"Downloading file from user {user.id}: {filename}")
        file = await context.bot.get_file(document.file_id)
        file_path = f"/tmp/{document.file_id}_{filename}"
        await file.download_to_drive(file_path)
        
        # Upload to backend server
        logger.info(f"Uploading to backend: {filename}")
        with open(file_path, 'rb') as f:
            files = {'file': f}
            data = {'user_id': user.id}
            response = requests.post(
                'http://localhost:5000/api/upload',
                files=files,
                data=data,
                timeout=30
            )
        
        # Cleanup temporary file
        if os.path.exists(file_path):
            os.remove(file_path)
        
        if response.status_code not in [200, 201]:
            error_data = response.json()
            await status_msg.edit_text(
                f"❌ Error processing file:\n\n{error_data.get('error', 'Unknown error')}"
            )
            return
        
        # Get session data
        session_data = response.json()
        session_id = session_data['session_id']
        total_pages = session_data['total_pages']
        
        # Create web app button
        web_app_url = f"{WEB_APP_URL}?session_id={session_id}&user_id={user.id}"
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(
                text="📖 Open Comic Reader",
                web_app={"url": web_app_url}
            )]
        ])
        
        # Send success message with button
        await status_msg.edit_text(
            f"✅ Ready to read!\n\n"
            f"📄 {filename}\n"
            f"📑 {total_pages} pages\n\n"
            f"Tap the button to open the reader →",
            reply_markup=keyboard
        )
        
        logger.info(f"Successfully processed comic for user {user.id}: {session_id}")
        
    except requests.exceptions.ConnectionError:
        await status_msg.edit_text(
            "❌ Backend server not responding.\n\n"
            "Please make sure the server is running on http://localhost:5000"
        )
        logger.error("Backend server connection failed")
    except requests.exceptions.Timeout:
        await status_msg.edit_text(
            "⏱️ Processing took too long. Please try again with a smaller file."
        )
        logger.error("Backend request timeout")
    except Exception as error:
        await status_msg.edit_text(
            f"❌ Error: {str(error)}"
        )
        logger.error(f"Error processing document: {str(error)}")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages"""
    await update.message.reply_text(
        "📁 Please send me a comic file to read.\n\n"
        "Use /help for more information."
    )


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors caused by updates"""
    logger.error(
        f"Update {update} caused error {context.error}",
        exc_info=context.error
    )


def create_bot_commands():
    """Create list of bot commands for menu"""
    return [
        BotCommand("start", "Start the bot"),
        BotCommand("help", "Show help information"),
    ]


async def set_bot_commands(application: Application):
    """Set bot commands visible in Telegram UI"""
    try:
        await application.bot.set_my_commands(create_bot_commands())
        logger.info("Bot commands set successfully")
    except TelegramError as e:
        logger.error(f"Failed to set bot commands: {str(e)}")


def main():
    """Start the bot"""
    # Create application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    
    # Add error handler
    application.add_error_handler(error_handler)
    
    # Set bot commands
    application.post_init = set_bot_commands
    
    # Start polling
    logger.info("Bot starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
