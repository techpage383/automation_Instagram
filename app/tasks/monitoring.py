"""
システム監視タスク
"""

from typing import Dict, Any
from datetime import datetime, timezone, timedelta
import structlog
import psutil
import redis

from app.celery_app import celery_app
from app.core.config import settings
from app.core.database import SessionLocal, check_db_connection
from app.models.account import InstagramAccount
from app.models.collection import DataCollectionJob, JobStatus
from app.models.post import Post, PostInsight

logger = structlog.get_logger()


@celery_app.task
def check_system_health() -> Dict[str, Any]:
    """システム全体のヘルスチェック"""
    try:
        logger.info("システムヘルスチェックを開始します")
        
        health_status = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "overall_status": "healthy",
            "checks": {}
        }
        
        # データベース接続チェック
        db_status = check_database_health()
        health_status["checks"]["database"] = db_status
        
        # Redis接続チェック
        redis_status = check_redis_health()
        health_status["checks"]["redis"] = redis_status
        
        # システムリソースチェック
        system_status = check_system_resources()
        health_status["checks"]["system"] = system_status
        
        # アカウント状態チェック
        accounts_status = check_accounts_health()
        health_status["checks"]["accounts"] = accounts_status
        
        # ジョブ状態チェック
        jobs_status = check_jobs_health()
        health_status["checks"]["jobs"] = jobs_status
        
        # 全体のステータスを判定
        failed_checks = sum(1 for check in health_status["checks"].values() if check["status"] == "failed")
        if failed_checks > 0:
            health_status["overall_status"] = "unhealthy"
        
        logger.info(f"システムヘルスチェックが完了しました", overall_status=health_status["overall_status"])
        
        return health_status
        
    except Exception as e:
        logger.error(f"システムヘルスチェックエラー: {e}")
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "overall_status": "error",
            "error": str(e)
        }


def check_database_health() -> Dict[str, Any]:
    """データベース接続のヘルスチェック"""
    try:
        is_connected = check_db_connection()
        
        if is_connected:
            return {
                "status": "healthy",
                "message": "データベース接続が正常です"
            }
        else:
            return {
                "status": "failed",
                "message": "データベース接続に失敗しました"
            }
            
    except Exception as e:
        return {
            "status": "failed",
            "message": f"データベースチェックエラー: {str(e)}"
        }


def check_redis_health() -> Dict[str, Any]:
    """Redis接続のヘルスチェック"""
    try:
        r = redis.from_url(settings.REDIS_URL)
        r.ping()
        
        return {
            "status": "healthy",
            "message": "Redis接続が正常です"
        }
        
    except Exception as e:
        return {
            "status": "failed",
            "message": f"Redis接続エラー: {str(e)}"
        }


def check_system_resources() -> Dict[str, Any]:
    """システムリソースのヘルスチェック"""
    try:
        # CPU使用率
        cpu_percent = psutil.cpu_percent(interval=1)
        
        # メモリ使用率
        memory = psutil.virtual_memory()
        memory_percent = memory.percent
        
        # ディスク使用率
        disk = psutil.disk_usage('/')
        disk_percent = disk.percent
        
        # 閾値チェック
        warnings = []
        if cpu_percent > 80:
            warnings.append(f"CPU使用率が高い: {cpu_percent}%")
        if memory_percent > 80:
            warnings.append(f"メモリ使用率が高い: {memory_percent}%")
        if disk_percent > 80:
            warnings.append(f"ディスク使用率が高い: {disk_percent}%")
        
        status = "healthy" if not warnings else "warning"
        
        return {
            "status": status,
            "message": "システムリソースをチェックしました",
            "metrics": {
                "cpu_percent": cpu_percent,
                "memory_percent": memory_percent,
                "disk_percent": disk_percent
            },
            "warnings": warnings
        }
        
    except Exception as e:
        return {
            "status": "failed",
            "message": f"システムリソースチェックエラー: {str(e)}"
        }


