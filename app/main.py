"""
FastAPI メインアプリケーション
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import time
import structlog

from app.core.config import settings
from app.core.database import engine
from app.api.v1.api import api_router
from app.core.middleware import RequestLoggingMiddleware
from app.core.monitoring import setup_monitoring

# ロガーの設定
logger = structlog.get_logger()

# FastAPIアプリケーションの作成
app = FastAPI(
    title="Instagram Graph API Manager",
    description="Instagram Graph APIを活用した複数アカウント管理システム",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# ミドルウェアの設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS
)

app.add_middleware(RequestLoggingMiddleware)

# モニタリングの設定
setup_monitoring(app)

# APIルーターの登録
app.include_router(api_router, prefix="/api/v1")

@app.on_event("startup")
async def startup_event():
    """アプリケーション起動時の処理"""
    logger.info("Instagram API Manager を起動中...")
    
    # データベース接続の確認
    try:
        # データベース接続テスト
        await engine.connect()
        logger.info("データベース接続が正常に確立されました")
    except Exception as e:
        logger.error(f"データベース接続エラー: {e}")
        raise

@app.on_event("shutdown")
async def shutdown_event():
    """アプリケーション終了時の処理"""
    logger.info("Instagram API Manager を終了中...")
    await engine.dispose()

@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "message": "Instagram Graph API Manager",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
async def health_check():
    """ヘルスチェックエンドポイント"""
    return {
        "status": "healthy",
        "timestamp": time.time()
    }

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """グローバル例外ハンドラー"""
    logger.error(
        "未処理の例外が発生しました",
        path=request.url.path,
        method=request.method,
        error=str(exc)
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "detail": "内部サーバーエラーが発生しました",
            "error": str(exc) if settings.DEBUG else "Internal Server Error"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    ) 