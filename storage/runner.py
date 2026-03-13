import datetime
from pathlib import Path
import pandas as pd
import mysql.connector
import json
import re
from config.settings import DB_CONFIG

SCHEMA_PATH = "storage/table_schema.json"

def validate_out_rule(out_rule: str|None):
    """
    out_rule の内容を検証し、破壊的なクエリや不正な構文が含まれている場合は例外を投げる。
    """
    if not out_rule:
        return

    # 複数のクエリ実行を禁止
    if ";" in out_rule:
        raise ValueError(f"不正な out_rule です（';' は使用できません）: {out_rule}")

    # 危険ワードチェック
    forbidden_keywords = [
        "DELETE", "INSERT", "UPDATE", "DROP", "TRUNCATE", 
        "ALTER", "REPLACE", "GRANT", "REVOKE", "EXECUTE"
    ]
    
    upper_rule = out_rule.upper()
    for kw in forbidden_keywords:
        # 正規表現で単語として存在するかチェック
        if re.search(rf"\b{kw}\b", upper_rule):
            raise ValueError(f"許可されていないキーワード '{kw}' が out_rule に含まれています。")

    # コメントアウトによる不正操作の防止
    if "--" in out_rule or "/*" in out_rule:
        raise ValueError("out_rule 内でコメント構文は使用できません。")

def load_schema():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def save_schema(schema: dict):
    with open(SCHEMA_PATH, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=4, ensure_ascii=False)

def backup_table(table_name: str, df_backup: pd.DataFrame):
    ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    path = Path(f"storage/backup/{table_name}{ts}.csv")
    path.parent.mkdir(exist_ok=True, parents=True)
    df_backup.to_csv(path, index=False, encoding="utf-8-sig")
    return path

def input_table(table_name: str, csv_path: Path):
    SCHEMA = load_schema()
    if table_name not in SCHEMA:
        raise KeyError(f"schema未定義: {table_name}")

    df = pd.read_csv(csv_path)

    # 列チェック
    expected_cols = SCHEMA[table_name]["in_columns"]
    if list(df.columns) != expected_cols:
        raise ValueError(f"CSV列がSCHEMAと不一致: {csv_path}\n期待: {expected_cols}\n実際: {list(df.columns)}")

    pk_list = SCHEMA[table_name]["primary_key"]
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    try:
        conn.start_transaction()

        df_backup = pd.DataFrame()
        if not df.empty:
            conditions = []
            params = []
            for _, row in df.iterrows():
                cond = " AND ".join(f"{pk}=%s" for pk in pk_list)
                conditions.append(f"({cond})")
                params.extend([row[pk] for pk in pk_list])
            where = " OR ".join(conditions)
            sql = f"SELECT * FROM {table_name} WHERE {where}"
            cursor.execute(sql, params)
            df_backup = pd.DataFrame(cursor.fetchall())

        backup_path = None
        if not df_backup.empty:
            backup_path = backup_table(table_name, df_backup)

        if not df.empty:
            cols = list(df.columns)
            placeholders = ", ".join(["%s"] * len(cols))
            updates = ", ".join(f"{c}=%s" for c in cols)
            sql = f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"
            for _, row in df.iterrows():
                values = list(row.values)
                cursor.execute(sql, values * 2)

        conn.commit()

    except mysql.connector.Error as e:
        conn.rollback()
        raise RuntimeError(f"DB更新失敗、ロールバックしました: {e}")

    finally:
        cursor.close()
        conn.close()

    return backup_path

def output_table(table_name: str, out_rule: str | None = None):
    SCHEMA = load_schema()
    if table_name not in SCHEMA:
        raise KeyError(f"schema未定義: {table_name}")
    
    columns = SCHEMA[table_name]["out_columns"]

    if not out_rule:
        out_rule = SCHEMA[table_name]["out_rule"]
    
    validate_out_rule(out_rule)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    path = Path(f"storage/out/{table_name}{ts}.csv")
    path.parent.mkdir(exist_ok=True, parents=True)

    col_sql = ", ".join(columns)
    sql = f"SELECT {col_sql} FROM {table_name} {out_rule}"

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    cursor.execute(sql)
    df = pd.DataFrame(cursor.fetchall())
    df = df[columns]
    df.to_csv(path, index=False, encoding="utf-8-sig")

    cursor.close()
    conn.close()
    return path


def create_template_csv(table_name: str, overwrite=False) -> Path:
    SCHEMA = load_schema()
    if table_name not in SCHEMA:
        raise KeyError(f"schema未定義: {table_name}")

    columns = SCHEMA[table_name]["in_columns"]
    path = Path(f"storage/in/{table_name}_template.csv")
    path.parent.mkdir(exist_ok=True, parents=True)

    if path.exists() and not overwrite:
        raise FileExistsError(f"{path} が既に存在します。--overwrite で上書き可能。")

    df = pd.DataFrame(columns=columns)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"template: {path}\ninput時はファイル名からtemplateを削除してください")
    return path

def add_schema(table_name: str, pk=None, in_columns=None, out_columns=None, out_rule=""):
    validate_out_rule(out_rule)
    SCHEMA = load_schema()
    if table_name in SCHEMA:
        raise KeyError(f"{table_name} はすでに SCHEMA に存在します。")
    pk = pk or []
    in_columns = in_columns or []
    out_columns = out_columns or []

    SCHEMA[table_name] = {
        "primary_key": pk,
        "in_columns": in_columns,
        "out_columns": out_columns,
        "out_rule": out_rule
    }
    save_schema(SCHEMA)

def refresh_out(dry_run=False):
    """
    storage/out 以下のファイルを全削除
    dry_run=True なら削除せずに対象リストを返す
    """
    out_dir = Path("storage/out")
    if not out_dir.exists():
        return []

    files = [f for f in out_dir.glob("*") if f.is_file() and f.name != ".gitkeep"]
    if dry_run:
        return files

    for f in files:
        f.unlink()
    return files

def list_backups(table_name: str):
    """指定テーブルのバックアップ一覧を新しい順に返す"""
    backup_dir = Path("storage/backup")
    backups = sorted(backup_dir.glob(f"{table_name}*.csv"), reverse=True)
    return backups

def restore_table(table_name: str):
    """バックアップCSVを選択してテーブルに復元"""
    import pandas as pd

    backups = list_backups(table_name)
    if not backups:
        print("バックアップが存在しません。")
        return

    print("0入力でキャンセルします。")
    print("復元可能なバックアップ一覧:")
    for i, f in enumerate(backups, start=1):
        print(f"{i}: {f.name}")

    
    choice = input("復元するバックアップ番号を入力してください: ").strip()

    if choice == "0":
        print("復元をキャンセルしました。")
        return
    try:
        idx = int(choice) - 1
        if idx < 0 or idx >= len(backups):
            raise ValueError
    except ValueError:
        print("番号が不正です。キャンセルします。")
        return

    backup_path = backups[idx]

    # DBに反映（update_table 内で差分バックアップも取得）
    print(f"{backup_path.name} を復元中...")
    backup_before_restore = input_table(table_name, backup_path)
    print(f"復元完了\n事前バックアップ: {backup_before_restore}")
