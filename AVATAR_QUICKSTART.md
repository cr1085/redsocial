# Avatar System - Quick Start Guide

## What Changed?

The application now automatically generates default avatars for missing profile and group pictures, eliminating 404 errors.

## How It Works

1. **User requests an image**: `GET /uploads/profile_pics/abc123.png`
2. **System checks if file exists**:
   - YES → Serve the actual image file
   - NO → Generate SVG avatar with user's initials
3. **Browser displays**: Either the real image or a colorful avatar with initials

## Testing the System

### 1. Start the Application

```bash
docker-compose up -d
```

### 2. Check Directories Were Created

```bash
docker exec -it badmen-backend ls -la /app/uploads/
```

Expected output:
```
drwxr-xr-x profile_pics
drwxr-xr-x group_pics
```

### 3. Run the Test Suite

```bash
docker exec -it badmen-backend python test_avatar_system.py
```

Expected output:
```
============================================================
 AVATAR GENERATION SYSTEM - TEST SUITE
============================================================

Testing Initials Extraction
============================================================
✓ 'John Doe' -> 'JD' (expected: 'JD')
✓ 'Alice' -> 'A' (expected: 'A')
...

ALL TESTS COMPLETED
```

### 4. Test in Browser

Open your browser and navigate to:

```
http://localhost:8000/uploads/profile_pics/nonexistent.png
```

You should see:
- A circular avatar with initials (not a 404 error)
- The initials "U" (for "User" - generic fallback)

### 5. Test with Real User

1. Login to the application
2. Check your profile picture URL (inspect element or check network tab)
3. If the image doesn't exist, you'll see an avatar with your initials

## Manual SVG Generation

Generate an avatar for any name:

```bash
docker exec -it badmen-backend python3 -c "
from app.utils.avatars import generate_avatar_svg
svg = generate_avatar_svg('John Doe')
print(svg)
"
```

Output:
```svg
<svg width="200" height="200" xmlns="http://www.w3.org/2000/svg">
    <circle cx="100" cy="100" r="100" fill="#886640"/>
    <text...>JD</text>
</svg>
```

## Viewing Logs

Watch avatar generation in real-time:

```bash
docker-compose logs -f backend | grep avatar
```

You'll see logs like:
```
INFO: File not found: profile_pics/abc123.png, attempting to generate default avatar
INFO: Generating avatar for user: john_doe
```

## Common Use Cases

### User Without Profile Picture

**Scenario**: New user registers but doesn't upload a profile picture

**Before**: 404 error, broken image icon
**After**: Colorful avatar with user's initials (e.g., "JD" for John Doe)

### Group Without Picture

**Scenario**: Group created without a custom picture

**Before**: 404 error
**After**: Avatar with group name initials (e.g., "BG" for "BadMen Group")

### Deleted Image File

**Scenario**: Image file exists in database but was deleted from filesystem

**Before**: 404 error
**After**: Avatar regenerated from user/group name

## Troubleshooting

### SVG not displaying in browser

**Check**: Browser console for errors
**Fix**: Clear browser cache, ensure correct MIME type

```bash
curl -I http://localhost:8000/uploads/profile_pics/test.png
```

Should show: `Content-Type: image/svg+xml`

### Generic "?" avatar shown instead of initials

**Check**: Database query is finding the user
**Debug**:
```bash
docker exec -it badmen-backend python3 -c "
from app.core.database import SessionLocal
from app.models.models import User

db = SessionLocal()
user = db.query(User).filter(User.profile_picture.like('%abc123%')).first()
print(f'Found user: {user.nickname if user else \"None\"}')
db.close()
"
```

### Directory not created

**Check**: Docker volume permissions
**Fix**:
```bash
docker exec -it badmen-backend chmod -R 777 /app/uploads/
```

## Integration with Frontend

The frontend doesn't need any changes! It continues to request images via the same URLs:

```html
<img src="/uploads/profile_pics/abc123.png" alt="User Avatar">
```

The backend transparently handles missing images by returning SVG avatars.

## Performance

- **SVG Generation**: ~1ms per avatar
- **Database Query**: ~5-10ms (indexed column)
- **Total Response Time**: ~10-15ms (versus 404 which is instant but breaks UX)

## Next Steps

1. Verify all existing users/groups have proper `profile_picture` fields in database
2. Monitor logs for any errors during avatar generation
3. Consider implementing caching if avatar generation becomes a bottleneck
4. Optionally customize avatar colors/styles for different user roles

## Quick Commands Reference

```bash
# Start application
docker-compose up -d

# View logs
docker-compose logs -f backend

# Run test suite
docker exec -it badmen-backend python test_avatar_system.py

# Check upload directories
docker exec -it badmen-backend ls -la /app/uploads/

# Test avatar generation
docker exec -it badmen-backend python3 -c "from app.utils.avatars import generate_avatar_svg; print(generate_avatar_svg('Test'))"

# Restart backend to apply changes
docker-compose restart backend

# View avatar generation logs
docker-compose logs backend | grep -i avatar

# Check database for users with profile pictures
docker exec -it badmen-backend python3 -c "from app.core.database import SessionLocal; from app.models.models import User; db = SessionLocal(); users = db.query(User).all(); [print(f'{u.nickname}: {u.profile_picture}') for u in users]; db.close()"
```

## Support

For detailed information, see `AVATAR_SYSTEM.md`

For issues or questions, check application logs:
```bash
docker-compose logs backend
```
