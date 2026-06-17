"""
認證 API。

支援兩種登入方式：
1. GitLab OAuth2：GET /auth/gitlab → GitLab 授權 → GET /auth/callback
2. 本地帳號：POST /auth/login（管理員建立的帳號使用）
"""
import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.models import User
from app.schemas import ChangePasswordRequest, LocalLoginRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/gitlab")
async def gitlab_login():
    url = (
        f"{settings.GITLAB_URL}/oauth/authorize"
        f"?client_id={settings.GITLAB_CLIENT_ID}"
        f"&redirect_uri={settings.GITLAB_REDIRECT_URI}"
        f"&response_type=code"
        f"&scope=read_user"
    )
    return RedirectResponse(url)


@router.get("/callback")
async def gitlab_callback(code: str, db: AsyncSession = Depends(get_db)):
    async with httpx.AsyncClient() as client:
        token_resp = await client.post(
            f"{settings.GITLAB_URL}/oauth/token",
            json={
                "client_id": settings.GITLAB_CLIENT_ID,
                "client_secret": settings.GITLAB_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.GITLAB_REDIRECT_URI,
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to exchange code for token")

        gitlab_token = token_resp.json().get("access_token")

        user_resp = await client.get(
            f"{settings.GITLAB_URL}/api/v4/user",
            headers={"Authorization": f"Bearer {gitlab_token}"},
        )
        if user_resp.status_code != 200:
            raise HTTPException(status_code=400, detail="Failed to fetch GitLab user info")

        gitlab_user = user_resp.json()

    result = await db.execute(
        select(User).where(User.gitlab_user_id == gitlab_user["id"])
    )
    user = result.scalar_one_or_none()

    if user:
        user.username = gitlab_user["username"]
        user.email = gitlab_user.get("email")
    else:
        user = User(
            gitlab_user_id=gitlab_user["id"],
            username=gitlab_user["username"],
            email=gitlab_user.get("email"),
            role="member",
        )
        db.add(user)

    await db.commit()
    await db.refresh(user)

    # noinspection PyTypeChecker
    token = create_access_token(user.id, user.username, user.role, user.must_change_password)
    return RedirectResponse(f"{settings.FRONTEND_URL}/auth/callback?token={token}")


@router.post("/login", response_model=TokenResponse)
async def local_login(body: LocalLoginRequest, db: AsyncSession = Depends(get_db)):
    """本地帳號登入（管理員建立的帳號使用）"""
    result = await db.execute(select(User).where(User.username == body.username))
    user = result.scalar_one_or_none()

    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(user.id, user.username, user.role, user.must_change_password)
    return TokenResponse(access_token=token, must_change_password=user.must_change_password)


@router.post("/change-password", response_model=TokenResponse)
async def change_password(
    body: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """變更密碼，成功後回傳更新後的 JWT（must_change_password 已清除）"""
    if len(body.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    result = await db.execute(select(User).where(User.id == int(current_user["sub"])))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    await db.commit()

    token = create_access_token(user.id, user.username, user.role, False)
    return TokenResponse(access_token=token, must_change_password=False)


@router.get("/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    """回傳目前登入的使用者資訊（JWT payload）"""
    return current_user
