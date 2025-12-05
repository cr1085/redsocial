from fastapi import FastAPI, Request, HTTPException, status as http_status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from apscheduler.schedulers.background import BackgroundScheduler
from contextlib import asynccontextmanager
import os
import logging
import sys
import re
from pathlib import Path

from app.core.database import engine, Base
from app.core.config import settings
from app.api import auth, users, friends, groups, chats, websocket, version, uploads
from app.tasks.cleanup import run_all_cleanup_tasks
from app.utils.avatars import generate_avatar_svg, generate_group_avatar_svg

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

# Crear tablas en la base de datos
Base.metadata.create_all(bind=engine)


# Scheduler para tareas periódicas
scheduler = BackgroundScheduler()


def create_admin_user():
    """Crea el usuario administrador si no existe"""
    from app.core.database import SessionLocal
    from app.models.models import User, UserRole
    from app.core.security import get_password_hash
    from app.core.config import settings

    db = SessionLocal()
    try:
        # Verificar si ya existe un admin
        admin = db.query(User).filter(User.role == UserRole.ADMIN).first()

        if not admin:
            print(f"👤 Creando usuario administrador: {settings.ADMIN_EMAIL}")
            admin = User(
                email=settings.ADMIN_EMAIL,
                nickname=settings.ADMIN_NICKNAME,
                hashed_password=get_password_hash(settings.ADMIN_PASSWORD),
                role=UserRole.ADMIN,
                is_active=True,
                email_verified=True
            )
            db.add(admin)
            db.commit()
            print(f"✅ Admin creado - Email: {settings.ADMIN_EMAIL}, Password: {settings.ADMIN_PASSWORD}")
        else:
            print(f"✅ Admin ya existe: {admin.email}")
    except Exception as e:
        print(f"❌ Error creando admin: {e}")
        db.rollback()
    finally:
        db.close()


