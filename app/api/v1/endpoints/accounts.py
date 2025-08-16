"""
アカウント管理エンドポイント
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.database import get_db
from app.models.account import InstagramAccount
from app.models.user import User
from app.core.auth import get_current_user

router = APIRouter()


class AccountCreate(BaseModel):
    """アカウント作成リクエスト"""
    instagram_business_account_id: str
    instagram_username: str
    access_token: str
    account_name: Optional[str] = None
    auto_collect_enabled: bool = True
    collection_interval: int = 3600


class AccountUpdate(BaseModel):
    """アカウント更新リクエスト"""
    account_name: Optional[str] = None
    auto_collect_enabled: Optional[bool] = None
    collection_interval: Optional[int] = None
    is_active: Optional[bool] = None


class AccountResponse(BaseModel):
    """アカウントレスポンス"""
    id: int
    instagram_business_account_id: str
    instagram_username: str
    account_name: Optional[str]
    instagram_account_type: str
    followers_count: int
    follows_count: int
    media_count: int
    is_active: bool
    auto_collect_enabled: bool
    collection_interval: int
    last_collection_at: Optional[str]
    error_count: int
    created_at: str
    
    class Config:
        from_attributes = True


@router.get("/", response_model=List[AccountResponse])
async def get_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """ユーザーのアカウント一覧を取得"""
    accounts = db.query(InstagramAccount).filter(
        InstagramAccount.user_id == current_user.id
    ).all()
    
    return accounts


@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """特定のアカウント情報を取得"""
    account = db.query(InstagramAccount).filter(
        InstagramAccount.id == account_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="アカウントが見つかりません"
        )
    
    return account


@router.post("/", response_model=AccountResponse)
async def create_account(
    account_data: AccountCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """新しいアカウントを追加"""
    # 既存のアカウントかチェック
    existing_account = db.query(InstagramAccount).filter(
        InstagramAccount.instagram_business_account_id == account_data.instagram_business_account_id
    ).first()
    
    if existing_account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="このアカウントは既に登録されています"
        )
    
    # 新しいアカウントを作成
    from datetime import datetime, timezone, timedelta
    
    account = InstagramAccount(
        user_id=current_user.id,
        instagram_business_account_id=account_data.instagram_business_account_id,
        instagram_username=account_data.instagram_username,
        access_token=account_data.access_token,
        account_name=account_data.account_name,
        auto_collect_enabled=account_data.auto_collect_enabled,
        collection_interval=account_data.collection_interval,
        expires_at=datetime.now(timezone.utc) + timedelta(days=60)  # 60日間有効
    )
    
    db.add(account)
    db.commit()
    db.refresh(account)
    
    return account


@router.put("/{account_id}", response_model=AccountResponse)
async def update_account(
    account_id: int,
    account_data: AccountUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """アカウント情報を更新"""
    account = db.query(InstagramAccount).filter(
        InstagramAccount.id == account_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="アカウントが見つかりません"
        )
    
    # 更新可能なフィールドを更新
    if account_data.account_name is not None:
        account.account_name = account_data.account_name
    if account_data.auto_collect_enabled is not None:
        account.auto_collect_enabled = account_data.auto_collect_enabled
    if account_data.collection_interval is not None:
        account.collection_interval = account_data.collection_interval
    if account_data.is_active is not None:
        account.is_active = account_data.is_active
    
    db.commit()
    db.refresh(account)
    
    return account


@router.delete("/{account_id}")
async def delete_account(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """アカウントを削除"""
    account = db.query(InstagramAccount).filter(
        InstagramAccount.id == account_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="アカウントが見つかりません"
        )
    
    db.delete(account)
    db.commit()
    
    return {"message": "アカウントが削除されました"}


@router.post("/{account_id}/refresh-token")
async def refresh_account_token(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """アカウントのトークンを更新"""
    account = db.query(InstagramAccount).filter(
        InstagramAccount.id == account_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="アカウントが見つかりません"
        )
    
    # トークン更新タスクを実行
    from app.tasks.token_refresh import refresh_single_account_token
    
    task = refresh_single_account_token.delay(account_id)
    
    return {
        "message": "トークン更新タスクが開始されました",
        "task_id": task.id
    }


@router.get("/{account_id}/status")
async def get_account_status(
    account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """アカウントの状態を取得"""
    account = db.query(InstagramAccount).filter(
        InstagramAccount.id == account_id,
        InstagramAccount.user_id == current_user.id
    ).first()
    
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="アカウントが見つかりません"
        )
    
    return {
        "account_id": account.id,
        "username": account.instagram_username,
        "is_active": account.is_active,
        "auto_collect_enabled": account.auto_collect_enabled,
        "last_collection_at": account.last_collection_at.isoformat() if account.last_collection_at else None,
        "error_count": account.error_count,
        "last_error_at": account.last_error_at.isoformat() if account.last_error_at else None,
        "token_expires_at": account.expires_at.isoformat(),
        "token_needs_refresh": account.needs_refresh()
    } 