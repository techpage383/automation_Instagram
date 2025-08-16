"""
トークン更新タスク
"""

from typing import Dict, Any
from datetime import datetime, timezone
import structlog

from app.celery_app import celery_app
from app.services.token_manager import TokenManager

logger = structlog.get_logger()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=300)
def refresh_expired_tokens(self) -> Dict[str, Any]:
    """期限切れまたは期限切れ間近のトークンを一括更新"""
    token_manager = None
    
    try:
        logger.info("トークン一括更新を開始します")
        
        token_manager = TokenManager()
        
        # 非同期関数を同期的に実行
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            results = loop.run_until_complete(token_manager.refresh_expired_tokens())
        finally:
            loop.close()
        
        logger.info("トークン一括更新が完了しました", **results)
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **results
        }
        
    except Exception as e:
        logger.error(f"トークン一括更新タスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)
        
    finally:
        if token_manager:
            del token_manager


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def refresh_single_account_token(self, account_id: int) -> Dict[str, Any]:
    """単一アカウントのトークンを更新"""
    token_manager = None
    
    try:
        from app.core.database import SessionLocal
        from app.models.account import InstagramAccount
        
        db = SessionLocal()
        
        # アカウント情報を取得
        account = db.query(InstagramAccount).filter(
            InstagramAccount.id == account_id
        ).first()
        
        if not account:
            raise ValueError(f"アカウントが見つかりません: {account_id}")
        
        logger.info(f"アカウント {account.instagram_username} のトークン更新を開始します")
        
        token_manager = TokenManager()
        
        # 非同期関数を同期的に実行
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            success = loop.run_until_complete(token_manager.refresh_account_token(account))
        finally:
            loop.close()
        
        if success:
            logger.info(f"アカウント {account.instagram_username} のトークン更新が完了しました")
            return {
                "status": "success",
                "account_id": account_id,
                "username": account.instagram_username,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            logger.error(f"アカウント {account.instagram_username} のトークン更新に失敗しました")
            raise Exception("トークン更新に失敗しました")
        
    except Exception as e:
        logger.error(f"アカウント {account_id} のトークン更新タスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)
        
    finally:
        if token_manager:
            del token_manager
        if 'db' in locals():
            db.close()


@celery_app.task
def cleanup_expired_refresh_tokens() -> Dict[str, Any]:
    """期限切れのリフレッシュトークンをクリーンアップ"""
    token_manager = None
    
    try:
        logger.info("期限切れリフレッシュトークンのクリーンアップを開始します")
        
        token_manager = TokenManager()
        deleted_count = token_manager.cleanup_expired_refresh_tokens()
        
        logger.info(f"期限切れリフレッシュトークンのクリーンアップが完了しました", deleted_count=deleted_count)
        
        return {
            "status": "success",
            "deleted_count": deleted_count,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"リフレッシュトークンクリーンアップタスクが失敗しました: {e}")
        
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    finally:
        if token_manager:
            del token_manager


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def validate_all_tokens(self) -> Dict[str, Any]:
    """全アカウントのトークン有効性を検証"""
    token_manager = None
    
    try:
        from app.core.database import SessionLocal
        from app.models.account import InstagramAccount
        
        db = SessionLocal()
        
        # アクティブなアカウントを取得
        accounts = db.query(InstagramAccount).filter(
            InstagramAccount.is_active == True
        ).all()
        
        logger.info(f"全アカウントのトークン検証を開始します", total_accounts=len(accounts))
        
        token_manager = TokenManager()
        
        results = {
            "total_accounts": len(accounts),
            "valid_count": 0,
            "invalid_count": 0,
            "results": []
        }
        
        # 非同期関数を同期的に実行
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            for account in accounts:
                try:
                    is_valid = loop.run_until_complete(token_manager.validate_token(account))
                    
                    if is_valid:
                        results["valid_count"] += 1
                        results["results"].append({
                            "account_id": account.id,
                            "username": account.instagram_username,
                            "status": "valid"
                        })
                    else:
                        results["invalid_count"] += 1
                        results["results"].append({
                            "account_id": account.id,
                            "username": account.instagram_username,
                            "status": "invalid"
                        })
                        
                except Exception as e:
                    logger.error(f"アカウント {account.instagram_username} のトークン検証エラー: {e}")
                    results["invalid_count"] += 1
                    results["results"].append({
                        "account_id": account.id,
                        "username": account.instagram_username,
                        "status": "error",
                        "error": str(e)
                    })
        finally:
            loop.close()
        
        logger.info("全アカウントのトークン検証が完了しました", **results)
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **results
        }
        
    except Exception as e:
        logger.error(f"トークン検証タスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)
        
    finally:
        if token_manager:
            del token_manager
        if 'db' in locals():
            db.close() 