

# Telegram Comic Reader Web App

A Telegram bot with integrated web app that allows users to read comic book files (CBZ, CBR, ZIP, RAR) directly within Telegram's native WebView interface.

## 🎯 Features

✅ **Easy Upload** - Send comic files directly to the bot  
✅ **Built-in Reader** - Read in Telegram without external apps  
✅ **Multiple Formats** - Support for CBZ, CBR, ZIP, and RAR archives  
✅ **Touch Friendly** - Swipe navigation, zoom, and intuitive controls  
✅ **Session Management** - Saves reading position automatically  
✅ **Private & Secure** - Files deleted after 24 hours, per-user access control  
✅ **Fast Processing** - Quick extraction and image serving  
✅ **Mobile Optimized** - Perfect for reading on the go  

## 📋 What's Included

### Backend Components
- **Flask Web Server** (`app.py`) - Serves the web app and handles file uploads
- **Telegram Bot** (`bot.py`) - Handles file uploads and generates reader links
- **Archive Handler** (`utils.py`) - Extracts and manages comic files
- **Database** (`database.py`) - SQLite-based session management
- **Configuration** (`config.py`) - Centralized settings

### Frontend Components
- Upload interface with drag-and-drop
- Full-featured comic reader with:
  - Page-by-page navigation
  - Swipe gestures for page turning
  - Double-tap zoom
  - Responsive design for mobile
  - Progress bar and page counter
  - Dark mode UI optimized for reading

### Documentation
- **SETUP.md** - Complete installation and deployment guide
- **API.md** - Detailed API documentation for developers

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Telegram Bot Token (get from @BotFather)

### Installation

```bash
# 1. Navigate to the project folder


# 2. Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1  # Windows PowerShell

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. Configure your bot token
copy .env.example .env
# Edit .env and set TELEGRAM_BOT_TOKEN
```

### Running Locally

**Terminal 1 - Start Web Server:**
```bash
cd backend
python app.py
```

**Terminal 2 - Start Bot:**
```bash
cd backend
python bot.py
```

Then find your bot on Telegram and send it a comic file!

## 📁 File Format Support

| Format | Status | Notes |
|--------|--------|-------|
| CBZ | ✅ Full | Comic book ZIP format |
| CBR | ✅ Full | Comic book RAR format (requires UnRAR) |
| ZIP | ✅ Full | Standard ZIP with images |
| RAR | ✅ Full | Standard RAR with images (requires UnRAR) |

**Supported image formats:** JPG, PNG, WebP, GIF  
**Maximum file size:** 20MB

## 🎮 How to Use

1. **Find your bot** on Telegram (search for the bot username)
2. **Send a comic file** (CBZ, CBR, ZIP, or RAR)
3. **Tap the button** "📖 Open Comic Reader"
4. **Start reading!**
   - Swipe left/right to turn pages
   - Use Previous/Next buttons
   - Double-tap to zoom
   - Tap back button to return

## 📚 Reading Controls

| Action | Effect |
|--------|--------|
| Swipe Left | Next page |
| Swipe Right | Previous page |
| Tap Prev/Next | Page navigation |
| Double Tap | Zoom in/out |
| Tap ← Button | Exit reader |
| Keyboard Arrows | Previous/Next (desktop) |

## 🔒 Security & Privacy

- 🔐 **Per-user access** - Only you can read your comics
- 🗑️ **Auto-cleanup** - Files deleted after 24 hours
- 🔑 **Session tokens** - Unique IDs for each reading session
- 📱 **Device only** - No cloud storage of your files
- ✅ **Open source** - See exactly how your data is handled

## 📖 Documentation

### For Users
- [SETUP.md](docs/SETUP.md) - Installation and usage guide
- [Troubleshooting section](docs/SETUP.md#troubleshooting) - Common issues and fixes

### For Developers
- [API.md](docs/API.md) - Complete API reference
- [Project Structure](docs/SETUP.md#project-structure) - Directory layout

## 🛠️ Technical Details

### Architecture
```
┌─────────────────────┐
│   Telegram User     │
│   (Mobile/Desktop)  │
└──────────┬──────────┘
           │
    ┌──────▼──────┐
    │  Telegram   │
    │   Bot API   │
    └──────┬──────┘
           │
    ┌──────▼──────────┐
    │  Flask Server   │
    │   (app.py)      │
    ├─────────────────┤
    │ • File Upload   │
    │ • Archive Ext.  │
    │ • Image Serving │
    │ • Session Mgmt  │
    └──────┬──────────┘
           │
    ┌──────▼──────────┐
    │  SQLite DB      │
    │  Temp Storage   │
    └─────────────────┘
```

### Tech Stack
- **Backend:** Flask, Python
- **Bot:** python-telegram-bot
- **Database:** SQLite
- **Frontend:** Vanilla JavaScript, async/await
- **Archive Handling:** zipfile, rarfile

## 📦 Dependencies

```
Flask==3.0.0              # Web framework
Flask-CORS==4.0.0         # CORS support
python-telegram-bot==20.3 # Telegram API
python-dotenv==1.0.0      # Environment config
requests==2.31.0          # HTTP requests
rarfile==4.1              # RAR extraction
```

## ⚙️ Configuration

Edit `.env` to customize:
```env
TELEGRAM_BOT_TOKEN=your_token_here
WEB_APP_URL=http://localhost:5000/comic
SERVER_PORT=5000
```

See [config.py](backend/config.py) for all available settings.

## 🚢 Deployment

The app can be deployed to:
- **AWS** (EC2, Lambda)
- **Heroku**
- **Google Cloud**
- **Azure**
- **DigitalOcean**
- **Docker** (included example)

See [SETUP.md - Production Deployment](docs/SETUP.md#production-deployment) for details.

## 📊 Performance

- **Upload speed:** Full processing within seconds
- **Image serving:** Instant load with caching
- **Memory usage:** Efficient stream processing
- **Cleanup:** Automatic removal of old files

## 🐛 Troubleshooting

Common issues and solutions are documented in [SETUP.md](docs/SETUP.md#troubleshooting).

**Quick Help:**
- Bot not responding? Check `TELEGRAM_BOT_TOKEN` in `.env`
- Backend error? Ensure `python app.py` is running
- File too large? Max is 20MB (Telegram limit)
- RAR not working? Install UnRAR utility

## 📝 Project Structure

```
New Pr/
├── backend/
│   ├── app.py                 # Flask server & web app
│   ├── bot.py                # Telegram bot
│   ├── config.py             # Settings
│   ├── utils.py              # Archive tools
│   ├── database.py           # Database ops
│   ├── requirements.txt       # Dependencies
│   ├── temp_comics/          # Temp files
│   └── comics.db             # Sessions (auto)
├── docs/
│   ├── SETUP.md              # Installation guide
│   └── API.md                # API reference
├── .env.example              # Config template
└── README.md                 # This file
```

## 🤝 Contributing

Improvements and fixes are welcome!

## 📄 License

This project is provided for personal use.

## ⭐ Support

If you find this useful, consider:
- Starring the repository
- Sharing with other comic fans
- Contributing improvements

---

**Happy reading! 📖✨**

For detailed setup and usage instructions, see [SETUP.md](docs/SETUP.md)
