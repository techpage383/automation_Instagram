"""
Celery アプリケーション設定
"""

from celery import Celery
from celery.schedules import crontab
import structlog

from app.core.config import settings

logger = structlog.get_logger()

# Celeryアプリケーションの作成
celery_app = Celery(
    "instagram_api_manager",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.data_collection",
        "app.tasks.token_refresh",
        "app.tasks.google_sheets",
        "app.tasks.monitoring"
    ]
)

# Celery設定
celery_app.conf.update(
    # タスク設定
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    
    # ワーカー設定
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    worker_disable_rate_limits=False,
    
    # タスク制限設定
    task_soft_time_limit=settings.CELERY_TASK_SOFT_TIME_LIMIT,
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT,
    
    # リトライ設定
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    
    # 結果設定
    result_expires=3600,  # 1時間
    result_persistent=True,
    
    # ログ設定
    worker_log_format="[%(asctime)s: %(levelname)s/%(processName)s] %(message)s",
    worker_task_log_format="[%(asctime)s: %(levelname)s/%(processName)s] [%(task_name)s(%(task_id)s)] %(message)s",
    
    # ビート設定（スケジューラー）
    beat_schedule={
        # 毎時0分にデータ収集を実行
        "collect-data-hourly": {
            "task": "app.tasks.data_collection.collect_all_accounts_data",
            "schedule": crontab(minute=0, hour="*"),
        },
        
        # 毎日午前2時にトークン更新を実行
        "refresh-tokens-daily": {
            "task": "app.tasks.token_refresh.refresh_expired_tokens",
            "schedule": crontab(minute=0, hour=2),
        },
        
        # 毎日午前3時にGoogleスプレッドシートに同期
        "sync-google-sheets-daily": {
            "task": "app.tasks.google_sheets.sync_all_data_to_sheets",
            "schedule": crontab(minute=0, hour=3),
        },
        
        # 毎時30分にシステム監視を実行
        "monitor-system-hourly": {
            "task": "app.tasks.monitoring.check_system_health",
            "schedule": crontab(minute=30, hour="*"),
        },
        
        # 毎日午前1時に古いデータをクリーンアップ
        "cleanup-old-data-daily": {
            "task": "app.tasks.data_collection.cleanup_old_data",
            "schedule": crontab(minute=0, hour=1),
        },
    },
    
    # ルーティング設定
    task_routes={
        "app.tasks.data_collection.*": {"queue": "data_collection"},
        "app.tasks.token_refresh.*": {"queue": "token_refresh"},
        "app.tasks.google_sheets.*": {"queue": "google_sheets"},
        "app.tasks.monitoring.*": {"queue": "monitoring"},
    },
    
    # キューの設定
    task_default_queue="default",
    task_default_exchange="default",
    task_default_routing_key="default",
)

# Celeryイベントハンドラー
@celery_app.task_failure.connect
def handle_task_failure(sender=None, task_id=None, exception=None, args=None, kwargs=None, traceback=None, einfo=None, **kw):
    """タスク失敗時のハンドラー"""
    logger.error(
        "Celeryタスクが失敗しました",
        task_id=task_id,
        task_name=sender.name if sender else "unknown",
        exception=str(exception),
        args=args,
        kwargs=kwargs
    )

@celery_app.task_success.connect
def handle_task_success(sender=None, result=None, **kw):
    """タスク成功時のハンドラー"""
    logger.info(
        "Celeryタスクが成功しました",
        task_name=sender.name if sender else "unknown",
        result=result
    )

@celery_app.task_revoked.connect
def handle_task_revoked(sender=None, request=None, terminated=None, signum=None, expired=None, **kw):
    """タスク取り消し時のハンドラー"""
    logger.warning(
        "Celeryタスクが取り消されました",
        task_id=request.id if request else "unknown",
        task_name=sender.name if sender else "unknown",
        terminated=terminated,
        expired=expired
    )

if __name__ == "__main__":
    celery_app.start() 