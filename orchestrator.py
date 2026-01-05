from cafef_crawler import CafeFAdvancedCrawler
from datetime import datetime
import pandas as pd
import sqlite3
import os

# CONFIG
START_DATE = datetime(2025, 12, 4)
END_DATE = datetime(2026, 1, 4)
OUTPUT_DIR = "output"

if not os.path.exists(OUTPUT_DIR):
    os.makedirs(OUTPUT_DIR)

def main():
    crawler = CafeFAdvancedCrawler(db_path=f"{OUTPUT_DIR}/cafef_news.db", headless=True)
    
    print(f"--- START CRAWLING: {START_DATE} to {END_DATE} ---")
    
    # 1. Crawl Category: Tai Chinh Ngan Hang
    # Using general stock market page as before or specific finance page?
    # User req: "https://cafef.vn/tai-chinh-ngan-hang.chn"
    cat_url = "https://cafef.vn/tai-chinh-ngan-hang.chn"
    print(f"Crawling Category: {cat_url}")
    crawler.crawl_category(cat_url, START_DATE, END_DATE)
    
    # 2. Crawl Events
    # User req: "Crawl company event"
    print("Crawling Events...")
    crawler.crawl_events(START_DATE, END_DATE)
    
    crawler.close()
    print("--- CRAWLING FINISHED ---")
    
    # 3. Export to Excel
    print("Exporting to Excel...")
    conn = sqlite3.connect(f"{OUTPUT_DIR}/cafef_news.db")
    df = pd.read_sql_query("SELECT * FROM news", conn)
    conn.close()
    
    exclude_cols = ['content_full'] # Keep full content in DB, maybe too heavy for Excel? 
    # User said: "Lưu dữ liệu nặng ra SQL". "Lưu ra cả Excel". 
    # Usually Excel output for user reading, maybe include content if not too huge.
    # Let's include everything but be mindful. 
    
    excel_path = f"{OUTPUT_DIR}/banks_news_{START_DATE.strftime('%d%m%y')}_{END_DATE.strftime('%d%m%y')}.xlsx"
    df.to_excel(excel_path, index=False)
    print(f"Saved: {excel_path} ({len(df)} records)")

if __name__ == "__main__":
    main()
