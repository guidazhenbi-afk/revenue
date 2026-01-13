# forecast/simulate/processor.py
import numpy as np
import pandas as pd

def build_elasticity_features(df):
    df = df.copy()

    # pickup（需要）
    df['pickup'] = df.groupby('business_date')['oh_room'].diff().fillna(0)

    # log 変換（0対策）
    df['log_pickup'] = np.log1p(df['pickup'])
    df['log_price']  = np.log(df['oh_adr'].replace(0, np.nan))

    # 在庫 regime
    df['is_cap_binding'] = (df['oh_occ'] > 0.85).astype(int)

    # LT bucket
    df['lt_bucket'] = pd.cut(
        df['lt'],
        bins=[0,7,21,60,180,999],
        labels=['lt_0_7','lt_8_21','lt_22_60','lt_61_180','lt_180p']
    )

    return df.dropna(subset=['log_price'])
