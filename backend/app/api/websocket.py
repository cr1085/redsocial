from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import logging
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.models import User, Message, Chat, Group, GroupMember, Block, UnreadMessage
from app.services.websocket import manager
from app.utils.spam import check_spam
import json

logger = logging.getLogger(__name__)

router = APIRouter()


async def get_user_from_token(token: str, db: Session) -> User:
    """Obtiene el usuario desde el token JWT"""
    logger.info(f"[websocket:get_user_from_token] Attempting to decode token")
    payload = decode_access_token(token)
    if not payload:
        logger.warning(f"[websocket:get_user_from_token] Token decode failed, payload is None")
        return None

    user_id = payload.get("sub")
    if not user_id:
        logger.warning(f"[websocket:get_user_from_token] No 'sub' field in token payload")
        return None

    logger.info(f"[websocket:get_user_from_token] Looking for user with ID: {user_id}")
    user = db.query(User).filter(User.id == int(user_id)).first()

    if user:
        logger.info(f"[websocket:get_user_from_token] User found: {user.nickname} (ID: {user.id})")
    else:
        logger.warning(f"[websocket:get_user_from_token] User {user_id} not found in database")

    return user


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    """Endpoint de WebSocket para mensajería en tiempo real"""
    logger.info(f"[websocket:endpoint] New WebSocket connection attempt")

    # Autenticar usuario
    user = await get_user_from_token(token, db)

    if not user:
        logger.warning(f"[websocket:endpoint] Authentication failed - invalid token")
        await websocket.close(code=1008)  # Policy violation
        return

    logger.info(f"[websocket:endpoint] User {user.id} ({user.nickname}) authenticated successfully")

    # Conectar usuario
    await manager.connect(websocket, user.id)
    logger.info(f"[websocket:endpoint] User {user.id} connected to WebSocket")

    # Marcar como online
    user.is_online = True
    db.commit()
    logger.info(f"[websocket:endpoint] User {user.id} marked as online")

    try:
        while True:
            # Recibir mensaje
            data = await websocket.receive_json()
            logger.info(f"[websocket:endpoint] User {user.id} sent message: type={data.get('type')}, chat_id={data.get('chat_id')}, group_id={data.get('group_id')}")

            message_type = data.get("type")  # "private", "group", "typing_start", "typing_stop"
            content = data.get("content", "").strip()
            chat_id = data.get("chat_id")
            group_id = data.get("group_id")
            image_url = data.get("image_url")  # URL de imagen adjunta (opcional)

            # Handle typing indicators (no content validation or spam check needed)
            if message_type in ["typing_start", "typing_stop"]:
                logger.info(f"[websocket:endpoint] User {user.id} typing indicator: {message_type}")

                # Private chat typing indicator
                if chat_id:
                    chat = db.query(Chat).filter(Chat.id == chat_id).first()
                    if chat and (chat.user1_id == user.id or chat.user2_id == user.id):
                        other_user_id = chat.user2_id if chat.user1_id == user.id else chat.user1_id
                        typing_data = {
                            "type": message_type,
                            "chat_id": chat_id,
                            "user": {
                                "id": user.id,
                                "nickname": user.nickname
                            }
                        }
                        logger.info(f"[websocket:endpoint] Sending typing indicator to user {other_user_id}")
                        await manager.send_personal_message(typing_data, other_user_id)

                # Group typing indicator
                elif group_id:
                    group = db.query(Group).filter(Group.id == group_id).first()
                    if group:
                        member = db.query(GroupMember).filter(
                            GroupMember.group_id == group_id,
                            GroupMember.user_id == user.id
                        ).first()
                        if member:
                            members = db.query(GroupMember).filter(
                                GroupMember.group_id == group_id,
                                GroupMember.user_id != user.id  # Don't send to self
                            ).all()
                            member_ids = [m.user_id for m in members]
                            typing_data = {
                                "type": message_type,
                                "group_id": group_id,
                                "user": {
                                    "id": user.id,
                                    "nickname": user.nickname
                                }
                            }
                            logger.info(f"[websocket:endpoint] Sending typing indicator to {len(member_ids)} group members")
                            await manager.send_group_message(typing_data, member_ids)

                continue  # Don't process as regular message

            # Handle active chat tracking
            if message_type == "active_chat":
                logger.info(f"[websocket:endpoint] User {user.id} set active chat: type={data.get('chat_type')}, id={data.get('chat_id')}")
                manager.set_active_chat(user.id, data.get('chat_type'), data.get('chat_id'))
                continue

            if message_type == "clear_active_chat":
                logger.info(f"[websocket:endpoint] User {user.id} cleared active chat")
                manager.clear_active_chat(user.id)
                continue

            # Validar que haya contenido o imagen
            if not content and not image_url:
                logger.warning(f"[websocket:endpoint] User {user.id} sent empty message (no content, no image), skipping")
                continue

            # Verificar spam (solo si hay contenido de texto)
            if content:
                logger.info(f"[websocket:endpoint] Checking spam for user {user.id}")
                is_spam = await check_spam(db, user.id, content)
                if is_spam:
                    logger.warning(f"[websocket:endpoint] User {user.id} detected as spam, banning")
                    await websocket.send_json({
                        "error": "Tu cuenta ha sido baneada por spam"
                    })
                    await websocket.close(code=1008)
                    break

            # Calcular expiración (1 hora)
            expires_at = datetime.utcnow() + timedelta(hours=1)

            # Mensaje privado
            if message_type == "private" and chat_id:
                logger.info(f"[websocket:endpoint] Processing private message for chat {chat_id}")
                chat = db.query(Chat).filter(Chat.id == chat_id).first()

                if not chat:
                    logger.warning(f"[websocket:endpoint] Chat {chat_id} not found")
                    await websocket.send_json({"error": "Chat no encontrado"})
                    continue

                # Verificar que el usuario sea parte del chat
                if chat.user1_id != user.id and chat.user2_id != user.id:
                    logger.warning(f"[websocket:endpoint] User {user.id} does not have access to chat {chat_id}")
                    await websocket.send_json({"error": "No tienes acceso a este chat"})
                    continue

                # Verificar que no estén bloqueados
                other_user_id = chat.user2_id if chat.user1_id == user.id else chat.user1_id
                logger.info(f"[websocket:endpoint] Checking for blocks between {user.id} and {other_user_id}")
                block = db.query(Block).filter(
                    ((Block.blocker_id == user.id) & (Block.blocked_id == other_user_id)) |
                    ((Block.blocker_id == other_user_id) & (Block.blocked_id == user.id))
                ).first()

                if block:
                    logger.warning(f"[websocket:endpoint] Block exists between {user.id} and {other_user_id}")
                    await websocket.send_json({"error": "No puedes enviar mensajes a este usuario"})
                    continue

                # Crear mensaje
                logger.info(f"[websocket:endpoint] Creating private message from {user.id} in chat {chat_id}, has_image={bool(image_url)}")
                message = Message(
                    content=content if content else "",  # Vacío si solo hay imagen
                    sender_id=user.id,
                    chat_id=chat_id,
                    image_url=image_url,
                    expires_at=expires_at
                )
                db.add(message)

                # Actualizar last_message_at del chat
                chat.last_message_at = datetime.utcnow()
                db.commit()
                db.refresh(message)
                logger.info(f"[websocket:endpoint] Private message created (ID: {message.id})")

                # Construir datos del mensaje
                message_data = {
                    "id": message.id,
                    "type": "private",
                    "content": message.content,
                    "image_url": message.image_url,
                    "sender": {
                        "id": user.id,
                        "nickname": user.nickname,
                        "profile_picture": user.profile_picture
                    },
                    "chat_id": chat_id,
                    "created_at": message.created_at.isoformat(),
                    "expires_at": message.expires_at.isoformat()
                }

                # Incrementar contador de no leídos si el receptor NO está viendo este chat
                if not manager.is_user_viewing_chat(other_user_id, 'private', chat_id):
                    logger.info(f"[websocket:endpoint] User {other_user_id} is not viewing chat {chat_id}, incrementing unread counter")
                    unread = db.query(UnreadMessage).filter(
                        UnreadMessage.user_id == other_user_id,
                        UnreadMessage.chat_id == chat_id
                    ).first()

                    if unread:
                        unread.unread_count += 1
                        logger.info(f"[websocket:endpoint] Incremented unread count to {unread.unread_count} for user {other_user_id} in chat {chat_id}")
                    else:
                        unread = UnreadMessage(
                            user_id=other_user_id,
                            chat_id=chat_id,
                            unread_count=1
                        )
                        db.add(unread)
                        logger.info(f"[websocket:endpoint] Created new unread record for user {other_user_id} in chat {chat_id}")

                    db.commit()
                else:
                    logger.info(f"[websocket:endpoint] User {other_user_id} IS viewing chat {chat_id}, NOT incrementing counter")

                # Enviar al receptor
                logger.info(f"[websocket:endpoint] Sending private message to user {other_user_id}")
                await manager.send_personal_message(message_data, other_user_id)

                # Enviar también al remitente para que vea su propio mensaje
                logger.info(f"[websocket:endpoint] Sending private message to sender {user.id}")
                await manager.send_personal_message(message_data, user.id)

            # Mensaje de grupo
            elif message_type == "group" and group_id:
                logger.info(f"[websocket:endpoint] Processing group message for group {group_id}")
                group = db.query(Group).filter(Group.id == group_id).first()

                if not group:
                    logger.warning(f"[websocket:endpoint] Group {group_id} not found")
                    await websocket.send_json({"error": "Grupo no encontrado"})
                    continue

                # Verificar que el usuario sea miembro del grupo
                logger.info(f"[websocket:endpoint] Checking if user {user.id} is member of group {group_id}")
                member = db.query(GroupMember).filter(
                    GroupMember.group_id == group_id,
                    GroupMember.user_id == user.id
                ).first()

                if not member:
                    logger.warning(f"[websocket:endpoint] User {user.id} is not a member of group {group_id}")
                    await websocket.send_json({"error": "No eres miembro de este grupo"})
                    continue

                # Crear mensaje
                logger.info(f"[websocket:endpoint] Creating group message from {user.id} in group {group_id}, has_image={bool(image_url)}")
                message = Message(
                    content=content if content else "",  # Vacío si solo hay imagen
                    sender_id=user.id,
                    group_id=group_id,
                    image_url=image_url,
                    expires_at=expires_at
                )
                db.add(message)

                # Actualizar last_activity_at del grupo
                group.last_activity_at = datetime.utcnow()
                db.commit()
                db.refresh(message)
                logger.info(f"[websocket:endpoint] Group message created (ID: {message.id})")

                # Enviar a todos los miembros del grupo
                logger.info(f"[websocket:endpoint] Getting all members of group {group_id}")
                members = db.query(GroupMember).filter(
                    GroupMember.group_id == group_id
                ).all()

                member_ids = [m.user_id for m in members]
                logger.info(f"[websocket:endpoint] Found {len(member_ids)} members in group {group_id}: {member_ids}")

                message_data = {
                    "id": message.id,
                    "type": "group",
                    "content": message.content,
                    "image_url": message.image_url,
                    "sender": {
                        "id": user.id,
                        "nickname": user.nickname,
                        "profile_picture": user.profile_picture
                    },
                    "group_id": group_id,
                    "created_at": message.created_at.isoformat(),
                    "expires_at": message.expires_at.isoformat()
                }

                # Incrementar contador de no leídos para miembros que NO están viendo este grupo
                for member_id in member_ids:
                    # No incrementar para el remitente
                    if member_id == user.id:
                        continue

                    if not manager.is_user_viewing_chat(member_id, 'group', group_id):
                        logger.info(f"[websocket:endpoint] User {member_id} is not viewing group {group_id}, incrementing unread counter")
                        unread = db.query(UnreadMessage).filter(
                            UnreadMessage.user_id == member_id,
                            UnreadMessage.group_id == group_id
                        ).first()

                        if unread:
                            unread.unread_count += 1
                            logger.info(f"[websocket:endpoint] Incremented unread count to {unread.unread_count} for user {member_id} in group {group_id}")
                        else:
                            unread = UnreadMessage(
                                user_id=member_id,
                                group_id=group_id,
                                unread_count=1
                            )
                            db.add(unread)
                            logger.info(f"[websocket:endpoint] Created new unread record for user {member_id} in group {group_id}")
                    else:
                        logger.info(f"[websocket:endpoint] User {member_id} IS viewing group {group_id}, NOT incrementing counter")

                db.commit()

                logger.info(f"[websocket:endpoint] Sending group message to {len(member_ids)} members")
                await manager.send_group_message(message_data, member_ids)

    except WebSocketDisconnect:
        logger.info(f"[websocket:endpoint] User {user.id} disconnected from WebSocket")
        pass
    finally:
        # Desconectar usuario
        logger.info(f"[websocket:endpoint] Cleaning up connection for user {user.id}")
        manager.disconnect(websocket, user.id)

        # Marcar como offline si no tiene más conexiones
        if not manager.is_user_online(user.id):
            logger.info(f"[websocket:endpoint] User {user.id} has no more connections, marking as offline")
            user.is_online = False
            db.commit()
        else:
            logger.info(f"[websocket:endpoint] User {user.id} still has active connections, remaining online")
