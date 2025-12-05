#!/bin/bash

# ============================================
# BadMen Chat - Configuration Verification Script
# ============================================
# This script verifies that all necessary configuration
# is in place before deployment.
# ============================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Counters
ERRORS=0
WARNINGS=0
SUCCESS=0

echo -e "${BLUE}=========================================="
echo -e "BadMen Chat - Configuration Verification"
echo -e "==========================================${NC}\n"

# ============================================
# 1. Check app.properties exists
# ============================================
echo -e "${BLUE}[1/10] Checking app.properties file...${NC}"
if [ -f "app.properties" ]; then
    echo -e "${GREEN}✓ app.properties found${NC}"
    ((SUCCESS++))
else
    echo -e "${RED}✗ app.properties NOT FOUND${NC}"
    echo -e "${YELLOW}  → Run: cp app.properties.example app.properties${NC}"
    echo -e "${YELLOW}  → Then edit app.properties with your values${NC}"
    ((ERRORS++))
fi
echo ""

# ============================================
# 2. Check for placeholder values
# ============================================
echo -e "${BLUE}[2/10] Checking for placeholder values...${NC}"
if [ -f "app.properties" ]; then
    PLACEHOLDERS=0

    if grep -q "change-this" app.properties; then
        echo -e "${YELLOW}⚠ Found 'change-this' placeholder in app.properties${NC}"
        ((PLACEHOLDERS++))
    fi

    if grep -q "CHANGE" app.properties; then
        echo -e "${YELLOW}⚠ Found 'CHANGE' placeholder in app.properties${NC}"
        ((PLACEHOLDERS++))
    fi

    if grep -q "your-" app.properties; then
        echo -e "${YELLOW}⚠ Found 'your-' placeholder in app.properties${NC}"
        ((PLACEHOLDERS++))
    fi

    if grep -q "example.com" app.properties; then
        echo -e "${YELLOW}⚠ Found 'example.com' placeholder in app.properties${NC}"
        ((PLACEHOLDERS++))
    fi

    if [ $PLACEHOLDERS -eq 0 ]; then
        echo -e "${GREEN}✓ No obvious placeholders found${NC}"
        ((SUCCESS++))
    else
        echo -e "${YELLOW}  → Review and update placeholder values in app.properties${NC}"
        ((WARNINGS++))
    fi
else
    echo -e "${YELLOW}⊘ Skipping (app.properties not found)${NC}"
fi
echo ""

