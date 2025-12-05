from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Table, Enum as SQLEnum
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
import enum
from app.core.database import Base


class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"


class FriendshipStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"


class GroupRole(str, enum.Enum):
    ADMIN = "admin"
    MEMBER = "member"


class ReportType(str, enum.Enum):
    USER = "user"
    GROUP = "group"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    nickname = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    profile_picture = Column(String, nullable=True)
    role = Column(SQLEnum(UserRole), default=UserRole.USER, nullable=False)
    is_active = Column(Boolean, default=False)  # False hasta confirmar email
    is_online = Column(Boolean, default=False)
    email_verified = Column(Boolean, default=False)
    verification_token = Column(String, nullable=True)
    reset_token = Column(String, nullable=True)
    reset_token_expires = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    last_login = Column(DateTime, nullable=True)

    # Relaciones
    sent_friendships = relationship(
        "Friendship",
        foreign_keys="Friendship.user_id",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    received_friendships = relationship(
        "Friendship",
        foreign_keys="Friendship.friend_id",
        back_populates="friend",
        cascade="all, delete-orphan"
    )
    blocks_initiated = relationship(
        "Block",
        foreign_keys="Block.blocker_id",
        back_populates="blocker",
        cascade="all, delete-orphan"
    )
    blocks_received = relationship(
        "Block",
        foreign_keys="Block.blocked_id",
        back_populates="blocked",
        cascade="all, delete-orphan"
    )
    chats_as_user1 = relationship(
        "Chat",
        foreign_keys="Chat.user1_id",
        back_populates="user1",
        cascade="all, delete-orphan"
    )
    chats_as_user2 = relationship(
        "Chat",
        foreign_keys="Chat.user2_id",
        back_populates="user2",
        cascade="all, delete-orphan"
    )
    messages = relationship("Message", back_populates="sender", cascade="all, delete-orphan")
    group_memberships = relationship("GroupMember", back_populates="user", cascade="all, delete-orphan")
    group_join_requests = relationship("GroupJoinRequest", back_populates="user", cascade="all, delete-orphan")
    reports_made = relationship(
        "Report",
        foreign_keys="Report.reporter_id",
        back_populates="reporter",
        cascade="all, delete-orphan"
    )
    spam_logs = relationship("MessageSpamLog", back_populates="user", cascade="all, delete-orphan")
    unread_messages = relationship("UnreadMessage", back_populates="user", cascade="all, delete-orphan")


class BannedCredentials(Base):
    """Credenciales baneadas que no pueden volver a registrarse"""
    __tablename__ = "banned_credentials"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=True)
    nickname = Column(String, unique=True, index=True, nullable=True)
    banned_at = Column(DateTime, default=func.now())
    reason = Column(String, nullable=True)  # spam, reports, admin_ban


class Friendship(Base):
    __tablename__ = "friendships"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    friend_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(SQLEnum(FriendshipStatus), default=FriendshipStatus.PENDING, nullable=False)
    created_at = Column(DateTime, default=func.now())
    accepted_at = Column(DateTime, nullable=True)

    # Relaciones
    user = relationship("User", foreign_keys=[user_id], back_populates="sent_friendships")
    friend = relationship("User", foreign_keys=[friend_id], back_populates="received_friendships")


class Block(Base):
    __tablename__ = "blocks"

    id = Column(Integer, primary_key=True, index=True)
    blocker_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    blocked_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=func.now())

    # Relaciones
    blocker = relationship("User", foreign_keys=[blocker_id], back_populates="blocks_initiated")
    blocked = relationship("User", foreign_keys=[blocked_id], back_populates="blocks_received")


class Chat(Base):
    """Chats privados entre dos usuarios"""
    __tablename__ = "chats"

    id = Column(Integer, primary_key=True, index=True)
    user1_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user2_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=func.now())
    last_message_at = Column(DateTime, nullable=True)

    # Relaciones
    user1 = relationship("User", foreign_keys=[user1_id], back_populates="chats_as_user1")
    user2 = relationship("User", foreign_keys=[user2_id], back_populates="chats_as_user2")
    messages = relationship("Message", back_populates="chat", cascade="all, delete-orphan")
    unread_messages = relationship("UnreadMessage", back_populates="chat", cascade="all, delete-orphan")


class Group(Base):
    __tablename__ = "groups"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    profile_picture = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())
    last_activity_at = Column(DateTime, default=func.now())

    # Relaciones
    members = relationship("GroupMember", back_populates="group", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="group", cascade="all, delete-orphan")
    join_requests = relationship("GroupJoinRequest", back_populates="group", cascade="all, delete-orphan")
    unread_messages = relationship("UnreadMessage", back_populates="group", cascade="all, delete-orphan")


class GroupMember(Base):
    __tablename__ = "group_members"

    id = Column(Integer, primary_key=True, index=True)
    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(SQLEnum(GroupRole), default=GroupRole.MEMBER, nullable=False)
    joined_at = Column(DateTime, default=func.now())

    # Relaciones
    group = relationship("Group", back_populates="members")
    user = relationship("User", back_populates="group_memberships")


class GroupJoinRequest(Base):
    __tablename__ = "group_join_requests"

    id = Column(Integer, primary_key=True, index=True)
    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=func.now())

    # Relaciones
    group = relationship("Group", back_populates="join_requests")
    user = relationship("User", back_populates="group_join_requests")


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    sender_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    chat_id = Column(Integer, ForeignKey("chats.id", ondelete="CASCADE"), nullable=True)
    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=True)
    image_url = Column(String, nullable=True)  # URL de imagen adjunta (opcional)
    created_at = Column(DateTime, default=func.now())
    expires_at = Column(DateTime, nullable=False)  # Se borra 1 hora después

    # Relaciones
    sender = relationship("User", back_populates="messages")
    chat = relationship("Chat", back_populates="messages")
    group = relationship("Group", back_populates="messages")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    reporter_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reported_user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    reported_group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=True)
    report_type = Column(SQLEnum(ReportType), nullable=False)
    created_at = Column(DateTime, default=func.now())

    # Relaciones
    reporter = relationship("User", foreign_keys=[reporter_id], back_populates="reports_made")


class MessageSpamLog(Base):
    """Log para detectar spam (3 mensajes idénticos)"""
    __tablename__ = "message_spam_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message_hash = Column(String, nullable=False)  # Hash del contenido del mensaje
    count = Column(Integer, default=1)
    first_sent_at = Column(DateTime, default=func.now())
    last_sent_at = Column(DateTime, default=func.now())

    # Relaciones
    user = relationship("User", back_populates="spam_logs")


class UnreadMessage(Base):
    """Tracking de mensajes no leídos por usuario y conversación"""
    __tablename__ = "unread_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    chat_id = Column(Integer, ForeignKey("chats.id", ondelete="CASCADE"), nullable=True, index=True)
    group_id = Column(Integer, ForeignKey("groups.id", ondelete="CASCADE"), nullable=True, index=True)
    unread_count = Column(Integer, default=0, nullable=False)
    last_read_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    # Relaciones
    user = relationship("User", back_populates="unread_messages")
    chat = relationship("Chat", back_populates="unread_messages")
    group = relationship("Group", back_populates="unread_messages")
