# Telegram Comic Reader - API Documentation

## Overview

The Comic Reader API provides endpoints for uploading comics, retrieving session information, and serving images to the web app.

## Base URL

Development: `http://localhost:5000`
Production: `https://your-domain.com`

## Authentication

All requests include `user_id` parameter to ensure users can only access their own comics. Sessions are validated server-side.

## Endpoints

### 1. Upload Comic

**Endpoint:** `POST /api/upload`

**Purpose:** Upload a comic file and initialize a reading session.

**Request:**
- **Content-Type:** `multipart/form-data`
- **Parameters:**
  - `file` (required): Comic file (CBZ, CBR, ZIP, or RAR)
  - `user_id` (required): Telegram user ID (integer)

**Example (cURL):**
```bash
curl -X POST http://localhost:5000/api/upload \
  -F "file=@mycomic.cbz" \
  -F "user_id=123456789"
```

**Success Response (201):**
```json
{
  "success": true,
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "total_pages": 24,
  "reader_url": "http://localhost:5000/comic?session_id=550e8400-e29b-41d4-a716-446655440000&user_id=123456789"
}
```

**Error Response (400):**
```json
{
  "error": "Unsupported file format",
  "supported": ["cbz", "cbr", "zip", "rar"]
}
```

**Status Codes:**
- `201`: File uploaded and processed successfully
- `400`: Invalid file or missing parameters
- `413`: File too large (max 20MB)
- `415`: Unsupported format

---

### 2. Get Session Information

**Endpoint:** `GET /api/session/<session_id>`

**Purpose:** Retrieve metadata about a reading session.

**Query Parameters:**
- `user_id` (required): Telegram user ID

**Example:**
```bash
curl http://localhost:5000/api/session/550e8400-e29b-41d4-a716-446655440000?user_id=123456789
```

**Success Response (200):**
```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "awesome-comic.cbz",
  "total_pages": 24,
  "current_page": 5,
  "created_at": "2024-01-15 14:30:00"
}
```

**Error Response (404):**
```json
{
  "error": "Session not found"
}
```

**Status Codes:**
- `200`: Session found
- `400`: Missing user_id
- `403`: Unauthorized (session belongs to different user)
- `404`: Session not found

---

### 3. Get Comic Page Image

**Endpoint:** `GET /api/image/<session_id>/<page_number>`

**Purpose:** Retrieve a specific page image from a comic.

**Query Parameters:**
- `user_id` (required): Telegram user ID

**Path Parameters:**
- `session_id`: UUID of the reading session
- `page_number`: Zero-indexed page number (0 = first page)

**Example:**
```bash
# Get page 5 (0-indexed, so this is the 6th page)
curl http://localhost:5000/api/image/550e8400-e29b-41d4-a716-446655440000/5?user_id=123456789 > page5.jpg
```

**Success Response (200):**
- Returns the image file with appropriate MIME type
- Headers: `Content-Type: image/jpeg` (or png, webp, gif)

**Error Response (400):**
```json
{
  "error": "Invalid page number"
}
```

**Status Codes:**
- `200`: Image returned successfully
- `400`: Invalid page number or missing user_id
- `403`: Unauthorized
- `404`: Session not found or image not found

---

### 4. Update Page Position

**Endpoint:** `PUT /api/page-position/<session_id>`

**Purpose:** Update and save the current page position in a reading session.

**Query Parameters:**
- `user_id` (required): Telegram user ID

**Request Body (JSON):**
```json
{
  "page_number": 5
}
```

**Example (cURL):**
```bash
curl -X PUT http://localhost:5000/api/page-position/550e8400-e29b-41d4-a716-446655440000?user_id=123456789 \
  -H "Content-Type: application/json" \
  -d '{"page_number": 5}'
```

**Success Response (200):**
```json
{
  "success": true,
  "page_number": 5
}
```

**Error Response (400):**
```json
{
  "error": "Invalid page number"
}
```

**Status Codes:**
- `200`: Position updated successfully
- `400`: Invalid parameters
- `403`: Unauthorized
- `404`: Session not found
- `500`: Database error

---

### 5. Close/Delete Session

**Endpoint:** `DELETE /api/close-session/<session_id>`

**Purpose:** End a reading session and cleanup associated files.

**Query Parameters:**
- `user_id` (required): Telegram user ID

**Example:**
```bash
curl -X DELETE http://localhost:5000/api/close-session/550e8400-e29b-41d4-a716-446655440000?user_id=123456789
```

**Success Response (200):**
```json
{
  "success": true
}
```

