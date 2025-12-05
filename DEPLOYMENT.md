# BadMen Chat - Deployment Guide

## Table of Contents
- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Development Environment](#development-environment)
- [Production Environment](#production-environment)
- [Volume Structure](#volume-structure)
- [Configuration](#configuration)
- [Deployment Process](#deployment-process)
- [Maintenance](#maintenance)
- [Troubleshooting](#troubleshooting)

---

## Overview

BadMen Chat uses a dual-environment configuration system:
- **Development**: Local environment with hot-reload and local volumes
- **Production**: Optimized deployment with persistent volumes at `/home/social/volumes/badmen/`

### Key Principles
- **Idempotent deployments**: Repository can be deleted and recreated without data loss
- **Persistent data only**: Only user data persists; everything else is rebuilt
- **Configuration separation**: Secrets are never committed to the repository

---

## Prerequisites

### Development
- Docker & Docker Compose
- Git
- 4GB+ RAM available
- Ports 8000, 5432, 6379 available

### Production
- Docker & Docker Compose
- Linux server (Ubuntu/Debian recommended)
- 8GB+ RAM recommended
- Domain configured (www.weird-core.com)
- SSL certificate (if using HTTPS directly, or use reverse proxy)

---

## Development Environment

### Initial Setup

1. **Clone the repository**
   ```bash
   cd /Users/cozar/Documents/FRIKILINUX
   git clone <repository-url> fk-badmen
   cd fk-badmen
   ```

2. **Configure app.properties**
   ```bash
   # Copy the example template
   cp app.properties.example app.properties

   # Edit with your local settings
   nano app.properties
   ```

3. **Create volume directories**
   ```bash
   mkdir -p dev-volumes/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}
   chmod -R 755 dev-volumes
   ```

4. **Start services**
   ```bash
   docker-compose up -d --build
   ```

5. **Verify deployment**
   ```bash
   docker-compose ps
   docker-compose logs -f backend
   ```

6. **Access the application**
   - Frontend: http://localhost:8000
   - API Docs: http://localhost:8000/docs

### Development Commands

```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f [service_name]

# Restart a service
docker-compose restart backend

# Stop all services
docker-compose down

# Stop and remove volumes (DANGER: deletes data)
docker-compose down -v

# Rebuild after code changes
docker-compose up -d --build backend

# Access database
docker-compose exec postgres psql -U badmen_user -d badmen

# Access Redis CLI
docker-compose exec redis redis-cli
```

---

## Production Environment

### Pre-Deployment Setup (ONE TIME ONLY)

This setup is done ONCE on the production server and persists across all deployments.

1. **Create persistent volume directories**
   ```bash
   sudo mkdir -p /home/social/volumes/badmen/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}

   # Set ownership (adjust user/group as needed)
   sudo chown -R social:social /home/social/volumes/badmen

   # Set permissions
   sudo chmod -R 755 /home/social/volumes/badmen/uploads
   sudo chmod 700 /home/social/volumes/badmen/postgres-data
   sudo chmod 700 /home/social/volumes/badmen/redis-data
   ```

2. **Create production app.properties**
   ```bash
   sudo nano /home/social/badmen-config/app.properties
   ```

   Use the template below and fill with production values.

### Production app.properties Template

```properties
# ============================================
# BadMen Chat - Production Configuration
# ============================================

# ENVIRONMENT
APP_ENV=production

# URLS & HOSTS
HOST_URL=https://www.weird-core.com

# DATABASE
DB_HOST=postgres
DB_PORT=5432
DB_NAME=badmen
DB_USER=badmen_user
DB_PASSWORD=CHANGE_TO_STRONG_PRODUCTION_PASSWORD

DATABASE_URL=postgresql://badmen_user:CHANGE_TO_STRONG_PRODUCTION_PASSWORD@postgres:5432/badmen

# REDIS
REDIS_URL=redis://redis:6379/0

# SECURITY
# Generate with: openssl rand -hex 32
SECRET_KEY=GENERATE_A_STRONG_RANDOM_KEY_HERE_MINIMUM_32_CHARACTERS

ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# EMAIL (SMTP)
SMTP_HOST=mail.frikilinux.com
SMTP_PORT=465
SMTP_USER=cozar@frikilinux.com
SMTP_PASS=YOUR_SMTP_PASSWORD_HERE

EMAIL_FROM=cozar@frikilinux.com
EMAIL_FROM_NAME=BadMen Chat

# UPLOADS
UPLOAD_DIR=/app/uploads
MAX_UPLOAD_SIZE=5242880

# CHAT SETTINGS
MESSAGE_LIFETIME_HOURS=1
INACTIVE_GROUP_DAYS=3
INACTIVE_CHAT_DAYS=3
MAX_GROUPS_PER_USER=3
MAX_REPORTS_BEFORE_BAN=5
SPAM_MESSAGE_THRESHOLD=3

# ADMIN CREDENTIALS
# CHANGE THESE IMMEDIATELY AFTER FIRST DEPLOYMENT!
ADMIN_EMAIL=admin@badmen.local
ADMIN_NICKNAME=admin
ADMIN_PASSWORD=CHANGE_THIS_STRONG_PASSWORD
```

### Security Checklist for Production

- [ ] Changed `DB_PASSWORD` to a strong random password
- [ ] Generated new `SECRET_KEY` using `openssl rand -hex 32`
- [ ] Updated `SMTP_PASS` with real credentials
- [ ] Changed `ADMIN_PASSWORD` to a strong password
- [ ] Verified `HOST_URL` points to correct domain
- [ ] Never committed `app.properties` to git

---

## Deployment Process

### First Deployment

```bash
# 1. SSH to production server
ssh social@your-server.com

# 2. Navigate to deployment directory
cd /home/social

# 3. Clone repository
git clone <repository-url> fk-badmen-deploy
cd fk-badmen-deploy

# 4. Copy production configuration
cp /home/social/badmen-config/app.properties .

# 5. Verify configuration
cat app.properties  # Check all values are correct

# 6. Deploy with production compose file
docker-compose -f docker-compose.prod.yml up -d --build

# 7. Monitor startup
docker-compose -f docker-compose.prod.yml logs -f

# 8. Verify health
docker-compose -f docker-compose.prod.yml ps
```

### Update Deployment (Subsequent Deployments)

The repository will be DELETED and recreated on each deployment. Only data in `/home/social/volumes/badmen/` persists.

```bash
# 1. SSH to production server
ssh social@your-server.com
cd /home/social/fk-badmen-deploy

# 2. Stop and remove containers
docker-compose -f docker-compose.prod.yml down

# 3. Delete repository directory
cd /home/social
rm -rf fk-badmen-deploy

# 4. Clone fresh repository
git clone <repository-url> fk-badmen-deploy
cd fk-badmen-deploy

# 5. Copy production configuration (from persistent location)
cp /home/social/badmen-config/app.properties .

# 6. Rebuild and start
docker-compose -f docker-compose.prod.yml up -d --build

# 7. Verify deployment
docker-compose -f docker-compose.prod.yml ps
docker-compose -f docker-compose.prod.yml logs -f backend
```

### Quick Update Script

Create this script at `/home/social/badmen-redeploy.sh`:

```bash
#!/bin/bash
set -e

echo "=========================================="
echo "BadMen Chat - Production Redeployment"
echo "=========================================="

DEPLOY_DIR="/home/social/fk-badmen-deploy"
CONFIG_DIR="/home/social/badmen-config"
REPO_URL="<your-git-repository-url>"

# Stop current deployment
if [ -d "$DEPLOY_DIR" ]; then
    echo "Stopping current deployment..."
    cd "$DEPLOY_DIR"
    docker-compose -f docker-compose.prod.yml down
    cd /home/social
    rm -rf "$DEPLOY_DIR"
fi

# Clone fresh repository
echo "Cloning fresh repository..."
git clone "$REPO_URL" "$DEPLOY_DIR"
cd "$DEPLOY_DIR"

# Copy configuration
echo "Copying production configuration..."
cp "$CONFIG_DIR/app.properties" .

# Deploy
echo "Building and starting services..."
docker-compose -f docker-compose.prod.yml up -d --build

# Show status
echo "Deployment complete! Status:"
docker-compose -f docker-compose.prod.yml ps

echo "=========================================="
echo "Viewing logs (Ctrl+C to exit):"
docker-compose -f docker-compose.prod.yml logs -f
```

Make it executable:
```bash
chmod +x /home/social/badmen-redeploy.sh
```

Run it:
```bash
/home/social/badmen-redeploy.sh
```

---

## Volume Structure

### Development (Local)

```
fk-badmen/
├── dev-volumes/                    # Git ignored, local only
│   ├── postgres-data/              # PostgreSQL database files
│   ├── redis-data/                 # Redis AOF persistence files
│   └── uploads/                    # User uploaded files
│       ├── profile_pics/           # User profile images
│       └── group_pics/             # Group images
```

### Production (Server)

```
/home/social/volumes/badmen/        # PERMANENT location
├── postgres-data/                  # PostgreSQL database files
├── redis-data/                     # Redis AOF persistence files
└── uploads/                        # User uploaded files
    ├── profile_pics/               # User profile images
    └── group_pics/                 # Group images

/home/social/badmen-config/         # PERMANENT config location
└── app.properties                  # Production configuration (NEVER in repo)

/home/social/fk-badmen-deploy/      # TEMPORARY - deleted on each deploy
├── backend/                        # Application code
├── frontend/                       # Static files
├── docker-compose.prod.yml         # Production compose file
└── app.properties                  # Copied from badmen-config/
```

---

## Configuration

### Environment Variables Priority

1. Docker Compose `environment:` section (highest priority)
2. `app.properties` file (via `env_file:`)
3. Default values in `config.py` (lowest priority)

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `APP_ENV` | Environment type | `development` or `production` |
| `HOST_URL` | Frontend URL | `https://www.weird-core.com` |
| `DATABASE_URL` | PostgreSQL connection | `postgresql://user:pass@host:5432/db` |
| `REDIS_URL` | Redis connection | `redis://redis:6379/0` |
| `SECRET_KEY` | JWT secret (32+ chars) | `openssl rand -hex 32` |
| `SMTP_HOST` | Email server | `mail.frikilinux.com` |
| `SMTP_PORT` | Email port | `465` or `587` |
| `SMTP_USER` | Email username | `noreply@example.com` |
| `SMTP_PASS` | Email password | `your-smtp-password` |

### Generating Secure Secrets

```bash
# Generate SECRET_KEY
openssl rand -hex 32

# Generate random password
openssl rand -base64 24

# Generate UUID
uuidgen
```

---

## Maintenance

### Database Backup

```bash
# Development
docker-compose exec postgres pg_dump -U badmen_user badmen > backup-$(date +%Y%m%d).sql

# Production
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml exec postgres pg_dump -U badmen_user badmen > /home/social/backups/badmen-$(date +%Y%m%d).sql
```

### Database Restore

```bash
# Stop backend to prevent connections
docker-compose -f docker-compose.prod.yml stop backend

# Restore
docker-compose -f docker-compose.prod.yml exec -T postgres psql -U badmen_user badmen < backup.sql

# Restart backend
docker-compose -f docker-compose.prod.yml start backend
```

### View Logs

```bash
# All services
docker-compose -f docker-compose.prod.yml logs -f

# Specific service
docker-compose -f docker-compose.prod.yml logs -f backend

# Last 100 lines
docker-compose -f docker-compose.prod.yml logs --tail=100 backend
```

### Cleanup Old Data

```bash
# Remove unused Docker images
docker image prune -a

# Remove unused volumes (DANGER!)
docker volume prune

# Remove stopped containers
docker container prune
```

### Monitor Resource Usage

```bash
# Container stats
docker stats

# Disk usage
docker system df

# Specific container
docker stats badmen_backend_prod
```

---

## Troubleshooting

### Backend won't start

```bash
# Check logs
docker-compose -f docker-compose.prod.yml logs backend

# Common issues:
# - app.properties missing
# - Invalid DATABASE_URL
# - Database not ready (wait for health check)
```

### Database connection errors

```bash
# Test database connectivity
docker-compose -f docker-compose.prod.yml exec backend ping postgres

# Check database is ready
docker-compose -f docker-compose.prod.yml exec postgres pg_isready -U badmen_user

# Check credentials
docker-compose -f docker-compose.prod.yml exec postgres psql -U badmen_user -d badmen -c "SELECT 1"
```

### Upload failures

```bash
# Check upload directory exists and permissions
docker-compose -f docker-compose.prod.yml exec backend ls -la /app/uploads

# Check volume mount
docker-compose -f docker-compose.prod.yml exec backend df -h /app/uploads

# On host, verify permissions
ls -la /home/social/volumes/badmen/uploads/
```

### Redis connection errors

```bash
# Test Redis connectivity
docker-compose -f docker-compose.prod.yml exec backend ping redis

# Check Redis is running
docker-compose -f docker-compose.prod.yml exec redis redis-cli ping

# Check Redis data
docker-compose -f docker-compose.prod.yml exec redis redis-cli INFO
```

### Port conflicts

```bash
# Check what's using port 8000
sudo lsof -i :8000

# Kill process on port
sudo kill -9 $(sudo lsof -t -i:8000)
```

### Out of disk space

```bash
# Check disk usage
df -h

# Check Docker disk usage
docker system df

# Clean up (be careful!)
docker system prune -a --volumes
```

### Reset everything (NUCLEAR OPTION - DATA LOSS!)

```bash
# Development
docker-compose down -v
rm -rf dev-volumes
mkdir -p dev-volumes/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}
docker-compose up -d --build

# Production (DANGER - DELETES ALL DATA!)
# Only do this if you have backups!
cd /home/social/fk-badmen-deploy
docker-compose -f docker-compose.prod.yml down -v
sudo rm -rf /home/social/volumes/badmen/*
# ... then recreate directories and redeploy
```

---

## Security Recommendations

### Production Checklist

- [ ] Use strong, unique passwords for all services
- [ ] Keep `app.properties` permissions restricted (600)
- [ ] Never commit `app.properties` to version control
- [ ] Use HTTPS (configure reverse proxy like Nginx)
- [ ] Keep Docker and system packages updated
- [ ] Configure firewall (UFW/iptables)
- [ ] Monitor logs for suspicious activity
- [ ] Regular backups of `/home/social/volumes/badmen/`
- [ ] Rotate SMTP credentials periodically
- [ ] Change default admin password immediately

### Firewall Configuration (UFW)

```bash
# Allow SSH
sudo ufw allow 22/tcp

# Allow HTTP/HTTPS (if using reverse proxy)
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Allow application port (if exposing directly)
sudo ufw allow 8000/tcp

# Enable firewall
sudo ufw enable
```

---

## Support

For issues or questions:
1. Check this documentation
2. Review application logs
3. Check Docker logs
4. Verify `app.properties` configuration
5. Ensure volumes have correct permissions

---

**Last Updated**: 2025-12-01
**Version**: 1.0.0
