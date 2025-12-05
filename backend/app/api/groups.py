from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import datetime
from app.core.database import get_db
from app.models.models import (
    User, Group, GroupMember, GroupJoinRequest, GroupRole,
    Friendship, FriendshipStatus, Report, ReportType, BannedCredentials
)
from app.schemas.group import (
    GroupCreate, GroupUpdate, GroupResponse, GroupListResponse,
    GroupJoinRequestResponse, GroupAdminListResponse
)
from app.schemas.user import UserPublicResponse
from app.api.deps import get_current_user, get_current_admin
from app.utils.files import save_upload_file, delete_file
from app.core.config import settings

router = APIRouter(prefix="/groups", tags=["groups"])


@router.post("/", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
async def create_group(
    group_data: GroupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Crea un nuevo grupo"""
    # Verificar límite de grupos por usuario
    user_groups_count = db.query(GroupMember).filter(
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).count()

    if user_groups_count >= settings.MAX_GROUPS_PER_USER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No puedes crear más de {settings.MAX_GROUPS_PER_USER} grupos"
        )

    # Crear grupo
    group = Group(
        name=group_data.name,
        description=group_data.description
    )
    db.add(group)
    db.flush()

    # Agregar al creador como admin
    member = GroupMember(
        group_id=group.id,
        user_id=current_user.id,
        role=GroupRole.ADMIN
    )
    db.add(member)
    db.commit()
    db.refresh(group)

    return group


@router.get("/", response_model=List[GroupListResponse])
async def list_groups(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista todos los grupos disponibles"""
    groups = db.query(Group).all()

    result = []
    for group in groups:
        member_count = db.query(GroupMember).filter(GroupMember.group_id == group.id).count()
        result.append({
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "profile_picture": group.profile_picture,
            "member_count": member_count,
            "last_activity_at": group.last_activity_at
        })

    return result


@router.get("/my-groups", response_model=List[GroupResponse])
async def list_my_groups(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista los grupos del usuario actual"""
    memberships = db.query(GroupMember).filter(
        GroupMember.user_id == current_user.id
    ).all()

    return [m.group for m in memberships]


@router.get("/my-admin-groups", response_model=List[GroupAdminListResponse])
async def get_my_admin_groups(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna grupos donde current_user es ADMIN"""
    memberships = db.query(GroupMember).filter(
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).all()

    result = []
    for membership in memberships:
        group = membership.group
        member_count = db.query(GroupMember).filter(GroupMember.group_id == group.id).count()
        pending_requests = db.query(GroupJoinRequest).filter(GroupJoinRequest.group_id == group.id).count()

        result.append({
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "profile_picture": group.profile_picture,
            "member_count": member_count,
            "pending_requests": pending_requests
        })

    return result


@router.get("/my-memberships", response_model=List[GroupListResponse])
async def get_my_memberships(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna grupos donde current_user es MEMBER (no admin)"""
    memberships = db.query(GroupMember).filter(
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.MEMBER
    ).all()

    result = []
    for membership in memberships:
        group = membership.group
        member_count = db.query(GroupMember).filter(GroupMember.group_id == group.id).count()

        result.append({
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "profile_picture": group.profile_picture,
            "member_count": member_count,
            "last_activity_at": group.last_activity_at
        })

    return result


@router.get("/my-requests", response_model=List[GroupListResponse])
async def get_my_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna grupos donde current_user tiene solicitud pendiente"""
    requests = db.query(GroupJoinRequest).filter(
        GroupJoinRequest.user_id == current_user.id
    ).all()

    result = []
    for request in requests:
        group = request.group
        member_count = db.query(GroupMember).filter(GroupMember.group_id == group.id).count()

        result.append({
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "profile_picture": group.profile_picture,
            "member_count": member_count,
            "last_activity_at": group.last_activity_at
        })

    return result


@router.get("/{group_id}", response_model=GroupResponse)
async def get_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Obtiene información de un grupo"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    return group


@router.put("/{group_id}", response_model=GroupResponse)
async def update_group(
    group_id: int,
    group_data: GroupUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Actualiza un grupo (solo admin del grupo)"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que sea admin del grupo
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    # Actualizar
    if group_data.name:
        group.name = group_data.name
    if group_data.description is not None:
        group.description = group_data.description

    db.commit()
    db.refresh(group)

    return group


@router.post("/{group_id}/profile-picture", response_model=GroupResponse)
async def upload_group_picture(
    group_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Sube una foto de perfil del grupo (solo admin)"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que sea admin del grupo
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    # Eliminar foto anterior si existe
    if group.profile_picture:
        await delete_file(group.profile_picture)

    # Guardar nueva foto
    file_path = await save_upload_file(file, "group_pics")
    group.profile_picture = file_path
    db.commit()
    db.refresh(group)

    return group


@router.delete("/{group_id}")
async def delete_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Elimina un grupo (solo admin del grupo)"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que sea admin del grupo
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    # Eliminar foto si existe
    if group.profile_picture:
        await delete_file(group.profile_picture)

    db.delete(group)
    db.commit()

    return {"message": "Grupo eliminado"}


# ============ MIEMBROS ============

@router.post("/{group_id}/join-request")
async def request_join_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Solicita unirse a un grupo"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que no sea ya miembro
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id
    ).first()

    if member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya eres miembro de este grupo"
        )

    # Verificar que no tenga solicitud pendiente
    existing_request = db.query(GroupJoinRequest).filter(
        GroupJoinRequest.group_id == group_id,
        GroupJoinRequest.user_id == current_user.id
    ).first()

    if existing_request:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya tienes una solicitud pendiente"
        )

    # Crear solicitud
    request = GroupJoinRequest(
        group_id=group_id,
        user_id=current_user.id
    )
    db.add(request)
    db.commit()

    return {"message": "Solicitud enviada"}


@router.get("/{group_id}/join-requests", response_model=List[GroupJoinRequestResponse])
async def list_join_requests(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lista solicitudes de unirse al grupo (solo admin)"""
    # Verificar que sea admin del grupo
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    requests = db.query(GroupJoinRequest).filter(
        GroupJoinRequest.group_id == group_id
    ).all()

    return requests


@router.post("/{group_id}/accept-join/{user_id}")
async def accept_join_request(
    group_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Acepta solicitud de unirse al grupo (solo admin)"""
    # Verificar que sea admin del grupo
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    # Verificar límite de 50 miembros
    member_count = db.query(GroupMember).filter(GroupMember.group_id == group_id).count()
    if member_count >= 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Group has reached maximum capacity (50 members)"
        )

    # Buscar solicitud
    request = db.query(GroupJoinRequest).filter(
        GroupJoinRequest.group_id == group_id,
        GroupJoinRequest.user_id == user_id
    ).first()

    if not request:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Solicitud no encontrada"
        )

    # Agregar como miembro
    new_member = GroupMember(
        group_id=group_id,
        user_id=user_id,
        role=GroupRole.MEMBER
    )
    db.add(new_member)
    db.delete(request)
    db.commit()

    return {"message": "Usuario agregado al grupo"}


@router.post("/{group_id}/add-member/{user_id}")
async def add_member(
    group_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Agrega un amigo al grupo (solo admin)"""
    # Verificar que sea admin del grupo
    admin_member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not admin_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    # Verificar límite de 50 miembros
    member_count = db.query(GroupMember).filter(GroupMember.group_id == group_id).count()
    if member_count >= 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Group has reached maximum capacity (50 members)"
        )

    # Verificar que sea amigo
    friendship = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) & (Friendship.friend_id == user_id)) |
        ((Friendship.user_id == user_id) & (Friendship.friend_id == current_user.id)),
        Friendship.status == FriendshipStatus.ACCEPTED
    ).first()

    if not friendship:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo puedes agregar a tus amigos"
        )

    # Verificar que no sea ya miembro
    existing_member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == user_id
    ).first()

    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El usuario ya es miembro del grupo"
        )

    # Agregar miembro
    member = GroupMember(
        group_id=group_id,
        user_id=user_id,
        role=GroupRole.MEMBER
    )
    db.add(member)
    db.commit()

    return {"message": "Usuario agregado al grupo"}


@router.get("/{group_id}/members", response_model=List[UserPublicResponse])
async def get_group_members(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna miembros del grupo (solo para miembros/admins)"""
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

    # Obtener todos los miembros
    members = db.query(GroupMember).filter(
        GroupMember.group_id == group_id
    ).all()

    return [m.user for m in members]


@router.get("/{group_id}/available-friends", response_model=List[UserPublicResponse])
async def get_available_friends_for_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retorna amigos del admin que NO son miembros del grupo"""
    # Verificar que el grupo existe
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que es admin del grupo
    is_admin = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres administrador de este grupo"
        )

    # Obtener IDs de miembros actuales del grupo
    member_ids = [m.user_id for m in db.query(GroupMember).filter(
        GroupMember.group_id == group_id
    ).all()]

    # Obtener amigos aceptados
    friendships = db.query(Friendship).filter(
        ((Friendship.user_id == current_user.id) | (Friendship.friend_id == current_user.id)),
        Friendship.status == FriendshipStatus.ACCEPTED
    ).all()

    # Filtrar amigos que no son miembros del grupo
    available_friends = []
    for friendship in friendships:
        friend = friendship.friend if friendship.user_id == current_user.id else friendship.user
        if friend.id not in member_ids:
            available_friends.append(friend)

    return available_friends


@router.delete("/{group_id}/members/{user_id}")
async def remove_member(
    group_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Elimina un miembro del grupo (admin) o sale del grupo (miembro)"""
    # Verificar que el usuario sea miembro
    member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == user_id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no es miembro del grupo"
        )

    # Si es el propio usuario saliendo del grupo
    if user_id == current_user.id:
        db.delete(member)
        db.commit()
        return {"message": "Has salido del grupo"}

    # Si quiere eliminar a otro, debe ser admin
    admin_member = db.query(GroupMember).filter(
        GroupMember.group_id == group_id,
        GroupMember.user_id == current_user.id,
        GroupMember.role == GroupRole.ADMIN
    ).first()

    if not admin_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para eliminar miembros"
        )

    db.delete(member)
    db.commit()

    return {"message": "Miembro eliminado del grupo"}


# ============ REPORTES ============

@router.post("/{group_id}/report")
async def report_group(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Reporta un grupo"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Verificar que no haya reportado ya
    existing_report = db.query(Report).filter(
        Report.reporter_id == current_user.id,
        Report.reported_group_id == group_id,
        Report.report_type == ReportType.GROUP
    ).first()

    if existing_report:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya has reportado este grupo"
        )

    # Crear reporte
    report = Report(
        reporter_id=current_user.id,
        reported_group_id=group_id,
        report_type=ReportType.GROUP
    )
    db.add(report)
    db.commit()

    # Verificar si llegó a 5 reportes
    total_reports = db.query(Report).filter(
        Report.reported_group_id == group_id,
        Report.report_type == ReportType.GROUP
    ).count()

    if total_reports >= settings.MAX_REPORTS_BEFORE_BAN:
        # Eliminar grupo
        if group.profile_picture:
            await delete_file(group.profile_picture)

        db.delete(group)
        db.commit()

        return {"message": "Grupo reportado y eliminado por alcanzar el límite de reportes"}

    return {"message": "Grupo reportado"}


@router.delete("/{group_id}/report")
async def remove_group_report(
    group_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Elimina un reporte de grupo"""
    report = db.query(Report).filter(
        Report.reporter_id == current_user.id,
        Report.reported_group_id == group_id,
        Report.report_type == ReportType.GROUP
    ).first()

    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No has reportado este grupo"
        )

    db.delete(report)
    db.commit()

    return {"message": "Reporte eliminado"}


# ============ ADMIN GLOBAL ============

@router.get("/admin/all", response_model=List[GroupListResponse])
async def list_all_groups_admin(
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Lista todos los grupos (solo admin global)"""
    groups = db.query(Group).all()

    result = []
    for group in groups:
        member_count = db.query(GroupMember).filter(GroupMember.group_id == group.id).count()
        result.append({
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "profile_picture": group.profile_picture,
            "member_count": member_count,
            "last_activity_at": group.last_activity_at
        })

    return result


@router.delete("/admin/{group_id}")
async def delete_group_admin(
    group_id: int,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Elimina un grupo (solo admin global)"""
    group = db.query(Group).filter(Group.id == group_id).first()

    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grupo no encontrado"
        )

    # Eliminar foto si existe
    if group.profile_picture:
        await delete_file(group.profile_picture)

    db.delete(group)
    db.commit()

    return {"message": "Grupo eliminado"}
