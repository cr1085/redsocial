from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.models import Message, Group, Chat, GroupMember, Friendship, FriendshipStatus
from app.core.config import settings
import os
from pathlib import Path


def cleanup_expired_messages():
    """Elimina mensajes que ya expiraron (1 hora después de enviarse) y sus imágenes asociadas"""
    db = SessionLocal()
    try:
        cutoff_time = datetime.utcnow()
        expired_messages = db.query(Message).filter(
            Message.expires_at <= cutoff_time
        ).all()

        count = len(expired_messages)
        images_deleted = 0

        for message in expired_messages:
            # Eliminar imagen asociada si existe
            if message.image_url:
                try:
                    image_path = Path(settings.UPLOAD_DIR) / message.image_url
                    if image_path.exists():
                        image_path.unlink()
                        images_deleted += 1
                        print(f"[CLEANUP] Imagen eliminada: {message.image_url}")
                except Exception as e:
                    print(f"[CLEANUP] Error eliminando imagen {message.image_url}: {e}")

            db.delete(message)

        db.commit()
        print(f"[CLEANUP] {count} mensajes expirados eliminados ({images_deleted} imágenes)")
    except Exception as e:
        print(f"[ERROR] Error limpiando mensajes: {e}")
        db.rollback()
    finally:
        db.close()


def cleanup_inactive_groups():
    """Elimina grupos sin actividad por más de 3 días"""
    db = SessionLocal()
    try:
        cutoff_time = datetime.utcnow() - timedelta(days=settings.INACTIVE_GROUP_DAYS)
        inactive_groups = db.query(Group).filter(
            Group.last_activity_at < cutoff_time
        ).all()

        count = len(inactive_groups)
        for group in inactive_groups:
            # Eliminar foto de perfil si existe
            if group.profile_picture:
                import os
                full_path = os.path.join(settings.UPLOAD_DIR, group.profile_picture.lstrip('/'))
                if os.path.exists(full_path):
                    try:
                        os.remove(full_path)
                    except:
                        pass

            db.delete(group)

        db.commit()
        print(f"[CLEANUP] {count} grupos inactivos eliminados")
    except Exception as e:
        print(f"[ERROR] Error limpiando grupos: {e}")
        db.rollback()
    finally:
        db.close()


def cleanup_inactive_chats():
    """
    Elimina chats entre NO-amigos que no han tenido actividad por más de 3 días.
    Los chats entre amigos se mantienen aunque estén vacíos.
    """
    db = SessionLocal()
    try:
        cutoff_time = datetime.utcnow() - timedelta(days=settings.INACTIVE_CHAT_DAYS)

        # Obtener todos los chats inactivos
        inactive_chats = db.query(Chat).filter(
            (Chat.last_message_at < cutoff_time) | (Chat.last_message_at == None)
        ).all()

        count = 0
        for chat in inactive_chats:
            # Verificar si son amigos
            friendship = db.query(Friendship).filter(
                ((Friendship.user_id == chat.user1_id) & (Friendship.friend_id == chat.user2_id)) |
                ((Friendship.user_id == chat.user2_id) & (Friendship.friend_id == chat.user1_id)),
                Friendship.status == FriendshipStatus.ACCEPTED
            ).first()

            # Solo eliminar si NO son amigos
            if not friendship:
                db.delete(chat)
                count += 1

        db.commit()
        print(f"[CLEANUP] {count} chats inactivos (no-amigos) eliminados")
    except Exception as e:
        print(f"[ERROR] Error limpiando chats: {e}")
        db.rollback()
    finally:
        db.close()


def cleanup_empty_friend_chats():
    """
    Elimina solo los MENSAJES de chats entre amigos que estén vacíos,
    pero mantiene el chat vacío.
    """
    db = SessionLocal()
    try:
        # Obtener todos los chats entre amigos
        chats_with_friends = db.query(Chat).all()

        count = 0
        for chat in chats_with_friends:
            # Verificar si son amigos
            friendship = db.query(Friendship).filter(
                ((Friendship.user_id == chat.user1_id) & (Friendship.friend_id == chat.user2_id)) |
                ((Friendship.user_id == chat.user2_id) & (Friendship.friend_id == chat.user1_id)),
                Friendship.status == FriendshipStatus.ACCEPTED
            ).first()

            # Si son amigos, eliminar solo los mensajes pero mantener el chat
            if friendship:
                messages = db.query(Message).filter(Message.chat_id == chat.id).all()
                if messages:
                    for message in messages:
                        # Solo eliminar mensajes que ya expiraron
                        if message.expires_at <= datetime.utcnow():
                            db.delete(message)
                            count += 1

        db.commit()
        print(f"[CLEANUP] {count} mensajes de chats de amigos eliminados (chats mantenidos)")
    except Exception as e:
        print(f"[ERROR] Error limpiando mensajes de chats de amigos: {e}")
        db.rollback()
    finally:
        db.close()


def run_all_cleanup_tasks():
    """Ejecuta todas las tareas de limpieza"""
    print(f"[CLEANUP] Iniciando tareas de limpieza - {datetime.utcnow()}")
    cleanup_expired_messages()
    cleanup_inactive_groups()
    cleanup_inactive_chats()
    cleanup_empty_friend_chats()
    print(f"[CLEANUP] Tareas de limpieza completadas - {datetime.utcnow()}")
