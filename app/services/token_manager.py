"""
OAuth 2.0 トークン管理サービス
"""

import asyncio
from typing import Optional, Dict, Any
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
import structlog

from app.core.database import SessionLocal
from app.models.account import InstagramAccount
from app.services.instagram_client import instagram_client, InstagramAuthError

logger = structlog.get_logger()


class TokenManager:
    """OAuth 2.0 トークン管理クラス"""
    
    def __init__(self):
        self.db = SessionLocal()
    
    async def refresh_account_token(self, account: InstagramAccount) -> bool:
        """アカウントのアクセストークンを更新"""
        try:
            logger.info(f"アカウント {account.instagram_username} のトークンを更新中...")
            
            # 現在のトークンで長期トークンを取得
            token_response = await instagram_client.get_long_lived_token(
                short_lived_token=account.access_token
            )
            
            # 新しいトークン情報を更新
            account.access_token = token_response.get("access_token")
            expires_in = token_response.get("expires_in", 5184000)  # 60日（秒）
            
            # 有効期限を計算
            account.expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
            
            # データベースを更新
            self.db.commit()
            
            logger.info(f"アカウント {account.instagram_username} のトークン更新が完了しました")
            return True
            
        except InstagramAuthError as e:
            logger.error(f"アカウント {account.instagram_username} のトークン更新に失敗: {e}")
            account.last_error_at = datetime.now(timezone.utc)
            account.error_count += 1
            self.db.commit()
            return False
            
        except Exception as e:
            logger.error(f"アカウント {account.instagram_username} のトークン更新エラー: {e}")
            return False
    
    async def refresh_expired_tokens(self) -> Dict[str, Any]:
        """期限切れまたは期限切れ間近のトークンを一括更新"""
        try:
            # 更新が必要なアカウントを取得
            accounts = self.db.query(InstagramAccount).filter(
                InstagramAccount.is_active == True,
                InstagramAccount.needs_refresh() == True
            ).all()
            
            logger.info(f"トークン更新が必要なアカウント数: {len(accounts)}")
            
            results = {
                "total_accounts": len(accounts),
                "success_count": 0,
                "failed_count": 0,
                "results": []
            }
            
            for account in accounts:
                try:
                    success = await self.refresh_account_token(account)
                    
                    if success:
                        results["success_count"] += 1
                        results["results"].append({
                            "account_id": account.id,
                            "username": account.instagram_username,
                            "status": "success"
                        })
                    else:
                        results["failed_count"] += 1
                        results["results"].append({
                            "account_id": account.id,
                            "username": account.instagram_username,
                            "status": "failed"
                        })
                    
                    # レートリミット対策
                    await asyncio.sleep(1)
                    
                except Exception as e:
                    logger.error(f"アカウント {account.instagram_username} のトークン更新エラー: {e}")
                    results["failed_count"] += 1
                    results["results"].append({
                        "account_id": account.id,
                        "username": account.instagram_username,
                        "status": "error",
                        "error": str(e)
                    })
            
            logger.info(f"トークン更新が完了しました", **results)
            return results
            
        except Exception as e:
            logger.error(f"トークン一括更新エラー: {e}")
            return {
                "total_accounts": 0,
                "success_count": 0,
                "failed_count": 0,
                "error": str(e)
            }
    
    async def validate_token(self, account: InstagramAccount) -> bool:
        """トークンの有効性を検証"""
        try:
            # トークンのデバッグ情報を取得
            debug_info = await instagram_client.debug_token(account.access_token)
            
            # トークンの有効性をチェック
            is_valid = debug_info.get("data", {}).get("is_valid", False)
            
            if not is_valid:
                logger.warning(f"アカウント {account.instagram_username} のトークンが無効です")
                account.last_error_at = datetime.now(timezone.utc)
                account.error_count += 1
                self.db.commit()
            
            return is_valid
            
        except Exception as e:
            logger.error(f"アカウント {account.instagram_username} のトークン検証エラー: {e}")
            return False
    
    async def get_valid_token(self, account: InstagramAccount) -> Optional[str]:
        """有効なトークンを取得（必要に応じて更新）"""
        try:
            # トークンの有効性をチェック
            if account.is_token_expired():
                logger.info(f"アカウント {account.instagram_username} のトークンが期限切れです")
                success = await self.refresh_account_token(account)
                if not success:
                    return None
            
            # トークンの有効性を検証
            is_valid = await self.validate_token(account)
            if not is_valid:
                return None
            
            return account.access_token
            
        except Exception as e:
            logger.error(f"アカウント {account.instagram_username} の有効トークン取得エラー: {e}")
            return None
    
    def cleanup_expired_refresh_tokens(self) -> int:
        """期限切れのリフレッシュトークンをクリーンアップ"""
        try:
            from app.models.auth import RefreshToken
            
            # 期限切れのリフレッシュトークンを削除
            expired_tokens = self.db.query(RefreshToken).filter(
                RefreshToken.expires_at < datetime.now(timezone.utc)
            ).delete()
            
            self.db.commit()
            
            logger.info(f"期限切れのリフレッシュトークンを削除しました: {expired_tokens}件")
            return expired_tokens
            
        except Exception as e:
            logger.error(f"リフレッシュトークンクリーンアップエラー: {e}")
            self.db.rollback()
            return 0
    
    def __del__(self):
        """デストラクタ"""
        if hasattr(self, 'db'):
            self.db.close() 