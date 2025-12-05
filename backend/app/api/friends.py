from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import logging
from app.core.database import get_db
from app.models.models import User, Friendship, Block, FriendshipStatus
from app.schemas.friendship import FriendListResponse, BlockResponse
from app.schemas.user import UserPublicResponse
from app.api.deps import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/friends", tags=["friends"])


@router.post("/{user_id}")
async def send_friend_request(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Envía una solicitud de amistad"""
    logger.info(f"[friends:send_friend_request] User {current_user.id} sending friend request to user {user_id}")

    # No te puedes agregar a ti mismo
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes agregarte a ti mismo"
        )

    # Verificar que el usuario exista
    logger.info(f"[friends:send_friend_request] Checking if user {user_id} exists")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        logger.warning(f"[friends:send_friend_request] User {user_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    # Verificar que no estén bloqueados
    logger.info(f"[friends:send_friend_request] Checking for blocks between users {current_user.id} and {user_id}")
    block = db.query(Block).filter(
        ((Block.blocker_id == current_user.id) & (Block.blocked_id == user_id)) |
        ((Block.blocker_id == user_id) & (Block.blocked_id == current_user.id))
    ).first()

    if block:
        logger.warning(f"[friends:send_friend_request] Block exists between users {current_user.id} and {user_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes enviar solicitud de amistad a este usuario"
        )

    # Verificar que no exista ya una solicitud
    logger.info(f"[friends:send_friend_request] Checking for existing friendship between {current_user.id} and {user_id}")
    existing = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) & (Friendship.friend_id == user_id)) |
        ((Friendship.user_id == user_id) & (Friendship.friend_id == current_user.id))
    ).first()

    if existing:
        if existing.status == FriendshipStatus.ACCEPTED:
            logger.warning(f"[friends:send_friend_request] Users {current_user.id} and {user_id} are already friends")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya son amigos"
            )
        else:
            logger.warning(f"[friends:send_friend_request] Pending request already exists between {current_user.id} and {user_id}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe una solicitud de amistad pendiente"
            )

    # Crear solicitud
    logger.info(f"[friends:send_friend_request] Creating friend request from {current_user.id} to {user_id}")
    friendship = Friendship(
        user_id=current_user.id,
        friend_id=user_id,
        status=FriendshipStatus.PENDING
    )
    db.add(friendship)
    db.commit()
    logger.info(f"[friends:send_friend_request] Friend request created successfully")

    return {"message": "Solicitud de amistad enviada"}


@router.post("/{user_id}/accept")
async def accept_friend_request(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Acepta una solicitud de amistad"""
    logger.info(f"[friends:accept_friend_request] User {current_user.id} accepting friend request from user {user_id}")

    # Buscar solicitud pendiente
    logger.info(f"[friends:accept_friend_request] Looking for pending request from {user_id} to {current_user.id}")
    friendship = db.query(Friendship).filter(
        Friendship.user_id == user_id,
        Friendship.friend_id == current_user.id,
        Friendship.status == FriendshipStatus.PENDING
    ).first()

    if not friendship:
        logger.warning(f"[friends:accept_friend_request] No pending request found from {user_id} to {current_user.id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay solicitud de amistad pendiente de este usuario"
        )

    # Aceptar solicitud
    logger.info(f"[friends:accept_friend_request] Accepting friendship request (ID: {friendship.id})")
    friendship.status = FriendshipStatus.ACCEPTED
    from datetime import datetime
    friendship.accepted_at = datetime.utcnow()
    db.commit()
    logger.info(f"[friends:accept_friend_request] Friendship accepted successfully")

    # Crear chat automáticamente al aceptar amistad
    logger.info(f"[friends:accept_friend_request] Creating/getting private chat between {current_user.id} and {user_id}")
    from app.services.chat_service import get_or_create_private_chat
    chat = get_or_create_private_chat(db, current_user.id, user_id)
    logger.info(f"[friends:accept_friend_request] Chat created/retrieved (ID: {chat.id})")

    return {"message": "Solicitud de amistad aceptada"}


@router.post("/reject/{user_id}")
async def reject_friend_request(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Rechaza solicitud recibida o cancela solicitud enviada"""
    # Buscar solicitud pendiente (puede ser enviada o recibida)
    friendship = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) & (Friendship.friend_id == user_id)) |
        ((Friendship.user_id == user_id) & (Friendship.friend_id == current_user.id)),
        Friendship.status == FriendshipStatus.PENDING
    ).first()

    if not friendship:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay solicitud de amistad pendiente con este usuario"
        )

    db.delete(friendship)
    db.commit()

    return {"message": "Solicitud de amistad rechazada"}


@router.delete("/{user_id}")
async def remove_friend(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Elimina un amigo"""
    friendship = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) & (Friendship.friend_id == user_id)) |
        ((Friendship.user_id == user_id) & (Friendship.friend_id == current_user.id))
    ).first()

    if not friendship:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay amistad con este usuario"
        )

    db.delete(friendship)
    db.commit()

    return {"message": "Amistad eliminada"}