def create_upload_directories():
    """Create upload directory structure if it doesn't exist"""
    try:
        upload_base = Path(settings.UPLOAD_DIR)
        upload_dirs = [
            upload_base / "profile_pics",
            upload_base / "group_pics",
            upload_base / "message_images"
        ]

        for dir_path in upload_dirs:
            dir_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"Upload directory ensured: {dir_path}")

        logger.info("Upload directory structure created successfully")
    except Exception as e:
        logger.error(f"Error creating upload directories: {e}")
        raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events"""
    # Startup
    print("🚀 Iniciando BadMen Chat...")

    # Create upload directory structure
    create_upload_directories()

    # Crear admin automáticamente
    create_admin_user()

    # Iniciar scheduler para tareas de limpieza
    # Ejecutar cada hora
    scheduler.add_job(run_all_cleanup_tasks, 'interval', hours=1)
    scheduler.start()
    print("✅ Scheduler iniciado - Tareas de limpieza cada hora")

    yield

    # Shutdown
    print("🛑 Deteniendo BadMen Chat...")
    scheduler.shutdown()
    print("✅ Scheduler detenido")


# Crear app
app = FastAPI(
    title="BadMen Chat API",
    description="API de chat en tiempo real con estilo Windows 95",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción, especificar dominios
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom handler for uploads with dynamic avatar generation
@app.get("/uploads/{file_path:path}")
async def serve_upload_file(file_path: str):
    """
    Serve uploaded files with dynamic default avatar generation.

    If a requested image doesn't exist, this handler will:
    1. Check if it's a profile_pics or group_pics request
    2. Query the database to get the user/group name
    3. Generate an SVG avatar with initials
    4. Return the SVG with proper content-type

    Args:
        file_path: Path to the file (e.g., "profile_pics/uuid.png")

    Returns:
        FileResponse for existing files or Response with SVG for missing images
    """
    from app.core.database import SessionLocal
    from app.models.models import User, Group

    # Construct full file path
    full_path = Path(settings.UPLOAD_DIR) / file_path

    # If file exists, serve it normally
    if full_path.exists() and full_path.is_file():
        return FileResponse(full_path)

    # File doesn't exist - check if we should generate a default avatar
    logger.info(f"File not found: {file_path}, attempting to generate default avatar")

    # Pattern for profile pictures: profile_pics/{uuid}.{ext}
    profile_match = re.match(r'^profile_pics/([a-f0-9\-]+)\.(png|jpg|jpeg|gif)$', file_path)
    if profile_match:
        uuid_part = profile_match.group(1)
        logger.info(f"Profile picture request for UUID pattern: {uuid_part}")

        # Query database for user with this profile picture
        db = SessionLocal()
        try:
            # Search for user with matching profile_picture
            user = db.query(User).filter(
                User.profile_picture.like(f"%{uuid_part}%")
            ).first()

            if user:
                logger.info(f"Generating avatar for user: {user.nickname}")
                svg_content = generate_avatar_svg(user.nickname or user.email)
                return Response(content=svg_content, media_type="image/svg+xml")
            else:
                logger.warning(f"No user found with profile_picture containing: {uuid_part}")
                # Generate generic avatar
                svg_content = generate_avatar_svg("User")
                return Response(content=svg_content, media_type="image/svg+xml")
        except Exception as e:
            logger.error(f"Error generating profile avatar: {e}")
            # Fallback to generic avatar
            svg_content = generate_avatar_svg("?")
            return Response(content=svg_content, media_type="image/svg+xml")
        finally:
            db.close()

    # Pattern for group pictures: group_pics/{uuid}.{ext}
    group_match = re.match(r'^group_pics/([a-f0-9\-]+)\.(png|jpg|jpeg|gif)$', file_path)
    if group_match:
        uuid_part = group_match.group(1)
        logger.info(f"Group picture request for UUID pattern: {uuid_part}")

        # Query database for group with this profile picture
        db = SessionLocal()
        try:
            # Search for group with matching profile_picture
            group = db.query(Group).filter(
                Group.profile_picture.like(f"%{uuid_part}%")
            ).first()

            if group:
                logger.info(f"Generating avatar for group: {group.name}")
                svg_content = generate_group_avatar_svg(group.name)
                return Response(content=svg_content, media_type="image/svg+xml")
            else:
                logger.warning(f"No group found with profile_picture containing: {uuid_part}")
                # Generate generic avatar
                svg_content = generate_group_avatar_svg("Group")
                return Response(content=svg_content, media_type="image/svg+xml")
        except Exception as e:
            logger.error(f"Error generating group avatar: {e}")
            # Fallback to generic avatar
            svg_content = generate_group_avatar_svg("?")
            return Response(content=svg_content, media_type="image/svg+xml")
        finally:
            db.close()

    # Not a recognized pattern - return 404
    logger.warning(f"File not found and no avatar generation pattern matched: {file_path}")
    raise HTTPException(status_code=404, detail="File not found")

# Servir frontend - Configuración ANTES de los routers API
# IMPORTANTE: Cuando se usa app.mount, el orden no importa porque mount tiene mayor prioridad
# Pero las rutas GET sí se ven afectadas por el orden, por eso las ponemos PRIMERO
frontend_path = "/app/frontend"
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=f"{frontend_path}/static"), name="static")

# Incluir routers de API
# CRÍTICO: Estos deben registrarse ANTES del catch-all del frontend
app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(friends.router, prefix="/api")
app.include_router(groups.router, prefix="/api")
app.include_router(chats.router, prefix="/api")
app.include_router(websocket.router, prefix="/api")
app.include_router(uploads.router, prefix="/api/uploads", tags=["uploads"])
app.include_router(version.router, prefix="/api")

# Health check endpoint
@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "BadMen Chat API"}


# Servir frontend - Rutas SPA
if os.path.exists(frontend_path):
    @app.get("/")
    async def serve_frontend():
        return FileResponse(f"{frontend_path}/templates/index.html")

    # SOLUCIÓN DEFINITIVA: Usar exception handler para 404s en lugar de catch-all
    # Esto asegura que las rutas API se evalúen primero
    @app.exception_handler(StarletteHTTPException)
    async def custom_http_exception_handler(request: Request, exc: StarletteHTTPException):
        """
        Maneja excepciones HTTP. Para 404s en rutas que no son API,
        sirve el SPA index.html para client-side routing.
        """
        # Si es 404 y NO es una ruta API ni upload, servir SPA
        if exc.status_code == 404:
            path = request.url.path
            # NO servir SPA para rutas API que genuinamente no existen
            if not path.startswith("/api") and not path.startswith("/uploads"):
                # Intentar servir archivo estático del frontend
                file_path = f"{frontend_path}/templates{path}"
                if os.path.exists(file_path) and os.path.isfile(file_path):
                    return FileResponse(file_path)
                # Fallback a index.html para SPA routing
                return FileResponse(f"{frontend_path}/templates/index.html")

        # Para otros errores o rutas API, devolver la respuesta de error normal
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail}
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
