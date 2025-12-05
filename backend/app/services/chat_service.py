from sqlalchemy.orm import Session
import logging
from app.models.models import Chat

logger = logging.getLogger(__name__)


def get_or_create_private_chat(db: Session, user1_id: int, user2_id: int) -> Chat:
    """
    Obtiene un chat existente o crea uno nuevo entre dos usuarios.

    Args:
        db: Sesión de base de datos
        user1_id: ID del primer usuario
        user2_id: ID del segundo usuario

    Returns:
        Chat: El chat existente o el nuevo chat creado

    Note:
        Los chats privados siempre almacenan el user_id menor en user1_id
        para evitar duplicados y facilitar búsquedas bidireccionales
    """
    logger.info(f"[chat_service:get_or_create] Looking for chat between users {user1_id} and {user2_id}")

    # Buscar chat existente (en cualquier orden)
    chat = db.query(Chat).filter(
        ((Chat.user1_id == user1_id) & (Chat.user2_id == user2_id)) |
        ((Chat.user1_id == user2_id) & (Chat.user2_id == user1_id))
    ).first()

    if not chat:
        # Crear nuevo chat (siempre user_id menor primero para consistencia)
        logger.info(f"[chat_service:get_or_create] No existing chat found, creating new chat between {user1_id} and {user2_id}")
        chat = Chat(
            user1_id=min(user1_id, user2_id),
            user2_id=max(user1_id, user2_id)
        )
        db.add(chat)
        db.commit()
        db.refresh(chat)
        logger.info(f"[chat_service:get_or_create] Created new chat (ID: {chat.id}) between users {chat.user1_id} and {chat.user2_id}")
    else:
        logger.info(f"[chat_service:get_or_create] Found existing chat (ID: {chat.id}) between users {user1_id} and {user2_id}")

    return chat
