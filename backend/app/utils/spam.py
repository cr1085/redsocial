import hashlib
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models.models import MessageSpamLog, User, BannedCredentials
from app.core.config import settings


def get_message_hash(content: str) -> str:
    """Genera un hash del contenido del mensaje"""
    return hashlib.sha256(content.encode()).hexdigest()


async def check_spam(db: Session, user_id: int, message_content: str) -> bool:
    """
    Verifica si el mensaje es spam.
    Retorna True si se detectó spam (y se debe banear al usuario)
    """
    message_hash = get_message_hash(message_content)

    # Buscar log existente para este usuario y hash
    spam_log = db.query(MessageSpamLog).filter(
        MessageSpamLog.user_id == user_id,
        MessageSpamLog.message_hash == message_hash
    ).first()

    # Si no existe, crear uno nuevo
    if not spam_log:
        spam_log = MessageSpamLog(
            user_id=user_id,
            message_hash=message_hash,
            count=1
        )
        db.add(spam_log)
        db.commit()
        return False

    # Si ya existe, incrementar contador
    spam_log.count += 1
    spam_log.last_sent_at = datetime.utcnow()

    # Si alcanzó el límite de spam, banear usuario
    if spam_log.count >= settings.SPAM_MESSAGE_THRESHOLD:
        user = db.query(User).filter(User.id == user_id).first()
        if user:
            # Agregar a lista de baneados
            banned = BannedCredentials(
                email=user.email,
                nickname=user.nickname,
                reason="spam"
            )
            db.add(banned)

            # Eliminar usuario (cascade eliminará todo lo relacionado)
            db.delete(user)
            db.commit()
            return True

    db.commit()
    return False


def cleanup_old_spam_logs(db: Session):
    """Limpia logs de spam antiguos (más de 1 hora)"""
    cutoff_time = datetime.utcnow() - timedelta(hours=1)
    db.query(MessageSpamLog).filter(
        MessageSpamLog.last_sent_at < cutoff_time
    ).delete()
    db.commit()
