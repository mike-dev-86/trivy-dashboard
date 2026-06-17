from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.api import auth, projects, scans, vulnerabilities
from app.api import admin
from app.db.session import AsyncSessionLocal, Base, engine
from app.models.models import User


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 若資料庫中不存在任何 admin，自動建立預設管理員帳號
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.role == "admin"))
        if not result.scalar_one_or_none():
            default_admin = User(
                username="admin",
                password_hash=hash_password(settings.ADMIN_DEFAULT_PASSWORD),
                role="admin",
                must_change_password=True,
            )
            session.add(default_admin)
            await session.commit()

    yield


app = FastAPI(title="Trivy Dashboard", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(scans.router)
app.include_router(vulnerabilities.router)
app.include_router(admin.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