@router.get("/", response_model=List[UserPublicResponse])
async def list_friends(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista todos los amigos"""
    logger.info(f"[friends:list_friends] User {current_user.id} requesting friends list")

    # Buscar amistades aceptadas
    logger.info(f"[friends:list_friends] Querying friendships for user {current_user.id}")
    friendships = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) | (Friendship.friend_id == current_user.id)),
        Friendship.status == FriendshipStatus.ACCEPTED
    ).all()
    logger.info(f"[friends:list_friends] Found {len(friendships)} accepted friendships for user {current_user.id}")

    friends = []
    for friendship in friendships:
        if friendship.user_id == current_user.id:
            friends.append(friendship.friend)
            logger.info(f"[friends:list_friends] Added friend {friendship.friend_id} (friendship ID: {friendship.id})")
        else:
            friends.append(friendship.user)
            logger.info(f"[friends:list_friends] Added friend {friendship.user_id} (friendship ID: {friendship.id})")

    logger.info(f"[friends:list_friends] Returning {len(friends)} friends for user {current_user.id}")
    return friends


@router.get("/requests", response_model=List[UserPublicResponse])
async def list_friend_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista solicitudes de amistad pendientes recibidas"""
    logger.info(f"[friends:list_friend_requests] User {current_user.id} requesting received friend requests")

    friendships = db.query(Friendship).filter(
        Friendship.friend_id == current_user.id,
        Friendship.status == FriendshipStatus.PENDING
    ).all()

    logger.info(f"[friends:list_friend_requests] Found {len(friendships)} pending requests for user {current_user.id}")
    return [f.user for f in friendships]


@router.get("/sent-requests", response_model=List[UserPublicResponse])
async def get_sent_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna usuarios a quienes el usuario actual envió solicitudes pendientes"""
    logger.info(f"[friends:get_sent_requests] User {current_user.id} requesting sent friend requests")

    friendships = db.query(Friendship).filter(
        Friendship.user_id == current_user.id,
        Friendship.status == FriendshipStatus.PENDING
    ).all()

    logger.info(f"[friends:get_sent_requests] Found {len(friendships)} sent pending requests from user {current_user.id}")
    return [f.friend for f in friendships]


# ============ BLOQUEOS ============

@router.post("/block/{user_id}")
async def block_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Bloquea a un usuario (bidireccional)"""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes bloquearte a ti mismo"
        )

    # Verificar que el usuario exista
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    # Verificar que no esté ya bloqueado
    existing = db.query(Block).filter(
        ((Block.blocker_id == current_user.id) & (Block.blocked_id == user_id)) |
        ((Block.blocker_id == user_id) & (Block.blocked_id == current_user.id))
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un bloqueo con este usuario"
        )

    # Eliminar amistad si existe
    friendship = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) & (Friendship.friend_id == user_id)) |
        ((Friendship.user_id == user_id) & (Friendship.friend_id == current_user.id))
    ).first()

    if friendship:
        db.delete(friendship)

    # Crear bloqueo
    block = Block(
        blocker_id=current_user.id,
        blocked_id=user_id
    )
    db.add(block)
    db.commit()

    return {"message": "Usuario bloqueado"}


@router.delete("/block/{user_id}")
async def unblock_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Desbloquea a un usuario"""
    block = db.query(Block).filter(
        ((Block.blocker_id == current_user.id) & (Block.blocked_id == user_id)) |
        ((Block.blocker_id == user_id) & (Block.blocked_id == current_user.id))
    ).first()

    if not block:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay bloqueo con este usuario"
        )

    db.delete(block)
    db.commit()

    return {"message": "Usuario desbloqueado"}


@router.get("/blocked", response_model=List[UserPublicResponse])
async def list_blocked_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista usuarios bloqueados"""
    blocks = db.query(Block).filter(Block.blocker_id == current_user.id).all()
    return [b.blocked for b in blocks]
