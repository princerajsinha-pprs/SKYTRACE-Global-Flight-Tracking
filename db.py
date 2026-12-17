import sqlite3
from pathlib import Path
import pandas as pd
DB_PATH = Path(__file__).resolve().parent / "flight_history.db"

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, recorded_at TEXT NOT NULL,
            icao24 TEXT, callsign TEXT, country TEXT, latitude REAL, longitude REAL,
            altitude_m REAL, speed_kmh REAL, heading REAL, on_ground INTEGER)""")

def save_positions(df):
    if df is None or df.empty: return
    data = df.copy()
    data["recorded_at"] = pd.Timestamp.now(tz="UTC").isoformat()
    cols = ["recorded_at","icao24","callsign","country","latitude","longitude",
            "altitude_m","speed_kmh","heading","on_ground"]
    for c in cols:
        if c not in data: data[c] = None
    with sqlite3.connect(DB_PATH) as con:
        data[cols].to_sql("positions", con, if_exists="append", index=False)

def load_recent_positions(limit=250):
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(
            "SELECT recorded_at,callsign,icao24,country,latitude,longitude,altitude_m,speed_kmh FROM positions ORDER BY id DESC LIMIT ?",
            con, params=(int(limit),))
