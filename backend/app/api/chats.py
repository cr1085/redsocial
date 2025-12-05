from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
import logging
from app.core.database import get_db
from app.models.models import (
    User, Chat, Message, Block, Friendship, FriendshipStatus,
    Group, GroupMember, UnreadMessage
)
from app.schemas.chat import ChatListResponse, MessageResponse, UnifiedChatListResponse
from app.api.deps import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chats", tags=["chats"])


@router.get("/", response_model=List[UnifiedChatListResponse])
async def list_chats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista todos los chats privados y grupos del usuario, ordenados por actividad"""
    logger.info(f"[chats:list_chats] User {current_user.id} requesting all chats")
    result = []

    # Obtener chats privados
    logger.info(f"[chats:list_chats] Querying private chats for user {current_user.id}")
    chats = db.query(Chat).filter(
        (Chat.user1_id == current_user.id) | (Chat.user2_id == current_user.id)
    ).all()
    logger.info(f"[chats:list_chats] Found {len(chats)} private chats for user {current_user.id}")

    for chat in chats:
        # Determinar el otro usuario
        other_user = chat.user2 if chat.user1_id == current_user.id else chat.user1

        # Obtener contador de no leídos
        unread = db.query(UnreadMessage).filter(
            UnreadMessage.user_id == current_user.id,
            UnreadMessage.chat_id == chat.id
        ).first()
        unread_count = unread.unread_count if unread else 0

        result.append({
            "id": chat.id,
            "type": "private",
            "name": other_user.nickname,
            "avatar": other_user.profile_picture,
            "is_online": other_user.is_online,
            "last_message_at": chat.last_message_at,
            "unread_count": unread_count
        })
        logger.info(f"[chats:list_chats] Added private chat {chat.id} with user {other_user.id} ({other_user.nickname}), unread: {unread_count}")

    # Obtener grupos donde es miembro o admin
    logger.info(f"[chats:list_chats] Querying group memberships for user {current_user.id}")
    memberships = db.query(GroupMember).filter(
        GroupMember.user_id == current_user.id
    ).all()
    logger.info(f"[chats:list_chats] Found {len(memberships)} group memberships for user {current_user.id}")

    for membership in memberships:
        group = membership.group

        # Obtener contador de no leídos
        unread = db.query(UnreadMessage).filter(
            UnreadMessage.user_id == current_user.id,
            UnreadMessage.group_id == group.id
        ).first()
        unread_count = unread.unread_count if unread else 0

        # Calcular número total de miembros del grupo
        member_count = db.query(GroupMember).filter(
            GroupMember.group_id == group.id
        ).count()

        result.append({
            "id": group.id,
            "type": "group",
            "name": group.name,
            "avatar": group.profile_picture,
            "is_online": None,  # Los grupos no tienen estado online
            "last_message_at": group.last_activity_at,
            "unread_count": unread_count,
            "member_count": member_count
        })
        logger.info(f"[chats:list_chats] Added group {group.id} ({group.name}), members: {member_count}, unread: {unread_count}")

    # Ordenar por last_message_at (más reciente primero)
    result.sort(key=lambda x: x["last_message_at"] if x["last_message_at"] else datetime.min, reverse=True)

    logger.info(f"[chats:list_chats] Returning {len(result)} total chats for user {current_user.id}")
    return result


@router.post("/{user_id}")
async def create_or_get_chat(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Crea un chat con otro usuario o retorna el existente"""
    logger.info(f"[chats:create_or_get_chat] User {current_user.id} creating/getting chat with user {user_id}")

    if user_id == current_user.id:
        logger.warning(f"[chats:create_or_get_chat] User {current_user.id} attempted to create chat with themselves")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes crear un chat contigo mismo"
        )

    # Verificar que el usuario exista
    logger.info(f"[chats:create_or_get_chat] Checking if user {user_id} exists")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        logger.warning(f"[chats:create_or_get_chat] User {user_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    # Verificar que no estén bloqueados
    logger.info(f"[chats:create_or_get_chat] Checking for blocks between {current_user.id} and {user_id}")
    block = db.query(Block).filter(
        ((Block.blocker_id == current_user.id) & (Block.blocked_id == user_id)) |
        ((Block.blocker_id == user_id) & (Block.blocked_id == current_user.id))
    ).first()

    if block:
        logger.warning(f"[chats:create_or_get_chat] Block exists between {current_user.id} and {user_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes crear un chat con este usuario"
        )

    # Buscar chat existente
    logger.info(f"[chats:create_or_get_chat] Looking for existing chat between {current_user.id} and {user_id}")
    chat = db.query(Chat).filter(
        ((Chat.user1_id == current_user.id) & (Chat.user2_id == user_id)) |
        ((Chat.user1_id == user_id) & (Chat.user2_id == current_user.id))
    ).first()

    # Si no existe, crear uno nuevo
    if not chat:
        logger.info(f"[chats:create_or_get_chat] No existing chat found, creating new chat")
        chat = Chat(
            user1_id=min(current_user.id, user_id),
            user2_id=max(current_user.id, user_id)
        )
        db.add(chat)
        db.commit()
        db.refresh(chat)
        logger.info(f"[chats:create_or_get_chat] Created new chat (ID: {chat.id})")
    else:
        logger.info(f"[chats:create_or_get_chat] Found existing chat (ID: {chat.id})")

    return {"chat_id": chat.id}


@router.get("/{chat_id}/messages", response_model=List[MessageResponse])
async def get_chat_messages(
    chat_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Obtiene los mensajes de un chat privado"""
    logger.info(f"[chats:get_chat_messages] User {current_user.id} requesting messages for chat {chat_id}")

    chat = db.query(Chat).filter(Chat.id == chat_id).first()

    if not chat:
        logger.warning(f"[chats:get_chat_messages] Chat {chat_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat no encontrado"
        )

    # Verificar que el usuario sea parte del chat
    if chat.user1_id != current_user.id and chat.user2_id != current_user.id:
        logger.warning(f"[chats:get_chat_messages] User {current_user.id} does not have access to chat {chat_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes acceso a este chat"
        )

    # Obtener mensajes que no han expirado
    logger.info(f"[chats:get_chat_messages] Querying messages for chat {chat_id}")
    messages = db.query(Message).filter(
        Message.chat_id == chat_id,
        Message.expires_at > datetime.utcnow()
    ).order_by(Message.created_at.asc()).all()

    logger.info(f"[chats:get_chat_messages] Found {len(messages)} messages for chat {chat_id}")
    return messages


@router.get("/groups/{group_id}/messages", response_model=List[MessageResponse])
async def get_group_messages(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna mensajes del grupo (validar que es miembro)"""
    # Verificar que el grupo existe
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que el usuario es miembro del grupo
    is_member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id
    ).first()

    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres miembro de este grupo"
        )

    # Obtener mensajes del grupo que no han expirado
    messages = db.query(Message).filter(
        Message.group_id == group_id,
        Message.expires_at > datetime.utcnow()
    ).order_by(Message.created_at.asc()).all()

    return messages


