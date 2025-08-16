"""
データ収集エンドポイント
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.database import get_db
from app.models.user import User
from app.models.collection import DataCollectionJob, JobStatus, JobType
from app.core.auth import get_current_user
from app.tasks.data_collection import collect_account_posts, collect_post_insights, collect_all_accounts_data

router = APIRouter()


class CollectionRequest(BaseModel):
    """データ収集リクエスト"""
    account_id: Optional[int] = None
    collect_posts: bool = True
    collect_insights: bool = True


class JobResponse(BaseModel):
    """ジョブレスポンス"""
    id: int
    job_type: str
    status: str
    started_at: Optional[str]
    completed_at: Optional[str]
    duration_seconds: Optional[int]
    total_items: int
    processed_items: int
    failed_items: int
    error_message: Optional[str]
    
    class Config:
        from_attributes = True


@router.post("/start")
async def start_data_collection(
    request: CollectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """データ収集を開始"""
    tasks = []
    
    if request.account_id:
        # 特定のアカウントのデータ収集
        if request.collect_posts:
            task = collect_account_posts.delay(request.account_id, current_user.id)
            tasks.append({
                "type": "posts_collection",
                "task_id": task.id,
                "account_id": request.account_id
            })
        
        if request.collect_insights:
            task = collect_post_insights.delay(request.account_id, current_user.id)
            tasks.append({
                "type": "insights_collection",
                "task_id": task.id,
                "account_id": request.account_id
            })
    else:
        # 全アカウントのデータ収集
        task = collect_all_accounts_data.delay()
        tasks.append({
            "type": "all_accounts_collection",
            "task_id": task.id
        })
    
    return {
        "message": "データ収集タスクが開始されました",
        "tasks": tasks
    }


@router.get("/status", response_model=List[JobResponse])
async def get_collection_status(
    account_id: Optional[int] = None,
    status: Optional[str] = None,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """データ収集状況を取得"""
    query = db.query(DataCollectionJob).filter(
        DataCollectionJob.user_id == current_user.id
    )
    
    if account_id:
        query = query.filter(DataCollectionJob.account_id == account_id)
    
    if status:
        try:
            job_status = JobStatus(status)
            query = query.filter(DataCollectionJob.status == job_status)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="無効なステータスです"
            )
    
    jobs = query.order_by(DataCollectionJob.created_at.desc()).limit(limit).all()
    
    return jobs


@router.get("/{job_id}", response_model=JobResponse)
async def get_job_detail(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """特定のジョブ詳細を取得"""
    job = db.query(DataCollectionJob).filter(
        DataCollectionJob.id == job_id,
        DataCollectionJob.user_id == current_user.id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ジョブが見つかりません"
        )
    
    return job


@router.post("/{job_id}/retry")
async def retry_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """失敗したジョブをリトライ"""
    job = db.query(DataCollectionJob).filter(
        DataCollectionJob.id == job_id,
        DataCollectionJob.user_id == current_user.id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ジョブが見つかりません"
        )
    
    if not job.can_retry():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="このジョブはリトライできません"
        )
    
    # ジョブタイプに応じてタスクを再実行
    if job.job_type == JobType.POSTS_COLLECTION:
        task = collect_account_posts.delay(job.account_id, current_user.id)
    elif job.job_type == JobType.INSIGHTS_COLLECTION:
        task = collect_post_insights.delay(job.account_id, current_user.id)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="サポートされていないジョブタイプです"
        )
    
    return {
        "message": "ジョブのリトライが開始されました",
        "task_id": task.id
    }


@router.delete("/{job_id}")
async def cancel_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """実行中のジョブをキャンセル"""
    job = db.query(DataCollectionJob).filter(
        DataCollectionJob.id == job_id,
        DataCollectionJob.user_id == current_user.id
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ジョブが見つかりません"
        )
    
    if not job.is_running():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="実行中のジョブのみキャンセルできます"
        )
    
    # ジョブステータスをキャンセルに変更
    job.status = JobStatus.CANCELLED
    job.completed_at = job.completed_at or job.started_at
    db.commit()
    
    return {"message": "ジョブがキャンセルされました"}


@router.get("/stats/summary")
async def get_collection_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """データ収集統計を取得"""
    from datetime import datetime, timezone, timedelta
    
    # 最近24時間の統計
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    
    total_jobs = db.query(DataCollectionJob).filter(
        DataCollectionJob.user_id == current_user.id,
        DataCollectionJob.created_at >= yesterday
    ).count()
    
    completed_jobs = db.query(DataCollectionJob).filter(
        DataCollectionJob.user_id == current_user.id,
        DataCollectionJob.created_at >= yesterday,
        DataCollectionJob.status == JobStatus.COMPLETED
    ).count()
    
    failed_jobs = db.query(DataCollectionJob).filter(
        DataCollectionJob.user_id == current_user.id,
        DataCollectionJob.created_at >= yesterday,
        DataCollectionJob.status == JobStatus.FAILED
    ).count()
    
    running_jobs = db.query(DataCollectionJob).filter(
        DataCollectionJob.user_id == current_user.id,
        DataCollectionJob.status == JobStatus.RUNNING
    ).count()
    
    # 成功率を計算
    success_rate = (completed_jobs / total_jobs * 100) if total_jobs > 0 else 0
    
    return {
        "period": "24時間",
        "total_jobs": total_jobs,
        "completed_jobs": completed_jobs,
        "failed_jobs": failed_jobs,
        "running_jobs": running_jobs,
        "success_rate": round(success_rate, 2)
    } 