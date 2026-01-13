# forecast/machine/processor.py
import pandas as pd
import numpy as np
import jpholiday
from datetime import timedelta

def build_features(df_oh, df_act, df_cap, mkt_list):
    if df_oh.empty:
        return pd.DataFrame()

    for d in [df_oh, df_act, df_cap]:
        d['business_date'] = pd.to_datetime(d['business_date'])
    df_oh['created_at'] = pd.to_datetime(df_oh['created_at'])

    # --- 1. Aggregation ---
    mkt_raw = df_oh[df_oh['category_code'] == 'MKT']
    df = mkt_raw.groupby(['business_date', 'created_at']).agg(
        oh_room=('room', 'sum'),
        oh_rev=('revenue', 'sum'),
        oh_pax=('pax', 'sum')
    ).reset_index()

    # --- 2. Capacity-Aware YoY Pace (RevPAR Basis) ---
    df = pd.merge(df, df_cap[['business_date', 'capacity']], on='business_date', how='left')
    df['oh_revpar_current'] = (df['oh_rev'] / df['capacity'].replace(0, np.nan)).fillna(0)

    df_ly = df[['business_date', 'created_at', 'oh_revpar_current']].copy()
    df_ly['business_date'] = df_ly['business_date'] + pd.Timedelta(days=364)
    df_ly['created_at'] = df_ly['created_at'] + pd.Timedelta(days=364)
    df_ly = df_ly.rename(columns={'oh_revpar_current': 'oh_revpar_ly'})

    df = pd.merge(df, df_ly[['business_date', 'created_at', 'oh_revpar_ly']], 
                  on=['business_date', 'created_at'], how='left')

    df['yoy_ratio'] = (
        df['oh_revpar_current'] / df['oh_revpar_ly'].replace(0, np.nan)
    ).fillna(1.0).clip(0.5, 3.0)

    # --- 3. MKT ratio ---
    mkt_pivot = mkt_raw.pivot_table(
        index=['business_date', 'created_at'],
        columns='channel_code',
        values='room', aggfunc='sum', fill_value=0
    )
    mkt_total = mkt_pivot.sum(axis=1)
    mkt_features = pd.DataFrame(index=mkt_pivot.index)
    for m in mkt_list:
        col = f'ratio_{m.lower()}'
        mkt_features[col] = (mkt_pivot[m] / mkt_total.replace(0, np.nan)).fillna(0) if m in mkt_pivot.columns else 0.0

    # --- 4. CNT ratio ---
    cnt_raw = df_oh[df_oh['category_code'] == 'CNT']
    cnt_agg = cnt_raw.groupby(['business_date', 'created_at']).agg(
        cnt_total=('room', 'sum'),
        cnt_jp=('room', lambda x: x[cnt_raw.loc[x.index, 'channel_code'] == 'JP'].sum())
    ).reset_index()
    cnt_agg['ratio_cnt_jp'] = (cnt_agg['cnt_jp'] / cnt_agg['cnt_total'].replace(0, np.nan)).fillna(0)

    # --- 5. Merge ---
    df = pd.merge(df, mkt_features.reset_index(), on=['business_date', 'created_at'], how='left')
    df = pd.merge(df, cnt_agg[['business_date', 'created_at', 'ratio_cnt_jp']], on=['business_date', 'created_at'], how='left').fillna(0)
    df = pd.merge(df, df_act, on='business_date', how='left')

    # --- 6. Temporal Features & Dynamic Peak Flag (精度向上) ---
    bd = df['business_date']
    ca = df['created_at']
    df['lt'] = (bd - ca).apply(lambda x: x.days)
    df['wday'] = bd.apply(lambda x: x.weekday())
    
    # ノイズ削減のため is_holiday, is_weekend を廃止。休前日判定に集約。
    df['is_tomorrow_holiday'] = bd.apply(lambda x: int(
        jpholiday.is_holiday((x + timedelta(days=1)).date()) or 
        (x + timedelta(days=1)).weekday() >= 5
    ))

    # --- 実績RevPARに基づいた真の「特日」判定 ---
    if not df_act.empty and 'act_revenue' in df_act.columns:
        temp_act = pd.merge(df_act, df_cap[['business_date', 'capacity']], on='business_date', how='left')
        temp_act['act_revpar'] = temp_act['act_revenue'] / temp_act['capacity'].replace(0, np.nan)
        # 上位12%（約年間45日）を特日として抽出。
        revpar_threshold = temp_act['act_revpar'].quantile(0.88)
        peak_dates = temp_act[temp_act['act_revpar'] >= revpar_threshold]['business_date']
        df['is_peak'] = bd.isin(peak_dates).astype(int)
    else:
        df['is_peak'] = 0

    # --- 7. Inventory ---
    df['oh_occ'] = df['oh_room'] / df['capacity'].replace(0, np.nan)
    df['rem_cap'] = (df['capacity'] - df['oh_room']).clip(lower=0)
    df['low_inv_flag'] = (df['rem_cap'] / df['capacity'].replace(0, np.nan) < 0.15).astype(int)
    df['oh_adr'] = (df['oh_rev'] / df['oh_room'].replace(0, np.nan)).fillna(0)

    # 交差項(inter_lt)はモデルの自然な学習を妨げる可能性があるため削除

    # --- 8. Target & Metrics ---
    df = df.sort_values(['business_date', 'created_at'])
    df['daily_pickup'] = df.groupby('business_date')['oh_room'].diff().fillna(0)
    df['pickup_7d_total'] = df.groupby('business_date')['daily_pickup'].transform(lambda x: x.rolling(7, min_periods=1).sum())
    df['raw_target'] = ((df['act_room'] - df['oh_room']) / df['rem_cap'].replace(0, np.nan)).fillna(0).clip(0, 1)
    df['target_pickup_ratio'] = df.groupby('created_at')['raw_target'].transform(lambda x: x.rolling(3, center=True, min_periods=1).mean())
    df['target_adr'] = (df['act_revenue'] / df['act_room'].replace(0, np.nan)).fillna(0)

    return df