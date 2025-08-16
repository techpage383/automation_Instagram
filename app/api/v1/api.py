"""
API v1 ルーター
"""

from fastapi import APIRouter

from app.api.v1.endpoints import accounts, auth, collection, data, monitoring

api_router = APIRouter()

# 各エンドポイントの登録
api_router.include_router(auth.router, prefix="/auth", tags=["認証"])
api_router.include_router(accounts.router, prefix="/accounts", tags=["アカウント管理"])
api_router.include_router(collection.router, prefix="/collect", tags=["データ収集"])
api_router.include_router(data.router, prefix="/data", tags=["データ取得"])
api_router.include_router(monitoring.router, prefix="/monitoring", tags=["監視"]) 