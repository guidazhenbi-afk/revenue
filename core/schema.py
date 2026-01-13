# core/schema.py
from config.settings import HOTEL_LIST
HOTEL_CODES = HOTEL_LIST

STR_YEARS = ["ty", "ny"]
DATA_TYPES = ["fore", "stat"]

CATEGORY_MAP = {
    "market": "MKT",
    "source": "SRC",
    "roomtype": "RTY",
    "country": "CNT"
}

SUBFOLDERS = {
    "market": ["all"],
    "source": ["all"]
}

EXCULUDE = [
    ["ny", "stat"]
]

PROCEDURES = [
    "refresh_caches"
]

SCHEMAS = {
    # res_forecast
    "fore": {
        "table": "onhand",
        "encoding": "cp932",
        "delimiter": "\t",
        "date_format": "%d-%b-%y",
        "skip_footer": 2,
        "columns": {
            "RESERVATION_DATE": ("business_date", "date_ymd"),
            "MARKET_CODE_SEQ": ("channel_code", "str"),
            "NO_DEFINITE_ROOMS": ("room", "int"),
            "TOTAL_REVENUE": ("revenue", "int"),
            "NO_OF_GUESTS": ("pax", "int"),
        },
        "auto_columns": {
            "hotel_code": lambda ctx: ctx["hotel_code"],
            "created_at": lambda ctx: ctx["created_at"],
            "category_code": lambda ctx: CATEGORY_MAP[ctx["category"]]
        },
        "filter": lambda row, ctx: row["business_date"] >= ctx["created_at"],
        "zero_skip_columns": ["room", "revenue", "pax"]
    },
    # res_statistics
    "stat": {
        "table": "actual",
        "encoding": "cp932",
        "delimiter": "\t",
        "date_format": "%d-%b-%y",
        "skip_footer": 2,
        "columns": {
            "BUSINESS_DATE": ("business_date", "date_ymd"),
            "CF_MASTER_SEQ": ("channel_code", "str"),
            "NO_DEFINITE_ROOMS": ("room", "int"),
            "REVENUE": ("revenue", "int"),
            "IN_GUEST": ("pax", "int"),
        },
        "auto_columns": {
            "hotel_code": lambda ctx: ctx["hotel_code"],
            "category_code": lambda ctx: CATEGORY_MAP[ctx["category"]]
        },
        "filter": lambda row, ctx: row["business_date"] < ctx["created_at"],
        "zero_skip_columns": ["room", "revenue", "pax"]
    }
}