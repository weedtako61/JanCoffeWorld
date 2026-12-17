from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session
from app.dependencies import current_user
from app.models import Consent, LoginAttempt, Order, RefreshToken, User
from app.schemas import (
    ClaimOrderRequest,
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
    TokenResponse,
)
from app.security import (
    create_access_token,
    hash_password,
    verify_guest_order_token,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)


router = APIRouter(prefix="/api/auth", tags=["Авторизация"])


def _user_payload(user: User) -> dict[str, object]:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "phone": user.phone,
        "role": user.role,
        "must_change_password": user.must_change_password,
    }


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.refresh_cookie_name,
        token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="lax",
        path="/api/auth",
    )


async def _issue_tokens(
    user: User, session: AsyncSession, response: Response
) -> TokenResponse:
    refresh = new_refresh_token()
    token_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh),
        expires_at=datetime.now(timezone.utc)
        + timedelta(days=settings.refresh_token_expire_days),
    )
    session.add(token_row)
    await session.flush()
    _set_refresh_cookie(response, refresh)
    return TokenResponse(
        access_token=create_access_token(user.id, user.role),
        user=_user_payload(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    payload: RegisterRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    email = str(payload.email).lower()
    existing = await session.scalar(select(User.id).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Пользователь с таким email уже существует")
    user = User(
        email=email,
        name=payload.name.strip(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role="customer",
    )
    session.add(user)
    await session.flush()
    tokens = await _issue_tokens(user, session, response)
    await session.commit()
    return tokens


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    email = str(payload.email).lower()
    ip = request.client.host if request.client else ""
    attempt = await session.scalar(
        select(LoginAttempt).where(LoginAttempt.email == email, LoginAttempt.ip == ip)
    )
    now = datetime.now(timezone.utc)
    if attempt and attempt.locked_until and (
        attempt.locked_until.replace(tzinfo=timezone.utc)
        if attempt.locked_until.tzinfo is None else attempt.locked_until
    ) > now:
        raise HTTPException(status_code=429, detail="Слишком много попыток входа. Попробуйте позже.")
    user = await session.scalar(select(User).where(User.email == email))
    valid = bool(user and user.is_active and verify_password(payload.password, user.password_hash))
    if not valid:
        if attempt is None:
            attempt = LoginAttempt(email=email, ip=ip, attempts=0)
            session.add(attempt)
        attempt.attempts += 1
        if attempt.attempts >= settings.max_login_attempts:
            attempt.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
            attempt.attempts = 0
        attempt.updated_at = now
        await session.commit()
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    if user is None:
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    if attempt:
        await session.delete(attempt)
    tokens = await _issue_tokens(user, session, response)
    await session.commit()
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Сессия истекла")
    digest = hash_refresh_token(raw_token)
    token_row = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == digest)
    )
    now = datetime.now(timezone.utc)
    if token_row is None:
        raise HTTPException(status_code=401, detail="Сессия недействительна")
    if token_row.revoked_at is not None:
        # Reuse of an old rotated token revokes every active session for the account.
        active = await session.scalars(
            select(RefreshToken).where(
                RefreshToken.user_id == token_row.user_id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        for row in active:
            row.revoked_at = now
        await session.commit()
        raise HTTPException(status_code=401, detail="Обнаружено повторное использование сессии")
    token_expires_at = (
        token_row.expires_at.replace(tzinfo=timezone.utc)
        if token_row.expires_at.tzinfo is None else token_row.expires_at
    )
    if token_expires_at <= now:
        token_row.revoked_at = now
        await session.commit()
        raise HTTPException(status_code=401, detail="Сессия истекла")
    user = await session.get(User, token_row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Учётная запись недоступна")
    token_row.revoked_at = now
    replacement = new_refresh_token()
    replacement_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(replacement),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    session.add(replacement_row)
    await session.flush()
    token_row.replaced_by = replacement_row.id
    _set_refresh_cookie(response, replacement)
    result = TokenResponse(
        access_token=create_access_token(user.id, user.role),
        user=_user_payload(user),
    )
    await session.commit()
    return result


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> Response:
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if raw_token:
        token_row = await session.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_refresh_token(raw_token)
            )
        )
        if token_row and token_row.revoked_at is None:
            token_row.revoked_at = datetime.now(timezone.utc)
            await session.commit()
    response.delete_cookie(
        settings.refresh_cookie_name,
        path="/api/auth",
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="lax",
    )
    return response


@router.get("/me")
async def me(user: User = Depends(current_user)) -> dict[str, object]:
    return _user_payload(user)



@router.post("/claim-order", response_model=TokenResponse, status_code=201)
async def claim_guest_order(
    payload: ClaimOrderRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    email = str(payload.email).lower()
    order = await session.scalar(
        select(Order).where(
            Order.order_number == payload.order_number,
            Order.email == email,
        )
    )
    if order is None or not verify_guest_order_token(
        payload.guest_token,
        order.id,
        order.email,
        order.guest_access_token_hash,
    ):
        raise HTTPException(status_code=404, detail="Заказ не найден")
    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail="Учётная запись с таким email уже существует. Войдите в неё.",
        )
    user = User(
        email=email,
        name=payload.name.strip(),
        password_hash=hash_password(payload.password),
        role="customer",
        is_active=True,
    )
    session.add(user)
    await session.flush()
    order.user_id = user.id
    order.guest_access_token_hash = None
    consents = await session.scalars(
        select(Consent).where(
            Consent.email == email,
            Consent.user_id.is_(None),
        )
    )
    for consent in consents:
        consent.user_id = user.id
    tokens = await _issue_tokens(user, session, response)
    await session.commit()
    return tokens


@router.post("/change-password", status_code=204)
async def change_password(
    payload: PasswordChangeRequest,
    user: User = Depends(current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Текущий пароль указан неверно")
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=400,
            detail="Новый пароль должен отличаться от текущего",
        )
    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    await session.commit()
    return Response(status_code=204)
