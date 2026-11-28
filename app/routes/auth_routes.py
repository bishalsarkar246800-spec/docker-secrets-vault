from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, UserRole, AuditAction
from app.schemas import UserLogin, UserCreate, UserResponse, TokenResponse
from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_client_ip,
    RoleChecker,
)
from app.audit import log_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication & User Management"])


@router.post("/login", response_model=TokenResponse)
def login(login_req: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Authenticate user with username and password, return JWT token."""
    ip_addr = get_client_ip(request)
    user = db.query(User).filter(User.username == login_req.username).first()

    if not user or not verify_password(login_req.password, user.password_hash):
        log_audit_event(
            db=db,
            action=AuditAction.LOGIN_FAILED,
            ip_address=ip_addr,
            status="FAILURE",
            user_id=user.id if user else None,
            details=f"Failed login attempt for username '{login_req.username}'",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        log_audit_event(
            db=db,
            action=AuditAction.LOGIN_FAILED,
            ip_address=ip_addr,
            status="FAILURE",
            user_id=user.id,
            details="Login attempt on inactive account",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    # Issue JWT token
    token = create_access_token(
        data={"sub": user.username, "role": user.role.value, "uid": user.id}
    )

    log_audit_event(
        db=db,
        action=AuditAction.LOGIN_SUCCESS,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=user.id,
        details="User logged in successfully",
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=60,
        user=user,
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(RoleChecker([UserRole.ADMIN]))],
)
def register_user(
    user_req: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    """Admin-only endpoint to create a new user with a specific role."""
    existing_user = db.query(User).filter(User.username == user_req.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Username '{user_req.username}' is already registered.",
        )

    new_user = User(
        username=user_req.username,
        password_hash=hash_password(user_req.password),
        role=user_req.role,
        is_active=True,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    ip_addr = get_client_ip(request)
    log_audit_event(
        db=db,
        action=AuditAction.CREATE,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=new_user.id,
        details=f"Admin registered new user '{new_user.username}' with role '{new_user.role.value}'",
    )

    return new_user
