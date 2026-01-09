# forecast/db.py
import mysql.connector
from datetime import date

def save_to_db(db_config, hotel_code, predict_df, eval_metrics):
    today = date.today().isoformat()
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM forecast_history WHERE hotel_code=%s AND forecast_date=%s", (hotel_code, today))
        cursor.execute("DELETE FROM model_evaluation WHERE hotel_code=%s AND forecast_date=%s", (hotel_code, today))
        
        # Forecast
        fc_sql = "INSERT INTO forecast_history (hotel_code, forecast_date, business_date, current_fc_rev, ai_reforecast_rev, rec_action, reasoning) VALUES (%s,%s,%s,%s,%s,%s,%s)"
        fc_data = [(hotel_code, today, r['business_date'].date(), float(r['oh_rev']), float(r['max_potential_rev']), r['rec_action'], r['reasoning']) for _, r in predict_df.iterrows()]
        cursor.executemany(fc_sql, fc_data)

        # Eval
        ev_sql = "INSERT INTO model_evaluation (hotel_code, forecast_date, segment_name, wape, rmse, sample_size) VALUES (%s,%s,%s,%s,%s,%s)"
        ev_data = [(hotel_code, today, k, float(v['wape']), float(v['rmse']), v['samples']) for k, v in eval_metrics.items()]
        cursor.executemany(ev_sql, ev_data)

        conn.commit()
    finally:
        cursor.close()
        conn.close()