"""
Instagram Graph API クライアント
"""

import httpx
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone, timedelta
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.models.account import InstagramAccount

logger = structlog.get_logger()


class InstagramGraphAPIClient:
    """Instagram Graph API クライアント"""
    
    def __init__(self):
        self.base_url = settings.INSTAGRAM_BASE_URL
        self.api_version = settings.INSTAGRAM_API_VERSION
        self.app_id = settings.INSTAGRAM_APP_ID
        self.app_secret = settings.INSTAGRAM_APP_SECRET
        
    def _build_url(self, endpoint: str) -> str:
        """API URLの構築"""
        return f"{self.base_url}/{self.api_version}/{endpoint}"
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        access_token: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """APIリクエストの実行"""
        url = self._build_url(endpoint)
        
        # パラメータの準備
        request_params = {
            "access_token": access_token,
            **(params or {})
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                if method.upper() == "GET":
                    response = await client.get(url, params=request_params)
                elif method.upper() == "POST":
                    response = await client.post(url, params=request_params, json=data)
                else:
                    raise ValueError(f"Unsupported HTTP method: {method}")
                
                response.raise_for_status()
                return response.json()
                
            except httpx.HTTPStatusError as e:
                logger.error(
                    "Instagram API HTTP エラー",
                    status_code=e.response.status_code,
                    response_text=e.response.text,
                    url=url
                )
                
                # レートリミットエラーの処理
                if e.response.status_code == 429:
                    retry_after = int(e.response.headers.get("Retry-After", 60))
                    logger.warning(f"レートリミットに達しました。{retry_after}秒後にリトライします。")
                    await asyncio.sleep(retry_after)
                    raise  # リトライをトリガー
                
                # 認証エラーの処理
                if e.response.status_code == 401:
                    logger.error("Instagram API 認証エラー")
                    raise InstagramAuthError("認証に失敗しました")
                
                raise InstagramAPIError(f"API エラー: {e.response.status_code}")
                
            except httpx.RequestError as e:
                logger.error("Instagram API リクエストエラー", error=str(e))
                raise InstagramAPIError(f"リクエストエラー: {str(e)}")
    
    async def get_account_info(self, access_token: str, account_id: str) -> Dict[str, Any]:
        """アカウント情報の取得"""
        endpoint = f"{account_id}"
        params = {
            "fields": "id,username,account_type,name,profile_picture_url,biography,website,followers_count,follows_count,media_count"
        }
        
        return await self._make_request("GET", endpoint, access_token, params=params)
    
    async def get_media_list(
        self, 
        access_token: str, 
        account_id: str,
        limit: int = 25,
        after: Optional[str] = None
    ) -> Dict[str, Any]:
        """メディアリストの取得"""
        endpoint = f"{account_id}/media"
        params = {
            "fields": "id,media_type,media_url,thumbnail_url,caption,timestamp,permalink,like_count,comments_count",
            "limit": limit
        }
        
        if after:
            params["after"] = after
            
        return await self._make_request("GET", endpoint, access_token, params=params)
    
    async def get_media_insights(
        self, 
        access_token: str, 
        media_id: str,
        metrics: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """メディアインサイトの取得"""
        if metrics is None:
            metrics = [
                "impressions", "reach", "engagement", "saved",
                "video_views", "video_view_rate", "video_play_actions"
            ]
        
        endpoint = f"{media_id}/insights"
        params = {
            "metric": ",".join(metrics),
            "period": "lifetime"
        }
        
        return await self._make_request("GET", endpoint, access_token, params=params)
    
    async def get_account_insights(
        self, 
        access_token: str, 
        account_id: str,
        metrics: Optional[List[str]] = None,
        period: str = "day",
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """アカウントインサイトの取得"""
        if metrics is None:
            metrics = [
                "impressions", "reach", "profile_views", "follower_count",
                "email_contacts", "phone_call_clicks", "text_message_clicks"
            ]
        
        endpoint = f"{account_id}/insights"
        params = {
            "metric": ",".join(metrics),
            "period": period
        }
        
        if since:
            params["since"] = int(since.timestamp())
        if until:
            params["until"] = int(until.timestamp())
            
        return await self._make_request("GET", endpoint, access_token, params=params)
    
    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """アクセストークンの更新"""
        endpoint = "oauth/access_token"
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "fb_exchange_token": refresh_token
        }
        
        return await self._make_request("GET", endpoint, "", params=params)
    
    async def debug_token(self, access_token: str) -> Dict[str, Any]:
        """トークンのデバッグ情報取得"""
        endpoint = "debug_token"
        params = {
            "input_token": access_token,
            "access_token": f"{self.app_id}|{self.app_secret}"
        }
        
        return await self._make_request("GET", endpoint, "", params=params)
    
    async def get_long_lived_token(self, short_lived_token: str) -> Dict[str, Any]:
        """短期トークンを長期トークンに変換"""
        endpoint = "oauth/access_token"
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.app_id,
            "client_secret": self.app_secret,
            "fb_exchange_token": short_lived_token
        }
        
        return await self._make_request("GET", endpoint, "", params=params)


class InstagramAuthError(Exception):
    """Instagram認証エラー"""
    pass


class InstagramAPIError(Exception):
    """Instagram APIエラー"""
    pass


class InstagramRateLimitError(Exception):
    """Instagramレートリミットエラー"""
    pass


# シングルトンインスタンス
instagram_client = InstagramGraphAPIClient() 