"""
データ収集タスク
"""

import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
import structlog

from app.celery_app import celery_app
from app.core.database import SessionLocal
from app.models.account import InstagramAccount
from app.models.post import Post, PostInsight
from app.models.collection import DataCollectionJob, JobStatus, JobType
from app.services.instagram_client import instagram_client, InstagramAuthError, InstagramAPIError
from app.services.token_manager import TokenManager

logger = structlog.get_logger()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def collect_account_posts(self, account_id: int, user_id: int) -> Dict[str, Any]:
    """アカウントの投稿データを収集"""
    db = SessionLocal()
    job = None
    
    try:
        # ジョブの作成
        job = DataCollectionJob(
            user_id=user_id,
            account_id=account_id,
            job_type=JobType.POSTS_COLLECTION,
            status=JobStatus.RUNNING,
            started_at=datetime.now(timezone.utc)
        )
        db.add(job)
        db.commit()
        
        # アカウント情報の取得
        account = db.query(InstagramAccount).filter(
            InstagramAccount.id == account_id,
            InstagramAccount.user_id == user_id
        ).first()
        
        if not account:
            raise ValueError(f"アカウントが見つかりません: {account_id}")
        
        # トークンの有効性チェック
        token_manager = TokenManager()
        if account.needs_refresh():
            logger.info(f"アカウント {account.instagram_username} のトークンを更新中...")
            await token_manager.refresh_account_token(account)
            db.refresh(account)
        
        # 投稿データの収集
        total_posts = 0
        processed_posts = 0
        failed_posts = 0
        
        # 最新の投稿から取得
        after = None
        while True:
            try:
                # Instagram APIから投稿リストを取得
                media_response = await instagram_client.get_media_list(
                    access_token=account.access_token,
                    account_id=account.instagram_business_account_id,
                    limit=25,
                    after=after
                )
                
                media_data = media_response.get("data", [])
                if not media_data:
                    break
                
                total_posts += len(media_data)
                
                # 各投稿を処理
                for media in media_data:
                    try:
                        await process_single_post(db, account, media)
                        processed_posts += 1
                        
                        # レートリミット対策
                        await asyncio.sleep(0.1)
                        
                    except Exception as e:
                        logger.error(f"投稿処理エラー: {e}", media_id=media.get("id"))
                        failed_posts += 1
                
                # 次のページがあるかチェック
                paging = media_response.get("paging", {})
                after = paging.get("cursors", {}).get("after")
                if not after:
                    break
                    
            except InstagramAuthError:
                logger.error(f"アカウント {account.instagram_username} の認証エラー")
                raise
            except InstagramAPIError as e:
                logger.error(f"Instagram API エラー: {e}")
                raise
            except Exception as e:
                logger.error(f"投稿収集エラー: {e}")
                raise
        
        # ジョブの完了
        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)
        job.duration_seconds = int((job.completed_at - job.started_at).total_seconds())
        job.total_items = total_posts
        job.processed_items = processed_posts
        job.failed_items = failed_posts
        
        # アカウントの最終収集時刻を更新
        account.last_collection_at = datetime.now(timezone.utc)
        account.error_count = 0
        
        db.commit()
        
        logger.info(
            f"アカウント {account.instagram_username} の投稿収集が完了しました",
            total_posts=total_posts,
            processed_posts=processed_posts,
            failed_posts=failed_posts
        )
        
        return {
            "status": "success",
            "account_id": account_id,
            "total_posts": total_posts,
            "processed_posts": processed_posts,
            "failed_posts": failed_posts
        }
        
    except Exception as e:
        logger.error(f"投稿収集タスクが失敗しました: {e}", account_id=account_id)
        
        if job:
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.now(timezone.utc)
            if job.started_at:
                job.duration_seconds = int((job.completed_at - job.started_at).total_seconds())
        
        # アカウントのエラーカウントを増加
        if account:
            account.last_error_at = datetime.now(timezone.utc)
            account.error_count += 1
        
        db.commit()
        
        # リトライ
        raise self.retry(exc=e)
        
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def collect_post_insights(self, account_id: int, user_id: int) -> Dict[str, Any]:
    """投稿のインサイトデータを収集"""
    db = SessionLocal()
    job = None
    
    try:
        # ジョブの作成
        job = DataCollectionJob(
            user_id=user_id,
            account_id=account_id,
            job_type=JobType.INSIGHTS_COLLECTION,
            status=JobStatus.RUNNING,
            started_at=datetime.now(timezone.utc)
        )
        db.add(job)
        db.commit()
        
        # アカウント情報の取得
        account = db.query(InstagramAccount).filter(
            InstagramAccount.id == account_id,
            InstagramAccount.user_id == user_id
        ).first()
        
        if not account:
            raise ValueError(f"アカウントが見つかりません: {account_id}")
        
        # インサイト未収集の投稿を取得（最新100件）
        posts = db.query(Post).filter(
            Post.account_id == account_id,
            Post.is_active == True
        ).order_by(Post.timestamp.desc()).limit(100).all()
        
        total_posts = len(posts)
        processed_posts = 0
        failed_posts = 0
        
        for post in posts:
            try:
                # インサイトデータを取得
                insights_response = await instagram_client.get_media_insights(
                    access_token=account.access_token,
                    media_id=post.instagram_media_id
                )
                
                # 既存のインサイトを削除
                db.query(PostInsight).filter(PostInsight.post_id == post.id).delete()
                
                # 新しいインサイトを保存
                for insight_data in insights_response.get("data", []):
                    insight = PostInsight(
                        post_id=post.id,
                        insight_type=insight_data.get("name"),
                        value=float(insight_data.get("values", [{}])[0].get("value", 0)),
                        period=insight_data.get("period", "lifetime")
                    )
                    db.add(insight)
                
                processed_posts += 1
                
                # レートリミット対策
                await asyncio.sleep(0.2)
                
            except Exception as e:
                logger.error(f"インサイト収集エラー: {e}", post_id=post.id)
                failed_posts += 1
        
        # ジョブの完了
        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)
        job.duration_seconds = int((job.completed_at - job.started_at).total_seconds())
        job.total_items = total_posts
        job.processed_items = processed_posts
        job.failed_items = failed_posts
        
        db.commit()
        
        logger.info(
            f"アカウント {account.instagram_username} のインサイト収集が完了しました",
            total_posts=total_posts,
            processed_posts=processed_posts,
            failed_posts=failed_posts
        )
        
        return {
            "status": "success",
            "account_id": account_id,
            "total_posts": total_posts,
            "processed_posts": processed_posts,
            "failed_posts": failed_posts
        }
        
    except Exception as e:
        logger.error(f"インサイト収集タスクが失敗しました: {e}", account_id=account_id)
        
        if job:
            job.status = JobStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.now(timezone.utc)
            if job.started_at:
                job.duration_seconds = int((job.completed_at - job.started_at).total_seconds())
        
        db.commit()
        
        # リトライ
        raise self.retry(exc=e)
        
    finally:
        db.close()


