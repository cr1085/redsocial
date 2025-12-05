import os
import uuid
import aiofiles
from PIL import Image
from fastapi import UploadFile, HTTPException
from app.core.config import settings


async def save_upload_file(file: UploadFile, directory: str) -> str:
    """Guarda un archivo subido y retorna el nombre del archivo"""
    # Validar tipo de archivo
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in settings.ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Tipo de archivo no permitido. Solo se permiten: {', '.join(settings.ALLOWED_IMAGE_TYPES)}"
        )

    # Generar nombre único
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(settings.UPLOAD_DIR, directory, unique_filename)

    # Crear directorio si no existe
    os.makedirs(os.path.dirname(file_path), exist_ok=True)

    # Guardar archivo
    async with aiofiles.open(file_path, 'wb') as out_file:
        content = await file.read()

        # Validar tamaño
        if len(content) > settings.MAX_UPLOAD_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"El archivo es demasiado grande. Máximo permitido: {settings.MAX_UPLOAD_SIZE / (1024*1024)}MB"
            )

        # Validar que sea una imagen válida y redimensionar
        try:
            img = Image.open(file.file)
            img.thumbnail((500, 500))  # Redimensionar a máximo 500x500
            img.save(file_path, optimize=True, quality=85)
        except Exception as e:
            raise HTTPException(status_code=400, detail="Archivo de imagen inválido")

    return f"/{directory}/{unique_filename}"


async def delete_file(file_path: str):
    """Elimina un archivo del sistema"""
    if file_path and file_path != "/default.png":
        full_path = os.path.join(settings.UPLOAD_DIR, file_path.lstrip('/'))
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except Exception as e:
                print(f"Error eliminando archivo {full_path}: {e}")
