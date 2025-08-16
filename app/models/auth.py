"""
認証関連モデル
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class RefreshToken(Base):
    """リフレッシュトークンテーブル"""
    
    __tablename__ = "refresh_tokens"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # トークン情報
    token = Column(String(255), unique=True, index=True, nullable=False)
    is_revoked = Column(Boolean, default=False)
    
    # 有効期限
    expires_at = Column(DateTime(timezone=True), nullable=False)
    
    # メタデータ
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used_at = Column(DateTime(timezone=True))
    
    # リレーションシップ
    user = relationship("User")
    
    def is_expired(self) -> bool:
        """トークンの有効期限チェック"""
        from datetime import datetime, timezone
        return datetime.now(timezone.utc) >= self.expires_at
    
    def is_valid(self) -> bool:
        """トークンが有効かチェック"""
        return not self.is_revoked and not self.is_expired()
    
    def __repr__(self):
        return f"<RefreshToken(id={self.id}, user_id={self.user_id}, revoked={self.is_revoked})>" 