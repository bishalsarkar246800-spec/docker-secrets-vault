from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AuditLog, AuditAction, User, UserRole
from app.schemas import PaginatedAuditLogs
from app.auth import RoleChecker

router = APIRouter(prefix="/audit-logs", tags=["Audit Trail"])


@router.get("", response_model=PaginatedAuditLogs)
def get_audit_logs(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(50, ge=1, le=200, description="Items per page"),
    action: Optional[AuditAction] = Query(None, description="Filter by action"),
    user_id: Optional[int] = Query(None, description="Filter by user id"),
    secret_name: Optional[str] = Query(None, description="Filter by secret name"),
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """Paginated immutable audit trail with filtering (Admin only)."""
    query = db.query(AuditLog)

    if action:
        query = query.filter(AuditLog.action == action)
    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if secret_name:
        query = query.filter(AuditLog.secret_name.ilike(f"%{secret_name}%"))

    total = query.count()
    offset = (page - 1) * limit
    logs = (
        query.order_by(AuditLog.timestamp.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return PaginatedAuditLogs(
        total=total,
        page=page,
        limit=limit,
        logs=logs,
    )
