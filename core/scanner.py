# core/scanner.py
import os
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import List

from core.schema import HOTEL_CODES, STR_YEARS, DATA_TYPES, CATEGORY_MAP, SUBFOLDERS, EXCULUDE
from config.settings import SHARED_DIR, KEY_DIR, LOG_PATH
from core.logger import NDJsonLogger, STATUS, EVENT

def is_excluded(str_year: str, data_type: str, category: str) -> bool:
    """除外ルールに該当するかの判定"""
    for rule in EXCULUDE:
        if len(rule) == 2:
            if str_year == rule[0] and data_type == rule[1]:
                return True
        elif len(rule) == 1:
            if rule[0] in [str_year, data_type, category]:
                return True
    return False

def scan_files(logger: NDJsonLogger) -> List[Path]:
    """
    指定ディレクトリから未処理ファイルを収集し、処理済みは solved ディレクトリに移動する。

    Args:
        logger (NDJsonLogger): ログ出力用インスタンス

    Returns:
        List[Path]: 未処理ファイルリスト
    """

    shared = Path(SHARED_DIR)
    key = KEY_DIR
    result_files: List[Path] = []

    # フォルダの組み合わせを走査する
    for hotel_code in HOTEL_CODES:
        for str_year in STR_YEARS:
            for data_type in DATA_TYPES:
                for category in CATEGORY_MAP.keys():

                    # 不要な組み合わせかの判定
                    if is_excluded(str_year, data_type, category):
                        continue
                    
                    for sub in SUBFOLDERS.get(category, [None]):
                        folder = shared / hotel_code / key / str_year / data_type / category
                        if sub:
                            folder = folder / sub

                        # フォルダーが存在しない場合WARNING
                        if not folder.exists():
                            logger.warning(
                                event=EVENT["FOLDER_MISSING"],
                                status=STATUS["WARNING"],
                                folder=str(folder)
                            )
                            continue
                        
                        # 未処理ファイルをresult_filesへ追加
                        for file in folder.iterdir():
                            if file.is_file():
                                result_files.append(file)

    return result_files