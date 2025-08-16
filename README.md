# Instagram Graph API 複数アカウント管理システム

## プロジェクト概要

Instagram Graph APIを活用した複数アカウントの投稿・インサイト情報を自動取得し、GoogleスプレッドシートとBIツールに連動させる高可用性システムです。

### 主要機能
- **複数アカウント管理**: 複数のInstagramビジネスアカウントを一元管理
- **自動データ収集**: 投稿データ、インサイト、エンゲージメント情報の自動取得
- **レートリミット対策**: キュー管理方式によるAPI呼び出しの分散処理
- **認証自動更新**: OAuth 2.0リフレッシュトークンの自動更新機構
- **データ連携**: GoogleスプレッドシートとBIツールへの自動データ同期
- **24時間稼働**: 高可用性を実現する監視・復旧機能

### 技術スタック
- **バックエンド**: Python 3.9+, FastAPI, Celery
- **データベース**: PostgreSQL, Redis
- **認証**: OAuth 2.0, JWT
- **キュー管理**: Redis + Celery
- **監視**: Prometheus + Grafana
- **コンテナ**: Docker, Docker Compose
- **CI/CD**: GitHub Actions

## システムアーキテクチャ

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Instagram     │    │   Google Sheets │    │   BI Tools      │
│   Graph API     │    │   API           │    │   (Tableau,     │
│                 │    │                 │    │    Power BI)    │
└─────────┬───────┘    └─────────┬───────┘    └─────────┬───────┘
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
                    ┌─────────────▼─────────────┐
                    │    API Gateway            │
                    │    (FastAPI)              │
                    └─────────────┬─────────────┘
                                  │
                    ┌─────────────▼─────────────┐
                    │    Authentication         │
                    │    Service                │
                    │    (OAuth 2.0 + JWT)      │
                    └─────────────┬─────────────┘
                                  │
                    ┌─────────────▼─────────────┐
                    │    Queue Manager          │
                    │    (Redis + Celery)       │
                    └─────────────┬─────────────┘
                                  │
                    ┌─────────────▼─────────────┐
                    │    Data Processing        │
                    │    Workers                │
                    └─────────────┬─────────────┘
                                  │
                    ┌─────────────▼─────────────┐
                    │    Database               │
                    │    (PostgreSQL)           │
                    └───────────────────────────┘
```

## セットアップ手順

### 前提条件
- Python 3.9以上
- Docker & Docker Compose
- PostgreSQL
- Redis

### 1. リポジトリのクローン
```bash
git clone <repository-url>
cd instagram-api-manager
```

### 2. 環境変数の設定
```bash
cp .env.example .env
# .envファイルを編集して必要な設定を行う
```

### 3. Docker Composeでの起動
```bash
docker-compose up -d
```

### 4. データベースマイグレーション
```bash
docker-compose exec api alembic upgrade head
```

### 5. 初期データの投入
```bash
docker-compose exec api python scripts/init_data.py
```

## 使用方法

### API エンドポイント

#### アカウント管理
- `GET /api/v1/accounts` - アカウント一覧取得
- `POST /api/v1/accounts` - 新規アカウント追加
- `PUT /api/v1/accounts/{account_id}` - アカウント情報更新
- `DELETE /api/v1/accounts/{account_id}` - アカウント削除

#### データ収集
- `POST /api/v1/collect/start` - データ収集開始
- `GET /api/v1/collect/status` - 収集状況確認
- `GET /api/v1/data/posts` - 投稿データ取得
- `GET /api/v1/data/insights` - インサイトデータ取得

#### 認証管理
- `POST /api/v1/auth/login` - ログイン
- `POST /api/v1/auth/refresh` - トークン更新
- `POST /api/v1/auth/logout` - ログアウト

## 監視・ログ

### Prometheus メトリクス
- API呼び出し回数
- レスポンス時間
- エラー率
- キュー待機時間

### Grafana ダッシュボード
- システム全体の稼働状況
- データ収集状況
- エラー監視
- パフォーマンス指標

## トラブルシューティング

### よくある問題

1. **APIレートリミットエラー**
   - キューの設定を確認
   - リトライ間隔の調整

2. **認証エラー**
   - リフレッシュトークンの有効性確認
   - OAuth設定の見直し

3. **データベース接続エラー**
   - 接続設定の確認
   - マイグレーションの実行

## ライセンス

MIT License

## 貢献

プルリクエストやイシューの報告を歓迎します。 