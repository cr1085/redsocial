import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.core.config import settings


async def send_email(to_email: str, subject: str, html_content: str):
    """Envía un email usando SMTP"""
    print(f"📧 [EMAIL] Preparando envío de email...")
    print(f"📧 [EMAIL] Destinatario: {to_email}")
    print(f"📧 [EMAIL] Asunto: {subject}")
    print(f"📧 [EMAIL] SMTP Host: {settings.SMTP_HOST}:{settings.SMTP_PORT}")
    print(f"📧 [EMAIL] SMTP User: {settings.SMTP_USER}")

    message = MIMEMultipart("alternative")
    message["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>"
    message["To"] = to_email
    message["Subject"] = subject

    html_part = MIMEText(html_content, "html")
    message.attach(html_part)

    try:
        print(f"📧 [EMAIL] Conectando al servidor SMTP...")
        await aiosmtplib.send(
            message,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASS,
            use_tls=True,
        )
        print(f"✅ [EMAIL] Email enviado exitosamente a {to_email}")
        return True
    except Exception as e:
        print(f"❌ [EMAIL] Error enviando email a {to_email}: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def send_verification_email(to_email: str, token: str, base_url: str):
    """Envía email de verificación

    Args:
        to_email: Email del destinatario
        token: Token de verificación
        base_url: URL base del servidor (ej: http://localhost:8000 o http://192.168.1.100:8000)
    """
    # Usar la URL base dinámica en lugar de settings.FRONTEND_URL
    verification_url = f"{base_url}/api/auth/verify-email?token={token}"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: 'MS Sans Serif', Arial, sans-serif; background-color: #008080; }}
            .window {{ background-color: #c0c0c0; border: 2px outset #ffffff; padding: 20px; margin: 50px auto; max-width: 500px; }}
            .title-bar {{ background: linear-gradient(to right, #000080, #1084d0); color: white; padding: 3px 5px; margin: -20px -20px 20px -20px; font-weight: bold; }}
            .button {{ background-color: #c0c0c0; border: 2px outset #ffffff; padding: 5px 20px; cursor: pointer; font-family: 'MS Sans Serif', Arial, sans-serif; }}
            .button:active {{ border: 2px inset #ffffff; }}
            a {{ color: #000080; }}
        </style>
    </head>
    <body>
        <div class="window">
            <div class="title-bar">BadMen Chat - Verificación de Email</div>
            <h2>¡Bienvenido a BadMen Chat!</h2>
            <p>Gracias por registrarte. Por favor verifica tu email haciendo clic en el siguiente enlace:</p>
            <p><a href="{verification_url}" class="button">Verificar Email</a></p>
            <p>O copia y pega este enlace en tu navegador:</p>
            <p><a href="{verification_url}">{verification_url}</a></p>
            <p>Este enlace expirará en 24 horas.</p>
            <hr>
            <p style="font-size: 12px; color: #666;">Si no solicitaste esta cuenta, ignora este mensaje.</p>
        </div>
    </body>
    </html>
    """

    return await send_email(to_email, "Verifica tu cuenta de BadMen Chat", html_content)


async def send_password_reset_email(to_email: str, token: str, base_url: str):
    """Envía email de recuperación de contraseña

    Args:
        to_email: Email del destinatario
        token: Token de reseteo
        base_url: URL base del servidor (ej: http://localhost:8000 o http://192.168.1.100:8000)
    """
    # Usar la URL base dinámica en lugar de settings.FRONTEND_URL
    reset_url = f"{base_url}/api/auth/reset-password?token={token}"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: 'MS Sans Serif', Arial, sans-serif; background-color: #008080; }}
            .window {{ background-color: #c0c0c0; border: 2px outset #ffffff; padding: 20px; margin: 50px auto; max-width: 500px; }}
            .title-bar {{ background: linear-gradient(to right, #000080, #1084d0); color: white; padding: 3px 5px; margin: -20px -20px 20px -20px; font-weight: bold; }}
            .button {{ background-color: #c0c0c0; border: 2px outset #ffffff; padding: 5px 20px; cursor: pointer; font-family: 'MS Sans Serif', Arial, sans-serif; }}
            .button:active {{ border: 2px inset #ffffff; }}
            a {{ color: #000080; }}
        </style>
    </head>
    <body>
        <div class="window">
            <div class="title-bar">BadMen Chat - Recuperación de Contraseña</div>
            <h2>Recuperar Contraseña</h2>
            <p>Recibimos una solicitud para restablecer tu contraseña. Haz clic en el siguiente enlace para continuar:</p>
            <p><a href="{reset_url}" class="button">Restablecer Contraseña</a></p>
            <p>O copia y pega este enlace en tu navegador:</p>
            <p><a href="{reset_url}">{reset_url}</a></p>
            <p>Este enlace expirará en 1 hora.</p>
            <hr>
            <p style="font-size: 12px; color: #666;">Si no solicitaste este cambio, ignora este mensaje.</p>
        </div>
    </body>
    </html>
    """

    return await send_email(to_email, "Recuperación de Contraseña - BadMen Chat", html_content)
