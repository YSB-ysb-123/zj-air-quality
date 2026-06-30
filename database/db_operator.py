import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "air_quality.db")

class DatabaseOperator:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self.conn = None
        self.connect()

    def connect(self):
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def close(self):
        if self.conn:
            self.conn.close()

    def execute_sql(self, sql, params=None):
        cursor = self.conn.cursor()
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        self.conn.commit()
        return cursor

    def init_tables(self):
        self.execute_sql("""
        CREATE TABLE IF NOT EXISTS air_quality (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            date TEXT NOT NULL,
            aqi INTEGER,
            quality_level TEXT,
            pm2_5 REAL,
            pm10 REAL,
            so2 REAL,
            no2 REAL,
            co REAL,
            o3 REAL,
            UNIQUE(city, date)
        )
        """)

        self.execute_sql("""
        CREATE TABLE IF NOT EXISTS weather (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            date TEXT NOT NULL,
            temp REAL,
            humidity REAL,
            wind_speed REAL,
            rainfall REAL,
            pressure REAL,
            UNIQUE(city, date)
        )
        """)

        self.execute_sql("""
        CREATE TABLE IF NOT EXISTS predicted_aqi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL,
            date TEXT NOT NULL,
            predicted_aqi REAL,
            model_version TEXT,
            UNIQUE(city, date, model_version)
        )
        """)

    def insert_record(self, table, data_dict):
        keys = ", ".join(data_dict.keys())
        placeholders = ", ".join(["?"] * len(data_dict))
        sql = f"INSERT OR IGNORE INTO {table} ({keys}) VALUES ({placeholders})"
        self.execute_sql(sql, tuple(data_dict.values()))

    def query_to_df(self, sql):
        import pandas as pd
        return pd.read_sql(sql, self.conn)

if __name__ == "__main__":
    db = DatabaseOperator()
    db.init_tables()
    print("数据库初始化完成")