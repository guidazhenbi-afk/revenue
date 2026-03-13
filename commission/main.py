from pathlib import Path
from datetime import date
import pandas as pd
import mysql.connector
import argparse
import sys

def create_channel_master_input_csv(unknown_channels):
    """
    未定義 channel だけを使った channel_master 入力用 CSV を作成
    """
    out_path = Path("storage/in/channel_master_undefined.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    df_out = pd.DataFrame({
        "raw_channel_name": sorted(unknown_channels),
        "normalized_channel": sorted(unknown_channels),  # 仮で同値
    })

    df_out.to_csv(out_path, index=False, encoding="utf-8-sig")
    return out_path

# =========================
# 0. CLI 引数
# =========================

parser = argparse.ArgumentParser()
parser.add_argument("--hotel_id", required=True)
args = parser.parse_args()

hotel_id = args.hotel_id

# =========================
# 1. CSV取得（当日・最新）
# =========================

today_str = date.today().strftime("%Y%m%d")
prefix = f"予約検索{today_str}"

downloads = Path.home() / "Downloads"
candidates = list(downloads.glob(f"{prefix}*.csv"))

if not candidates:
    raise FileNotFoundError("本日の予約検索CSVが見つかりません")

csv_file = max(candidates, key=lambda p: p.stat().st_mtime)
print(f"Using CSV: {csv_file.name}")

try:
    # =========================
    # 2. CSV読み込み
    # =========================

    df = pd.read_csv(csv_file, encoding="cp932")

    # =========================
    # 3. カラム名を英語に変換
    # =========================

    df = df.rename(columns={
        "予約受信日": "received_date",
        "通知種別": "event_type",
        "販売先名": "channel_name",
        "販売先予約番号": "booking_id",
        "チェックアウト日": "checkout_date",
        "宿泊施設原資": "facility_amount",
        "合計宿泊料金(総額)": "total_amount",
    })

    # =========================
    # 4. 型変換・前処理
    # =========================

    df["received_date"] = pd.to_datetime(df["received_date"], format="%Y%m%d")
    df["checkout_date"] = pd.to_datetime(df["checkout_date"], format="%Y%m%d")
    df["checkout_month"] = df["checkout_date"].dt.strftime("%Y-%m")

    for col in ["total_amount", "facility_amount"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["status"] = df["event_type"].apply(
        lambda x: "canceled" if x == "取消" else "active"
    )

    # =========================
    # 5. MySQL接続
    # =========================

    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Makabe1215!",
        database="revenue",
        autocommit=False
    )
    cursor = conn.cursor()

    # =========================
    # 6. channel_master 読み込み
    # =========================

    cursor.execute("""
        SELECT raw_channel_name, normalized_channel
        FROM channel_master
    """)
    channel_map = {raw: norm for raw, norm in cursor.fetchall()}

    # =========================
    # 7. channel 正規化チェック
    # =========================

    csv_channels = set(df["channel_name"].dropna().unique())
    unknown_channels = sorted(csv_channels - set(channel_map.keys()))

    if unknown_channels:
        print("ERROR: channel_master に未定義の販売先があります。")
        for ch in unknown_channels:
            print(f"  - {ch}")

        csv_path = create_channel_master_input_csv(unknown_channels)
        print(f"\nchannel_master 入力用CSVを作成しました:")
        print(f"  {csv_path}")
        print("\nnormalized_channel を修正後、以下を実行してください:")
        print("  python cli.py input channel_master")

        raise RuntimeError("未定義 channel が存在するため処理を中断します。")

    # =========================
    # 8. channel 正規化
    # =========================

    df["channel_name"] = df["channel_name"].map(channel_map)

    # =========================
    # 9. reservations_current UPSERT
    # =========================

    upsert_sql = """
    INSERT INTO reservations_current (
        hotel_id,
        booking_id,
        channel_name,
        checkout_date,
        checkout_month,
        total_amount,
        facility_amount,
        status,
        last_event_type,
        last_received_at
    )
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
        channel_name     = VALUES(channel_name),
        checkout_date     = VALUES(checkout_date),
        checkout_month    = VALUES(checkout_month),
        total_amount     = VALUES(total_amount),
        facility_amount  = VALUES(facility_amount),
        status           = VALUES(status),
        last_event_type  = VALUES(last_event_type),
        last_received_at = VALUES(last_received_at);
    """

    for row in df.itertuples(index=False):
        cursor.execute(
            upsert_sql,
            (
                hotel_id,
                row.booking_id,
                row.channel_name,
                row.checkout_date.date(),
                row.checkout_month,
                row.total_amount,
                row.facility_amount,
                row.status,
                row.event_type,
                row.received_date.date(),
            )
        )

    # =========================
    # 10. sales_monthly 洗い替え
    # =========================

    cursor.execute(
        "DELETE FROM sales_monthly WHERE hotel_id = %s",
        (hotel_id,)
    )

    aggregate_sql = """
    INSERT INTO sales_monthly
    SELECT
        hotel_id,
        channel_name,
        checkout_month,
        SUM(total_amount),
        SUM(facility_amount),
        CURRENT_DATE
    FROM reservations_current
    WHERE status = 'active'
      AND hotel_id = %s
    GROUP BY hotel_id, channel_name, checkout_month;
    """

    cursor.execute(aggregate_sql, (hotel_id,))
    conn.commit()

    # =========================
    # 11. CSV削除（成功時のみ）
    # =========================

    csv_file.unlink()
    print(f"CSV deleted: {csv_file.name}")

except Exception as e:
    print("ERROR occurred. Rollback.")
    if "conn" in locals():
        conn.rollback()
    raise

finally:
    try:
        cursor.close()
        conn.close()
    except:
        pass

print("Daily batch completed successfully.")
