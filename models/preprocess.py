import pandas as pd
import numpy as np

def load_merged_data(db):
    sql = """
    SELECT a.*, w.temp, w.humidity, w.wind_speed, w.rainfall, w.pressure
    FROM air_quality a
    LEFT JOIN weather w ON a.city = w.city AND a.date = w.date
    ORDER BY a.city, a.date
    """
    df = db.query_to_df(sql)
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.month
    df["season"] = df["month"].map({
        1:"冬季",2:"冬季",3:"春季",4:"春季",5:"春季",
        6:"夏季",7:"夏季",8:"夏季",9:"秋季",10:"秋季",
        11:"秋季",12:"冬季"
    })
    return df

def get_missing_stats(df):
    missing = df.isnull().sum().reset_index()
    missing.columns = ["字段", "缺失数量"]
    missing["缺失率(%)"] = round(missing["缺失数量"] / len(df) * 100, 2)
    return missing


def fill_missing_values(df):
    numeric_cols = ["aqi", "pm2_5", "pm10", "so2", "no2", "co", "o3",
                    "temp", "humidity", "wind_speed", "rainfall", "pressure"]

    df = df.sort_values(["city", "date"]).copy()

    # 强制转换所有数值列为浮点型，无法转换的置为NaN
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # 按城市分组做线性插值 + 前后向填充
    for col in numeric_cols:
        df[col] = df.groupby("city")[col].transform(
            lambda x: x.interpolate(method="linear").bfill().ffill()
        )

    return df