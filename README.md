Revenue Data Management System
ホテルの売上データを解析し、データベースへ統合・運用するためのシステムです。

1. システム構成と責務
   本プロジェクトは、データの「流れ」を作る Core と、データの「保管・品質」を担う Storage の 2 つのレイヤーで構成されています。

Core Layer (バッチ処理)
scanner.py: SHARED_DIR 内の未処理ファイルを探索。

parser.py: TXT データを DataFrame へ変換（正規化）。

runner.py: ファイル移動（\_solved への移動）を含むワークフロー制御。

logger.py: 処理結果を NDJSON 形式で記録。

Storage Layer (運用管理)
runner.py: スキーマ駆動（table_schema.json）による DB 操作。

cli.py: データのインポート/エクスポート、バックアップ、復元などの手動メンテナンス。

2. CLI 使用方法
   storage/runner.py の機能を使い、エンジニアが安全にデータベースを操作するためのコマンドを提供します。

Bash

# 1. テーブルデータの出力 (storage/out へ)

python cli.py output [table_name]

# 2. CSV によるデータ更新 (自動バックアップ付き)

# storage/in/[table_name].csv を配置して実行

python cli.py input [table_name]

# 3. ミスした際の復元 (対話形式でバックアップを選択)

python cli.py restore [table_name]

# 4. 新規テーブル定義の追加

python cli.py add_schema [table_name] --pk id --in_columns col1 col2 3. TODO / ロードマップ
今後の機能拡張として、以下の実装を予定しています。

A. ファイルリカバリ機能 (core 関連)
\_solved からの差し戻し処理: 誤って処理、あるいは再解析が必要になった際、\_solved ディレクトリから SHARED_DIR へファイルを安全に戻し、DB の関連レコードをクリーニングする機能の追加。

B. ログ解析・可視化 (cli 関連)
バッチログ解析コマンド: NDJSON 形式で蓄積されたバッチログを CLI 上で集計し、エラー率や未処理ファイルの滞留状況を表示する機能。

CLI 操作ログの永続化: 現在標準出力のみの cli.py の操作履歴（いつ・誰が・どのテーブルを input したか）を、監査ログとして storage/logs/ に保存する仕組み。

C. ストレージ管理の自動化
古いバックアップのクリーンアップ: storage/backup/ 内のファイルが増えすぎないよう、一定期間（例：30 日）を過ぎた古い CSV を自動削除する機能。

設計のポイント
安全第一 (Fail-Safe): storage への input 時は必ず backup を作成し、restore コマンドでいつでも戻せる状態を維持します。

スキーマの柔軟性: カラムの増減や主キーの変更はコードを触らず table_schema.json の更新で対応可能です
