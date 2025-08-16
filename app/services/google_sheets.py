"""
Googleスプレッドシート連携サービス
"""

import pandas as pd
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import structlog
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.account import InstagramAccount
from app.models.post import Post, PostInsight

logger = structlog.get_logger()


class GoogleSheetsService:
    """Googleスプレッドシート連携サービス"""
    
    def __init__(self):
        self.credentials = None
        self.service = None
        self._initialize_service()
    
    def _initialize_service(self):
        """Google Sheets APIサービスの初期化"""
        try:
            if settings.GOOGLE_CREDENTIALS_FILE:
                # サービスアカウントキーファイルから認証
                self.credentials = Credentials.from_service_account_file(
                    settings.GOOGLE_CREDENTIALS_FILE,
                    scopes=settings.GOOGLE_SHEETS_SCOPES
                )
            else:
                # 環境変数から認証情報を取得
                import json
                import os
                
                credentials_json = os.getenv("GOOGLE_CREDENTIALS_JSON")
                if credentials_json:
                    credentials_info = json.loads(credentials_json)
                    self.credentials = Credentials.from_service_account_info(
                        credentials_info,
                        scopes=settings.GOOGLE_SHEETS_SCOPES
                    )
                else:
                    raise ValueError("Google認証情報が設定されていません")
            
            self.service = build('sheets', 'v4', credentials=self.credentials)
            logger.info("Google Sheets APIサービスが初期化されました")
            
        except Exception as e:
            logger.error(f"Google Sheets APIサービス初期化エラー: {e}")
            raise
    
    def create_spreadsheet(self, title: str) -> str:
        """新しいスプレッドシートを作成"""
        try:
            spreadsheet_body = {
                'properties': {
                    'title': title
                },
                'sheets': [
                    {
                        'properties': {
                            'title': '投稿データ',
                            'gridProperties': {
                                'rowCount': 1000,
                                'columnCount': 20
                            }
                        }
                    },
                    {
                        'properties': {
                            'title': 'インサイトデータ',
                            'gridProperties': {
                                'rowCount': 1000,
                                'columnCount': 15
                            }
                        }
                    },
                    {
                        'properties': {
                            'title': 'アカウント情報',
                            'gridProperties': {
                                'rowCount': 100,
                                'columnCount': 15
                            }
                        }
                    }
                ]
            }
            
            spreadsheet = self.service.spreadsheets().create(
                body=spreadsheet_body
            ).execute()
            
            spreadsheet_id = spreadsheet['spreadsheetId']
            logger.info(f"スプレッドシートが作成されました: {spreadsheet_id}")
            
            return spreadsheet_id
            
        except HttpError as e:
            logger.error(f"スプレッドシート作成エラー: {e}")
            raise
    
    def update_sheet_data(self, spreadsheet_id: str, sheet_name: str, data: List[List[Any]]) -> bool:
        """シートデータを更新"""
        try:
            # 既存のデータをクリア
            range_name = f"{sheet_name}!A:Z"
            self.service.spreadsheets().values().clear(
                spreadsheetId=spreadsheet_id,
                range=range_name
            ).execute()
            
            # 新しいデータを書き込み
            body = {
                'values': data
            }
            
            self.service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=f"{sheet_name}!A1",
                valueInputOption='RAW',
                body=body
            ).execute()
            
            logger.info(f"シート {sheet_name} のデータが更新されました")
            return True
            
        except HttpError as e:
            logger.error(f"シートデータ更新エラー: {e}")
            return False
    
    def append_sheet_data(self, spreadsheet_id: str, sheet_name: str, data: List[List[Any]]) -> bool:
        """シートにデータを追加"""
        try:
            body = {
                'values': data
            }
            
            self.service.spreadsheets().values().append(
                spreadsheetId=spreadsheet_id,
                range=f"{sheet_name}!A:A",
                valueInputOption='RAW',
                insertDataOption='INSERT_ROWS',
                body=body
            ).execute()
            
            logger.info(f"シート {sheet_name} にデータが追加されました")
            return True
            
        except HttpError as e:
            logger.error(f"シートデータ追加エラー: {e}")
            return False
    
    def format_sheet(self, spreadsheet_id: str, sheet_name: str) -> bool:
        """シートのフォーマットを設定"""
        try:
            requests = [
                # ヘッダー行のフォーマット
                {
                    'repeatCell': {
                        'range': {
                            'sheetId': self._get_sheet_id(spreadsheet_id, sheet_name),
                            'startRowIndex': 0,
                            'endRowIndex': 1
                        },
                        'cell': {
                            'userEnteredFormat': {
                                'backgroundColor': {
                                    'red': 0.2,
                                    'green': 0.6,
                                    'blue': 0.9
                                },
                                'textFormat': {
                                    'bold': True,
                                    'foregroundColor': {
                                        'red': 1.0,
                                        'green': 1.0,
                                        'blue': 1.0
                                    }
                                }
                            }
                        },
                        'fields': 'userEnteredFormat(backgroundColor,textFormat)'
                    }
                },
                # 列幅の自動調整
                {
                    'autoResizeDimensions': {
                        'dimensions': {
                            'sheetId': self._get_sheet_id(spreadsheet_id, sheet_name),
                            'dimension': 'COLUMNS',
                            'startIndex': 0,
                            'endIndex': 20
                        }
                    }
                }
            ]
            
            self.service.spreadsheets().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body={'requests': requests}
            ).execute()
            
            logger.info(f"シート {sheet_name} のフォーマットが設定されました")
            return True
            
        except HttpError as e:
            logger.error(f"シートフォーマットエラー: {e}")
            return False
    
    def _get_sheet_id(self, spreadsheet_id: str, sheet_name: str) -> int:
        """シートIDを取得"""
        try:
            spreadsheet = self.service.spreadsheets().get(
                spreadsheetId=spreadsheet_id
            ).execute()
            
            for sheet in spreadsheet['sheets']:
                if sheet['properties']['title'] == sheet_name:
                    return sheet['properties']['sheetId']
            
            raise ValueError(f"シート {sheet_name} が見つかりません")
            
        except HttpError as e:
            logger.error(f"シートID取得エラー: {e}")
            raise
    
    def export_posts_data(self, spreadsheet_id: str, account_id: Optional[int] = None) -> bool:
        """投稿データをエクスポート"""
        try:
            db = SessionLocal()
            
            # 投稿データを取得
            query = db.query(Post).join(InstagramAccount)
            if account_id:
                query = query.filter(Post.account_id == account_id)
            
            posts = query.all()
            
            # データフレームに変換
            data = []
            headers = [
                '投稿ID', 'アカウント名', 'メディアID', 'メディアタイプ', 'キャプション',
                '投稿日時', 'いいね数', 'コメント数', 'シェア数', '保存数',
                'メディアURL', 'サムネイルURL', 'パーマリンク'
            ]
            data.append(headers)
            
            for post in posts:
                row = [
                    post.id,
                    post.account.instagram_username,
                    post.instagram_media_id,
                    post.media_type,
                    post.caption or '',
                    post.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                    post.like_count,
                    post.comments_count,
                    post.shares_count,
                    post.saves_count,
                    post.media_url or '',
                    post.thumbnail_url or '',
                    post.instagram_permalink or ''
                ]
                data.append(row)
            
            # スプレッドシートに書き込み
            success = self.update_sheet_data(spreadsheet_id, '投稿データ', data)
            
            if success:
                self.format_sheet(spreadsheet_id, '投稿データ')
            
            db.close()
            return success
            
        except Exception as e:
            logger.error(f"投稿データエクスポートエラー: {e}")
            return False
    
    def export_insights_data(self, spreadsheet_id: str, account_id: Optional[int] = None) -> bool:
        """インサイトデータをエクスポート"""
        try:
            db = SessionLocal()
            
            # インサイトデータを取得
            query = db.query(PostInsight).join(Post).join(InstagramAccount)
            if account_id:
                query = query.filter(Post.account_id == account_id)
            
            insights = query.all()
            
            # データフレームに変換
            data = []
            headers = [
                'インサイトID', '投稿ID', 'アカウント名', 'インサイトタイプ',
                '値', '期間', '収集日時'
            ]
            data.append(headers)
            
            for insight in insights:
                row = [
                    insight.id,
                    insight.post_id,
                    insight.post.account.instagram_username,
                    insight.insight_type,
                    insight.value,
                    insight.period,
                    insight.collected_at.strftime('%Y-%m-%d %H:%M:%S')
                ]
                data.append(row)
            
            # スプレッドシートに書き込み
            success = self.update_sheet_data(spreadsheet_id, 'インサイトデータ', data)
            
            if success:
                self.format_sheet(spreadsheet_id, 'インサイトデータ')
            
            db.close()
            return success
            
        except Exception as e:
            logger.error(f"インサイトデータエクスポートエラー: {e}")
            return False
    
    def export_accounts_data(self, spreadsheet_id: str) -> bool:
        """アカウント情報をエクスポート"""
        try:
            db = SessionLocal()
            
            # アカウントデータを取得
            accounts = db.query(InstagramAccount).all()
            
            # データフレームに変換
            data = []
            headers = [
                'アカウントID', 'ユーザーID', 'Instagramユーザー名', 'アカウント名',
                'アカウントタイプ', 'フォロワー数', 'フォロー数', '投稿数',
                'ウェブサイト', '自己紹介', '最終収集日時', 'エラー回数',
                'アクティブ', '自動収集有効'
            ]
            data.append(headers)
            
            for account in accounts:
                row = [
                    account.id,
                    account.user_id,
                    account.instagram_username,
                    account.account_name or '',
                    account.instagram_account_type,
                    account.followers_count,
                    account.follows_count,
                    account.media_count,
                    account.website or '',
                    account.biography or '',
                    account.last_collection_at.strftime('%Y-%m-%d %H:%M:%S') if account.last_collection_at else '',
                    account.error_count,
                    'はい' if account.is_active else 'いいえ',
                    'はい' if account.auto_collect_enabled else 'いいえ'
                ]
                data.append(row)
            
            # スプレッドシートに書き込み
            success = self.update_sheet_data(spreadsheet_id, 'アカウント情報', data)
            
            if success:
                self.format_sheet(spreadsheet_id, 'アカウント情報')
            
            db.close()
            return success
            
        except Exception as e:
            logger.error(f"アカウントデータエクスポートエラー: {e}")
            return False


# シングルトンインスタンス
google_sheets_service = GoogleSheetsService() 