from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from sqlalchemy.sql.expression import func
from typing import List
from app.core.database import get_db
from app.core.security import get_password_hash
from app.models.models import User, BannedCredentials, Friendship, Block, Report, ReportType, Group, GroupMember
from app.schemas.user import UserResponse, UserUpdate, UserPublicResponse
from app.api.deps import get_current_user, get_current_admin
from app.utils.files import save_upload_file, delete_file
from app.core.config import settings

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """Obtiene el perfil del usuario actual"""
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Actualiza el perfil del usuario actual"""
    # Si se quiere cambiar el email
    if user_data.email and user_data.email != current_user.email:
        # Verificar que no esté baneado
        banned = db.query(BannedCredentials).filter(BannedCredentials.email == user_data.email).first()
        if banned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Este email está baneado"
            )

        # Verificar que no exista
        existing = db.query(User).filter(User.email == user_data.email).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El email ya está en uso"
            )
        current_user.email = user_data.email

    # Si se quiere cambiar el nickname
    if user_data.nickname and user_data.nickname != current_user.nickname:
        # Verificar que no esté baneado
        banned = db.query(BannedCredentials).filter(BannedCredentials.nickname == user_data.nickname).first()
        if banned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Este nickname está baneado"
            )

        # Verificar que no exista
        existing = db.query(User).filter(User.nickname == user_data.nickname).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El nickname ya está en uso"
            )
        current_user.nickname = user_data.nickname

    # Si se quiere cambiar la contraseña
    if user_data.password:
        current_user.hashed_password = get_password_hash(user_data.password)

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/me/profile-picture", response_model=UserResponse)
async def upload_profile_picture(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Sube una foto de perfil"""
    # Eliminar foto anterior si existe
    if current_user.profile_picture:
        await delete_file(current_user.profile_picture)

    # Guardar nueva foto
    file_path = await save_upload_file(file, "profile_pics")
    current_user.profile_picture = file_path
    db.commit()
    db.refresh(current_user)

    return current_user


@router.get("/online", response_model=List[UserPublicResponse])
async def get_online_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=20)
):
    """
    Obtiene la lista de usuarios online en orden aleatorio

    - No incluye al usuario actual ni al admin
    - Máximo 20 usuarios por página
    - Paginación con skip y limit
    - Orden aleatorio
    """
    users = db.query(User).filter(
        and_(
            User.id != current_user.id,
            User.role != "admin",
            User.is_online == True
        )
    ).order_by(func.random()).offset(skip).limit(limit).all()

    return users


@router.get("/all", response_model=List[UserPublicResponse])
async def get_all_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100)
):
    """
    Retorna todos los usuarios: primero online (aleatorio), luego offline (alfabético)

    - No incluye al usuario actual ni al admin
    - Online users en orden aleatorio
    - Offline users en orden alfabético
    - Paginación con skip y limit
    """
    # Usuarios online ordenados aleatoriamente
    online_users = db.query(User).filter(
        and_(
            User.id != current_user.id,
            User.role != "admin",
            User.is_online == True
        )
    ).order_by(func.random()).all()

    # Usuarios offline ordenados alfabéticamente
    offline_users = db.query(User).filter(
        and_(
            User.id != current_user.id,
            User.role != "admin",
            User.is_online == False
        )
    ).order_by(User.nickname.asc()).all()

    # Combinar y aplicar paginación
    all_users = online_users + offline_users
    paginated_users = all_users[skip:skip + limit]

    return paginated_users


@router.get("/search", response_model=List[UserPublicResponse])
async def search_users(
    query: str = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=20)
):
    """
    Busca usuarios por nickname o email

    - Si query está vacío o no se proporciona, devuelve usuarios online
    - Si query tiene valor, busca por nickname/email
    - No incluye al usuario actual ni al admin
    - Máximo 20 usuarios por página
    """
    # Si no hay query o está vacío, devolver usuarios online
    if not query or query.strip() == "":
        users = db.query(User).filter(
            and_(
                User.id != current_user.id,
                User.role != "admin",
                User.is_online == True
            )
        ).offset(skip).limit(limit).all()
    else:
        # Si hay query, buscar por nickname o email
        users = db.query(User).filter(
            and_(
                User.id != current_user.id,
                User.role != "admin",
                or_(
                    User.nickname.ilike(f"%{query}%"),
                    User.email.ilike(f"%{query}%")
                )
            )
        ).offset(skip).limit(limit).all()

    return users


@router.get("/{user_id}", response_model=UserPublicResponse)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Obtiene información pública de un usuario"""
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    # No mostrar al admin global
    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    return user


@router.post("/{user_id}/report")
async def report_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Reporta a un usuario"""
    # Verificar que el usuario exista
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    # No se puede reportar al admin global
    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes reportar a este usuario"
        )

    # Verificar que no haya reportado ya
    existing_report = db.query(Report).filter(
        Report.reporter_id == current_user.id,
        Report.reported_user_id == user_id,
        Report.report_type == ReportType.USER
    ).first()

    if existing_report:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya has reportado a este usuario"
        )

    # Crear reporte
    report = Report(
        reporter_id=current_user.id,
        reported_user_id=user_id,
        report_type=ReportType.USER
    )
    db.add(report)
    db.commit()

    # Verificar si llegó a 5 reportes
    total_reports = db.query(Report).filter(
        Report.reported_user_id == user_id,
        Report.report_type == ReportType.USER
    ).count()

    if total_reports >= settings.MAX_REPORTS_BEFORE_BAN:
        # Banear usuario
        banned = BannedCredentials(
            email=user.email,
            nickname=user.nickname,
            reason="reports"
        )
        db.add(banned)

        # Eliminar grupos que administra
        admin_groups = db.query(Group).join(GroupMember).filter(
            GroupMember.user_id == user.id,
            GroupMember.role == "admin"
        ).all()

        for group in admin_groups:
            db.delete(group)

        # Eliminar usuario
        db.delete(user)
        db.commit()

        return {"message": "Usuario reportado y baneado por alcanzar el límite de reportes"}

    return {"message": "Usuario reportado exitosamente"}


@router.delete("/{user_id}/report")
async def remove_report(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Elimina un reporte de usuario"""
    report = db.query(Report).filter(
        Report.reporter_id == current_user.id,
        Report.reported_user_id == user_id,
        Report.report_type == ReportType.USER
    ).first()

    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No has reportado a este usuario"
        )

    db.delete(report)
    db.commit()

    return {"message": "Reporte eliminado"}


# ============ ADMIN ENDPOINTS ============

@router.get("/", response_model=List[UserPublicResponse])
async def list_users(
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Lista todos los usuarios (solo admin)"""
    users = db.query(User).filter(User.role != "admin").all()
    return users


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Elimina un usuario (solo admin)"""
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )

    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes eliminar al admin global"
        )

    # Banear credenciales
    banned = BannedCredentials(
        email=user.email,
        nickname=user.nickname,
        reason="admin_ban"
    )
    db.add(banned)

    # Eliminar foto de perfil
    if user.profile_picture:
        await delete_file(user.profile_picture)

    # Eliminar grupos que administra
    admin_groups = db.query(Group).join(GroupMember).filter(
        GroupMember.user_id == user.id,
        GroupMember.role == "admin"
    ).all()

    for group in admin_groups:
        if group.profile_picture:
            await delete_file(group.profile_picture)
        db.delete(group)

    # Eliminar usuario (cascade eliminará todo lo demás)
    db.delete(user)
    db.commit()

    return {"message": "Usuario eliminado y baneado"}
