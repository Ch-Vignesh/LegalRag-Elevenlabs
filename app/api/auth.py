from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import create_access_token, get_password_hash, verify_password
from app.core.utils import normalize_phone_number
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    normalized_phone = None
    if payload.phone_number:
        normalized_phone = normalize_phone_number(payload.phone_number)
        if not normalized_phone:
            raise HTTPException(status_code=400, detail="Enter a valid phone number.")

    if normalized_phone:
        existing_user = db.scalar(
            select(User).where(
                or_(User.username == payload.username.strip(), User.phone_number == normalized_phone)
            )
        )
    else:
        existing_user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if existing_user:
        raise HTTPException(status_code=400, detail="Username or phone number already exists.")

    user = User(
        username=payload.username.strip(),
        password_hash=get_password_hash(payload.password),
        phone_number=normalized_phone,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    return TokenResponse(
        access_token=create_access_token(user.id),
        user=UserResponse.model_validate(user),
    )
