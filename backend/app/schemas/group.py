from pydantic import BaseModel, validator
from typing import Optional, List
from datetime import datetime
from app.schemas.user import UserPublicResponse
from app.schemas.chat import MessageResponse


class GroupCreate(BaseModel):
    name: str
    description: Optional[str] = None

    @validator('name')
    def name_valid(cls, v):
        if len(v) < 3 or len(v) > 100:
            raise ValueError('El nombre del grupo debe tener entre 3 y 100 caracteres')
        return v


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None

    @validator('name')
    def name_valid(cls, v):
        if v is None:
            return v
        if len(v) < 3 or len(v) > 100:
            raise ValueError('El nombre del grupo debe tener entre 3 y 100 caracteres')
        return v


class GroupMemberResponse(BaseModel):
    id: int
    user: UserPublicResponse
    role: str
    joined_at: datetime

    class Config:
        from_attributes = True


class GroupResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    profile_picture: Optional[str]
    created_at: datetime
    last_activity_at: datetime
    members: List[GroupMemberResponse] = []
    messages: List[MessageResponse] = []

    class Config:
        from_attributes = True


class GroupListResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    profile_picture: Optional[str]
    member_count: int
    last_activity_at: datetime

    class Config:
        from_attributes = True


class GroupJoinRequestResponse(BaseModel):
    id: int
    user: UserPublicResponse
    created_at: datetime

    class Config:
        from_attributes = True


class GroupAdminListResponse(BaseModel):
    """Respuesta para grupos donde el usuario es admin"""
    id: int
    name: str
    description: Optional[str]
    profile_picture: Optional[str]
    member_count: int
    pending_requests: int

    class Config:
        from_attributes = True
