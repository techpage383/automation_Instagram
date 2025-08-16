#!/usr/bin/env python3
"""
初期データ投入スクリプト
"""

import asyncio
import sys
import os
from datetime import datetime, timezone, timedelta

# プロジェクトルートをパスに追加
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal, init_db
from app.models.user import User
from app.models.account import InstagramAccount
from app.core.auth import get_password_hash


async def create_initial_data():
    """初期データを作成"""
    db = SessionLocal()
    
    try:
        # 管理者ユーザーの作成
        admin_user = User(
            username="admin",
            email="admin@example.com",
            hashed_password=get_password_hash("admin123"),
            full_name="システム管理者",
            is_active=True,
            is_superuser=True
        )
        
        # 既存の管理者ユーザーをチェック
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if not existing_admin:
            db.add(admin_user)
            print("管理者ユーザーを作成しました")
        else:
            print("管理者ユーザーは既に存在します")
        
        # テストユーザーの作成
        test_user = User(
            username="testuser",
            email="test@example.com",
            hashed_password=get_password_hash("test123"),
            full_name="テストユーザー",
            is_active=True,
            is_superuser=False
        )
        
        existing_test = db.query(User).filter(User.username == "testuser").first()
        if not existing_test:
            db.add(test_user)
            print("テストユーザーを作成しました")
        else:
            print("テストユーザーは既に存在します")
        
        db.commit()
        
        # テスト用Instagramアカウントの作成（管理者ユーザー用）
        if not existing_admin:
            test_account = InstagramAccount(
                user_id=admin_user.id,
                instagram_business_account_id="test_business_id_123",
                instagram_username="test_instagram_account",
                access_token="test_access_token",
                account_name="テストInstagramアカウント",
                instagram_account_type="BUSINESS",
                followers_count=1000,
                follows_count=500,
                media_count=50,
                is_active=True,
                auto_collect_enabled=True,
                collection_interval=3600,
                expires_at=datetime.now(timezone.utc) + timedelta(days=60)
            )
            
            db.add(test_account)
            print("テストInstagramアカウントを作成しました")
        
        db.commit()
        print("初期データの作成が完了しました")
        
    except Exception as e:
        print(f"初期データ作成エラー: {e}")
        db.rollback()
        raise
    finally:
        db.close()


async def main():
    """メイン関数"""
    print("Instagram API Manager 初期データ作成を開始します...")
    
    try:
        # データベースの初期化
        await init_db()
        print("データベースの初期化が完了しました")
        
        # 初期データの作成
        await create_initial_data()
        
        print("\n=== 初期データ作成完了 ===")
        print("管理者ユーザー:")
        print("  ユーザー名: admin")
        print("  パスワード: admin123")
        print("  メール: admin@example.com")
        print("\nテストユーザー:")
        print("  ユーザー名: testuser")
        print("  パスワード: test123")
        print("  メール: test@example.com")
        print("\nシステムを起動するには:")
        print("  docker-compose up -d")
        print("\nAPIドキュメント:")
        print("  http://localhost:8000/docs")
        
    except Exception as e:
        print(f"初期化エラー: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main()) 