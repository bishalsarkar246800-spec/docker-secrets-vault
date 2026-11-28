from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models import AuditLog, AuditAction


def log_audit_event(
    db: Session,
    action: AuditAction,
    ip_address: str,
    status: str = "SUCCESS",
    user_id: Optional[int] = None,
    secret_id: Optional[int] = None,
    secret_name: Optional[str] = None,
    details: Optional[str] = None,
    commit: bool = True,
) -> AuditLog:
    """
    Records an immutable audit event in the database.
    Crucial: Details must never contain raw plaintext secrets.
    """
    audit_entry = AuditLog(
        user_id=user_id,
        secret_id=secret_id,
        secret_name=secret_name,
        action=action,
        ip_address=ip_address or "unknown",
        status=status,
        details=details,
        timestamp=datetime.now(timezone.utc),
    )
    db.add(audit_entry)
    if commit:
        db.commit()
        db.refresh(audit_entry)
    return audit_entry