# ============================================
# 3. Check SECRET_KEY length
# ============================================
echo -e "${BLUE}[3/10] Checking SECRET_KEY...${NC}"
if [ -f "app.properties" ]; then
    SECRET_KEY=$(grep "^SECRET_KEY=" app.properties | cut -d'=' -f2)
    if [ -n "$SECRET_KEY" ]; then
        KEY_LENGTH=${#SECRET_KEY}
        if [ $KEY_LENGTH -ge 32 ]; then
            echo -e "${GREEN}✓ SECRET_KEY has sufficient length ($KEY_LENGTH chars)${NC}"
            ((SUCCESS++))
        else
            echo -e "${RED}✗ SECRET_KEY too short ($KEY_LENGTH chars, minimum 32 required)${NC}"
            echo -e "${YELLOW}  → Generate with: openssl rand -hex 32${NC}"
            ((ERRORS++))
        fi
    else
        echo -e "${RED}✗ SECRET_KEY is empty${NC}"
        ((ERRORS++))
    fi
else
    echo -e "${YELLOW}⊘ Skipping (app.properties not found)${NC}"
fi
echo ""

# ============================================
# 4. Check required environment variables
# ============================================
echo -e "${BLUE}[4/10] Checking required variables...${NC}"
if [ -f "app.properties" ]; then
    REQUIRED_VARS=("APP_ENV" "HOST_URL" "DATABASE_URL" "REDIS_URL" "SECRET_KEY" "SMTP_HOST" "SMTP_PORT" "SMTP_USER" "SMTP_PASS")
    MISSING=0

    for VAR in "${REQUIRED_VARS[@]}"; do
        if grep -q "^${VAR}=" app.properties && [ -n "$(grep "^${VAR}=" app.properties | cut -d'=' -f2)" ]; then
            : # Variable exists and is not empty
        else
            echo -e "${RED}✗ Missing or empty: $VAR${NC}"
            ((MISSING++))
        fi
    done

    if [ $MISSING -eq 0 ]; then
        echo -e "${GREEN}✓ All required variables present${NC}"
        ((SUCCESS++))
    else
        echo -e "${RED}✗ $MISSING required variable(s) missing or empty${NC}"
        ((ERRORS++))
    fi
else
    echo -e "${YELLOW}⊘ Skipping (app.properties not found)${NC}"
fi
echo ""

# ============================================
# 5. Check Docker and Docker Compose
# ============================================
echo -e "${BLUE}[5/10] Checking Docker installation...${NC}"
if command -v docker &> /dev/null; then
    DOCKER_VERSION=$(docker --version | cut -d' ' -f3 | cut -d',' -f1)
    echo -e "${GREEN}✓ Docker found (version $DOCKER_VERSION)${NC}"
    ((SUCCESS++))
else
    echo -e "${RED}✗ Docker not found${NC}"
    echo -e "${YELLOW}  → Install Docker from https://docs.docker.com/get-docker/${NC}"
    ((ERRORS++))
fi

if command -v docker-compose &> /dev/null || docker compose version &> /dev/null; then
    echo -e "${GREEN}✓ Docker Compose found${NC}"
    ((SUCCESS++))
else
    echo -e "${RED}✗ Docker Compose not found${NC}"
    echo -e "${YELLOW}  → Install Docker Compose${NC}"
    ((ERRORS++))
fi
echo ""

# ============================================
# 6. Check for correct compose file
# ============================================
echo -e "${BLUE}[6/10] Checking Docker Compose files...${NC}"
DEV_COMPOSE_OK=0
PROD_COMPOSE_OK=0

if [ -f "docker-compose.yml" ]; then
    echo -e "${GREEN}✓ docker-compose.yml found (development)${NC}"
    ((DEV_COMPOSE_OK++))
    ((SUCCESS++))
else
    echo -e "${RED}✗ docker-compose.yml NOT FOUND${NC}"
    ((ERRORS++))
fi

if [ -f "docker-compose.prod.yml" ]; then
    echo -e "${GREEN}✓ docker-compose.prod.yml found (production)${NC}"
    ((PROD_COMPOSE_OK++))
    ((SUCCESS++))
else
    echo -e "${RED}✗ docker-compose.prod.yml NOT FOUND${NC}"
    ((ERRORS++))
fi
echo ""

# ============================================
# 7. Check volume directories (development)
# ============================================
echo -e "${BLUE}[7/10] Checking volume directories (dev)...${NC}"
VOLUME_DIRS=("dev-volumes" "dev-volumes/postgres-data" "dev-volumes/redis-data" "dev-volumes/uploads" "dev-volumes/uploads/profile_pics" "dev-volumes/uploads/group_pics")
MISSING_DIRS=0

for DIR in "${VOLUME_DIRS[@]}"; do
    if [ ! -d "$DIR" ]; then
        ((MISSING_DIRS++))
    fi
done

if [ $MISSING_DIRS -eq 0 ]; then
    echo -e "${GREEN}✓ All development volume directories exist${NC}"
    ((SUCCESS++))
else
    echo -e "${YELLOW}⚠ $MISSING_DIRS volume director(ies) missing (will be created automatically)${NC}"
    echo -e "${YELLOW}  → Or create manually: mkdir -p dev-volumes/{postgres-data,redis-data,uploads/profile_pics,uploads/group_pics}${NC}"
    ((WARNINGS++))
fi
echo ""

# ============================================
# 8. Check .gitignore
# ============================================
echo -e "${BLUE}[8/10] Checking .gitignore configuration...${NC}"
if [ -f ".gitignore" ]; then
    GITIGNORE_OK=0

    if grep -q "app.properties" .gitignore; then
        ((GITIGNORE_OK++))
    else
        echo -e "${RED}✗ app.properties not in .gitignore${NC}"
    fi

    if grep -q "dev-volumes" .gitignore; then
        ((GITIGNORE_OK++))
    else
        echo -e "${YELLOW}⚠ dev-volumes not in .gitignore${NC}"
    fi

    if [ $GITIGNORE_OK -eq 2 ]; then
        echo -e "${GREEN}✓ .gitignore properly configured${NC}"
        ((SUCCESS++))
    else
        echo -e "${YELLOW}⚠ .gitignore may need updates${NC}"
        ((WARNINGS++))
    fi
else
    echo -e "${RED}✗ .gitignore NOT FOUND${NC}"
    ((ERRORS++))
fi
echo ""

# ============================================
# 9. Check backend directory structure
# ============================================
echo -e "${BLUE}[9/10] Checking backend structure...${NC}"
BACKEND_FILES=("backend/Dockerfile" "backend/requirements.txt" "backend/app/main.py" "backend/app/core/config.py")
MISSING_FILES=0

for FILE in "${BACKEND_FILES[@]}"; do
    if [ ! -f "$FILE" ]; then
        echo -e "${RED}✗ Missing: $FILE${NC}"
        ((MISSING_FILES++))
    fi
done

if [ $MISSING_FILES -eq 0 ]; then
    echo -e "${GREEN}✓ Backend structure looks good${NC}"
    ((SUCCESS++))
else
    echo -e "${RED}✗ $MISSING_FILES backend file(s) missing${NC}"
    ((ERRORS++))
fi
echo ""

# ============================================
# 10. Check documentation
# ============================================
echo -e "${BLUE}[10/10] Checking documentation...${NC}"
DOCS=("app.properties.example" "DEPLOYMENT.md" "PRODUCTION_SETUP.md")
MISSING_DOCS=0

for DOC in "${DOCS[@]}"; do
    if [ ! -f "$DOC" ]; then
        echo -e "${YELLOW}⚠ Missing documentation: $DOC${NC}"
        ((MISSING_DOCS++))
    fi
done

if [ $MISSING_DOCS -eq 0 ]; then
    echo -e "${GREEN}✓ All documentation present${NC}"
    ((SUCCESS++))
else
    echo -e "${YELLOW}⚠ $MISSING_DOCS documentation file(s) missing${NC}"
    ((WARNINGS++))
fi
echo ""

# ============================================
# Summary
# ============================================
echo -e "${BLUE}=========================================="
echo -e "Verification Summary"
echo -e "==========================================${NC}"
echo -e "${GREEN}Success: $SUCCESS${NC}"
echo -e "${YELLOW}Warnings: $WARNINGS${NC}"
echo -e "${RED}Errors: $ERRORS${NC}"
echo ""

if [ $ERRORS -eq 0 ]; then
    if [ $WARNINGS -eq 0 ]; then
        echo -e "${GREEN}✓ All checks passed! You're ready to deploy.${NC}"
        echo -e "${GREEN}  → Development: docker-compose up -d --build${NC}"
        echo -e "${GREEN}  → Production: docker-compose -f docker-compose.prod.yml up -d --build${NC}"
        exit 0
    else
        echo -e "${YELLOW}⚠ Minor warnings found, but you can proceed.${NC}"
        echo -e "${YELLOW}  → Review warnings above${NC}"
        exit 0
    fi
else
    echo -e "${RED}✗ Critical errors found. Fix them before deployment.${NC}"
    echo -e "${RED}  → Review errors above${NC}"
    exit 1
fi