@celery_app.task
def collect_all_accounts_data() -> Dict[str, Any]:
    """全アカウントのデータ収集を実行"""
    db = SessionLocal()
    
    try:
        # アクティブなアカウントを取得
        accounts = db.query(InstagramAccount).filter(
            InstagramAccount.is_active == True,
            InstagramAccount.auto_collect_enabled == True
        ).all()
        
        results = []
        for account in accounts:
            try:
                # 投稿収集タスクをキューに追加
                collect_account_posts.delay(account.id, account.user_id)
                
                # インサイト収集タスクをキューに追加
                collect_post_insights.delay(account.id, account.user_id)
                
                results.append({
                    "account_id": account.id,
                    "username": account.instagram_username,
                    "status": "queued"
                })
                
            except Exception as e:
                logger.error(f"アカウント {account.instagram_username} のタスク登録エラー: {e}")
                results.append({
                    "account_id": account.id,
                    "username": account.instagram_username,
                    "status": "error",
                    "error": str(e)
                })
        
        logger.info(f"全アカウントのデータ収集タスクを登録しました", total_accounts=len(accounts))
        
        return {
            "status": "success",
            "total_accounts": len(accounts),
            "results": results
        }
        
    except Exception as e:
        logger.error(f"全アカウントデータ収集エラー: {e}")
        return {
            "status": "error",
            "error": str(e)
        }
        
    finally:
        db.close()


@celery_app.task
def cleanup_old_data() -> Dict[str, Any]:
    """古いデータのクリーンアップ"""
    db = SessionLocal()
    
    try:
        # 30日以上前の古い投稿を削除
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=30)
        
        deleted_posts = db.query(Post).filter(
            Post.timestamp < cutoff_date
        ).delete()
        
        # 失敗したジョブのクリーンアップ（7日以上前）
        cutoff_date_jobs = datetime.now(timezone.utc) - timedelta(days=7)
        
        deleted_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.status.in_([JobStatus.FAILED, JobStatus.COMPLETED]),
            DataCollectionJob.created_at < cutoff_date_jobs
        ).delete()
        
        db.commit()
        
        logger.info(f"古いデータのクリーンアップが完了しました", deleted_posts=deleted_posts, deleted_jobs=deleted_jobs)
        
        return {
            "status": "success",
            "deleted_posts": deleted_posts,
            "deleted_jobs": deleted_jobs
        }
        
    except Exception as e:
        logger.error(f"データクリーンアップエラー: {e}")
        db.rollback()
        return {
            "status": "error",
            "error": str(e)
        }
        
    finally:
        db.close()


async def process_single_post(db: Session, account: InstagramAccount, media_data: Dict[str, Any]) -> None:
    """単一投稿の処理"""
    # 既存の投稿をチェック
    existing_post = db.query(Post).filter(
        Post.instagram_media_id == media_data.get("id")
    ).first()
    
    if existing_post:
        # 既存の投稿を更新
        existing_post.like_count = media_data.get("like_count", 0)
        existing_post.comments_count = media_data.get("comments_count", 0)
        existing_post.updated_at = datetime.now(timezone.utc)
    else:
        # 新しい投稿を作成
        post = Post(
            account_id=account.id,
            instagram_media_id=media_data.get("id"),
            instagram_permalink=media_data.get("permalink"),
            media_type=media_data.get("media_type"),
            media_url=media_data.get("media_url"),
            thumbnail_url=media_data.get("thumbnail_url"),
            caption=media_data.get("caption"),
            timestamp=datetime.fromisoformat(media_data.get("timestamp").replace("Z", "+00:00")),
            like_count=media_data.get("like_count", 0),
            comments_count=media_data.get("comments_count", 0)
        )
        db.add(post)
    
    db.commit() 