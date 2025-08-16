"""
監視エンドポイント
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Dict, Any

from app.core.auth import get_current_user
from app.models.user import User
from app.tasks.monitoring import check_system_health, generate_system_report

router = APIRouter()


class HealthCheckResponse(BaseModel):
    """ヘルスチェックレスポンス"""
    timestamp: str
    overall_status: str
    checks: Dict[str, Any]


class SystemReportResponse(BaseModel):
    """システムレポートレスポンス"""
    timestamp: str
    health_status: Dict[str, Any]
    statistics: Dict[str, Any]


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """システム全体のヘルスチェック"""
    try:
        # ヘルスチェックタスクを実行
        result = check_system_health.delay()
        health_status = result.get()
        
        return health_status
        
    except Exception as e:
        return {
            "timestamp": "2024-01-01T00:00:00Z",
            "overall_status": "error",
            "checks": {
                "error": {
                    "status": "failed",
                    "message": f"ヘルスチェックエラー: {str(e)}"
                }
            }
        }


@router.get("/report", response_model=SystemReportResponse)
async def get_system_report(
    current_user: User = Depends(get_current_user)
):
    """システムレポートを取得"""
    try:
        # システムレポートタスクを実行
        result = generate_system_report.delay()
        report = result.get()
        
        return report
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"システムレポート生成エラー: {str(e)}"
        )


@router.get("/metrics")
async def get_system_metrics():
    """システムメトリクスを取得"""
    try:
        import psutil
        import redis
        
        # システムリソースメトリクス
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # Redis接続メトリクス
        try:
            from app.core.config import settings
            r = redis.from_url(settings.REDIS_URL)
            r.ping()
            redis_status = "connected"
        except Exception:
            redis_status = "disconnected"
        
        # データベース接続メトリクス
        try:
            from app.core.database import check_db_connection
            db_status = "connected" if check_db_connection() else "disconnected"
        except Exception:
            db_status = "error"
        
        return {
            "timestamp": "2024-01-01T00:00:00Z",
            "system": {
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_available": memory.available,
                "memory_total": memory.total,
                "disk_percent": disk.percent,
                "disk_free": disk.free,
                "disk_total": disk.total
            },
            "services": {
                "redis": redis_status,
                "database": db_status
            }
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"メトリクス取得エラー: {str(e)}"
        )


@router.get("/queue/status")
async def get_queue_status():
    """キューの状態を取得"""
    try:
        import redis
        from app.core.config import settings
        
        r = redis.from_url(settings.REDIS_URL)
        
        # キューの長さを取得
        queue_lengths = {}
        for queue_name in ["default", "data_collection", "token_refresh", "google_sheets", "monitoring"]:
            try:
                length = r.llen(queue_name)
                queue_lengths[queue_name] = length
            except Exception:
                queue_lengths[queue_name] = -1
        
        return {
            "timestamp": "2024-01-01T00:00:00Z",
            "queue_lengths": queue_lengths,
            "redis_info": {
                "connected": True,
                "memory_used": r.info()["used_memory_human"],
                "clients_connected": r.info()["connected_clients"]
            }
        }
        
    except Exception as e:
        return {
            "timestamp": "2024-01-01T00:00:00Z",
            "queue_lengths": {},
            "error": str(e)
        }


@router.get("/tasks/status")
async def get_tasks_status():
    """タスクの実行状況を取得"""
    try:
        from app.core.database import SessionLocal
        from app.models.collection import DataCollectionJob, JobStatus
        from datetime import datetime, timezone, timedelta
        
        db = SessionLocal()
        
        # 最近24時間のタスク統計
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
        
        # 平均実行時間
        completed_jobs_with_duration = db.query(DataCollectionJob).filter(
            DataCollectionJob.created_at >= yesterday,
            DataCollectionJob.status == JobStatus.COMPLETED,
            DataCollectionJob.duration_seconds.isnot(None)
        ).all()
        
        avg_duration = 0
        if completed_jobs_with_duration:
            total_duration = sum(job.duration_seconds for job in completed_jobs_with_duration)
            avg_duration = total_duration / len(completed_jobs_with_duration)
        
        db.close()
        
        return {
            "timestamp": "2024-01-01T00:00:00Z",
            "period": "24時間",
            "statistics": {
                "total_jobs": total_jobs,
                "completed_jobs": completed_jobs,
                "failed_jobs": failed_jobs,
                "running_jobs": running_jobs,
                "success_rate": round((completed_jobs / total_jobs * 100) if total_jobs > 0 else 0, 2),
                "average_duration_seconds": round(avg_duration, 2)
            }
        }
        
    except Exception as e:
        return {
            "timestamp": "2024-01-01T00:00:00Z",
            "error": str(e)
        }


@router.post("/cleanup")
async def trigger_cleanup(
    current_user: User = Depends(get_current_user)
):
    """クリーンアップタスクを実行"""
    try:
        from app.tasks.data_collection import cleanup_old_data
        from app.tasks.token_refresh import cleanup_expired_refresh_tokens
        from app.tasks.monitoring import cleanup_old_logs
        
        # 各クリーンアップタスクを実行
        results = {}
        
        # 古いデータのクリーンアップ
        try:
            result = cleanup_old_data.delay()
            results["old_data"] = result.get()
        except Exception as e:
            results["old_data"] = {"status": "error", "error": str(e)}
        
        # 期限切れリフレッシュトークンのクリーンアップ
        try:
            result = cleanup_expired_refresh_tokens.delay()
            results["refresh_tokens"] = result.get()
        except Exception as e:
            results["refresh_tokens"] = {"status": "error", "error": str(e)}
        
        # 古いログのクリーンアップ
        try:
            result = cleanup_old_logs.delay()
            results["old_logs"] = result.get()
        except Exception as e:
            results["old_logs"] = {"status": "error", "error": str(e)}
        
        return {
            "message": "クリーンアップタスクが実行されました",
            "results": results
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"クリーンアップ実行エラー: {str(e)}"
        ) 