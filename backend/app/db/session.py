from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

# 建立 async 資料庫引擎，echo=True 會在 console 印出實際執行的 SQL（開發用）
engine = create_async_engine(settings.DATABASE_URL, echo=True)

# 建立 Session 工廠，expire_on_commit=False 避免 commit 後物件變成 expired 狀態
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


# 所有 SQLAlchemy Model 的基底類別，統一繼承這個
class Base(DeclarativeBase):
    pass


# FastAPI 的 dependency，每個 request 會拿到一個獨立的 db session
# 用 yield 確保 request 結束後 session 自動關閉
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
