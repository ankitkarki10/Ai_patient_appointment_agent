from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import create_access_token, create_refresh_token, decode_token, get_password_hash, verify_password
from app.database.connection import get_db
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenRefreshRequest, TokenResponse, UserLoginRequest, UserRegisterRequest, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


async def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_db),
) -> User:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token required")

    token = authorization.removeprefix("Bearer ").strip()
    payload = decode_token(token)
    user = await UserRepository(session).get_by_id(payload["sub"])
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterRequest, session: AsyncSession = Depends(get_db)) -> UserResponse:
    repo = UserRepository(session)
    if await repo.get_by_email(str(payload.email)):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = await repo.create(payload, get_password_hash(payload.password), payload.role.lower())
    return UserResponse(
        id=user.id,
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        phone=user.phone,
        role=payload.role.lower(),
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLoginRequest, session: AsyncSession = Depends(get_db)) -> TokenResponse:
    repo = UserRepository(session)
    user = await repo.get_by_email(str(payload.email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return TokenResponse(
        access_token=create_access_token(str(user.id), role=user.role.name),
        refresh_token=create_refresh_token(str(user.id), role=user.role.name),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: TokenRefreshRequest) -> TokenResponse:
    decoded = decode_token(payload.refresh_token)
    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    return TokenResponse(
        access_token=create_access_token(decoded["sub"], role=decoded.get("role")),
        refresh_token=create_refresh_token(decoded["sub"], role=decoded.get("role")),
    )


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=user.id,
        first_name=user.first_name,
        last_name=user.last_name,
        email=user.email,
        phone=user.phone,
        role=user.role.name,
        is_active=user.is_active,
        created_at=user.created_at,
    )