**Status Codes:**
- `200`: Session closed and files deleted
- `403`: Unauthorized
- `404`: Session not found
- `500`: Cleanup error (but session is still deleted)

---

### 6. Health Check

**Endpoint:** `GET /health`

**Purpose:** Verify server is running.

**Example:**
```bash
curl http://localhost:5000/health
```

**Response (200):**
```json
{
  "status": "ok"
}
```

---

## Data Models

### Comic Session
```json
{
  "session_id": "string (UUID)",
  "user_id": "integer (Telegram user ID)",
  "extract_id": "string (UUID for extraction folder)",
  "filename": "string (original filename)",
  "total_pages": "integer",
  "current_page": "integer (0-indexed)",
  "created_at": "ISO 8601 timestamp",
  "last_accessed": "ISO 8601 timestamp",
  "image_paths": "array of relative file paths"
}
```

---

## Error Responses

All error responses follow this format:

```json
{
  "error": "Human-readable error message",
  "details": "Optional additional information"
}
```

### Common Error Codes

| Status | Meaning | Solution |
|--------|---------|----------|
| 400 | Bad Request | Check required parameters |
| 403 | Forbidden | Verify user_id matches session owner |
| 404 | Not Found | Session has expired or been deleted |
| 413 | Payload Too Large | File exceeds 20MB limit |
| 415 | Unsupported Media Type | File format not supported |
| 500 | Server Error | Check server logs |

---

## File Format Support

### Supported Archive Formats
- **CBZ** (Comic Book ZIP) - ZIP with .cbz extension
- **CBR** (Comic Book RAR) - RAR with .cbr extension
- **ZIP** - Standard ZIP archives
- **RAR** - Standard RAR archives

### Supported Image Formats Inside Archives
- JPG/JPEG
- PNG
- WebP
- GIF

---

## Session Management

### Session Lifetime
- Default: 2 hours of inactivity
- Files deleted after 24 hours automatically
- User can manually delete session by calling `/api/close-session`

### Session Security
- Sessions are tied to `user_id`
- Cross-user access is rejected (403 Forbidden)
- Session IDs are UUIDs and cryptographically random
- No persistent session tokens needed

---

## Rate Limiting

Current implementation has no rate limiting. For production, consider:
- OpenStack Paste Deploy
- Flask-Limiter
- Reverse proxy rate limiting (nginx)

### Recommended Limits
- 10 uploads per minute per user
- 100 image requests per minute per session

---

## Examples

### Complete Reading Session Flow

```python
import requests

BASE_URL = "http://localhost:5000"
USER_ID = 123456789

# Step 1: Upload comic
with open("comic.cbz", "rb") as f:
    response = requests.post(
        f"{BASE_URL}/api/upload",
        files={"file": f},
        data={"user_id": USER_ID}
    )
    session_id = response.json()["session_id"]
    total_pages = response.json()["total_pages"]

# Step 2: Get session info
session = requests.get(
    f"{BASE_URL}/api/session/{session_id}",
    params={"user_id": USER_ID}
).json()

# Step 3: Load pages
for page in range(total_pages):
    response = requests.get(
        f"{BASE_URL}/api/image/{session_id}/{page}",
        params={"user_id": USER_ID}
    )
    with open(f"page_{page}.jpg", "wb") as f:
        f.write(response.content)
    
    # Update position
    requests.put(
        f"{BASE_URL}/api/page-position/{session_id}",
        json={"page_number": page},
        params={"user_id": USER_ID}
    )

# Step 4: Close session
requests.delete(
    f"{BASE_URL}/api/close-session/{session_id}",
    params={"user_id": USER_ID}
)
```

---

## Web App Integration

The web app (`/comic` endpoint) uses these APIs internally:

```javascript
// Load session
const session = await fetch(`/api/session/${sessionId}?user_id=${userId}`).json();

// Load image
fetch(`/api/image/${sessionId}/${pageNum}?user_id=${userId}`)

// Save position
await fetch(`/api/page-position/${sessionId}?user_id=${userId}`, {
  method: 'PUT',
  body: JSON.stringify({ page_number: pageNum })
})
```

Refer to the web app code in `app.py` for full implementation details.

---

## Notes

- All timestamps are in ISO 8601 format
- Page numbers are zero-indexed (0 is first page)
- Images are served with appropriate cache headers
- CORS is enabled for WebApp compatibility
- All responses are JSON except `/api/image/*` which returns binary image data

---

For more information, see [SETUP.md](SETUP.md)
