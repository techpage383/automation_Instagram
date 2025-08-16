"""
投稿とインサイトモデル
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON, Float
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class Post(Base):
    """Instagram投稿テーブル"""
    
    __tablename__ = "posts"
    
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("instagram_accounts.id"), nullable=False)
    
    # Instagram Graph API情報
    instagram_media_id = Column(String(100), unique=True, index=True, nullable=False)
    instagram_permalink = Column(String(500))
    
    # 投稿情報
    media_type = Column(String(50), nullable=False)  # IMAGE, VIDEO, CAROUSEL_ALBUM
    media_url = Column(String(500))
    thumbnail_url = Column(String(500))
    caption = Column(Text)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    
    # エンゲージメント情報
    like_count = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    shares_count = Column(Integer, default=0)
    saves_count = Column(Integer, default=0)
    
    # メタデータ
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # 追加情報（JSON形式）
    metadata = Column(JSON, default={})
    
    # リレーションシップ
    account = relationship("InstagramAccount", back_populates="posts")
    insights = relationship("PostInsight", back_populates="post", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Post(id={self.id}, media_id='{self.instagram_media_id}', media_type='{self.media_type}')>"


class PostInsight(Base):
    """投稿インサイトテーブル"""
    
    __tablename__ = "post_insights"
    
    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("posts.id"), nullable=False)
    
    # インサイト情報
    insight_type = Column(String(100), nullable=False)  # impressions, reach, engagement, etc.
    value = Column(Float, nullable=False)
    period = Column(String(50), default="lifetime")  # lifetime, day, week, month
    
    # メタデータ
    collected_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # リレーションシップ
    post = relationship("Post", back_populates="insights")
    
    def __repr__(self):
        return f"<PostInsight(id={self.id}, post_id={self.post_id}, type='{self.insight_type}', value={self.value})>" 