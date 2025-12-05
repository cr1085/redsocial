from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.schemas.user import UserPublicResponse


class MessageCreate(BaseModel):
    content: str
    chat_id: Optional[int] = None
    group_id: Optional[int] = None


class MessageResponse(BaseModel):
    id: int
    content: str
    image_url: Optional[str] = None
    sender: UserPublicResponse
    chat_id: Optional[int]
    group_id: Optional[int]
    created_at: datetime
    expires_at: datetime

    class Config:
        from_attributes = True


class ChatResponse(BaseModel):
    id: int
    user1: UserPublicResponse
    user2: UserPublicResponse
    created_at: datetime
    last_message_at: Optional[datetime]
    messages: List[MessageResponse] = []

    class Config:
        from_attributes = True


class ChatListResponse(BaseModel):
    id: int
    other_user: UserPublicResponse
    last_message_at: Optional[datetime]
    unread_count: int = 0

    class Config:
        from_attributes = True


class UnifiedChatListResponse(BaseModel):
    """Respuesta unificada para chats privados y grupos"""
    id: int
    type: str  # "private" o "group"
    name: str
    avatar: Optional[str]
    is_online: Optional[bool]  # Solo para chats privados
    last_message_at: Optional[datetime]
    unread_count: int = 0
    member_count: Optional[int] = None  # Solo para grupos

    class Config:
        from_attributes = True
