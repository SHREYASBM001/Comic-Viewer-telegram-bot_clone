"""
Flask Web App Server for Telegram Comic Reader
Handles file uploads, image serving, and session management
"""
from flask import Flask, request, jsonify, send_file, render_template_string
from flask_cors import CORS
import os
import uuid
import mimetypes
from werkzeug.utils import secure_filename
from datetime import datetime

from config import (
    WEB_APP_URL, SERVER_PORT, SERVER_HOST, UPLOAD_FOLDER,
    MAX_FILE_SIZE, ALLOWED_EXTENSIONS, SUPPORTED_IMAGE_FORMATS
)
from utils import extract_comic_archive, cleanup_extraction, is_allowed_file
from database import (
    init_db, create_comic_session, get_comic_session, 
    update_page_position, delete_comic_session, validate_session
)

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Configuration
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Initialize database
init_db()


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'ok'}), 200


@app.route('/', methods=['GET'])
def index():
    """Serve the web app"""
    return render_template_string(get_web_app_html()), 200


@app.route('/comic', methods=['GET'])
def comic():
    """Load comic reader for a session"""
    session_id = request.args.get('session_id')
    user_id_str = request.args.get('user_id')
    
    if not session_id or not user_id_str:
        return jsonify({'error': 'Missing session_id or user_id'}), 400
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        return jsonify({'error': 'Invalid user_id'}), 400
    
    # Validate session
    if not validate_session(session_id, user_id):
        return jsonify({'error': 'Invalid or expired session'}), 403
    
    session = get_comic_session(session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    
    return render_template_string(get_comic_reader_html(), 
                                 session_id=session_id,
                                 user_id=user_id), 200


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """
    Handle comic file upload
    Expects multipart/form-data with 'file' and 'user_id'
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    if 'user_id' not in request.form:
        return jsonify({'error': 'No user_id provided'}), 400
    
    try:
        user_id = int(request.form['user_id'])
    except ValueError:
        return jsonify({'error': 'Invalid user_id'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    if not is_allowed_file(file.filename):
        return jsonify({
            'error': 'Unsupported file format',
            'supported': list(ALLOWED_EXTENSIONS)
        }), 415
    
    # Check file size
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    
    if file_size > MAX_FILE_SIZE:
        return jsonify({
            'error': f'File too large (max {MAX_FILE_SIZE / 1024 / 1024:.0f}MB)',
            'file_size_mb': file_size / 1024 / 1024
        }), 413
    
    try:
        # Save uploaded file temporarily
        filename = secure_filename(file.filename)
        temp_upload_id = str(uuid.uuid4())
        upload_path = os.path.join(UPLOAD_FOLDER, f"{temp_upload_id}_{filename}")
        file.save(upload_path)
        
        # Extract archive
        extract_id = str(uuid.uuid4())
        extraction_result = extract_comic_archive(upload_path, extract_id)
        
        # Remove temporary upload file
        os.remove(upload_path)
        
        if not extraction_result['success']:
            return jsonify({'error': extraction_result['message']}), 400
        
        # Create session
        session_id = str(uuid.uuid4())
        image_paths = extraction_result['image_paths']
        total_pages = extraction_result['total_pages']
        
        if create_comic_session(session_id, user_id, extract_id, 
                               filename, total_pages, image_paths):
            return jsonify({
                'success': True,
                'session_id': session_id,
                'total_pages': total_pages,
                'reader_url': f"{WEB_APP_URL}?session_id={session_id}&user_id={user_id}"
            }), 201
        else:
            cleanup_extraction(extract_id)
            return jsonify({'error': 'Failed to create session'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500


@app.route('/api/session/<session_id>', methods=['GET'])
def get_session(session_id):
    """Get session information"""
    user_id_str = request.args.get('user_id')
    
    if not user_id_str:
        return jsonify({'error': 'Missing user_id'}), 400
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        return jsonify({'error': 'Invalid user_id'}), 400
    
    if not validate_session(session_id, user_id):
        return jsonify({'error': 'Unauthorized'}), 403
    
    session = get_comic_session(session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    
    return jsonify({
        'session_id': session['session_id'],
        'filename': session['filename'],
        'total_pages': session['total_pages'],
        'current_page': session['current_page'],
        'created_at': session['created_at']
    }), 200


@app.route('/api/image/<session_id>/<int:page_number>', methods=['GET'])
def get_image(session_id, page_number):
    """Serve image for a specific page"""
    user_id_str = request.args.get('user_id')
    
    if not user_id_str:
        return jsonify({'error': 'Missing user_id'}), 400
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        return jsonify({'error': 'Invalid user_id'}), 400
    
    if not validate_session(session_id, user_id):
        return jsonify({'error': 'Unauthorized'}), 403
    
    session = get_comic_session(session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    
    if page_number < 0 or page_number >= session['total_pages']:
        return jsonify({'error': 'Invalid page number'}), 400
    
    image_rel_path = session['image_paths'][page_number]
    extract_folder = os.path.join(UPLOAD_FOLDER, session['extract_id'])
    image_path = os.path.join(extract_folder, image_rel_path)
    
    if not os.path.exists(image_path):
        return jsonify({'error': 'Image not found'}), 404
    
    # Update last accessed page
    update_page_position(session_id, page_number)
    
    try:
        return send_file(
            image_path,
            mimetype=mimetypes.guess_type(image_path)[0] or 'image/jpeg'
        )
    except Exception as e:
        return jsonify({'error': f'Failed to serve image: {str(e)}'}), 500


@app.route('/api/page-position/<session_id>', methods=['PUT'])
def update_position(session_id):
    """Update current page position"""
    user_id_str = request.args.get('user_id')
    data = request.get_json()
    
    if not user_id_str:
        return jsonify({'error': 'Missing user_id'}), 400
    
    if not data or 'page_number' not in data:
        return jsonify({'error': 'Missing page_number'}), 400
    
    try:
        user_id = int(user_id_str)
        page_number = int(data['page_number'])
    except ValueError:
        return jsonify({'error': 'Invalid parameters'}), 400
    
    if not validate_session(session_id, user_id):
        return jsonify({'error': 'Unauthorized'}), 403
    
    session = get_comic_session(session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    
    if page_number < 0 or page_number >= session['total_pages']:
        return jsonify({'error': 'Invalid page number'}), 400
    
    if update_page_position(session_id, page_number):
        return jsonify({'success': True, 'page_number': page_number}), 200
    else:
        return jsonify({'error': 'Failed to update position'}), 500


@app.route('/api/close-session/<session_id>', methods=['DELETE'])
def close_session(session_id):
    """Close and cleanup a session"""
    user_id_str = request.args.get('user_id')
    
    if not user_id_str:
        return jsonify({'error': 'Missing user_id'}), 400
    
    try:
        user_id = int(user_id_str)
    except ValueError:
        return jsonify({'error': 'Invalid user_id'}), 400
    
    if not validate_session(session_id, user_id):
        return jsonify({'error': 'Unauthorized'}), 403
    
    session = get_comic_session(session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    
    # Cleanup files
    cleanup_extraction(session['extract_id'])
    
    # Delete session
    if delete_comic_session(session_id):
        return jsonify({'success': True}), 200
    else:
        return jsonify({'error': 'Failed to close session'}), 500


@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle file too large errors"""
    return jsonify({
        'error': f'File too large (max {MAX_FILE_SIZE / 1024 / 1024:.0f}MB)'
    }), 413


def get_web_app_html():
    """Return HTML for upload page"""
    return '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Telegram Comic Reader</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
                padding: 20px;
                color: #333;
            }
            .container {
                background: white;
                border-radius: 20px;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
                padding: 40px;
                max-width: 500px;
                width: 100%;
                text-align: center;
            }
            h1 {
                margin-bottom: 10px;
                color: #333;
                font-size: 28px;
            }
            .subtitle {
                color: #666;
                margin-bottom: 30px;
                font-size: 14px;
            }
            .upload-area {
                border: 3px dashed #667eea;
                border-radius: 15px;
                padding: 40px 20px;
                margin: 20px 0;
                cursor: pointer;
                transition: all 0.3s;
                background: #f8f9ff;
            }
            .upload-area:hover {
                background: #f0f2ff;
                border-color: #764ba2;
            }
            .upload-area.dragover {
                background: #e8ebff;
                border-color: #764ba2;
                transform: scale(1.02);
            }
            .upload-icon {
                font-size: 48px;
                margin-bottom: 15px;
            }
            .upload-text {
                color: #667eea;
                font-weight: 600;
                margin-bottom: 10px;
            }
            .upload-hint {
                color: #999;
                font-size: 13px;
            }
            input[type="file"] {
                display: none;
            }
            .formats {
                margin: 20px 0;
                padding: 15px;
                background: #f5f5f5;
                border-radius: 10px;
                font-size: 13px;
                color: #666;
            }
            .format-badge {
                display: inline-block;
                background: white;
                padding: 5px 10px;
                border-radius: 5px;
                margin: 5px 5px 0 0;
                border: 1px solid #ddd;
                font-weight: 500;
            }
            .status {
                display: none;
                margin-top: 20px;
                padding: 15px;
                border-radius: 10px;
                font-size: 14px;
            }
            .status.loading {
                display: block;
                background: #e3f2fd;
                color: #1976d2;
                animation: pulse 1.5s infinite;
            }
            .status.success {
                display: block;
                background: #e8f5e9;
                color: #388e3c;
            }
            .status.error {
                display: block;
                background: #ffebee;
                color: #d32f2f;
            }
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.7; }
            }
            .spinner {
                display: inline-block;
                width: 16px;
                height: 16px;
                border: 2px solid #1976d2;
                border-top-color: transparent;
                border-radius: 50%;
                animation: spin 0.8s linear infinite;
                margin-right: 8px;
                vertical-align: middle;
            }
            @keyframes spin {
                to { transform: rotate(360deg); }
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>📖 Comic Reader</h1>
            <p class="subtitle">Read your favorite comics in Telegram</p>
            
            <div class="upload-area" id="uploadArea">
                <div class="upload-icon">📁</div>
                <div class="upload-text">Click to upload or drag & drop</div>
                <div class="upload-hint">Your comic file will be ready to read instantly</div>
                <input type="file" id="fileInput" accept=".cbz,.cbr,.zip,.rar">
            </div>
            
            <div class="formats">
                <strong>Supported Formats:</strong><br>
                <div class="format-badge">CBZ</div>
                <div class="format-badge">CBR</div>
                <div class="format-badge">ZIP</div>
                <div class="format-badge">RAR</div>
                <br><em>Max file size: 20MB</em>
            </div>
            
            <div id="status" class="status"></div>
        </div>

        <script>
            const uploadArea = document.getElementById('uploadArea');
            const fileInput = document.getElementById('fileInput');
            const statusDiv = document.getElementById('status');
            
            // Get user ID from Telegram WebApp
            let userId = null;
            if (window.Telegram && window.Telegram.WebApp) {
                userId = window.Telegram.WebApp.initData ? 
                    parseInt(new URLSearchParams(window.Telegram.WebApp.initData).get('user_id')) :
                    Date.now(); // Fallback ID for development
            } else {
                userId = Date.now(); // Fallback for browser testing
            }
            
            uploadArea.addEventListener('click', () => fileInput.click());
            
            uploadArea.addEventListener('dragover', (e) => {
                e.preventDefault();
                uploadArea.classList.add('dragover');
            });
            
            uploadArea.addEventListener('dragleave', () => {
                uploadArea.classList.remove('dragover');
            });
            
            uploadArea.addEventListener('drop', (e) => {
                e.preventDefault();
                uploadArea.classList.remove('dragover');
                const files = e.dataTransfer.files;
                if (files.length > 0) {
                    fileInput.files = files;
                    handleFileSelect();
                }
            });
            
            fileInput.addEventListener('change', handleFileSelect);
            
            function handleFileSelect() {
                const file = fileInput.files[0];
                if (!file) return;
                
                uploadFile(file);
            }
            
            function updateStatus(message, type) {
                statusDiv.textContent = message;
                statusDiv.className = 'status ' + type;
                if (type === 'loading') {
                    statusDiv.innerHTML = '<span class="spinner"></span>' + message;
                }
            }
            
            async function uploadFile(file) {
                const formData = new FormData();
                formData.append('file', file);
                formData.append('user_id', userId);
                
                updateStatus('Uploading and processing...', 'loading');
                
                try {
                    const response = await fetch('/api/upload', {
                        method: 'POST',
                        body: formData
                    });
                    
                    if (!response.ok) {
                        const error = await response.json();
                        throw new Error(error.error || 'Upload failed');
                    }
                    
                    const data = await response.json();
                    updateStatus(`✓ Ready! ${data.total_pages} pages found`, 'success');
                    
                    // Open comic reader after 1 second
                    setTimeout(() => {
                        window.location.href = `/comic?session_id=${data.session_id}&user_id=${userId}`;
                    }, 1000);
                    
                } catch (error) {
                    updateStatus('❌ ' + error.message, 'error');
                    fileInput.value = '';
                }
            }
        </script>
    </body>
    </html>
    '''


def get_comic_reader_html():
    """Return HTML for comic reader"""
    return '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
        <meta name="theme-color" content="#1a1a1a">
        <title>Reading Comic</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
                -webkit-touch-callout: none;
                -webkit-user-select: none;
                user-select: none;
                -webkit-tap-highlight-color: transparent;
            }
            html, body {
                width: 100%;
                height: 100%;
                overflow: hidden;
            }
            body {
                background: #1a1a1a;
                color: #fff;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
                display: flex;
                flex-direction: column;
            }
            .reader-container {
                flex: 1;
                position: relative;
                overflow: hidden;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .reader-viewport {
                width: 100%;
                height: 100%;
                position: relative;
                overflow: hidden;
                cursor: grab;
                background: #0a0a0a;
            }
            .reader-viewport:active {
                cursor: grabbing;
            }
            .reader-viewport img {
                max-width: 100%;
                max-height: 100%;
                width: auto;
                height: auto;
                object-fit: contain;
                transition: transform 0.15s cubic-bezier(0.25, 0.46, 0.45, 0.94);
                image-rendering: -webkit-optimize-contrast;
                backface-visibility: hidden;
                will-change: transform;
            }
            /* Page slide animation */
            .page-slide-in {
                animation: slideInHorizontal 0.4s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
            }
            .page-slide-in.vertical {
                animation: slideInVertical 0.4s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
            }
            @keyframes slideInHorizontal {
                from {
                    opacity: 0.7;
                    transform: translateX(var(--slide-direction));
                }
                to {
                    opacity: 1;
                    transform: translateX(0);
                }
            }
            @keyframes slideInVertical {
                from {
                    opacity: 0.7;
                    transform: translateY(var(--slide-direction));
                }
                to {
                    opacity: 1;
                    transform: translateY(0);
                }
            }
            body.fullscreen {
                --ui-height: 0;
            }
            body.fullscreen .top-bar,
            body.fullscreen .bottom-bar {
                display: none;
            }
            body.fullscreen .reader-container {
                height: 100%;
            }
            .image-loader {
                position: absolute;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                display: none;
                flex-direction: column;
                align-items: center;
                gap: 15px;
            }
            .image-loader.active {
                display: flex;
            }
            .spinner-ring {
                width: 40px;
                height: 40px;
                border: 3px solid rgba(255, 255, 255, 0.2);
                border-top-color: #fff;
                border-radius: 50%;
                animation: spin 1s linear infinite;
            }
            @keyframes spin {
                to { transform: rotate(360deg); }
            }
            .top-bar {
                background: linear-gradient(180deg, rgba(0, 0, 0, 0.7) 0%, transparent 100%);
                padding: 15px 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                position: relative;
                z-index: 10;
                min-height: 50px;
            }
            .back-btn {
                background: rgba(255, 255, 255, 0.2);
                border: none;
                color: white;
                width: 40px;
                height: 40px;
                border-radius: 8px;
                font-size: 20px;
                cursor: pointer;
                display: flex;
                align-items: center;
                justify-content: center;
                transition: background 0.3s;
            }
            .back-btn:active {
                background: rgba(255, 255, 255, 0.3);
            }
            .title-text {
                font-size: 14px;
                font-weight: 600;
                flex: 1;
                text-align: center;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
                padding: 0 15px;
            }
            .bottom-bar {
                background: linear-gradient(180deg, transparent 0%, rgba(0, 0, 0, 0.8) 100%);
                padding: 20px;
                display: flex;
                gap: 10px;
                align-items: center;
                justify-content: space-between;
                position: relative;
                z-index: 10;
            }
            .nav-btn {
                background: rgba(100, 150, 255, 0.8);
                border: none;
                color: white;
                padding: 8px 16px;
                border-radius: 8px;
                font-size: 14px;
                cursor: pointer;
                font-weight: 600;
                transition: background 0.3s;
                flex: 1;
            }
            .nav-btn:active {
                background: rgba(100, 150, 255, 1);
            }
            .nav-btn:disabled {
                background: rgba(100, 100, 100, 0.5);
                cursor: not-allowed;
            }
            .page-info {
                text-align: center;
                font-size: 13px;
                color: #ccc;
                white-space: nowrap;
            }
            .progress-bar {
                width: 100%;
                height: 3px;
                background: rgba(255, 255, 255, 0.1);
                border-radius: 2px;
                overflow: hidden;
                margin-bottom: 15px;
            }
            .progress-fill {
                height: 100%;
                background: #6496ff;
                transition: width 0.3s;
            }
            .gesture-hint {
                position: absolute;
                bottom: 80px;
                left: 50%;
                transform: translateX(-50%);
                font-size: 12px;
                color: rgba(255, 255, 255, 0.5);
                pointer-events: none;
                opacity: 0;
                animation: fadeout 3s forwards;
            }
            @keyframes fadeout {
                0% { opacity: 1; }
                70% { opacity: 1; }
                100% { opacity: 0; }
            }
            .zoom-controls {
                position: absolute;
                right: 10px;
                bottom: 100px;
                display: flex;
                flex-direction: column;
                gap: 5px;
                z-index: 5;
                opacity: 0;
                pointer-events: none;
                transition: opacity 0.3s;
            }
            .zoom-controls.visible {
                opacity: 1;
                pointer-events: all;
            }
            .zoom-btn {
                background: rgba(0, 0, 0, 0.6);
                border: 1px solid rgba(255, 255, 255, 0.3);
                color: white;
                width: 36px;
                height: 36px;
                border-radius: 6px;
                cursor: pointer;
                font-size: 16px;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .zoom-btn:active {
                background: rgba(0, 0, 0, 0.8);
            }
            @media (max-width: 480px) {
                .title-text {
                    font-size: 12px;
                }
                .page-info {
                    font-size: 12px;
                }
                .nav-btn {
                    padding: 6px 12px;
                    font-size: 13px;
                }
            }
        </style>
    </head>
    <body>
        <div class="top-bar">
            <button class="back-btn" id="backBtn">←</button>
            <div class="title-text" id="titleText"></div>
            <button class="back-btn" id="modeBtn" title="Toggle scroll mode: Horizontal → Vertical (M key)">⬌</button>
        </div>
        
        <div class="reader-container">
            <div class="reader-viewport" id="readerViewport">
                <img id="pageImage" alt="Comic page">
            </div>
            <div class="image-loader" id="imageLoader">
                <div class="spinner-ring"></div>
            </div>
            <div class="zoom-controls" id="zoomControls">
                <button class="zoom-btn" id="zoomOutBtn">−</button>
                <button class="zoom-btn" id="zoomInBtn">+</button>
            </div>
        </div>
        
        <div class="bottom-bar">
            <div class="progress-bar">
                <div class="progress-fill" id="progressFill"></div>
            </div>
            <button class="nav-btn" id="prevBtn">← Prev</button>
            <div class="page-info" id="pageInfo"></div>
            <button class="nav-btn" id="nextBtn">Next →</button>
            <button class="nav-btn" id="fullscreenBtn" style="padding: 8px 12px; flex: 0;" title="Fullscreen (F key or double-tap center)">⛶</button>
        </div>

        <script>
            // ===== PERFECT READER - Enhanced Gesture System =====
            const urlParams = new URLSearchParams(window.location.search);
            const sessionId = urlParams.get('session_id');
            const userId = urlParams.get('user_id');
            
            if (!sessionId || !userId) {
                alert('Missing session or user ID');
                window.location.href = '/';
            }
            
            // Elements
            const pageImage = document.getElementById('pageImage');
            const pageInfo = document.getElementById('pageInfo');
            const prevBtn = document.getElementById('prevBtn');
            const nextBtn = document.getElementById('nextBtn');
            const backBtn = document.getElementById('backBtn');
            const titleText = document.getElementById('titleText');
            const progressFill = document.getElementById('progressFill');
            const imageLoader = document.getElementById('imageLoader');
            const readerViewport = document.getElementById('readerViewport');
            const topBar = document.querySelector('.top-bar');
            const bottomBar = document.querySelector('.bottom-bar');
            const zoomControls = document.getElementById('zoomControls');
            const zoomInBtn = document.getElementById('zoomInBtn');
            const zoomOutBtn = document.getElementById('zoomOutBtn');
            const modeBtn = document.getElementById('modeBtn');
            const fullscreenBtn = document.getElementById('fullscreenBtn');
            
            // State Management
            const state = {
                currentPage: 0,
                totalPages: 0,
                sessionTitle: '',
                isLoading: false,
                zoomLevel: 1,
                panX: 0,
                panY: 0,
                uiVisible: true,
                uiHideTimer: null,
                isFullscreen: false,
                scrollMode: 'horizontal' // 'horizontal' or 'vertical'
            };
            
            // Touch Tracking
            const touch = {
                startX: 0,
                startY: 0,
                startTime: 0,
                lastX: 0,
                lastY: 0,
                lastTime: 0,
                deltaX: 0,
                deltaY: 0,
                velocity: 0,
                isMultiTouch: false,
                initialDistance: 0
            };
            
            // Initialize Telegram WebApp
            if (window.Telegram && window.Telegram.WebApp) {
                window.Telegram.WebApp.expand();
                window.Telegram.WebApp.disableVerticalSwipes();
            }
            
            // ===== PAGE LOADING =====
            async function loadSession() {
                try {
                    const response = await fetch(`/api/session/${sessionId}?user_id=${userId}`);
                    const data = await response.json();
                    state.totalPages = data.total_pages;
                    state.sessionTitle = data.filename;
                    state.currentPage = data.current_page || 0;
                    titleText.textContent = state.sessionTitle.split('/').pop();
                    await loadPage(state.currentPage);
                } catch (error) {
                    showError('Failed to load session: ' + error.message);
                }
            }
            
            async function loadPage(pageNum) {
                if (pageNum < 0 || pageNum >= state.totalPages) return;
                state.isLoading = true;
                imageLoader.classList.add('active');
                
                // Determine slide direction for animation
                const isMovingForward = pageNum > state.currentPage;
                const slideDir = isMovingForward ? '30px' : '-30px';
                document.documentElement.style.setProperty('--slide-direction', slideDir);
                
                try {
                    state.currentPage = pageNum;
                    state.zoomLevel = 1;
                    state.panX = 0;
                    state.panY = 0;
                    pageImage.src = `/api/image/${sessionId}/${pageNum}?user_id=${userId}&t=${Date.now()}`;
                    
                    // Remove animation classes before adding them to retrigger animation
                    pageImage.classList.remove('page-slide-in', 'vertical');
                    
                    pageImage.onload = () => {
                        // Trigger slide animation with proper direction
                        setTimeout(() => {
                            pageImage.classList.add('page-slide-in');
                            if (state.scrollMode === 'vertical') {
                                pageImage.classList.add('vertical');
                            }
                        }, 10);
                        
                        state.isLoading = false;
                        imageLoader.classList.remove('active');
                        updateUI();
                        updateImageTransform();
                    };
                    
                    pageImage.onerror = () => {
                        state.isLoading = false;
                        imageLoader.classList.remove('active');
                        showError('Failed to load page');
                    };
                } catch (error) {
                    state.isLoading = false;
                    imageLoader.classList.remove('active');
                    showError('Error loading page: ' + error.message);
                }
            }
            
            function updateUI() {
                pageInfo.textContent = `${state.currentPage + 1} / ${state.totalPages}`;
                progressFill.style.width = ((state.currentPage + 1) / state.totalPages) * 100 + '%';
                prevBtn.disabled = state.currentPage === 0;
                nextBtn.disabled = state.currentPage === state.totalPages - 1;
            }
            
            function showError(message) {
                alert(message);
            }
            
            // ===== ZOOM & PAN =====
            function updateImageTransform() {
                pageImage.style.transform = `scale(${state.zoomLevel}) translate(${state.panX}px, ${state.panY}px)`;
                state.zoomLevel === 1 ? zoomControls.classList.remove('visible') : zoomControls.classList.add('visible');
            }
            
            function setZoom(level) {
                state.zoomLevel = Math.max(1, Math.min(level, 3));
                if (state.zoomLevel === 1) {
                    state.panX = 0;
                    state.panY = 0;
                }
                updateImageTransform();
            }
            
            zoomInBtn.addEventListener('click', () => setZoom(state.zoomLevel + 0.3));
            zoomOutBtn.addEventListener('click', () => setZoom(state.zoomLevel - 0.3));
            
            // ===== ENHANCED TOUCH GESTURES =====
            function getDistance(touches) {
                if (touches.length < 2) return 0;
                const dx = touches[0].clientX - touches[1].clientX;
                const dy = touches[0].clientY - touches[1].clientY;
                return Math.sqrt(dx * dx + dy * dy);
            }
            
            readerViewport.addEventListener('touchstart', (e) => {
                if (state.isLoading) return;
                
                touch.startX = e.touches[0].clientX;
                touch.startY = e.touches[0].clientY;
                touch.startTime = Date.now();
                touch.lastX = touch.startX;
                touch.lastY = touch.startY;
                touch.lastTime = touch.startTime;
                
                if (e.touches.length > 1) {
                    touch.isMultiTouch = true;
                    touch.initialDistance = getDistance(e.touches);
                } else {
                    touch.isMultiTouch = false;
                }
                
                // Show UI on tap
                showUI();
            }, { passive: true });
            
            readerViewport.addEventListener('touchmove', (e) => {
                if (state.isLoading) return;
                
                if (touch.isMultiTouch && e.touches.length > 1) {
                    // Pinch zoom
                    e.preventDefault();
                    const currentDistance = getDistance(e.touches);
                    const scale = currentDistance / touch.initialDistance;
                    const newZoom = Math.max(1, Math.min(state.zoomLevel * scale, 3));
                    
                    setZoom(newZoom);
                    touch.initialDistance = currentDistance;
                } else if (state.zoomLevel > 1) {
                    // Pan while zoomed
                    e.preventDefault();
                    const deltaX = e.touches[0].clientX - touch.lastX;
                    const deltaY = e.touches[0].clientY - touch.lastY;
                    
                    state.panX = Math.max(-100, Math.min(100, state.panX + deltaX / state.zoomLevel));
                    state.panY = Math.max(-100, Math.min(100, state.panY + deltaY / state.zoomLevel));
                    
                    updateImageTransform();
                }
                
                touch.lastX = e.touches[0].clientX;
                touch.lastY = e.touches[0].clientY;
                touch.lastTime = Date.now();
            }, { passive: false });
            
            readerViewport.addEventListener('touchend', (e) => {
                if (touch.isMultiTouch) {
                    touch.isMultiTouch = false;
                    return;
                }
                
                const deltaX = touch.lastX - touch.startX;
                const deltaY = touch.lastY - touch.startY;
                const duration = Date.now() - touch.startTime;
                
                // Prevent page turn if user is panning zoomed image
                if (state.zoomLevel > 1 && Math.abs(state.panX) > 20) {
                    return;
                }
                
                // Calculate velocity based on scroll mode
                let velocity, swipeThreshold;
                if (state.scrollMode === 'horizontal') {
                    velocity = Math.abs(deltaX) / duration;
                    swipeThreshold = Math.max(30, 80 - velocity * 30);
                    
                    // Horizontal mode: detect left-right swipes
                    if (Math.abs(deltaY) < 50 && Math.abs(deltaX) > swipeThreshold) {
                        if (deltaX > 0) {
                            if (state.currentPage > 0) loadPage(state.currentPage - 1);
                        } else {
                            if (state.currentPage < state.totalPages - 1) loadPage(state.currentPage + 1);
                        }
                    }
                } else {
                    velocity = Math.abs(deltaY) / duration;
                    swipeThreshold = Math.max(30, 80 - velocity * 30);
                    
                    // Vertical mode: detect up-down swipes
                    if (Math.abs(deltaX) < 50 && Math.abs(deltaY) > swipeThreshold) {
                        if (deltaY > 0) {
                            if (state.currentPage > 0) loadPage(state.currentPage - 1);
                        } else {
                            if (state.currentPage < state.totalPages - 1) loadPage(state.currentPage + 1);
                        }
                    }
                }
            }, { passive: true });
            
            // ===== TAP ZONES (Adapt to scroll mode) =====
            readerViewport.addEventListener('click', (e) => {
                if (state.isLoading) return;
                
                const rect = readerViewport.getBoundingClientRect();
                const tapX = e.clientX - rect.left;
                const tapY = e.clientY - rect.top;
                const tapZoneSize = rect.width * 0.25;
                const tapZoneHeightSize = rect.height * 0.25;
                
                if (state.scrollMode === 'horizontal') {
                    // Horizontal mode: left/right zones for page navigation
                    if (tapX < tapZoneSize && state.currentPage > 0) {
                        // Tapped left zone - previous page
                        loadPage(state.currentPage - 1);
                    } else if (tapX > rect.width - tapZoneSize && state.currentPage < state.totalPages - 1) {
                        // Tapped right zone - next page
                        loadPage(state.currentPage + 1);
                    } else {
                        // Tapped center - toggle UI
                        toggleUI();
                    }
                } else {
                    // Vertical mode: top/bottom zones for page navigation
                    if (tapY < tapZoneHeightSize && state.currentPage > 0) {
                        // Tapped top zone - previous page
                        loadPage(state.currentPage - 1);
                    } else if (tapY > rect.height - tapZoneHeightSize && state.currentPage < state.totalPages - 1) {
                        // Tapped bottom zone - next page
                        loadPage(state.currentPage + 1);
                    } else {
                        // Tapped center - toggle UI
                        toggleUI();
                    }
                }
            });
            
            // ===== DOUBLE TAP FOR FULLSCREEN (CENTER ONLY) =====
            let lastTap = 0;
            let tapCount = 0;
            readerViewport.addEventListener('touchend', (e) => {
                const now = Date.now();
                if (now - lastTap < 300) {
                    tapCount++;
                    if (tapCount === 2) {
                        e.preventDefault();
                        // Check if double tap is in the center area
                        const rect = readerViewport.getBoundingClientRect();
                        const tapX = e.changedTouches[0].clientX - rect.left;
                        const tapY = e.changedTouches[0].clientY - rect.top;
                        
                        // Center area: 30-70% of width and height
                        const isCenterX = tapX > rect.width * 0.3 && tapX < rect.width * 0.7;
                        const isCenterY = tapY > rect.height * 0.3 && tapY < rect.height * 0.7;
                        
                        if (isCenterX && isCenterY) {
                            // Double tap at center - toggle fullscreen
                            toggleFullscreen();
                        }
                        // Note: Only pinch/multi-touch zoom is available, no double-tap zoom
                        tapCount = 0;
                    }
                } else {
                    tapCount = 1;
                }
                lastTap = now;
            }, { passive: false });
            
            // ===== FULLSCREEN MANAGEMENT =====
            function toggleFullscreen() {
                if (!state.isFullscreen) {
                    enterFullscreen();
                } else {
                    exitFullscreen();
                }
            }
            
            function enterFullscreen() {
                const elem = document.documentElement;
                if (elem.requestFullscreen) {
                    elem.requestFullscreen().catch(err => {
                        // Fallback: use CSS fullscreen if native fullscreen fails
                        state.isFullscreen = true;
                        document.body.classList.add('fullscreen');
                        updateFullscreenBtn();
                    });
                } else if (elem.webkitRequestFullscreen) {
                    elem.webkitRequestFullscreen();
                } else {
                    state.isFullscreen = true;
                    document.body.classList.add('fullscreen');
                    updateFullscreenBtn();
                }
                state.isFullscreen = true;
                updateFullscreenBtn();
                hideUI();
            }
            
            function exitFullscreen() {
                if (document.fullscreenElement || document.webkitFullscreenElement) {
                    if (document.exitFullscreen) {
                        document.exitFullscreen();
                    } else if (document.webkitExitFullscreen) {
                        document.webkitExitFullscreen();
                    }
                }
                state.isFullscreen = false;
                document.body.classList.remove('fullscreen');
                updateFullscreenBtn();
                showUI();
            }
            
            function updateFullscreenBtn() {
                fullscreenBtn.textContent = state.isFullscreen ? '⛶ Exit' : '⛶';
            }
            
            document.addEventListener('fullscreenchange', () => {
                state.isFullscreen = !!document.fullscreenElement;
                updateFullscreenBtn();
            });
            
            // ===== SCROLL MODE TOGGLE =====
            function toggleScrollMode() {
                state.scrollMode = state.scrollMode === 'horizontal' ? 'vertical' : 'horizontal';
                const mode = state.scrollMode === 'horizontal' ? 'Horizontal' : 'Vertical';
                modeBtn.textContent = state.scrollMode === 'horizontal' ? '⬌' : '⬍';
                showUI();
            }
            
            // ===== UI AUTO-HIDE =====
            function showUI() {
                if (!state.uiVisible) {
                    topBar.style.opacity = '1';
                    bottomBar.style.opacity = '1';
                    state.uiVisible = true;
                }
                clearTimeout(state.uiHideTimer);
                state.uiHideTimer = setTimeout(hideUI, 3000);
            }
            
            function hideUI() {
                if (state.uiVisible && !state.isLoading) {
                    topBar.style.opacity = '0';
                    bottomBar.style.opacity = '0';
                    state.uiVisible = false;
                }
            }
            
            function toggleUI() {
                if (state.uiVisible) {
                    hideUI();
                } else {
                    showUI();
                }
            }
            
            // Add transitions for UI fade
            topBar.style.transition = 'opacity 0.3s';
            bottomBar.style.transition = 'opacity 0.3s';
            
            // ===== BUTTON CONTROLS =====
            prevBtn.addEventListener('click', () => {
                if (state.currentPage > 0) loadPage(state.currentPage - 1);
            });
            
            nextBtn.addEventListener('click', () => {
                if (state.currentPage < state.totalPages - 1) loadPage(state.currentPage + 1);
            });
            
            backBtn.addEventListener('click', closeSession);
            modeBtn.addEventListener('click', toggleScrollMode);
            fullscreenBtn.addEventListener('click', toggleFullscreen);
            
            // Keyboard navigation
            document.addEventListener('keydown', (e) => {
                if (e.key === 'ArrowLeft' || e.key === 'a') prevBtn.click();
                if (e.key === 'ArrowRight' || e.key === 'd') nextBtn.click();
                if (e.key === 'f' || e.key === 'F') toggleFullscreen();
                if (e.key === 'm' || e.key === 'M') toggleScrollMode();
            });
            
            // ===== SESSION CLEANUP =====
            async function closeSession() {
                try {
                    await fetch(`/api/close-session/${sessionId}?user_id=${userId}`, {
                        method: 'DELETE'
                    });
                } catch (e) {
                    console.error('Failed to close session:', e);
                }
                window.location.href = '/';
            }
            
            window.addEventListener('beforeunload', closeSession);
            
            // Start application
            loadSession();
            showUI();
            updateFullscreenBtn();
        </script>
    </body>
    </html>
    '''


if __name__ == '__main__':
    app.run(host=SERVER_HOST, port=SERVER_PORT, debug=False)
