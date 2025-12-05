from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
import uuid
import logging
from pathlib import Path

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.models import User
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()


async def save_upload_file(file: UploadFile, subdirectory: str) -> str:
    """
    Guarda un archivo subido en el directorio correspondiente

    Args:
        file: Archivo subido
        subdirectory: Subdirectorio donde guardar (profile_pics, group_pics, message_images)

    Returns:
        str: Ruta relativa del archivo guardado
    """
    try:
        # Validar tipo de archivo
        if not file.content_type or not file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El archivo debe ser una imagen"
            )

        # Validar extensión (solo WebP permitido para optimización)
        if not file.filename.lower().endswith('.webp'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solo se permiten imágenes en formato WebP"
            )

        # Generar nombre único
        file_extension = '.webp'
        unique_filename = f"{uuid.uuid4()}{file_extension}"

        # Crear ruta completa
        upload_dir = Path(settings.UPLOAD_DIR) / subdirectory
        upload_dir.mkdir(parents=True, exist_ok=True)

        file_path = upload_dir / unique_filename

        # Guardar archivo
        contents = await file.read()

        # Validar tamaño (máximo 5MB)
        if len(contents) > settings.MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"El archivo es muy grande. Tamaño máximo: {settings.MAX_UPLOAD_SIZE / (1024*1024):.1f}MB"
            )

        with open(file_path, 'wb') as f:
            f.write(contents)

        # Retornar ruta relativa
        relative_path = f"{subdirectory}/{unique_filename}"
        logger.info(f"[uploads] File saved successfully: {relative_path}, size: {len(contents)} bytes")

        return relative_path

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[uploads] Error saving file: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al guardar el archivo"
        )


@router.post("/message-image")
async def upload_message_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Sube una imagen para un mensaje
    Las imágenes se eliminan automáticamente cuando expira el mensaje (1 hora)
    """
    logger.info(f"[uploads:message_image] User {current_user.id} uploading message image: {file.filename}")

    try:
        # Guardar imagen en message_images
        image_path = await save_upload_file(file, "message_images")

        logger.info(f"[uploads:message_image] Image uploaded successfully: {image_path}")

        return {
            "image_url": image_path,
            "message": "Imagen subida exitosamente"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[uploads:message_image] Error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al subir la imagen"
        )


@router.post("/profile-picture")
async def upload_profile_picture(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Sube o actualiza la imagen de perfil del usuario
    """
    logger.info(f"[uploads:profile_picture] User {current_user.id} uploading profile picture: {file.filename}")

    try:
        # Guardar imagen
        image_path = await save_upload_file(file, "profile_pics")

        # Actualizar usuario
        old_picture = current_user.profile_picture
        current_user.profile_picture = image_path
        db.commit()

        logger.info(f"[uploads:profile_picture] Profile picture updated: {image_path}")

        # TODO: Eliminar imagen anterior si existe
        if old_picture:
            try:
                old_file_path = Path(settings.UPLOAD_DIR) / old_picture
                if old_file_path.exists():
                    old_file_path.unlink()
                    logger.info(f"[uploads:profile_picture] Old picture deleted: {old_picture}")
            except Exception as e:
                logger.warning(f"[uploads:profile_picture] Failed to delete old picture: {str(e)}")

        return {
            "profile_picture": image_path,
            "message": "Foto de perfil actualizada exitosamente"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[uploads:profile_picture] Error: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al subir la foto de perfil"
        )


@router.post("/group-picture/{group_id}")
async def upload_group_picture(
    group_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Sube o actualiza la imagen de un grupo
    Solo el creador del grupo puede actualizarla
    """
    from app.models.models import Group, GroupMember, GroupRole

    logger.info(f"[uploads:group_picture] User {current_user.id} uploading group {group_id} picture: {file.filename}")

    try:
        # Verificar que el grupo existe
        group = db.query(Group).filter(Group.id == group_id).first()
        if not group:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Grupo no encontrado"
            )

        # Verificar que el usuario es admin del grupo
        membership = db.query(GroupMember).filter(
            GroupMember.group_id == group_id,
            GroupMember.user_id == current_user.id
        ).first()

        if not membership or membership.role != GroupRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo el administrador del grupo puede cambiar la imagen"
            )

        # Guardar imagen
        image_path = await save_upload_file(file, "group_pics")

        # Actualizar grupo
        old_picture = group.profile_picture
        group.profile_picture = image_path
        db.commit()

        logger.info(f"[uploads:group_picture] Group picture updated: {image_path}")

        # TODO: Eliminar imagen anterior si existe
        if old_picture:
            try:
                old_file_path = Path(settings.UPLOAD_DIR) / old_picture
                if old_file_path.exists():
                    old_file_path.unlink()
                    logger.info(f"[uploads:group_picture] Old picture deleted: {old_picture}")
            except Exception as e:
                logger.warning(f"[uploads:group_picture] Failed to delete old picture: {str(e)}")

        return {
            "profile_picture": image_path,
            "message": "Imagen del grupo actualizada exitosamente"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[uploads:group_picture] Error: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al subir la imagen del grupo"
        )
