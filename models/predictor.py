import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

def build_features(df):
    df = df.copy()
    df = df.sort_values(["city", "date"])
    df["aqi_lag1"] = df.groupby("city")["aqi"].shift(1)
    df["aqi_lag3"] = df.groupby("city")["aqi"].shift(3)
    df["pm25_lag1"] = df.groupby("city")["pm2_5"].shift(1)

    df["month"] = df["date"].dt.month
    df["dayofweek"] = df["date"].dt.dayofweek
    df["pm25_pm10_ratio"] = df["pm2_5"] / (df["pm10"] + 1e-6)

    df = df.dropna(subset=["aqi_lag1", "aqi_lag3", "pm25_lag1"])
    return df

def evaluate_predictions(y_true, y_pred):
    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    r2 = r2_score(y_true, y_pred)

    mask = y_true != 0
    mape = np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100

    denominator = (np.abs(y_true) + np.abs(y_pred)) / 2
    mask_s = denominator != 0
    smape = np.mean(np.abs(y_true[mask_s] - y_pred[mask_s]) / denominator[mask_s]) * 100

    return {
        "MAE": round(mae, 2),
        "RMSE": round(rmse, 2),
        "R²": round(r2, 3),
        "MAPE(%)": round(mape, 2),
        "SMAPE(%)": round(smape, 2)
    }

def train_model(df):
    df = build_features(df)

    feature_cols = [
        "aqi_lag1", "aqi_lag3", "pm25_lag1",
        "temp", "humidity", "wind_speed", "rainfall",
        "month", "dayofweek", "pm25_pm10_ratio", "city"
    ]
    X = df[feature_cols]
    y = df["aqi"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, shuffle=False
    )

    numeric_cols = [c for c in feature_cols if c != "city"]
    cat_cols = ["city"]

    preprocessor = ColumnTransformer([
        ("num", StandardScaler(), numeric_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols)
    ])

    model = Pipeline([
        ("preprocessor", preprocessor),
        ("regressor", RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1))
    ])

    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    baseline_pred = np.full_like(y_test, y_train.mean())

    metrics_model = evaluate_predictions(y_test.values, y_pred)
    metrics_baseline = evaluate_predictions(y_test.values, baseline_pred)

    result_df = pd.DataFrame({
        "基线模型": metrics_baseline,
        "当前模型": metrics_model
    }).T

    pred_df = pd.DataFrame({
        "city": X_test["city"].values,
        "date": df.loc[X_test.index, "date"].values,
        "predicted_aqi": y_pred,
        "true_aqi": y_test.values
    })

    return model, result_df, pred_df