import re
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict, field_validator
from app.models import UserRole, AuditAction


# ---------------- Auth Schemas ----------------
class UserLogin(BaseModel):
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=6)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9_\-\.]+$")
    password: str = Field(..., min_length=8, max_length=128)
    role: UserRole = UserRole.DEVELOPER

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """Enforces password complexity: upper, lower, digit, and symbol."""
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit.")
        if not re.search(r"[!@#$%^&*()_\-+=\[\]{}|;:,.<>?]", v):
            raise ValueError("Password must contain at least one special character.")
        return v


class UserResponse(BaseModel):
    id: int
    username: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


# ---------------- Secret Schemas ----------------
class SecretCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200, pattern=r"^[A-Za-z0-9_\-\.]+$")
    value: str = Field(..., min_length=1, description="Plaintext secret value to be encrypted")
    description: Optional[str] = Field(None, max_length=500)
    rotation_enabled: bool = False
    rotation_interval_days: Optional[int] = Field(None, ge=1, le=365)


class SecretUpdate(BaseModel):
    value: str = Field(..., min_length=1, description="New plaintext secret value")
    description: Optional[str] = Field(None, max_length=500)
    rotation_enabled: Optional[bool] = None
    rotation_interval_days: Optional[int] = Field(None, ge=1, le=365)


class SecretMetadataResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    owner_id: Optional[int]
    rotation_enabled: bool
    rotation_interval_days: Optional[int]
    next_rotation_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SecretDetailResponse(SecretMetadataResponse):
    value: str  # Decrypted active secret value
    version_num: int


class SecretVersionResponse(BaseModel):
    id: int
    secret_id: int
    version_num: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SecretRollbackRequest(BaseModel):
    version: int = Field(..., ge=1)


# ---------------- Audit Log Schemas ----------------
class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int]
    secret_id: Optional[int]
    secret_name: Optional[str]
    action: AuditAction
    ip_address: str
    status: str
    details: Optional[str]
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class PaginatedAuditLogs(BaseModel):
    total: int
    page: int
    limit: int
    logs: List[AuditLogResponse]


# ---------------- Health Schema ----------------
class HealthCheckResponse(BaseModel):
    status: str
    vault_database: str
    scheduler_running: bool
    timestamp: datetime
