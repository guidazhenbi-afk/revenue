# core/runner.py
from pathlib import Path
import mysql.connector
import os

from config.settings import DB_CONFIG, SHARED_DIR, KEY_DIR, LOG_PATH
from core.scanner import scan_files
from core.schema import SCHEMAS
from core.logger import NDJsonLogger, STATUS, EVENT
from core.parser import parse_txt

def parse_path(file: Path, shared_dir: Path):
    """パスを解析して各情報を分割"""
    shared_dir_str = shared_dir.as_posix().rstrip("/")
    file_posix = file.as_posix()

    rel_path = file_posix[len(shared_dir_str):].lstrip("/")
    parts = rel_path.split("/")

    hotel_code = parts[0]
    key_dir    = parts[1]
    str_year   = parts[2]
    data_type  = parts[3]
    category   = parts[4]
    subfolder  = parts[5] if len(parts) > 5 else None

    return hotel_code, key_dir, str_year, data_type, category, subfolder

def insert_dataframe(df, table_name, cursor) -> None:
    """DataFrameをDBにINSERTする"""
    if df.empty:
        return
    cols = df.columns.tolist()
    placeholders = ", ".join(["%s"] * len(cols))
    sql = f"INSERT IGNORE INTO {table_name} ({', '.join(cols)}) VALUES ({placeholders})"
    cursor.executemany(sql, [tuple(row) for row in df.to_numpy()])

def mark_solved(file: Path) -> Path:
    """処理済みファイルをsolvedディレクトリへ移動"""    
    solved_path = Path(str(file).replace(KEY_DIR, KEY_DIR + "_solved", 1))
    solved_path.parent.mkdir(parents=True, exist_ok=True)
    file.rename(solved_path)
    return solved_path

def run(logger: NDJsonLogger) -> None:
    """
    全ファイルに対してバッチ処理を実行

    1. MySQLに接続
    2. scan_filesで未処理ファイルを取得
    3. parse_txtでDataFrameに変換
    4. DBにINSERT
    5. 処理済みは solved_file でログ記録＆ファイル移動

    Args:
        logger (NDJsonLogger): ログ出力用インスタンス
    """

    # DB接続を確認し、失敗すればFAILで即return
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
    except Exception as e:
        logger.error(event=EVENT["DB_ERROR"], status=STATUS["FAIL"], error=str(e))
        return

    files_to_process = scan_files(logger=logger)
    # バッチ開始
    logger.batch_start(file_count=len(files_to_process))
    solved_count = 0

    for file in files_to_process:
        hotel_code, key_dir, str_year, data_type, category, subfolder = parse_path(file, Path(SHARED_DIR))
        schema = SCHEMAS[data_type]

        try:
            df = parse_txt(file, schema, logger, hotel_code, category)
            if not df.empty:
                insert_dataframe(df, schema["table"], cursor)
                conn.commit()

            solved_path = mark_solved(file)
            # ログ記録
            logger.solved_file(solved_path)
            solved_count += 1

        # ログを残してロールバック
        except mysql.connector.Error as e:
            conn.rollback()
            logger.error(event=EVENT["DB_ERROR"], status=STATUS["FAIL"], file=str(file), error=str(e))

        except Exception as e:
            conn.rollback()
            logger.error(event=EVENT["SOLVE_FILE"], status=STATUS["FAIL"], file=str(file), error=str(e))

        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()

    cursor.close()
    conn.close()
    # バッチ終了
    logger.batch_end(file_count=solved_count)
