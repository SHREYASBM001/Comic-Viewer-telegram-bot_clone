# Production Deployment Guide

This guide covers deploying the Telegram Comic Reader to production.

## Prerequisites

- Domain name with HTTPS (SSL/TLS certificate)
- Cloud hosting (AWS, DigitalOcean, Heroku, etc.)
- Basic knowledge of command line / SSH

## Option 1: Docker Deployment (Recommended)

### Using Docker Hub / Container Registry

1. **Build & Push Image:**
```bash
docker build -t your-registry/comic-reader .
docker push your-registry/comic-reader
```

2. **Deploy with docker-compose:**
```bash
docker-compose -f docker-compose.yml up -d
```

3. **Set Environment Variables:**
```bash
docker-compose config  # Verify
docker-compose logs -f  # Follow logs
```

### Using Heroku

1. **Install Heroku CLI**
```bash
choco install heroku-cli  # Windows
```

2. **Initialize Heroku App**
```bash
heroku login
heroku create comic-reader-app
```

3. **Add Procfile:**
```
web: cd backend && gunicorn -w 4 -b 0.0.0.0:$PORT app:app
```

4. **Deploy:**
```bash
git push heroku main
heroku config:set TELEGRAM_BOT_TOKEN=your_token
heroku open
```

## Option 2: Traditional Server Deployment

### Using Ubuntu 22.04 + Nginx + Gunicorn

1. **SSH into server:**
```bash
ssh ubuntu@your-server-ip
```

2. **Install dependencies:**
```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv nginx unrar

# Clone project
cd /opt
sudo git clone your-repo comic-reader
cd comic-reader
```

3. **Create virtual environment:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
pip install gunicorn
```

4. **Setup systemd service:**
Create `/etc/systemd/system/comic-reader.service`:
```ini
[Unit]
Description=Telegram Comic Reader
After=network.target

[Service]
Type=notify
User=www-data
WorkingDirectory=/opt/comic-reader/backend
Environment="TELEGRAM_BOT_TOKEN=your_token"
Environment="WEB_APP_URL=https://your-domain.com/comic"
ExecStart=/opt/comic-reader/venv/bin/gunicorn -w 4 -b 127.0.0.1:5000 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

5. **Start service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable comic-reader
sudo systemctl start comic-reader
sudo systemctl status comic-reader
```

6. **Configure Nginx:**
Create `/etc/nginx/sites-available/comic-reader`:
```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    # Redirect to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    # SSL configuration (use Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;
    
    # Security headers
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        
        # Support for large uploads
        client_max_body_size 20M;
    }
}
```

Enable site:
```bash
sudo ln -s /etc/nginx/sites-available/comic-reader /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

7. **Setup SSL with Let's Encrypt:**
```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot certonly --nginx -d your-domain.com
```

## Option 3: AWS EC2 Deployment

1. **Launch EC2 Instance:**
   - Ubuntu 22.04 AMI
   - t3.micro or larger
   - Security group: allow ports 22 (SSH), 80 (HTTP), 443 (HTTPS)

2. **Follow "Traditional Server Deployment" steps above**

3. **Set up RDS (optional):**
   - Currently uses SQLite, but can be migrated to PostgreSQL

4. **Configure CloudFront (optional):**
   - Caches images for faster loading

## Environment Variables for Production

```bash
# .env
TELEGRAM_BOT_TOKEN=your_bot_token
WEB_APP_URL=https://your-domain.com/comic
SERVER_HOST=0.0.0.0
SERVER_PORT=5000

# Security
SECRET_KEY=generate_with_secrets.token_hex(32)
DEBUG=False

# Database (if using PostgreSQL)
DATABASE_URL=postgresql://user:pass@host/dbname
```

## Monitoring & Logs

### View Application Logs:
```bash
# Systemd service
sudo journalctl -u comic-reader -f

# Docker container
docker-compose logs -f

# Application logs file (if configured)
tail -f /var/log/comic-reader/app.log
```

### Health Monitoring:
```bash
# Check service status
curl https://your-domain.com/health

# AWS CloudWatch
# Add metrics and alarms in AWS console
```

## Security Checklist

- [ ] HTTPS certificate installed and valid
- [ ] Firewall properly configured
- [ ] Bot token stored as environment variable (not in code)
- [ ] Database backups configured
- [ ] Temp file cleanup enabled (default: 24 hours)
- [ ] Access logs reviewed
- [ ] Rate limiting configured (optional)
- [ ] Regular security updates applied

## Performance Optimization

### Database
```python
# Add indexing if scaling (in database.py)
CREATE INDEX idx_user_sessions ON comic_sessions(user_id);
CREATE INDEX idx_last_accessed ON comic_sessions(last_accessed);
```

### Web Server
- Use Gunicorn with multiple workers (4-8)
- Enable gzip compression in Nginx
- Add CloudFront CDN for images

### File Storage
- Move temp folder to SSD if possible
- Use S3 or similar for production (modify utils.py)
- Monitor disk space

## Scaling

### Horizontal Scaling (Multiple Servers)
1. Use load balancer (Nginx, AWS ELB)
2. Share database on central server
3. Share temp_comics folder (NFS or S3)

### Vertical Scaling (Bigger Server)
1. Increase server specs
2. Increase Gunicorn workers (w = 2*CPU_cores + 1)
3. Increase database cache

## Backup Strategy

```bash
# Daily backup script
#!/bin/bash
DATE=$(date +%Y%m%d)
tar -czf /backups/comic-reader-$DATE.tar.gz /opt/comic-reader/backend/comics.db
```

## Rollback Procedure

```bash
# If deployment fails
cd /opt/comic-reader
git revert HEAD
systemctl restart comic-reader

# Restore from backup
sqlite3 < /backups/comics.db.bak
```

## Troubleshooting Production Issues

### "502 Bad Gateway"
```bash
# Check if Gunicorn is running
ps aux | grep gunicorn
sudo systemctl restart comic-reader
```

### "Timeout" errors
- Increase proxy timeout in Nginx
- Increase Gunicorn timeout
- Check server resources (RAM, CPU)

### File upload failures
- Check disk space: `df -h`
- Verify permissions: `ls -la backend/temp_comics/`
- Check nginx `client_max_body_size`

## Monitoring Commands

```bash
# Server resources
top -b -n 1 | head -20

# Disk usage
du -sh /opt/comic-reader/*

# Database size
ls -lh comics.db

# Network connections
ss -tunap | grep 5000

# Nginx status
curl http://localhost/nginx_status
```

## Support

For deployment issues:
1. Check logs: `journalctl -u comic-reader -f`
2. Verify environment variables
3. Test API endpoints: `curl https://your-domain.com/health`
4. Check file permissions and disk space

---

Congratulations on your production deployment! 🚀

For help, refer to [SETUP.md](SETUP.md) or check the application logs.
