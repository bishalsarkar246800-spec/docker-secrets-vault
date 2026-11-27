import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Enum as SQLEnum,
    Text,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship
from app.database import Base


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    DEVELOPER = "developer"
    READONLY = "readonly"


class AuditAction(str, enum.Enum):
    CREATE = "CREATE"
    READ = "READ"
    UPDATE = "UPDATE"
    ROTATE = "ROTATE"
    ROLLBACK = "ROLLBACK"
    DELETE = "DELETE"
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILED = "LOGIN_FAILED"
    DOCKER_START = "DOCKER_START"
    DOCKER_STOP = "DOCKER_STOP"
    DOCKER_PAUSE = "DOCKER_PAUSE"
    DOCKER_UNPAUSE = "DOCKER_UNPAUSE"
    DOCKER_RESTART = "DOCKER_RESTART"
    DOCKER_CREATE = "DOCKER_CREATE"
    DOCKER_DELETE = "DOCKER_DELETE"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(SQLEnum(UserRole), nullable=False, default=UserRole.DEVELOPER)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    secrets = relationship("Secret", back_populates="owner", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user")


class Secret(Base):
    __tablename__ = "secrets"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    name = Column(String(200), unique=True, nullable=False, index=True)
    description = Column(String(500), nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    rotation_enabled = Column(Boolean, default=False, nullable=False)
    rotation_interval_days = Column(Integer, nullable=True)
    next_rotation_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    owner = relationship("User", back_populates="secrets")
    versions = relationship(
        "SecretVersion",
        back_populates="secret",
        cascade="all, delete-orphan",
        order_by="desc(SecretVersion.version_num)",
    )
    audit_logs = relationship("AuditLog", back_populates="secret")


class SecretVersion(Base):
    __tablename__ = "secret_versions"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    secret_id = Column(Integer, ForeignKey("secrets.id", ondelete="CASCADE"), nullable=False, index=True)
    version_num = Column(Integer, nullable=False)
    encrypted_value = Column(Text, nullable=False)  # Base64 ciphertext
    nonce = Column(String(64), nullable=False)        # Base64 12-byte nonce
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    secret = relationship("Secret", back_populates="versions")

    __table_args__ = (
        UniqueConstraint("secret_id", "version_num", name="uq_secret_version"),
        Index("idx_secret_active", "secret_id", "is_active"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    secret_id = Column(Integer, ForeignKey("secrets.id", ondelete="SET NULL"), nullable=True, index=True)
    secret_name = Column(String(200), nullable=True, index=True)
    action = Column(SQLEnum(AuditAction), nullable=False, index=True)
    ip_address = Column(String(45), nullable=False)  # Supports IPv4 and IPv6
    status = Column(String(20), nullable=False, default="SUCCESS")  # SUCCESS or FAILURE
    details = Column(String(1000), nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    user = relationship("User", back_populates="audit_logs")
    secret = relationship("Secret", back_populates="audit_logs")