@router.post("/{chat_id}/mark-read")
async def mark_chat_as_read(
    chat_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Marca un chat privado como leído (resetea contador de no leídos)"""
    logger.info(f"[chats:mark_as_read] User {current_user.id} marking chat {chat_id} as read")

    # Verificar que el chat existe y el usuario tiene acceso
    chat = db.query(Chat).filter(Chat.id == chat_id).first()
    if not chat:
        logger.warning(f"[chats:mark_as_read] Chat {chat_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat no encontrado"
        )

    if chat.user1_id != current_user.id and chat.user2_id != current_user.id:
        logger.warning(f"[chats:mark_as_read] User {current_user.id} does not have access to chat {chat_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes acceso a este chat"
        )

    # Buscar o crear registro de unread_messages
    unread = db.query(UnreadMessage).filter(
        UnreadMessage.user_id == current_user.id,
        UnreadMessage.chat_id == chat_id
    ).first()

    if unread:
        unread.unread_count = 0
        unread.last_read_at = datetime.utcnow()
        logger.info(f"[chats:mark_as_read] Updated existing unread record for chat {chat_id}")
    else:
        unread = UnreadMessage(
            user_id=current_user.id,
            chat_id=chat_id,
            unread_count=0,
            last_read_at=datetime.utcnow()
        )
        db.add(unread)
        logger.info(f"[chats:mark_as_read] Created new unread record for chat {chat_id}")

    db.commit()
    logger.info(f"[chats:mark_as_read] Chat {chat_id} marked as read for user {current_user.id}")
    return {"message": "Chat marcado como leído"}


@router.post("/groups/{group_id}/mark-read")
async def mark_group_as_read(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Marca un grupo como leído (resetea contador de no leídos)"""
    logger.info(f"[chats:mark_group_as_read] User {current_user.id} marking group {group_id} as read")

    # Verificar que el grupo existe
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        logger.warning(f"[chats:mark_group_as_read] Group {group_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que el usuario es miembro del grupo
    is_member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id
    ).first()

    if not is_member:
        logger.warning(f"[chats:mark_group_as_read] User {current_user.id} is not a member of group {group_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres miembro de este grupo"
        )

    # Buscar o crear registro de unread_messages
    unread = db.query(UnreadMessage).filter(
        UnreadMessage.user_id == current_user.id,
        UnreadMessage.group_id == group_id
    ).first()

    if unread:
        unread.unread_count = 0
        unread.last_read_at = datetime.utcnow()
        logger.info(f"[chats:mark_group_as_read] Updated existing unread record for group {group_id}")
    else:
        unread = UnreadMessage(
            user_id=current_user.id,
            group_id=group_id,
            unread_count=0,
            last_read_at=datetime.utcnow()
        )
        db.add(unread)
        logger.info(f"[chats:mark_group_as_read] Created new unread record for group {group_id}")

    db.commit()
    logger.info(f"[chats:mark_group_as_read] Group {group_id} marked as read for user {current_user.id}")
    return {"message": "Grupo marcado como leído"}


@router.delete("/{chat_id}")
async def delete_chat(
    chat_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Elimina un chat (solo si no son amigos)"""
    chat = db.query(Chat).filter(Chat.id == chat_id).first()

    if not chat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat no encontrado"
        )

    # Verificar que el usuario sea parte del chat
    if chat.user1_id != current_user.id and chat.user2_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes acceso a este chat"
        )

    # Determinar el otro usuario
    other_user_id = chat.user2_id if chat.user1_id == current_user.id else chat.user1_id

    # Verificar que no sean amigos
    friendship = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) & (Friendship.friend_id == other_user_id)) |
        ((Friendship.user_id == other_user_id) & (Friendship.friend_id == current_user.id)),
        Friendship.status == FriendshipStatus.ACCEPTED
    ).first()

    if friendship:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes eliminar chats con amigos"
        )

    # Eliminar chat (cascade eliminará mensajes)
    db.delete(chat)
    db.commit()

    return {"message": "Chat eliminado"}
