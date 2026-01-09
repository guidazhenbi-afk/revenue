# core/parser.py
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict

from config.logger import NDJsonLogger, STATUS, EVENT

def parse_txt(
    path: Path | str, 
    schema: Dict, 
    logger: NDJsonLogger,
    hotel_code=None,
    category=None
) -> pd.DataFrame:

    """
    テキストファイルを読み込み、schema.pyに従ってDataFrameに変換

    Args:
        path (Path|str): 読み込むファイルパス
        schema (dict): 読み込みスキーマ定義
        logger (NDJsonLogger): ログ出力用インスタンス
        hotel_code (str,optional): ホテルコード
        category (str,optional): カテゴリー
        
    Returns:
        pd.DataFrame: 加工後のDataFrame
    """

    path = Path(path)
    created_at = datetime.fromtimestamp(path.stat().st_mtime).date()
    skip_footer = schema.get("skip_footer", 0)
    date_format = schema.get("date_format")
    if not date_format:
        raise ValueError("date_format is required for date_ymd columns")

    # txt読み込み
    df = pd.read_csv(
        Path(path),
        encoding=schema["encoding"],
        sep=schema["delimiter"],
        usecols=schema["columns"].keys(),
        dtype=str,
        keep_default_na=False,
        skipfooter=skip_footer,
        engine="python" if skip_footer > 0 else "c"
    )

    # 列のリネーム
    rename_map = {txt: db for txt, (db, _) in schema["columns"].items()}
    df = df.rename(columns=rename_map)

    # データ型の変換
    for txt_col, (db_col, dtype) in schema["columns"].items():
        if dtype == "int":
            df[db_col] = pd.to_numeric(df[db_col], errors="coerce")
        elif dtype == "date_ymd":
            df[db_col] = pd.to_datetime(
                df[db_col], format=date_format, errors="coerce"
            ).dt.date

    df = df.replace({"": None})
    zero_cols = schema.get("zero_skip_columns")

    # zero_colsが全て0の行はスキップ
    if zero_cols:
        df = df[~(df[zero_cols].eq(0).all(axis=1))]
    
    context = {
        "path": path,
        "hotel_code": hotel_code,
        "category": category,
        "created_at": created_at
    }

    # auto_columnsで定義されたlambdaによって列を追加する
    for col, func in schema.get("auto_columns", {}).items():
        df[col] = func(context)

    # filterがあれば適用
    filter_func = schema.get("filter")
    if filter_func:
        mask = df.apply(lambda r: filter_func(r.to_dict(), context), axis=1)
        df = df[mask]

    # dfが空の場合はWARNING
    if df.empty:
        logger.warning(event=EVENT["EMPTY_DF"], status=STATUS["WARNING"], file=str(path))

    return df