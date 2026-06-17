from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str

    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str = "trivy_dashboard"

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60 * 8

    GITLAB_URL: str
    GITLAB_CLIENT_ID: str
    GITLAB_CLIENT_SECRET: str
    GITLAB_REDIRECT_URI: str = "http://localhost:8000/auth/callback"

    FRONTEND_URL: str = "http://localhost:5173"

    # 系統預設管理員密碼，首次啟動若無任何管理員時自動建立
    # 正式環境務必透過環境變數覆蓋，並在首次登入後立即修改
    ADMIN_DEFAULT_PASSWORD: str = "Admin@12345"

    class Config:
        env_file = ".env"


settings = Settings()
