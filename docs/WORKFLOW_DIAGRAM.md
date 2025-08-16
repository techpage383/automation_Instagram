# Instagram API Manager ワークフロー図

## 1. システム全体ワークフロー

```mermaid
graph TB
    A[ユーザー] --> B[FastAPI Gateway]
    B --> C[認証サービス]
    C --> D[アカウント管理]
    D --> E[データ収集スケジューラー]
    E --> F[Redis Queue]
    F --> G[Celery Workers]
    G --> H[Instagram Graph API]
    H --> I[データベース]
    I --> J[Google Sheets API]
    J --> K[BI Tools]
    
    L[Prometheus] --> M[Grafana Dashboard]
    N[監視システム] --> L
    O[ログシステム] --> N
```

## 2. データ収集ワークフロー

```mermaid
sequenceDiagram
    participant S as スケジューラー
    participant Q as Redis Queue
    participant W as Celery Worker
    participant T as Token Manager
    participant I as Instagram API
    participant D as Database
    participant M as Monitoring

    S->>Q: データ収集タスク追加
    Q->>W: タスク取得
    W->>T: トークン有効性チェック
    alt トークン期限切れ
        T->>T: トークン自動更新
    end
    W->>I: API呼び出し
    alt レートリミット
        I->>W: 429エラー
        W->>W: 待機・リトライ
    end
    I->>W: データ応答
    W->>D: データ保存
    W->>M: メトリクス記録
    W->>Q: タスク完了
```

## 3. 認証更新ワークフロー

```mermaid
flowchart TD
    A[定期チェック開始] --> B{トークン期限切れ?}
    B -->|No| C[次のチェックまで待機]
    B -->|Yes| D[更新タスク実行]
    D --> E[現在のトークンで長期トークン取得]
    E --> F{取得成功?}
    F -->|No| G[エラーログ記録]
    F -->|Yes| H[新しいトークン保存]
    H --> I[アカウント状態更新]
    I --> J[更新完了ログ]
    G --> K[手動対応が必要]
```

## 4. エラーハンドリングワークフロー

```mermaid
flowchart TD
    A[API呼び出し] --> B{成功?}
    B -->|Yes| C[データ処理]
    B -->|No| D{エラータイプ判定}
    D -->|認証エラー| E[トークン更新]
    D -->|レートリミット| F[待機・リトライ]
    D -->|ネットワークエラー| G[指数バックオフ]
    D -->|その他| H[エラーログ]
    
    E --> I{更新成功?}
    I -->|Yes| A
    I -->|No| J[アカウント無効化]
    
    F --> K{リトライ回数制限?}
    K -->|No| A
    K -->|Yes| L[タスク失敗]
    
    G --> M{最大リトライ?}
    M -->|No| A
    M -->|Yes| L
    
    C --> N[データベース保存]
    H --> O[監視システム通知]
    L --> P[失敗タスク記録]
```

## 5. 監視・アラートワークフロー

```mermaid
graph LR
    A[システムメトリクス] --> B[Prometheus]
    C[アプリケーションログ] --> D[Log Aggregator]
    E[ビジネスメトリクス] --> F[Custom Metrics]
    
    B --> G[Grafana Dashboard]
    D --> G
    F --> G
    
    G --> H{閾値チェック}
    H -->|超過| I[アラート発報]
    H -->|正常| J[継続監視]
    
    I --> K[通知システム]
    K --> L[Email/Slack通知]
    K --> M[自動復旧実行]
```

## 6. データ連携ワークフロー

```mermaid
sequenceDiagram
    participant S as Sync Scheduler
    participant D as Database
    participant G as Google Sheets API
    participant F as Format Service
    participant N as Notification

    S->>D: 最新データ取得
    D->>S: データ返却
    S->>G: スプレッドシート更新
    G->>F: フォーマット適用
    F->>G: フォーマット済みデータ
    G->>S: 更新完了
    S->>N: 同期完了通知
```

## 7. システム起動ワークフロー

```mermaid
flowchart TD
    A[システム起動] --> B[環境変数読み込み]
    B --> C[データベース接続確認]
    C --> D{接続成功?}
    D -->|No| E[エラーログ・終了]
    D -->|Yes| F[Redis接続確認]
    F --> G{接続成功?}
    G -->|No| H[エラーログ・終了]
    G -->|Yes| I[テーブル作成確認]
    I --> J{テーブル存在?}
    J -->|No| K[マイグレーション実行]
    J -->|Yes| L[APIサーバー起動]
    K --> L
    L --> M[Celery Worker起動]
    M --> N[スケジューラー起動]
    N --> O[監視システム起動]
    O --> P[システム稼働開始]
```

## 8. 障害復旧ワークフロー

```mermaid
flowchart TD
    A[障害検知] --> B{障害レベル判定}
    B -->|軽微| C[自動復旧実行]
    B -->|中程度| D[自動復旧 + 通知]
    B -->|重大| E[手動対応 + 緊急通知]
    
    C --> F{復旧成功?}
    F -->|Yes| G[復旧完了ログ]
    F -->|No| D
    
    D --> H{復旧成功?}
    H -->|Yes| G
    H -->|No| E
    
    E --> I[エスカレーション]
    I --> J[手動復旧作業]
    J --> K{復旧完了?}
    K -->|Yes| G
    K -->|No| L[システム停止]
    
    G --> M[監視継続]
```

## 9. セキュリティワークフロー

```mermaid
flowchart TD
    A[リクエスト受信] --> B[JWT認証]
    B --> C{認証成功?}
    C -->|No| D[401エラー]
    C -->|Yes| E[権限チェック]
    E --> F{権限あり?}
    F -->|No| G[403エラー]
    F -->|Yes| H[リクエスト処理]
    
    H --> I[レートリミットチェック]
    I --> J{制限内?}
    J -->|No| K[429エラー]
    J -->|Yes| L[処理実行]
    
    L --> M[監査ログ記録]
    M --> N[レスポンス返却]
```

## 10. パフォーマンス最適化ワークフロー

```mermaid
flowchart TD
    A[パフォーマンス監視] --> B{閾値超過?}
    B -->|No| C[継続監視]
    B -->|Yes| D[原因分析]
    
    D --> E{原因特定}
    E -->|CPU負荷| F[ワーカー数増加]
    E -->|メモリ不足| G[メモリ最適化]
    E -->|DB負荷| H[クエリ最適化]
    E -->|API制限| I[バッチサイズ調整]
    
    F --> J[設定変更適用]
    G --> J
    H --> J
    I --> J
    
    J --> K[効果測定]
    K --> L{改善確認?}
    L -->|Yes| C
    L -->|No| M[追加対策検討]
    M --> D
```

これらのワークフロー図により、システムの各コンポーネントがどのように連携し、データがどのように流れるかを視覚的に理解できます。各ワークフローは実際のシステムの動作に基づいて設計されており、運用時のトラブルシューティングやシステム改善の参考資料として活用できます。 