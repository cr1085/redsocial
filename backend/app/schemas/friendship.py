from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.schemas.user import UserPublicResponse


class FriendshipResponse(BaseModel):
    id: int
    user: UserPublicResponse
    friend: UserPublicResponse
    status: str
    created_at: datetime
    accepted_at: Optional[datetime]

    class Config:
        from_attributes = True


class FriendListResponse(BaseModel):
    id: int
    friend: UserPublicResponse
    accepted_at: datetime

    class Config:
        from_attributes = True


class BlockResponse(BaseModel):
    id: int
    blocked_user: UserPublicResponse
    created_at: datetime

    class Config:
        from_attributes = True
