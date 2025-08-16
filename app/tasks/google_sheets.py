"""
Googleスプレッドシート連携タスク
"""

from typing import Dict, Any, Optional
from datetime import datetime, timezone
import structlog

from app.celery_app import celery_app
from app.services.google_sheets import google_sheets_service

logger = structlog.get_logger()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=300)
def sync_all_data_to_sheets(self, spreadsheet_id: Optional[str] = None) -> Dict[str, Any]:
    """全データをGoogleスプレッドシートに同期"""
    try:
        logger.info("Googleスプレッドシートへのデータ同期を開始します")
        
        # スプレッドシートIDが指定されていない場合は新規作成
        if not spreadsheet_id:
            title = f"Instagram API Manager Data - {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}"
            spreadsheet_id = google_sheets_service.create_spreadsheet(title)
            logger.info(f"新しいスプレッドシートを作成しました: {spreadsheet_id}")
        
        results = {
            "spreadsheet_id": spreadsheet_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sheets": {}
        }
        
        # 投稿データの同期
        try:
            success = google_sheets_service.export_posts_data(spreadsheet_id)
            results["sheets"]["posts"] = {
                "status": "success" if success else "failed",
                "message": "投稿データの同期が完了しました" if success else "投稿データの同期に失敗しました"
            }
            logger.info("投稿データの同期が完了しました")
        except Exception as e:
            logger.error(f"投稿データ同期エラー: {e}")
            results["sheets"]["posts"] = {
                "status": "error",
                "message": str(e)
            }
        
        # インサイトデータの同期
        try:
            success = google_sheets_service.export_insights_data(spreadsheet_id)
            results["sheets"]["insights"] = {
                "status": "success" if success else "failed",
                "message": "インサイトデータの同期が完了しました" if success else "インサイトデータの同期に失敗しました"
            }
            logger.info("インサイトデータの同期が完了しました")
        except Exception as e:
            logger.error(f"インサイトデータ同期エラー: {e}")
            results["sheets"]["insights"] = {
                "status": "error",
                "message": str(e)
            }
        
        # アカウント情報の同期
        try:
            success = google_sheets_service.export_accounts_data(spreadsheet_id)
            results["sheets"]["accounts"] = {
                "status": "success" if success else "failed",
                "message": "アカウント情報の同期が完了しました" if success else "アカウント情報の同期に失敗しました"
            }
            logger.info("アカウント情報の同期が完了しました")
        except Exception as e:
            logger.error(f"アカウント情報同期エラー: {e}")
            results["sheets"]["accounts"] = {
                "status": "error",
                "message": str(e)
            }
        
        # 成功したシート数をカウント
        success_count = sum(1 for sheet in results["sheets"].values() if sheet["status"] == "success")
        total_count = len(results["sheets"])
        
        results["summary"] = {
            "total_sheets": total_count,
            "success_count": success_count,
            "failed_count": total_count - success_count
        }
        
        logger.info(f"Googleスプレッドシートへのデータ同期が完了しました", **results["summary"])
        
        return {
            "status": "success",
            **results
        }
        
    except Exception as e:
        logger.error(f"Googleスプレッドシート同期タスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def sync_account_data_to_sheets(self, account_id: int, spreadsheet_id: str) -> Dict[str, Any]:
    """特定アカウントのデータをGoogleスプレッドシートに同期"""
    try:
        logger.info(f"アカウント {account_id} のデータをGoogleスプレッドシートに同期します")
        
        results = {
            "account_id": account_id,
            "spreadsheet_id": spreadsheet_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sheets": {}
        }
        
        # 投稿データの同期
        try:
            success = google_sheets_service.export_posts_data(spreadsheet_id, account_id)
            results["sheets"]["posts"] = {
                "status": "success" if success else "failed",
                "message": "投稿データの同期が完了しました" if success else "投稿データの同期に失敗しました"
            }
        except Exception as e:
            logger.error(f"アカウント {account_id} の投稿データ同期エラー: {e}")
            results["sheets"]["posts"] = {
                "status": "error",
                "message": str(e)
            }
        
        # インサイトデータの同期
        try:
            success = google_sheets_service.export_insights_data(spreadsheet_id, account_id)
            results["sheets"]["insights"] = {
                "status": "success" if success else "failed",
                "message": "インサイトデータの同期が完了しました" if success else "インサイトデータの同期に失敗しました"
            }
        except Exception as e:
            logger.error(f"アカウント {account_id} のインサイトデータ同期エラー: {e}")
            results["sheets"]["insights"] = {
                "status": "error",
                "message": str(e)
            }
        
        # 成功したシート数をカウント
        success_count = sum(1 for sheet in results["sheets"].values() if sheet["status"] == "success")
        total_count = len(results["sheets"])
        
        results["summary"] = {
            "total_sheets": total_count,
            "success_count": success_count,
            "failed_count": total_count - success_count
        }
        
        logger.info(f"アカウント {account_id} のデータ同期が完了しました", **results["summary"])
        
        return {
            "status": "success",
            **results
        }
        
    except Exception as e:
        logger.error(f"アカウント {account_id} のGoogleスプレッドシート同期タスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)


@celery_app.task
def create_new_spreadsheet(title: str) -> Dict[str, Any]:
    """新しいGoogleスプレッドシートを作成"""
    try:
        logger.info(f"新しいGoogleスプレッドシートを作成します: {title}")
        
        spreadsheet_id = google_sheets_service.create_spreadsheet(title)
        
        logger.info(f"新しいGoogleスプレッドシートが作成されました: {spreadsheet_id}")
        
        return {
            "status": "success",
            "spreadsheet_id": spreadsheet_id,
            "title": title,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Googleスプレッドシート作成タスクが失敗しました: {e}")
        
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def export_posts_to_sheets(self, spreadsheet_id: str, account_id: Optional[int] = None) -> Dict[str, Any]:
    """投稿データをGoogleスプレッドシートにエクスポート"""
    try:
        logger.info("投稿データをGoogleスプレッドシートにエクスポートします")
        
        success = google_sheets_service.export_posts_data(spreadsheet_id, account_id)
        
        if success:
            logger.info("投稿データのエクスポートが完了しました")
            return {
                "status": "success",
                "spreadsheet_id": spreadsheet_id,
                "account_id": account_id,
                "message": "投稿データのエクスポートが完了しました",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            logger.error("投稿データのエクスポートに失敗しました")
            raise Exception("投稿データのエクスポートに失敗しました")
        
    except Exception as e:
        logger.error(f"投稿データエクスポートタスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def export_insights_to_sheets(self, spreadsheet_id: str, account_id: Optional[int] = None) -> Dict[str, Any]:
    """インサイトデータをGoogleスプレッドシートにエクスポート"""
    try:
        logger.info("インサイトデータをGoogleスプレッドシートにエクスポートします")
        
        success = google_sheets_service.export_insights_data(spreadsheet_id, account_id)
        
        if success:
            logger.info("インサイトデータのエクスポートが完了しました")
            return {
                "status": "success",
                "spreadsheet_id": spreadsheet_id,
                "account_id": account_id,
                "message": "インサイトデータのエクスポートが完了しました",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            logger.error("インサイトデータのエクスポートに失敗しました")
            raise Exception("インサイトデータのエクスポートに失敗しました")
        
    except Exception as e:
        logger.error(f"インサイトデータエクスポートタスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def export_accounts_to_sheets(self, spreadsheet_id: str) -> Dict[str, Any]:
    """アカウント情報をGoogleスプレッドシートにエクスポート"""
    try:
        logger.info("アカウント情報をGoogleスプレッドシートにエクスポートします")
        
        success = google_sheets_service.export_accounts_data(spreadsheet_id)
        
        if success:
            logger.info("アカウント情報のエクスポートが完了しました")
            return {
                "status": "success",
                "spreadsheet_id": spreadsheet_id,
                "message": "アカウント情報のエクスポートが完了しました",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            logger.error("アカウント情報のエクスポートに失敗しました")
            raise Exception("アカウント情報のエクスポートに失敗しました")
        
    except Exception as e:
        logger.error(f"アカウント情報エクスポートタスクが失敗しました: {e}")
        
        # リトライ
        raise self.retry(exc=e) 