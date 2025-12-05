from fastapi import APIRouter
import subprocess

router = APIRouter(prefix="/version", tags=["version"])


@router.get("/")
async def get_version():
    """Retorna la versión actual desde git tags"""
    try:
        # Obtener el tag más reciente
        tag = subprocess.check_output(
            ['git', 'describe', '--tags', '--abbrev=0'],
            stderr=subprocess.STDOUT,
            cwd='/app'
        ).decode('utf-8').strip()

        # Obtener el commit hash corto
        commit = subprocess.check_output(
            ['git', 'rev-parse', '--short', 'HEAD'],
            stderr=subprocess.STDOUT,
            cwd='/app'
        ).decode('utf-8').strip()

        return {
            "version": tag,
            "commit": commit,
            "full": f"{tag}-{commit}"
        }
    except:
        return {
            "version": "0.1.0-dev",
            "commit": "unknown",
            "full": "0.1.0-dev"
        }
