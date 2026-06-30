import pandas as pd
import numpy as np

def calc_correlation_matrix(df, method="pearson"):
    cols = ["pm2_5", "pm10", "so2", "no2", "co", "o3",
            "temp", "humidity", "wind_speed", "rainfall"]
    corr_matrix = df[cols].corr(method=method)
    return corr_matrix

def calc_by_season(df, method="pearson"):
    result = {}
    for season in ["春季", "夏季", "秋季", "冬季"]:
        sub_df = df[df["season"] == season]
        if len(sub_df) > 0:
            result[season] = calc_correlation_matrix(sub_df, method)
    return result