def check_accounts_health() -> Dict[str, Any]:
    """アカウント状態のヘルスチェック"""
    try:
        db = SessionLocal()
        
        # 全アカウント数
        total_accounts = db.query(InstagramAccount).count()
        
        # アクティブなアカウント数
        active_accounts = db.query(InstagramAccount).filter(
            InstagramAccount.is_active == True
        ).count()
        
        # エラーが多いアカウント数（エラー回数5回以上）
        error_accounts = db.query(InstagramAccount).filter(
            InstagramAccount.error_count >= 5
        ).count()
        
        # トークン期限切れ間近のアカウント数
        expired_soon_accounts = db.query(InstagramAccount).filter(
            InstagramAccount.needs_refresh() == True
        ).count()
        
        warnings = []
        if error_accounts > 0:
            warnings.append(f"エラーが多いアカウント: {error_accounts}件")
        if expired_soon_accounts > 0:
            warnings.append(f"トークン期限切れ間近のアカウント: {expired_soon_accounts}件")
        
        status = "healthy" if not warnings else "warning"
        
        db.close()
        
        return {
            "status": status,
            "message": "アカウント状態をチェックしました",
            "metrics": {
                "total_accounts": total_accounts,
                "active_accounts": active_accounts,
                "error_accounts": error_accounts,
                "expired_soon_accounts": expired_soon_accounts
            },
            "warnings": warnings
        }
        
    except Exception as e:
        return {
            "status": "failed",
            "message": f"アカウント状態チェックエラー: {str(e)}"
        }


def check_jobs_health() -> Dict[str, Any]:
    """ジョブ状態のヘルスチェック"""
    try:
        db = SessionLocal()
        
        # 最近24時間のジョブ統計
        yesterday = datetime.now(timezone.utc) - timedelta(days=1)
        
        total_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.created_at >= yesterday
        ).count()
        
        completed_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.created_at >= yesterday,
            DataCollectionJob.status == JobStatus.COMPLETED
        ).count()
        
        failed_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.created_at >= yesterday,
            DataCollectionJob.status == JobStatus.FAILED
        ).count()
        
        running_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.status == JobStatus.RUNNING
        ).count()
        
        # 実行中のジョブが長時間続いている場合のチェック
        long_running_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.status == JobStatus.RUNNING,
            DataCollectionJob.started_at <= datetime.now(timezone.utc) - timedelta(hours=2)
        ).count()
        
        warnings = []
        if failed_jobs > 0:
            warnings.append(f"失敗したジョブ: {failed_jobs}件")
        if long_running_jobs > 0:
            warnings.append(f"長時間実行中のジョブ: {long_running_jobs}件")
        
        status = "healthy" if not warnings else "warning"
        
        db.close()
        
        return {
            "status": status,
            "message": "ジョブ状態をチェックしました",
            "metrics": {
                "total_jobs_24h": total_jobs,
                "completed_jobs_24h": completed_jobs,
                "failed_jobs_24h": failed_jobs,
                "running_jobs": running_jobs,
                "long_running_jobs": long_running_jobs
            },
            "warnings": warnings
        }
        
    except Exception as e:
        return {
            "status": "failed",
            "message": f"ジョブ状態チェックエラー: {str(e)}"
        }


@celery_app.task
def generate_system_report() -> Dict[str, Any]:
    """システムレポートの生成"""
    try:
        logger.info("システムレポートを生成します")
        
        # ヘルスチェックを実行
        health_status = check_system_health()
        
        # 追加の統計情報を収集
        db = SessionLocal()
        
        # データ統計
        total_posts = db.query(Post).count()
        total_insights = db.query(PostInsight).count()
        total_accounts = db.query(InstagramAccount).count()
        
        # 最近7日間のデータ収集統計
        week_ago = datetime.now(timezone.utc) - timedelta(days=7)
        recent_jobs = db.query(DataCollectionJob).filter(
            DataCollectionJob.created_at >= week_ago
        ).all()
        
        job_stats = {
            "total": len(recent_jobs),
            "completed": len([j for j in recent_jobs if j.status == JobStatus.COMPLETED]),
            "failed": len([j for j in recent_jobs if j.status == JobStatus.FAILED]),
            "running": len([j for j in recent_jobs if j.status == JobStatus.RUNNING])
        }
        
        db.close()
        
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "health_status": health_status,
            "statistics": {
                "total_posts": total_posts,
                "total_insights": total_insights,
                "total_accounts": total_accounts,
                "recent_jobs": job_stats
            }
        }
        
        logger.info("システムレポートが生成されました")
        
        return report
        
    except Exception as e:
        logger.error(f"システムレポート生成エラー: {e}")
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": str(e)
        }


@celery_app.task
def cleanup_old_logs() -> Dict[str, Any]:
    """古いログファイルのクリーンアップ"""
    try:
        logger.info("古いログファイルのクリーンアップを開始します")
        
        # ここでログファイルのクリーンアップ処理を実装
        # 実際の実装はログファイルの場所や形式に依存
        
        cleaned_files = 0  # 実際のクリーンアップ処理で更新
        
        logger.info(f"古いログファイルのクリーンアップが完了しました", cleaned_files=cleaned_files)
        
        return {
            "status": "success",
            "cleaned_files": cleaned_files,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"ログクリーンアップエラー: {e}")
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        } 