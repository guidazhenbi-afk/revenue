import pandas as pd
import numpy as np
import jpholiday
from datetime import timedelta

def build_features(df_oh, df_act, df_cap, mkt_list):
    if df_oh.empty: return pd.DataFrame()
    for d in [df_oh, df_act, df_cap]: d['business_date'] = pd.to_datetime(d['business_date'])
    df_oh['created_at'] = pd.to_datetime(df_oh['created_at'])

    # Ratio logic (MKT)
    mkt_raw = df_oh[df_oh['category_code'] == 'MKT']
    mkt_pivot = mkt_raw.pivot_table(index=['business_date', 'created_at'], columns='channel_code', values='room', aggfunc='sum', fill_value=0)
    mkt_total = mkt_pivot.sum(axis=1)
    
    mkt_features = pd.DataFrame(index=mkt_pivot.index)
    for m in mkt_list:
        col = f'ratio_{m.lower()}'
        mkt_features[col] = (mkt_pivot[m] / mkt_total.replace(0, np.nan)).fillna(0) if m in mkt_pivot.columns else 0.0

    # Ratio logic (CNT)
    cnt_raw = df_oh[df_oh['category_code'] == 'CNT']
    cnt_agg = cnt_raw.groupby(['business_date', 'created_at']).agg(
        cnt_total=('room', 'sum'),
        cnt_jp=('room', lambda x: x[cnt_raw.loc[x.index, 'channel_code'] == 'JP'].sum())
    ).reset_index()
    cnt_agg['ratio_cnt_jp'] = (cnt_agg['cnt_jp'] / cnt_agg['cnt_total'].replace(0, np.nan)).fillna(0)

    # Merge
    df = mkt_raw.groupby(['business_date', 'created_at']).agg(oh_room=('room', 'sum'), oh_rev=('revenue', 'sum')).reset_index()
    df = pd.merge(df, mkt_features.reset_index(), on=['business_date', 'created_at'], how='left')
    df = pd.merge(df, cnt_agg[['business_date', 'created_at', 'ratio_cnt_jp']], on=['business_date', 'created_at'], how='left').fillna(0)
    df = pd.merge(pd.merge(df, df_cap, on='business_date'), df_act, on='business_date', how='left')

    # Basic Features
    df['lt'] = (df['business_date'] - df['created_at']).dt.days
    df['wday'] = df['business_date'].dt.weekday
    df['is_holiday'] = df['business_date'].apply(lambda x: 1 if jpholiday.is_holiday(x) else 0)
    df['is_tomorrow_holiday'] = (df['business_date'] + timedelta(days=1)).apply(lambda x: 1 if jpholiday.is_holiday(x) or x.weekday() >= 5 else 0)
    df['is_weekend'] = df['business_date'].dt.weekday.apply(lambda x: 1 if x >= 4 else 0)

    # 在庫状況の指標化
    df['oh_occ'] = df['oh_room'] / df['capacity'].replace(0, np.nan)
    df['rem_cap'] = (df['capacity'] - df['oh_room']).clip(lower=0)
    df['low_inv_flag'] = (df['rem_cap'] / df['capacity'].replace(0, np.nan) < 0.15).astype(int)
    
    # 割り算のゼロ除算対応を徹底し、連続値を保持
    df['oh_adr'] = (df['oh_rev'] / df['oh_room'].replace(0, np.nan)).fillna(0)

    for m in mkt_list:
        df[f'inter_lt_{m.lower()}'] = df[f'ratio_{m.lower()}'] * df['lt']

    # Rolling calculations
    df = df.sort_values(['business_date', 'created_at'])
    df['daily_pickup'] = df.groupby('business_date')['oh_room'].diff().fillna(0)
    df['pickup_7d_total'] = df.groupby('business_date')['daily_pickup'].transform(lambda x: x.rolling(window=7, min_periods=1).sum())

    # Target
    df['raw_target'] = ((df['act_room'] - df['oh_room']) / df['rem_cap'].replace(0, np.nan)).fillna(0).clip(0, 1)
    df['target_pickup_ratio'] = df.groupby('created_at')['raw_target'].transform(lambda x: x.rolling(window=3, center=True, min_periods=1).mean())
    df['target_adr'] = (df['act_revenue'] / df['act_room'].replace(0, np.nan)).fillna(0)
    
    return df