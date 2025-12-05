from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import secrets
from app.core.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token
from app.core.config import settings
from app.models.models import User, BannedCredentials
from app.schemas.user import UserCreate, UserResponse, LoginRequest, Token, PasswordResetRequest, PasswordReset
from app.utils.email import send_verification_email, send_password_reset_email

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Registra un nuevo usuario"""
    print(f"👤 [REGISTER] Intento de registro para email: {user_data.email}, nickname: {user_data.nickname}")

    # Verificar que el email no esté baneado
    banned = db.query(BannedCredentials).filter(
        (BannedCredentials.email == user_data.email) |
        (BannedCredentials.nickname == user_data.nickname)
    ).first()

    if banned:
        print(f"❌ [REGISTER] Email o nickname baneado: {user_data.email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Este email o nickname está baneado y no puede registrarse"
        )

    # Verificar que el email no exista
    existing_email = db.query(User).filter(User.email == user_data.email).first()
    if existing_email:
        print(f"⚠️ [REGISTER] Email ya existe: {user_data.email}, Verificado: {existing_email.email_verified}")

        # Si el email ya existe pero no está verificado, permitir reenvío
        if not existing_email.email_verified:
            print(f"📧 [REGISTER] Usuario no verificado, reenviando email de verificación...")
            # Generar nuevo token
            verification_token = secrets.token_urlsafe(32)
            existing_email.verification_token = verification_token
            db.commit()

            # Obtener URL base dinámica
            base_url = str(request.base_url).rstrip('/')

            # Reenviar email
            await send_verification_email(existing_email.email, verification_token, base_url)

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Este email ya está registrado pero no verificado. Se ha reenviado el correo de verificación."
            )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El email ya está registrado"
        )

    # Verificar que el nickname no exista
    existing_nickname = db.query(User).filter(User.nickname == user_data.nickname).first()
    if existing_nickname:
        print(f"❌ [REGISTER] Nickname ya existe: {user_data.nickname}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nickname ya está en uso"
        )

    # Crear token de verificación
    verification_token = secrets.token_urlsafe(32)
    print(f"🔑 [REGISTER] Token de verificación generado: {verification_token[:20]}...")

    # Crear usuario
    user = User(
        email=user_data.email,
        nickname=user_data.nickname,
        hashed_password=get_password_hash(user_data.password),
        verification_token=verification_token,
        is_active=False,
        email_verified=False
    )

    db.add(user)
    db.commit()
    db.refresh(user)
    print(f"✅ [REGISTER] Usuario creado en DB con ID: {user.id}")

    # Obtener URL base dinámica del request
    base_url = str(request.base_url).rstrip('/')

    # Enviar email de verificación
    print(f"📧 [REGISTER] Enviando email de verificación...")
    email_sent = await send_verification_email(user.email, verification_token, base_url)

    if email_sent:
        print(f"✅ [REGISTER] Email de verificación enviado exitosamente")
    else:
        print(f"❌ [REGISTER] Falló el envío del email de verificación")

    # Log con URL dinámica
    print(f"🔗 [REGISTER] URL de verificación: {base_url}/api/auth/verify-email?token={verification_token}")

    return user


@router.post("/login", response_model=Token)
async def login(login_data: LoginRequest, db: Session = Depends(get_db)):
    """Inicia sesión"""
    print(f"🔐 [LOGIN] Intento de login para: {login_data.email}")

    # Buscar usuario por email
    user = db.query(User).filter(User.email == login_data.email).first()

    if not user:
        print(f"❌ [LOGIN] Usuario no encontrado: {login_data.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos"
        )

    print(f"👤 [LOGIN] Usuario encontrado - ID: {user.id}, Verificado: {user.email_verified}, Activo: {user.is_active}")

    if not verify_password(login_data.password, user.hashed_password):
        print(f"❌ [LOGIN] Contraseña incorrecta para: {login_data.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos"
        )

    if not user.email_verified:
        print(f"⚠️ [LOGIN] Email no verificado para: {login_data.email}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Por favor verifica tu email antes de iniciar sesión"
        )

    # Actualizar last_login
    user.last_login = datetime.utcnow()
    user.is_active = True
    db.commit()
    print(f"✅ [LOGIN] Login exitoso para: {login_data.email}")

    # Crear token JWT
    access_token = create_access_token(data={"sub": str(user.id)})

    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/verify-email")
async def verify_email(token: str, request: Request, db: Session = Depends(get_db)):
    """Verifica el email del usuario"""
    print(f"✉️ [VERIFY] Intento de verificación con token: {token[:20]}...")

    user = db.query(User).filter(User.verification_token == token).first()

    # Obtener la URL base del request actual (localhost o IP)
    base_url = str(request.base_url).rstrip('/')

    if not user:
        print(f"❌ [VERIFY] Token inválido o no encontrado: {token[:20]}...")
        # Redirigir al frontend con error
        return RedirectResponse(url=f"{base_url}/?verified=error", status_code=303)

    print(f"👤 [VERIFY] Usuario encontrado: {user.email} (ID: {user.id})")
    print(f"📊 [VERIFY] Estado antes - Verificado: {user.email_verified}, Activo: {user.is_active}")

    user.email_verified = True
    user.is_active = True
    user.verification_token = None
    db.commit()

    print(f"✅ [VERIFY] Email verificado exitosamente para: {user.email}")
    print(f"📊 [VERIFY] Estado después - Verificado: {user.email_verified}, Activo: {user.is_active}")

    # Crear token de acceso para auto-login
    access_token = create_access_token(data={"sub": str(user.id)})
    print(f"🔑 [VERIFY] Token de acceso creado para auto-login")

    # Redirigir al frontend con éxito y token para auto-login
    return RedirectResponse(url=f"{base_url}/?verified=success&token={access_token}", status_code=303)


@router.post("/resend-verification")
async def resend_verification(data: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    """Reenvía el email de verificación"""
    print(f"📧 [RESEND] Solicitud de reenvío para: {data.email}")

    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        print(f"⚠️ [RESEND] Usuario no encontrado: {data.email}")
        # Por seguridad, no revelamos si el email existe o no
        return {"message": "Si el email existe y no está verificado, se ha reenviado el correo de verificación."}

    if user.email_verified:
        print(f"ℹ️ [RESEND] Email ya verificado: {data.email}")
        return {"message": "Este email ya está verificado. Puedes iniciar sesión."}

    # Generar nuevo token
    verification_token = secrets.token_urlsafe(32)
    user.verification_token = verification_token
    db.commit()

    # Obtener URL base dinámica
    base_url = str(request.base_url).rstrip('/')

    print(f"🔑 [RESEND] Nuevo token generado para: {data.email}")
    print(f"🔗 [RESEND] URL de verificación: {base_url}/api/auth/verify-email?token={verification_token}")

    # Reenviar email con URL dinámica
    email_sent = await send_verification_email(user.email, verification_token, base_url)

    if email_sent:
        print(f"✅ [RESEND] Email de verificación reenviado exitosamente")
    else:
        print(f"❌ [RESEND] Falló el reenvío del email de verificación")

    return {"message": "Si el email existe y no está verificado, se ha reenviado el correo de verificación."}


@router.post("/forgot-password")
async def forgot_password(data: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    """Solicita recuperación de contraseña"""
    user = db.query(User).filter(User.email == data.email).first()

    # Por seguridad, siempre retornamos el mismo mensaje
    if not user:
        return {"message": "Si el email existe, recibirás un enlace de recuperación"}

    # Generar token de recuperación
    reset_token = secrets.token_urlsafe(32)
    user.reset_token = reset_token
    user.reset_token_expires = datetime.utcnow() + timedelta(hours=1)
    db.commit()

    # Obtener URL base dinámica
    base_url = str(request.base_url).rstrip('/')

    # Enviar email con URL dinámica
    await send_password_reset_email(user.email, reset_token, base_url)

    return {"message": "Si el email existe, recibirás un enlace de recuperación"}


@router.post("/reset-password")
async def reset_password(data: PasswordReset, db: Session = Depends(get_db)):
    """Restablece la contraseña"""
    user = db.query(User).filter(User.reset_token == data.token).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de recuperación inválido"
        )

    if user.reset_token_expires < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El token ha expirado"
        )

    # Actualizar contraseña
    user.hashed_password = get_password_hash(data.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    db.commit()

    return {"message": "Contraseña actualizada exitosamente"}


@router.post("/debug/get-verification-token")
async def debug_get_verification_token(data: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    """
    SOLO PARA DESARROLLO: Obtiene el token de verificación de un usuario.
    Esto es para debugging cuando el email no llega.
    """
    print(f"🔍 [DEBUG] Solicitud de token para: {data.email}")

    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        print(f"❌ [DEBUG] Usuario no encontrado: {data.email}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    if user.email_verified:
        print(f"ℹ️ [DEBUG] Usuario ya verificado: {data.email}")
        return {
            "message": "Email ya verificado. Puedes iniciar sesión.",
            "email_verified": True
        }

    if not user.verification_token:
        print(f"⚠️ [DEBUG] Usuario sin token de verificación: {data.email}")
        # Generar nuevo token
        verification_token = secrets.token_urlsafe(32)
        user.verification_token = verification_token
        db.commit()
        print(f"🔑 [DEBUG] Nuevo token generado para: {data.email}")
    else:
        verification_token = user.verification_token

    # Obtener URL base dinámica
    base_url = str(request.base_url).rstrip('/')
    verification_url = f"{base_url}/api/auth/verify-email?token={verification_token}"

    print(f"🔗 [DEBUG] URL de verificación para {data.email}:")
    print(f"🔗 [DEBUG] {verification_url}")

    return {
        "message": "Token de verificación obtenido (revisa los logs del servidor)",
        "email_verified": False,
        "url": verification_url,
        "token": verification_token
    }
