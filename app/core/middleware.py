"""
カスタムミドルウェア
"""

import time
import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = structlog.get_logger()


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """リクエストログgingミドルウェア"""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # リクエスト情報をログ
        logger.info(
            "リクエスト開始",
            method=request.method,
            url=str(request.url),
            client_ip=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent")
        )
        
        try:
            response = await call_next(request)
            
            # レスポンス情報をログ
            process_time = time.time() - start_time
            logger.info(
                "リクエスト完了",
                method=request.method,
                url=str(request.url),
                status_code=response.status_code,
                process_time=round(process_time, 3)
            )
            
            # レスポンスヘッダーに処理時間を追加
            response.headers["X-Process-Time"] = str(process_time)
            
            return response
            
        except Exception as e:
            # エラー情報をログ
            process_time = time.time() - start_time
            logger.error(
                "リクエストエラー",
                method=request.method,
                url=str(request.url),
                error=str(e),
                process_time=round(process_time, 3)
            )
            raise 