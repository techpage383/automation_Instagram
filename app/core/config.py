"""
アプリケーション設定管理
"""

from typing import List, Optional
from pydantic import BaseSettings, validator
import os


class Settings(BaseSettings):
    """アプリケーション設定クラス"""
    
    # 基本設定
    PROJECT_NAME: str = "Instagram Graph API Manager"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # サーバー設定
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # セキュリティ設定
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # データベース設定
    DATABASE_URL: str
    
    # Redis設定
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Instagram Graph API設定
    INSTAGRAM_APP_ID: str
    INSTAGRAM_APP_SECRET: str
    INSTAGRAM_API_VERSION: str = "v18.0"
    INSTAGRAM_BASE_URL: str = "https://graph.facebook.com"
    
    # Google API設定
    GOOGLE_CREDENTIALS_FILE: Optional[str] = None
    GOOGLE_SHEETS_SCOPES: List[str] = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    
    # レートリミット設定
    RATE_LIMIT_CALLS_PER_HOUR: int = 200
    RATE_LIMIT_CALLS_PER_DAY: int = 4800
    RATE_LIMIT_RETRY_DELAY: int = 60  # 秒
    
    # キューワーカー設定
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"
    CELERY_TASK_SOFT_TIME_LIMIT: int = 300
    CELERY_TASK_TIME_LIMIT: int = 600
    
    # 監視設定
    PROMETHEUS_ENABLED: bool = True
    METRICS_PORT: int = 9090
    
    # ログ設定
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    
    # CORS設定
    ALLOWED_HOSTS: List[str] = ["*"]
    
    # データ収集設定
    DATA_COLLECTION_INTERVAL: int = 3600  # 1時間
    MAX_RETRY_ATTEMPTS: int = 3
    BATCH_SIZE: int = 100
    
    @validator("DATABASE_URL", pre=True)
    def assemble_db_url(cls, v: Optional[str], values: dict) -> str:
        """データベースURLの構築"""
        if isinstance(v, str):
            return v
        
        # 環境変数から構築
        user = os.getenv("POSTGRES_USER", "instagram_user")
        password = os.getenv("POSTGRES_PASSWORD", "instagram_password")
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        db = os.getenv("POSTGRES_DB", "instagram_api")
        
        return f"postgresql://{user}:{password}@{host}:{port}/{db}"
    
    @validator("SECRET_KEY", pre=True)
    def validate_secret_key(cls, v: Optional[str]) -> str:
        """シークレットキーの検証"""
        if not v:
            raise ValueError("SECRET_KEY must be set")
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return v
    
    @validator("INSTAGRAM_APP_ID", "INSTAGRAM_APP_SECRET", pre=True)
    def validate_instagram_credentials(cls, v: Optional[str], field: str) -> str:
        """Instagram認証情報の検証"""
        if not v:
            raise ValueError(f"{field} must be set")
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# 設定インスタンスの作成
settings = Settings() 