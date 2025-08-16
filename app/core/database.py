"""
データベース設定とセッション管理
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import structlog

from app.core.config import settings

logger = structlog.get_logger()

# データベースエンジンの作成
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=10,
    max_overflow=20,
    echo=settings.DEBUG,
    # テスト用の設定
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

# セッションファクトリーの作成
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ベースクラスの作成
Base = declarative_base()


def get_db():
    """データベースセッションの取得"""
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"データベースセッションエラー: {e}")
        db.rollback()
        raise
    finally:
        db.close()


async def init_db():
    """データベースの初期化"""
    try:
        # テーブルの作成
        Base.metadata.create_all(bind=engine)
        logger.info("データベーステーブルが正常に作成されました")
    except Exception as e:
        logger.error(f"データベース初期化エラー: {e}")
        raise


def check_db_connection():
    """データベース接続の確認"""
    try:
        with engine.connect() as connection:
            connection.execute("SELECT 1")
        return True
    except Exception as e:
        logger.error(f"データベース接続確認エラー: {e}")
        return False 