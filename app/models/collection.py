"""
データ収集ジョブモデル
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class JobStatus(enum.Enum):
    """ジョブステータス"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(enum.Enum):
    """ジョブタイプ"""
    POSTS_COLLECTION = "posts_collection"
    INSIGHTS_COLLECTION = "insights_collection"
    ACCOUNT_UPDATE = "account_update"
    TOKEN_REFRESH = "token_refresh"


class DataCollectionJob(Base):
    """データ収集ジョブテーブル"""
    
    __tablename__ = "data_collection_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    account_id = Column(Integer, ForeignKey("instagram_accounts.id"), nullable=False)
    
    # ジョブ情報
    job_type = Column(Enum(JobType), nullable=False)
    status = Column(Enum(JobStatus), default=JobStatus.PENDING, nullable=False)
    priority = Column(Integer, default=0)  # 優先度（数値が大きいほど優先）
    
    # 実行情報
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    duration_seconds = Column(Integer)
    
    # 結果情報
    total_items = Column(Integer, default=0)
    processed_items = Column(Integer, default=0)
    failed_items = Column(Integer, default=0)
    
    # エラー情報
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    
    # メタデータ
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # 追加情報（JSON形式）
    parameters = Column(JSON, default={})
    result_data = Column(JSON, default={})
    
    # リレーションシップ
    user = relationship("User", back_populates="collection_jobs")
    account = relationship("InstagramAccount", back_populates="collection_jobs")
    
    def is_running(self) -> bool:
        """ジョブが実行中かチェック"""
        return self.status == JobStatus.RUNNING
    
    def is_completed(self) -> bool:
        """ジョブが完了しているかチェック"""
        return self.status == JobStatus.COMPLETED
    
    def is_failed(self) -> bool:
        """ジョブが失敗しているかチェック"""
        return self.status == JobStatus.FAILED
    
    def can_retry(self) -> bool:
        """リトライ可能かチェック"""
        return self.retry_count < self.max_retries and self.status == JobStatus.FAILED
    
    def __repr__(self):
        return f"<DataCollectionJob(id={self.id}, type='{self.job_type.value}', status='{self.status.value}')>" 