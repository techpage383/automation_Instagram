"""
Prometheusメトリクス監視
"""

from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi import FastAPI, Request
from fastapi.responses import Response
import time

# メトリクスの定義
http_requests_total = Counter(
    'http_requests_total',
    'Total number of HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint']
)

celery_tasks_total = Counter(
    'celery_tasks_total',
    'Total number of Celery tasks',
    ['task_name', 'status']
)

instagram_active_accounts = Gauge(
    'instagram_active_accounts',
    'Number of active Instagram accounts'
)

data_collection_jobs_total = Counter(
    'data_collection_jobs_total',
    'Total number of data collection jobs',
    ['status']
)

api_rate_limit_hits = Counter(
    'api_rate_limit_hits',
    'Number of API rate limit hits',
    ['api_name']
)


def setup_monitoring(app: FastAPI):
    """Prometheusメトリクス監視の設定"""
    
    @app.middleware("http")
    async def prometheus_middleware(request: Request, call_next):
        start_time = time.time()
        
        response = await call_next(request)
        
        # リクエストメトリクスを記録
        duration = time.time() - start_time
        http_requests_total.labels(
            method=request.method,
            endpoint=request.url.path,
            status=response.status_code
        ).inc()
        
        http_request_duration_seconds.labels(
            method=request.method,
            endpoint=request.url.path
        ).observe(duration)
        
        return response
    
    @app.get("/metrics")
    async def metrics():
        """Prometheusメトリクスエンドポイント"""
        return Response(
            generate_latest(),
            media_type=CONTENT_TYPE_LATEST
        )


def record_celery_task(task_name: str, status: str):
    """Celeryタスクメトリクスを記録"""
    celery_tasks_total.labels(task_name=task_name, status=status).inc()


def record_data_collection_job(status: str):
    """データ収集ジョブメトリクスを記録"""
    data_collection_jobs_total.labels(status=status).inc()


def record_api_rate_limit(api_name: str):
    """APIレートリミットメトリクスを記録"""
    api_rate_limit_hits.labels(api_name=api_name).inc()


def update_active_accounts_count(count: int):
    """アクティブアカウント数メトリクスを更新"""
    instagram_active_accounts.set(count) 