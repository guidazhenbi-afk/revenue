# config/logger.py
import atexit
import json 
import socket 
import uuid 
from datetime import datetime, timezone 
from pathlib import Path 
from typing import Any 

STATUS = { 
    "RUNNING": "RUNNING", 
    "SUCCESS": "SUCCESS", 
    "FAIL": "FAIL",
    "WARNING": "WARNING"
} 

LEVEL = { 
    "INFO": "INFO", 
    "WARNING": "WARNING", 
    "ERROR": "ERROR" 
} 

EVENT = { 
    "EMPTY_DF": "empty_df", 
    "FOLDER_MISSING": "folder_missing", 
    "FOLDER_SKIP": "folder_skip", 
    "BATCH_START": "batch_start", 
    "SOLVE_FILE": "solve_file", 
    "DB_ERROR": "db_error", 
    "LOOP_ENTERED": "loop_entered",
    "LOOP_EXIT": "loop_exit",
    "EXECUTE_PROCEDURE": "execute_procedure",
    "BATCH_END": "batch_end" 
}

class NDJsonLogger:
    """
    NDJSON形式でログを書き込むクラス。

    Attributes:
        path (Path): ログファイルのパス
        job_id (str): 処理単位ごとのジョブID
        host (str): ホスト名
    """

    def __init__(self, path: Path | str, job_id: str | None = None, buffer_size: int = 1000):
        self.path = Path(path)
        if self.path.suffix == "":
            raise ValueError("Logger path must be a file path")

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.job_id = job_id or str(uuid.uuid4())
        self.host = socket.getfqdn()
        self.buffer: list[dict] = []
        self.buffer_size = buffer_size
        atexit.register(self.flush)

    def log(self, level: str, event: str, status: str, **kwargs: Any) -> None:
        """
        ログをNDJSON形式で追記する

        Args:
            level (str): INFO/WARNING/ERROR
            event (str): イベント名
            status (str): ステータス
            **kwargs: その他ログ情報
        """
        if level not in LEVEL.values():
            raise ValueError(f"Invalid level: {level}")
        if event not in EVENT.values():
            raise ValueError(f"Invalid event: {event}")
        if status not in STATUS.values():
            raise ValueError(f"Invalid status: {status}")

        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "event": event,
            "status": status,
            "job_id": self.job_id,
            "host": self.host,
            **kwargs
        }

        self.buffer.append(record)

        if len(self.buffer) >= self.buffer_size:
            self.flush()


    # --- イベント用ラッパー ---
    def batch_start(self, file_count: int) -> None:
        """バッチ開始時ログ"""
        self.info(
            event=EVENT["BATCH_START"],
            status=STATUS["RUNNING"],
            total_files=file_count
        )
        self.flush()

    def batch_end(self, file_count: int) -> None:
        """バッチ終了時ログ"""
        self.info(
            event=EVENT["BATCH_END"],
            status=STATUS["SUCCESS"],
            processed_files=file_count
        )
        self.flush()

    def solved_file(self, file: Path | str, **kw: Any) -> None:
        """ファイル処理完了時ログ"""
        self.log(
            level=LEVEL["INFO"],
            event=EVENT["SOLVE_FILE"],
            status=STATUS["SUCCESS"],
            file=str(file),
            **kw
        )

    def flush(self) -> None:
        """実際にファイルに書き込む"""
        if not self.buffer:
            return

        with open(self.path, "a", encoding="utf-8") as f:
            for r in self.buffer:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        self.buffer.clear()

    # --- レベル固定のログ関数 ---
    def info(self, event: str, status: str, **kw: Any) -> None:
        """INFOレベルで出力"""
        self.log(level=LEVEL["INFO"], event=event, status=status, **kw)

    def warning(self, event: str, status: str, **kw: Any) -> None:
        """WARNINGレベルで出力"""
        self.log(level=LEVEL["WARNING"], event=event, status=status, **kw)

    def error(self, event: str, status: str, **kw: Any) -> None:
        """ERRORレベルで出力"""
        self.log(level=LEVEL["ERROR"], event=event, status=status, **kw)
        self.flush()