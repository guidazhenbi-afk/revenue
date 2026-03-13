# forecast/simulate/processor.py
import numpy as np
import pandas as pd

def build_elasticity_features(df):
    df = df.copy()

    # pickup
    df['pickup'] = df.groupby('business_date')['oh_room'].diff()

    # 正の pickup のみ
    df = df[df['pickup'] > 0]

    # price（0除外）
    df = df[df['oh_adr'] > 0]

    # log変換
    df['log_pickup'] = np.log(df['pickup'])
    df['log_price'] = np.log(df['oh_adr'])

    # 在庫 regime
    df['is_cap_binding'] = (df['oh_occ'] > 0.85).astype(int)

    # LT bucket固定
    df['lt_bucket'] = pd.cut(
        df['lt'],
        bins=[0,7,21,60,180,999],
        labels=['lt_0_7','lt_8_21','lt_22_60','lt_61_180','lt_180p']
    )

    # 他の特徴量も残す（importanceチェック用）
    df['weekday'] = df['business_date'].dt.weekday
    df['month'] = df['business_date'].dt.month

    return df
