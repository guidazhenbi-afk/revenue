# forecast/machine/db.py
import os
import mysql.connector
from datetime import date
from pathlib import Path
import pandas as pd
import numpy as np

def save_to_db(db_config, hotel_code, predict_df, eval_metrics):
    today = date.today().isoformat()
    output_dir = 'storage/out'
    os.makedirs(output_dir, exist_ok=True)
    forecast_file = f"{output_dir}/forecast_{hotel_code}_{today}.csv"
    eval_file = f"{output_dir}/eval_{hotel_code}_{today}.csv"

    predict_df_csv = predict_df.copy()
    predict_df_csv['hotel_code'] = hotel_code
    predict_df_csv['forecast_date'] = today

    forecast_cols = [
        'hotel_code', 'forecast_date', 'business_date',
        'oh_room', 'oh_adr', 'oh_rev', 'oh_pax',
        'forecast_room', 'forecast_adr', 'forecast_rev', 'forecast_pax'
    ]

    eval_df = pd.DataFrame(eval_metrics)
    eval_df['forecast_date'] = today
    eval_df['hotel_code'] = hotel_code

    eval_cols = [
        "hotel_code", "forecast_date", "segment_name", 
        "wape_room", "rmse_room", "mae_adr", "rmse_adr", "dir_acc_adr", "sample_size"
    ]

    predict_df_csv[forecast_cols].to_csv(forecast_file, index=False, encoding='utf-8-sig')
    eval_df[eval_cols].to_csv(eval_file, index=False, encoding='utf-8-sig')
    print(f"CSV saved: {forecast_file}, {eval_file}")

    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM forecast_history WHERE hotel_code=%s AND forecast_date=%s", (hotel_code, today))
        cursor.execute("DELETE FROM model_evaluation WHERE hotel_code=%s AND forecast_date=%s", (hotel_code, today))
        
        fc_sql = """
            INSERT INTO forecast_history (
                hotel_code, forecast_date, business_date,
                oh_room, oh_adr, oh_rev, oh_pax,
                forecast_room, forecast_adr, forecast_rev, forecast_pax
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """
        
        fc_data = []
        for r in predict_df_csv.itertuples(index=False):
            fc_data.append((
                r.hotel_code,
                r.forecast_date,
                r.business_date.date() if hasattr(r.business_date, 'date') else r.business_date,
                float(r.oh_room) if pd.notnull(r.oh_room) else 0.0,
                float(r.oh_adr) if pd.notnull(r.oh_adr) else 0.0,
                float(r.oh_rev) if pd.notnull(r.oh_rev) else 0.0,
                float(r.oh_pax) if pd.notnull(r.oh_pax) else 0.0,
                float(r.forecast_room) if pd.notnull(r.forecast_room) else None,
                float(r.forecast_adr) if pd.notnull(r.forecast_adr) else None,
                float(r.forecast_rev) if pd.notnull(r.forecast_rev) else None,
                float(r.forecast_pax) if pd.notnull(r.forecast_pax) else None
            ))

        cursor.executemany(fc_sql, fc_data)

        ev_sql = """
            INSERT INTO model_evaluation
            (hotel_code, forecast_date, segment_name,
            wape_room, rmse_room, mae_adr, rmse_adr, dir_acc_adr,
            sample_size)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """

        ev_data = [
            (
                r.hotel_code, r.forecast_date, r.segment_name,
                float(r.wape_room), float(r.rmse_room),
                float(r.mae_adr), float(r.rmse_adr), float(r.dir_acc_adr),
                int(r.sample_size)
            )
            for r in eval_df.itertuples(index=False)
        ]

        cursor.executemany(ev_sql, ev_data)

        conn.commit()
        print(f"Database updated for {hotel_code}")

    except Exception as e:
        conn.rollback()
        print(f"Database error for {hotel_code}: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()
    
    return Path(forecast_file), Path(eval_file)