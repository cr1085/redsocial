from pydantic import BaseModel, EmailStr, validator
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    email: EmailStr
    nickname: str


class UserCreate(UserBase):
    password: str

    @validator('nickname')
    def nickname_valid(cls, v):
        if len(v) < 3 or len(v) > 50:
            raise ValueError('El nickname debe tener entre 3 y 50 caracteres')
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('El nickname solo puede contener letras, números, guiones y guiones bajos')
        return v

    @validator('password')
    def password_valid(cls, v):
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    nickname: Optional[str] = None
    password: Optional[str] = None

    @validator('nickname')
    def nickname_valid(cls, v):
        if v is None:
            return v
        if len(v) < 3 or len(v) > 50:
            raise ValueError('El nickname debe tener entre 3 y 50 caracteres')
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('El nickname solo puede contener letras, números, guiones y guiones bajos')
        return v

    @validator('password')
    def password_valid(cls, v):
        if v is None:
            return v
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v


class UserResponse(BaseModel):
    id: int
    email: str
    nickname: str
    profile_picture: Optional[str]
    is_online: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserPublicResponse(BaseModel):
    """Información pública del usuario (sin email)"""
    id: int
    nickname: str
    profile_picture: Optional[str]
    is_online: bool

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    user_id: Optional[int] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordReset(BaseModel):
    token: str
    new_password: str

    @validator('new_password')
    def password_valid(cls, v):
        if len(v) < 8:
            raise ValueError('La contraseña debe tener al menos 8 caracteres')
        return v
