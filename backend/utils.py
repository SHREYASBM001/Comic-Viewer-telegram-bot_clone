"""
Utility functions for archive extraction and image processing
"""
import os
import sys
import zipfile
import shutil
from pathlib import Path
from config import UPLOAD_FOLDER, SUPPORTED_IMAGE_FORMATS, ALLOWED_EXTENSIONS

try:
    import rarfile
    RARFILE_AVAILABLE = True
except ImportError:
    RARFILE_AVAILABLE = False

try:
    import fitz  # PyMuPDF
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


def get_file_extension(filename):
    """Get file extension in lowercase"""
    return filename.rsplit('.', 1)[1].lower() if '.' in filename else ''


def is_allowed_file(filename):
    """Check if file extension is allowed"""
    return get_file_extension(filename) in ALLOWED_EXTENSIONS


def is_image_file(filename):
    """Check if file is a supported image format"""
    return get_file_extension(filename).lower() in SUPPORTED_IMAGE_FORMATS


def extract_comic_archive(file_path, extract_id):
    """
    Extract comic archive or PDF to a temporary folder
    
    Args:
        file_path: Path to the archive file or PDF
        extract_id: Unique identifier for this extraction
        
    Returns:
        dict: {
            'success': bool,
            'image_paths': list of image paths,
            'extract_folder': folder path,
            'message': error message if failed
        }
    """
    extract_folder = os.path.join(UPLOAD_FOLDER, extract_id)
    
    try:
        # Create extraction directory
        os.makedirs(extract_folder, exist_ok=True)
        
        file_ext = get_file_extension(file_path).lower()
        
        # Extract based on file type
        if file_ext == 'cbz' or file_ext == 'zip':
            try:
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_folder)
            except zipfile.BadZipFile:
                return {
                    'success': False,
                    'message': 'Invalid or corrupted ZIP archive'
                }
        elif file_ext == 'cbr' or file_ext == 'rar':
            if not RARFILE_AVAILABLE:
                return {
                    'success': False,
                    'message': 'RAR support not installed. Install rarfile: pip install rarfile'
                }
            try:
                with rarfile.RarFile(file_path, 'r') as rar_ref:
                    rar_ref.extractall(extract_folder)
            except Exception as e:
                return {
                    'success': False,
                    'message': f'Failed to extract RAR file: {str(e)}'
                }
        elif file_ext == 'pdf':
            # Convert PDF pages to images using PyMuPDF
            if not PDF_AVAILABLE:
                return {
                    'success': False,
                    'message': 'PDF support not installed. Install: pip install pymupdf pillow'
                }
            
            try:
                # Open PDF with PyMuPDF (fitz)
                doc = fitz.open(file_path)
                
                if len(doc) == 0:
                    return {
                        'success': False,
                        'message': 'PDF has no pages or is corrupted'
                    }
                
                # Convert each page to image
                for page_num in range(len(doc)):
                    try:
                        # Render page as image (2.0 = ~150 DPI for readability)
                        page = doc[page_num]
                        zoom_matrix = fitz.Matrix(2, 2)
                        pix = page.get_pixmap(matrix=zoom_matrix, alpha=False)
                        
                        # Save as JPEG
                        image_path = os.path.join(extract_folder, f'page_{page_num + 1:04d}.jpg')
                        pix.save(image_path, "jpeg")
                    except Exception as e:
                        print(f"Warning: Failed to convert page {page_num + 1} of PDF: {str(e)}")
                        continue
                
                doc.close()
                
            except Exception as e:
                return {
                    'success': False,
                    'message': f'Failed to convert PDF: {str(e)}'
                }
        else:
            return {
                'success': False,
                'message': 'Unsupported file format'
            }
        
        # Find all image files in extracted folder
        image_paths = []
        for root, dirs, files in os.walk(extract_folder):
            for file in files:
                if is_image_file(file):
                    rel_path = os.path.relpath(os.path.join(root, file), extract_folder)
                    image_paths.append(rel_path)
        
        # Sort images naturally (handle numeric sorting)
        image_paths.sort(key=lambda x: [int(c) if c.isdigit() else c.lower() 
                                         for c in Path(x).stem.replace('/', '')
                                         + '.' + Path(x).suffix])
        
        if not image_paths:
            return {
                'success': False,
                'message': 'No images found in file'
            }
        
        return {
            'success': True,
            'image_paths': image_paths,
            'extract_folder': extract_folder,
            'total_pages': len(image_paths)
        }
        
    except Exception as e:
        # Cleanup on error
        if os.path.exists(extract_folder):
            shutil.rmtree(extract_folder)
        return {
            'success': False,
            'message': f'Extraction failed: {str(e)}'
        }


def cleanup_extraction(extract_id):
    """Remove extraction folder and files"""
    extract_folder = os.path.join(UPLOAD_FOLDER, extract_id)
    if os.path.exists(extract_folder):
        try:
            shutil.rmtree(extract_folder)
            return True
        except Exception as e:
            print(f"Warning: Failed to cleanup {extract_folder}: {str(e)}")
            return False
    return True


def cleanup_old_extractions(max_age_hours=24):
    """Remove extraction folders older than max_age_hours"""
    import time
    current_time = time.time()
    max_age_seconds = max_age_hours * 3600
    
    try:
        for item in os.listdir(UPLOAD_FOLDER):
            item_path = os.path.join(UPLOAD_FOLDER, item)
            if os.path.isdir(item_path):
                item_age = current_time - os.path.getmtime(item_path)
                if item_age > max_age_seconds:
                    shutil.rmtree(item_path)
                    print(f"Cleaned up old extraction: {item}")
    except Exception as e:
        print(f"Error during cleanup: {str(e)}")
