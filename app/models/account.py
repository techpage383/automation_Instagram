"""
Instagramアカウントモデル
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class InstagramAccount(Base):
    """Instagramアカウントテーブル"""
    
    __tablename__ = "instagram_accounts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Instagram Graph API情報
    instagram_business_account_id = Column(String(100), unique=True, index=True, nullable=False)
    instagram_username = Column(String(100), index=True, nullable=False)
    instagram_account_type = Column(String(50), default="BUSINESS")  # BUSINESS, CREATOR
    
    # アクセストークン情報
    access_token = Column(Text, nullable=False)
    token_type = Column(String(50), default="bearer")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    
    # アカウント情報
    account_name = Column(String(200))
    profile_picture_url = Column(String(500))
    biography = Column(Text)
    website = Column(String(500))
    followers_count = Column(Integer, default=0)
    follows_count = Column(Integer, default=0)
    media_count = Column(Integer, default=0)
    
    # 設定情報
    is_active = Column(Boolean, default=True)
    auto_collect_enabled = Column(Boolean, default=True)
    collection_interval = Column(Integer, default=3600)  # 秒
    
    # メタデータ
    last_collection_at = Column(DateTime(timezone=True))
    last_error_at = Column(DateTime(timezone=True))
    error_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # 追加設定（JSON形式）
    settings = Column(JSON, default={})
    
    # リレーションシップ
    user = relationship("User", back_populates="accounts")
    posts = relationship("Post", back_populates="account", cascade="all, delete-orphan")
    collection_jobs = relationship("DataCollectionJob", back_populates="account")
    
    def is_token_expired(self) -> bool:
        """アクセストークンの有効期限チェック"""
        from datetime import datetime, timezone
        return datetime.now(timezone.utc) >= self.expires_at
    
    def needs_refresh(self) -> bool:
        """トークンの更新が必要かチェック（1時間前）"""
        from datetime import datetime, timezone, timedelta
        refresh_threshold = self.expires_at - timedelta(hours=1)
        return datetime.now(timezone.utc) >= refresh_threshold
    
    def __repr__(self):
        return f"<InstagramAccount(id={self.id}, username='{self.instagram_username}', business_id='{self.instagram_business_account_id}')>" 