from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    # Environment
    APP_ENV: str = "development"

    # Database
    DATABASE_URL: str
    DB_HOST: Optional[str] = None
    DB_PORT: Optional[int] = None
    DB_NAME: Optional[str] = None
    DB_USER: Optional[str] = None
    DB_PASSWORD: Optional[str] = None

    # Redis
    REDIS_URL: str

    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 horas

    # Email
    SMTP_HOST: str
    SMTP_PORT: int
    SMTP_USER: str
    SMTP_PASS: str
    EMAIL_FROM: str = "cozar@frikilinux.com"
    EMAIL_FROM_NAME: str = "BadMen Chat"

    # Frontend
    FRONTEND_URL: str
    HOST_URL: Optional[str] = None  # Alias for FRONTEND_URL

    # Uploads
    UPLOAD_DIR: str = "/app/uploads"
    MAX_UPLOAD_SIZE: int = 5 * 1024 * 1024  # 5MB
    ALLOWED_IMAGE_TYPES: list = [".jpg", ".jpeg", ".png", ".gif"]

    # Chat settings
    MESSAGE_LIFETIME_HOURS: int = 1
    INACTIVE_GROUP_DAYS: int = 3
    INACTIVE_CHAT_DAYS: int = 3
    MAX_GROUPS_PER_USER: int = 3
    MAX_REPORTS_BEFORE_BAN: int = 5
    SPAM_MESSAGE_THRESHOLD: int = 3  # Mensajes idénticos para detectar spam

    # Admin por defecto (se crea automáticamente)
    ADMIN_EMAIL: str = "admin@badmen.local"
    ADMIN_NICKNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"

    class Config:
        # Try app.properties first, fallback to .env
        env_file = "app.properties" if os.path.exists("app.properties") else ".env"
        case_sensitive = True
        extra = "ignore"  # Ignore extra fields in properties file

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # If HOST_URL is set but FRONTEND_URL is not, use HOST_URL
        if self.HOST_URL and not self.FRONTEND_URL:
            self.FRONTEND_URL = self.HOST_URL


settings = Settings()
