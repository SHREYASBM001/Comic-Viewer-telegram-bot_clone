# Telegram Comic Reader - Setup Guide

## Project Overview

A Telegram bot with integrated web app for reading comic books (CBZ, CBR, ZIP, RAR, PDF) directly within Telegram's WebView interface.

### Key Features
- ✅ Upload CBZ, CBR, ZIP, RAR, or PDF files
- ✅ Read comics and PDFs in Telegram's native webview
- ✅ Touch-friendly navigation (swipe, buttons, zoom)
- ✅ Automatic session management
- ✅ Private, secure file handling
- ✅ Auto-cleanup after 24 hours

## Prerequisites

- Python 3.8+
- pip (Python package manager)
- Telegram account and Telegram Bot API token
- (Optional) UnRAR utility for RAR support

### Get Telegram Bot Token

1. Open Telegram and search for **@BotFather**
2. Send `/start` and follow instructions
3. Send `/newbot` to create a new bot
4. Copy your bot token (you'll need this)
5. Note the bot username

## Installation

### 1. Clone/Download Project

```bash
cd "c:\Users\shrey\OneDrive\Desktop\New Pr"
```

### 2. Create Virtual Environment (Recommended)

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**
```cmd
python -m venv venv
venv\Scripts\activate.bat
```

**macOS/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r backend/requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
copy .env.example .env
```

Edit `.env` and set your values:
```
TELEGRAM_BOT_TOKEN=YOUR_BOT_TOKEN_FROM_BOTFATHER
WEB_APP_URL=http://localhost:5000/comic
SERVER_HOST=0.0.0.0
SERVER_PORT=5000
```

### 5. Optional: Install RAR Support

For RAR file support, install UnRAR:

**Windows:**
- Download from: https://www.win-rar.com/
- Or use Chocolatey: `choco install unrar`

**Ubuntu/Debian:**
```bash
sudo apt-get install unrar
```

**macOS:**
```bash
brew install unrar
```

## Running the Application

### Development Mode (Local Testing)

**Terminal 1 - Start Flask Server:**
```bash
cd backend
python app.py
```

Output should show:
```
* Running on http://0.0.0.0:5000
```

**Terminal 2 - Start Telegram Bot:**
```bash
cd backend
python bot.py
```

Output should show:
```
Bot starting...
```

### Testing Locally

1. Find your bot on Telegram (search for your bot username)
2. Send it a test comic file (CBZ/CBR/ZIP/RAR)
3. Tap the "📖 Open Comic Reader" button
4. The web app should load in Telegram's WebView

## Production Deployment

### For Cloud Deployment (AWS, Heroku, DigitalOcean, etc.)

1. **Update `.env` with production URLs:**
   ```
   TELEGRAM_BOT_TOKEN=YOUR_BOT_TOKEN
   WEB_APP_URL=https://your-domain.com/comic
   SERVER_HOST=0.0.0.0
   SERVER_PORT=5000
   ```

2. **Deploy Backend:**
   ```bash
   # Install on server
   pip install -r requirements.txt
   
   # Run with production server (not Flask debug)
   gunicorn -w 4 -b 0.0.0.0:5000 app:app
   ```

3. **Set up domain with HTTPS:**
   - Use Let's Encrypt for free SSL
   - Point `your-domain.com` to your server

4. **Environment Setup:**
   - Set environment variables on server
   - Or create `.env` file in production

### Recommended: Use Docker

Create `Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
```

Build and run:
```bash
docker build -t comic-reader .
docker run -e TELEGRAM_BOT_TOKEN=YOUR_TOKEN -p 5000:5000 comic-reader
```

## Project Structure

```
New Pr/
├── backend/
│   ├── app.py                 # Flask web server
│   ├── bot.py                # Telegram bot handler
│   ├── config.py             # Configuration settings
│   ├── utils.py              # Archive extraction utilities
│   ├── database.py           # Database operations
│   ├── requirements.txt       # Python dependencies
│   ├── temp_comics/          # Temporary extracted files
│   ├── static/               # Static assets
│   └── comics.db             # SQLite database (auto-created)
├── frontend/                 # (Optional) Frontend source files
├── docs/                     # Documentation
│   ├── SETUP.md             # This file
│   └── API.md               # API documentation
├── .env.example             # Environment template
└── .env                     # Your configuration (not in git)
```

## API Endpoints

### Upload Comic
- **POST** `/api/upload`
- **Body:** form-data with `file` and `user_id`
- **Response:** `{ session_id, total_pages, reader_url }`

### Get Session Info
- **GET** `/api/session/<session_id>?user_id=<user_id>`
- **Response:** Session details

### Get Image
- **GET** `/api/image/<session_id>/<page_number>?user_id=<user_id>`
- **Response:** Image file

### Update Page Position
- **PUT** `/api/page-position/<session_id>?user_id=<user_id>`
- **Body:** `{ page_number }`

### Close Session
- **DELETE** `/api/close-session/<session_id>?user_id=<user_id>`

See [API.md](API.md) for detailed documentation.

## Troubleshooting

### "Bot not responding"
- Check `TELEGRAM_BOT_TOKEN` is correct
- Bot should show "Bot starting..." message
- Make sure bot.py is running in separate terminal

### "Backend not responding"
- Check Flask server is running: `python app.py`
- Verify port 5000 is available
- Check firewall settings

### "File too large" error
- Default limit is 20MB (Telegram limit)
- Edit `config.py` to change `MAX_FILE_SIZE` if needed

### "RAR support not installed"
- Install python package: `pip install rarfile`
- Install UnRAR utility (see Prerequisites)

### Images not loading in web app
- Check browser console for errors
- Verify session_id and user_id are valid
- Check temp_comics folder for extracted files

### Database errors
- Delete `comics.db` file and restart bot
- Database will be recreated automatically

## Security Notes

- ⚠️ All files are stored locally and deleted after 24 hours
- ⚠️ Sessions are tied to user_id for privacy
- ⚠️ Never share your `TELEGRAM_BOT_TOKEN`
- ⚠️ Session URLs include user_id - don't share session links
- ⚠️ For production, use HTTPS and strong secret tokens

## Performance Tips

- **Large files:** Consider increasing session timeout in `config.py`
- **Many users:** Deploy on more powerful server or use load balancing
- **Storage:** Monitor `backend/temp_comics` folder size
- **Database:** Backup SQLite database periodically

## Support & Development

For issues or features:
1. Check [Troubleshooting](#troubleshooting) section
2. Check application logs in terminal
3. Review database.db after errors

## License

This project is provided as-is for personal use.

---

Happy reading! 📖✨
