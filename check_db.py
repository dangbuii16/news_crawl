import sqlite3
import pandas as pd
import time

db_path = "output/cafef_news.db"
try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT count(*) FROM news")
    count = cursor.fetchone()[0]
    print(f"Total records in DB: {count}")
    
    print("\nRecent 5 records:")
    df = pd.read_sql_query("SELECT ticker, source_type, title, published_time FROM news ORDER BY id DESC LIMIT 5", conn)
    print(df)
    conn.close()
except Exception as e:
    print(f"Error reading DB: {e}")
