import time
import re
import os
import sqlite3
import unicodedata
import random
import logging
from datetime import datetime, timedelta
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import sys

# Setup logging
logging.basicConfig(
    filename='crawler.log', 
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class CafeFAdvancedCrawler:
    def __init__(self, db_path="cafef_news.db", headless=True, save_all=False, max_clicks=5000):
        self.db_path = db_path
        self.save_all = save_all  # Debug mode: save all articles, not just banks
        self.max_clicks = max_clicks  # Safety cap for button clicking
        self.driver = self._init_driver(headless)
        self._init_db()
        self.specific_bank_keywords = self._get_specific_bank_keywords()
        
    def _init_driver(self, headless):
        options = webdriver.ChromeOptions()
        if headless:
            options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        # Anti-detection / Politeness
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.93 Safari/537.36")
        
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)
    
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS news (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                title TEXT,
                published_time TIMESTAMP,
                url TEXT UNIQUE,
                summary TEXT,
                content_full TEXT,
                website TEXT,
                source_type TEXT,
                crawled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()

    def _get_specific_bank_keywords(self):
        """
        Defines precise keywords as per User Requirement A.
        Structure: ticker -> {ticker, common_name[], full_name_vi}
        """
        return [
            {"ticker": "VCB", "common_name": ["Vietcombank"], "full_name_vi": "Ngân hàng TMCP Ngoại thương Việt Nam"},
            {"ticker": "BID", "common_name": ["BIDV"], "full_name_vi": "Ngân hàng TMCP Đầu tư và Phát triển Việt Nam"},
            {"ticker": "CTG", "common_name": ["VietinBank"], "full_name_vi": "Ngân hàng TMCP Công Thương Việt Nam"},
            {"ticker": "TCB", "common_name": ["Techcombank"], "full_name_vi": "Ngân hàng TMCP Kỹ Thương Việt Nam"},
            {"ticker": "VPB", "common_name": ["VPBank"], "full_name_vi": "Ngân hàng TMCP Việt Nam Thịnh Vượng"},
            {"ticker": "MBB", "common_name": ["MB", "MB Bank"], "full_name_vi": "Ngân hàng TMCP Quân đội"},
            {"ticker": "ACB", "common_name": ["ACB"], "full_name_vi": "Ngân hàng TMCP Á Châu"},
            {"ticker": "STB", "common_name": ["Sacombank"], "full_name_vi": "Ngân hàng TMCP Sài Gòn Thương Tín"},
            {"ticker": "HDB", "common_name": ["HDBank"], "full_name_vi": "Ngân hàng TMCP Phát triển TPHCM"}, 
            {"ticker": "OCB", "common_name": ["OCB"], "full_name_vi": "Ngân hàng TMCP Phương Đông"},
            {"ticker": "LPB", "common_name": ["LPBank", "LienVietPostBank"], "full_name_vi": "Ngân hàng TMCP Bưu điện Liên Việt"},
            {"ticker": "TPB", "common_name": ["TPBank", "Tien Phong Bank"], "full_name_vi": "Ngân hàng TMCP Tiên Phong"},
            {"ticker": "VIB", "common_name": ["VIB"], "full_name_vi": "Ngân hàng TMCP Quốc Tế Việt Nam"},
            {"ticker": "SSB", "common_name": ["SeABank"], "full_name_vi": "Ngân hàng TMCP Đông Nam Á"},
            {"ticker": "MSB", "common_name": ["MSB", "Maritime Bank"], "full_name_vi": "Ngân hàng TMCP Hàng Hải Việt Nam"},
            {"ticker": "EIB", "common_name": ["Eximbank"], "full_name_vi": "Ngân hàng TMCP Xuất Nhập Khẩu Việt Nam"},
            {"ticker": "SHB", "common_name": ["SHB"], "full_name_vi": "Ngân hàng TMCP Sài Gòn - Hà Nội"},
            {"ticker": "SGB", "common_name": ["Saigonbank"], "full_name_vi": "Ngân hàng TMCP Sài Gòn Công Thương"},
            {"ticker": "NAB", "common_name": ["Nam A Bank", "Nam Á Bank"], "full_name_vi": "Ngân hàng TMCP Nam Á"},
            {"ticker": "BAB", "common_name": ["Bac A Bank", "Bắc Á Bank"], "full_name_vi": "Ngân hàng TMCP Bắc Á"},
            {"ticker": "BVB", "common_name": ["BVBank", "Viet Capital Bank", "Bản Việt"], "full_name_vi": "Ngân hàng TMCP Bản Việt"},
            {"ticker": "ABB", "common_name": ["ABBank", "An Bình"], "full_name_vi": "Ngân hàng TMCP An Bình"},
            {"ticker": "VBB", "common_name": ["VietBank"], "full_name_vi": "Ngân hàng TMCP Việt Nam Thương Tín"},
            {"ticker": "PGB", "common_name": ["PGBank"], "full_name_vi": "Ngân hàng TMCP Thịnh vượng và Phát triển"},
        ]

    def normalize_text(self, text):
        if not text: return ""
        text = unicodedata.normalize('NFKC', text)
        text = text.replace('–', '-').replace('—', '-').replace('−', '-')
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def extract_specific_matches(self, title, summary):
        """
        Returns list of tickers that match Rule 1 & Rule 2.
        Text = Title + Summary only. 
        """
        matched = set()
        text_norm = self.normalize_text(f"{title} {summary}").lower()
        
        for bank in self.specific_bank_keywords:
            ticker = bank['ticker']
            
            # --- Rule 1: Specific Matches ---
            
            # 1. Match Ticker (Strict Boundary)
            # (?<![A-Z0-9]){TICKER}(?![A-Z0-9])
            ticker_pattern = r'(?<![a-zA-Z0-9])' + re.escape(ticker.lower()) + r'(?![a-zA-Z0-9])'
            if re.search(ticker_pattern, text_norm):
                matched.add(ticker)
                continue
                
            # 2. Match Common Name and Full Name
            # Combine them for iteration
            names_to_check = bank['common_name'] + [bank['full_name_vi']]
            found_name = False
            for name in names_to_check:
                if not name: continue
                name_lower = name.lower()
                
                # Special Case: "MB" must be strictly boundary matched
                if name_lower == "mb":
                    mb_pattern = r'(?<![a-zA-Z0-9])mb(?![a-zA-Z0-9])'
                    if re.search(mb_pattern, text_norm):
                        found_name = True
                        break
                else:
                    # Generic phrase match
                    if name_lower in text_norm:
                        found_name = True
                        break
            
            if found_name:
                matched.add(ticker)
                
        return list(matched)

    def parse_time(self, time_str):
        if not time_str: return None
        time_str = self.normalize_text(time_str).lower()
        now = datetime.now()
        try:
            if "phút trước" in time_str:
                minutes = int(re.search(r'\d+', time_str).group())
                return now - timedelta(minutes=minutes)
            elif "giờ trước" in time_str:
                hours = int(re.search(r'\d+', time_str).group())
                return now - timedelta(hours=hours)
            elif "ngày trước" in time_str:
                days = int(re.search(r'\d+', time_str).group())
                return now - timedelta(days=days)
            elif "vừa xong" in time_str:
                return now
            else:
                 clean = re.sub(r'[^0-9:/ -]', '', time_str).strip()
                 try:
                     return datetime.strptime(clean, "%d/%m/%Y %H:%M")
                 except:
                     pass
                 try:
                     return datetime.strptime(clean, "%d-%m-%Y %H:%M")
                 except:
                     pass
                 match = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4}).*?(\d{1,2}:\d{2})', clean)
                 if match:
                      d = match.group(1).replace('-', '/')
                      t = match.group(2)
                      return datetime.strptime(f"{d} {t}", "%d/%m/%Y %H:%M")
        except Exception as e:
            logging.error(f"Date parse error '{time_str}': {e}")
        return None

    def fetch_article_content(self, url):
        content = ""
        for attempt in range(3):
            try:
                # Random delay
                time.sleep(random.uniform(0.5, 1.5))
                self.driver.get(url)
                try:
                    WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, ".content_text, #mainContent"))
                    )
                except:
                    pass 
                
                soup = BeautifulSoup(self.driver.page_source, 'html.parser')
                container = soup.select_one('.content_text') or soup.select_one('#mainContent') or soup.select_one('.detail-content')
                
                if container:
                    for script in container(["script", "style", "div.link-content-footer"]):
                        script.decompose()
                    content = container.get_text(separator="\n", strip=True)
                
                if content:
                    return content
            except Exception as e:
                logging.warning(f"Fetch content error {url} (Attempt {attempt+1}): {e}")
                time.sleep(2 * (attempt + 1)) 
        return content

    def save_to_db(self, item):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR IGNORE INTO news (ticker, title, published_time, url, summary, content_full, website, source_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                item['ticker'],
                item['title'],
                item['published_time'],
                item['url'],
                item['summary'],
                item['content_full'],
                'cafef.vn',
                item['source_type']
            ))
            conn.commit()
            conn.close()
            logging.info(f"Saved: {item['title'][:30]}...")
        except Exception as e:
            logging.error(f"DB Save error: {e}")

    def _print_progress(self, current_date, start_date, end_date):
        if not current_date or not start_date or not end_date:
            return
        
        # Avoid division by zero
        total_seconds = (end_date - start_date).total_seconds()
        if total_seconds <= 0: total_seconds = 1
            
        # We process from End -> Start.
        # Elapsed "work" is how far we've gone from EndDate downwards.
        # But `current_date` might be > `end_date` initially (e.g. today).
        
        # Distance from current item to start date
        remaining_seconds = (current_date - start_date).total_seconds()
        
        # If remaining is more than total (i.e. we are in future of end_date), 0% done of the RANGE.
        # If remaining is <= 0 (we passed start_date), 100% done.
        
        # Percent completed = 1 - (remaining / total)
        percent = 0.0
        if remaining_seconds <= 0:
            percent = 100.0
        elif remaining_seconds >= total_seconds:
            percent = 0.0
        else:
            percent = (1.0 - (remaining_seconds / total_seconds)) * 100.0
            
        sys.stdout.write(f"\rCrawling: {current_date.strftime('%d/%m/%Y')} - Progress: {percent:.2f}%")
        sys.stdout.flush()
    
    def click_view_more(self, prev_count):
        """
        Robust helper to click 'Xem thêm' button with multi-method fallback.
        
        Args:
            prev_count: Number of .tlitem elements before clicking
            
        Returns:
            bool: True if click succeeded and new items loaded, False otherwise
        """
        # Multi-selector fallback (per spec)
        selectors = [
            ".list__viewmore .btn-viewmore",  # Primary: button inside wrapper
            ".btn-viewmore",                   # Fallback 1: just the button
            "div.btn-viewmore"                 # Fallback 2: div variant
        ]
        
        button = None
        selector_used = None
        
        # Try each selector
        for selector in selectors:
            try:
                button = self.driver.find_element(By.CSS_SELECTOR, selector)
                if button and button.is_displayed():
                    selector_used = selector
                    logging.info(f"Found 'Xem thêm' button using selector: {selector}")
                    break
            except:
                continue
        
        if not button:
            logging.warning("Could not find 'Xem thêm' button with any selector")
            return False
        
        # Scroll button into view
        try:
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
            time.sleep(0.5)
        except Exception as e:
            logging.error(f"Failed to scroll button into view: {e}")
            return False
        
        # Wait for button to be clickable
        try:
            WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, selector_used))
            )
        except Exception as e:
            logging.warning(f"Button not clickable after wait: {e}")
            # Continue anyway, try to click
        
        # Multi-method click with fallbacks
        click_success = False
        click_method = None
        
        # Method 1: ActionChains
        try:
            ActionChains(self.driver).move_to_element(button).click().perform()
            click_method = "ActionChains"
            click_success = True
            logging.info(f"Clicked using {click_method}")
        except Exception as e:
            logging.warning(f"ActionChains click failed: {e}")
            
            # Method 2: JavaScript click
            try:
                self.driver.execute_script("arguments[0].click();", button)
                click_method = "JavaScript"
                click_success = True
                logging.info(f"Clicked using {click_method}")
            except Exception as e2:
                logging.warning(f"JavaScript click failed: {e2}")
                
                # Method 3: dispatchEvent click
                try:
                    self.driver.execute_script("""
                        var btn = arguments[0];
                        var event = new MouseEvent('click', {bubbles: true, cancelable: true, view: window});
                        btn.dispatchEvent(event);
                    """, button)
                    click_method = "dispatchEvent"
                    click_success = True
                    logging.info(f"Clicked using {click_method}")
                except Exception as e3:
                    logging.error(f"All click methods failed: {e3}")
                    return False
        
        if not click_success:
            return False
        
        # Wait for content to load
        time.sleep(random.uniform(4.0, 6.0))
        
        # Verify new items loaded
        try:
            new_count = len(self.driver.find_elements(By.CSS_SELECTOR, '.tlitem'))
            if new_count > prev_count:
                logging.info(f"✓ New content loaded: {prev_count} → {new_count} items (method: {click_method})")
                return True
            else:
                logging.warning(f"✗ No new items after click: still {new_count} items")
                return False
        except Exception as e:
            logging.error(f"Failed to verify item count: {e}")
            return False


    def crawl_category(self, category_url, start_date, end_date):
        """
        Crawl news from category page with robust 'Xem thêm' button clicking.
        
        Key features:
        - Decoupled loading from filtering (load regardless of matches)
        - seen_urls deduplication
        - Time-based stopping (last_item_time < start_date)
        - MAX_CLICKS safety cap
        - Robust click_view_more helper
        """
        logging.info(f"Crawling Category: {category_url}")
        self.driver.get(category_url)
        
        print(f"\nStarting crawl for {category_url}...")
        
        # State tracking
        seen_urls = set()
        click_count = 0
        stop_crawling = False
        
        while not stop_crawling:
            # Wait for items to be present
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, '.tlitem'))
                )
            except:
                logging.warning("Timeout waiting for .tlitem elements")
                # Continue to parse what we have
            
            # Parse current DOM
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            items = soup.select('.tlitem')
            
            if not items:
                logging.warning("No .tlitem found on page")
                print("\nNo items found. Stopping.")
                break
            
            # Determine last_item_time for stopping logic
            last_item_time = None
            for item in reversed(items):  # Check from bottom-most
                time_node = item.select_one('.time')
                if time_node:
                    last_item_time = self.parse_time(time_node.get_text(strip=True))
                    if last_item_time:
                        break
            
            # Update progress
            if last_item_time:
                self._print_progress(last_item_time, start_date, end_date)
            
            # PRIMARY STOP CONDITION: Time-based
            if last_item_time and last_item_time < start_date:
                print(f"\n✓ Reached target date: {last_item_time.strftime('%d/%m/%Y')} < {start_date.strftime('%d/%m/%Y')}")
                logging.info(f"Stop: last_item_time ({last_item_time}) < start_date ({start_date})")
                stop_crawling = True
                break
            
            # Process ALL items (filter by seen_urls)
            items_processed_this_batch = 0
            items_saved_this_batch = 0
            
            for item in items:
                title_node = item.select_one('h3 a')
                if not title_node:
                    continue
                
                # Build URL
                href = title_node.get('href', '')
                if href.startswith('/'):
                    link = "https://cafef.vn" + href
                else:
                    link = href
                
                # Deduplication
                if link in seen_urls:
                    continue
                seen_urls.add(link)
                items_processed_this_batch += 1
                
                # Parse time
                time_node = item.select_one('.time')
                pub_date = self.parse_time(time_node.get_text(strip=True)) if time_node else None
                
                # Filter by date window
                if pub_date:
                    if pub_date > end_date:
                        continue  # Too new
                    if pub_date < start_date:
                        continue  # Too old (will be caught by global stop)
                    
                    # Extract title and summary
                    title = title_node.get_text(strip=True)
                    sapo = item.select_one('.sapo').get_text(strip=True) if item.select_one('.sapo') else ""
                    
                    # FILTER LOGIC
                    if self.save_all:
                        # DEBUG MODE: Save everything
                        content = self.fetch_article_content(link)
                        self.save_to_db({
                            'ticker': 'ALL',
                            'title': title,
                            'published_time': pub_date,
                            'url': link,
                            'summary': sapo,
                            'content_full': content,
                            'source_type': 'category'
                        })
                        items_saved_this_batch += 1
                    else:
                        # NORMAL MODE: Filter by bank keywords
                        matched_tickers = self.extract_specific_matches(title, sapo)
                        if matched_tickers:
                            content = self.fetch_article_content(link)
                            self.save_to_db({
                                'ticker': ",".join(matched_tickers),
                                'title': title,
                                'published_time': pub_date,
                                'url': link,
                                'summary': sapo,
                                'content_full': content,
                                'source_type': 'category'
                            })
                            items_saved_this_batch += 1
            
            logging.info(f"Batch: processed={items_processed_this_batch}, saved={items_saved_this_batch}, total_seen={len(seen_urls)}")
            
            # TRY TO LOAD MORE (DECOUPLED FROM FILTERING!)
            # Always attempt to click "Xem thêm" if we haven't stopped yet
            if not stop_crawling:
                # Safety cap check
                if click_count >= self.max_clicks:
                    print(f"\n⚠ Reached MAX_CLICKS safety cap ({self.max_clicks}). Stopping.")
                    logging.warning(f"Stop: click_count ({click_count}) >= max_clicks ({self.max_clicks})")
                    stop_crawling = True
                    break
                
                # Get current item count
                prev_count = len(self.driver.find_elements(By.CSS_SELECTOR, '.tlitem'))
                
                # Attempt to click "Xem thêm"
                click_success = self.click_view_more(prev_count)
                click_count += 1
                
                if click_success:
                    logging.info(f"Click {click_count}/{self.max_clicks}: SUCCESS")
                    # Continue to next iteration to process new items
                else:
                    # Button not found or click failed
                    logging.info(f"Click {click_count}/{self.max_clicks}: FAILED - button not found")
                    # Incremental scroll down and retry (per spec)
                    logging.info("Trying incremental scroll...")
                    self.driver.execute_script("window.scrollBy(0, 500);")
                    time.sleep(2)
                    
                    # Retry once more
                    retry_prev_count = len(self.driver.find_elements(By.CSS_SELECTOR, '.tlitem'))
                    retry_success = self.click_view_more(retry_prev_count)
                    
                    if not retry_success:
                        # Button truly doesn't exist
                        print("\n✓ No more 'Xem thêm' button found (retried). End of list.")
                        logging.info("Stop: button not found after retry")
                        stop_crawling = True
        
        print("\nDone category.")
        
        print(f"\nStarting crawl for {category_url}...")
        
        processed_count = 0 
        
        while not stop_crawling:
            # Wait for items to be present?
            try:
                # Short wait to ensure DOM is updated after click
                WebDriverWait(self.driver, 5).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, '.tlitem'))
                )
            except:
                pass # Continue to parse what we have
                
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            items = soup.select('.tlitem')
            
            if not items:
                logging.warning("No items found on page.")
                print("No items found.")
                break
            
            total_items = len(items)
            new_items = items[processed_count:] 
            
            # If no new items appeared after click, detection might be stuck or end of list
            if not new_items and processed_count > 0:
                # Try waiting a bit more or verify if button is gone
                pass 

            # Check last item for date (Global stop condition)
            last_item_time = None
            if items:
                # Check the last few items to be sure, sometimes ads/stickies mess up order
                # But usually CafeF chronological.
                # Use the very last item.
                last_node = items[-1].select_one('.time')
                if last_node:
                    last_item_time = self.parse_time(last_node.get_text(strip=True))

            # Update Progress based on the last item in the viewport
            if last_item_time:
                self._print_progress(last_item_time, start_date, end_date)
            
            # STOP Condition: old data
            if last_item_time and last_item_time < start_date:
                print(f"\\nReached date {last_item_time} < {start_date}. Stopping.")
                stop_crawling = True
            
            # Process ONLY new items
            for item in new_items:
                title_node = item.select_one('h3 a')
                if not title_node: continue
                link = "https://cafef.vn" + title_node['href'] if title_node['href'].startswith('/') else title_node['href']
                
                time_node = item.select_one('.time')
                pub_date = self.parse_time(time_node.get_text(strip=True)) if time_node else None
                
                # Filter by date window
                if pub_date:
                    if pub_date > end_date:
                        continue # Too new
                    if pub_date < start_date:
                         # We might see an old item before the very last one?
                         # Just skip it, let the global check determine stop.
                         continue
                         
                    # FILTER LOGIC (Rule 1 & Rule 2 compliance)
                    title = title_node.get_text(strip=True)
                    sapo = item.select_one('.sapo').get_text(strip=True) if item.select_one('.sapo') else ""
                    
                    if self.save_all:
                        # DEBUG MODE: Save all articles without filtering
                        content = self.fetch_article_content(link)
                        self.save_to_db({
                            'ticker': 'ALL',  # Mark as unfiltered
                            'title': title,
                            'published_time': pub_date,
                            'url': link,
                            'summary': sapo,
                            'content_full': content,
                            'source_type': 'category'
                        })
                    else:
                        # NORMAL MODE: Filter by bank keywords
                        matched_tickers = self.extract_specific_matches(title, sapo)
                        
                        if matched_tickers:
                            content = self.fetch_article_content(link)
                            self.save_to_db({
                                'ticker': ",".join(matched_tickers),
                                'title': title,
                                'published_time': pub_date,
                                'url': link,
                                'summary': sapo,
                                'content_full': content,
                                'source_type': 'category'
                            })
            
            # Update processed count
            processed_count = total_items
            
            # CRITICAL: Only try to click button if:
            # 1. We've processed all current items (processed_count == total_items)
            # 2. We haven't reached the date threshold yet (not stop_crawling)
            # 3. We actually HAD new items to process (suggests more might exist)
            
            if not stop_crawling and len(new_items) > 0:
                # CLICK "Xem thêm" with RETRY LOGIC
                # CafeF loads old content slowly, need to wait and verify
                
                button_found = False
                new_content_loaded = False
                max_retries = 5  # Increased from 3 to allow more retries
                retry_count = 0
                
                # FIX: Get fresh count from DOM, not cached value
                items_before_click = len(self.driver.find_elements(By.CSS_SELECTOR, '.tlitem'))
                
                while retry_count < max_retries and not new_content_loaded:
                    try:
                        # 1. Scroll ALL the way to bottom to trigger dynamic content load
                        self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                        time.sleep(2.0)  # Wait for JS to potentially render button
                        
                        # 2. CRITICAL: Wait for button to be rendered by JavaScript
                        # The button doesn't exist in initial HTML - it's added by JS!
                        try:
                            logging.info("Waiting for 'Xem thêm' button to appear (JS render)...")
                            button_element = WebDriverWait(self.driver, 15).until(
                                EC.presence_of_element_located((By.CSS_SELECTOR, ".list__viewmore .btn-viewmore"))
                            )
                            logging.info("Button appeared in DOM")
                        except Exception as wait_ex:
                            logging.warning(f"Button did not appear after 15s: {wait_ex}")
                            # Button truly doesn't exist
                            break
                        
                        # 3. Click button via JavaScript
                        click_script = """
                        var btn = document.querySelector('.list__viewmore .btn-viewmore');
                        if (btn) {
                            btn.scrollIntoView({ block: 'center' });
                            btn.click();
                            return true;
                        }
                        return false;
                        """
                        
                        result = self.driver.execute_script(click_script)
                        
                        if result:
                            button_found = True
                            logging.info(f"Successfully clicked 'Xem thêm' button (attempt {retry_count + 1})")
                            
                            # 4. CRITICAL: Wait longer for old content to load
                            # CafeF takes time to load historical data
                            wait_time = random.uniform(5.0, 7.0)
                            logging.info(f"Waiting {wait_time:.1f}s for content to load...")
                            time.sleep(wait_time)
                            
                            # 5. Verify new content actually appeared
                            soup_check = BeautifulSoup(self.driver.page_source, 'html.parser')
                            items_after = soup_check.select('.tlitem')
                            items_after_count = len(items_after)
                            
                            if items_after_count > items_before_click:
                                new_content_loaded = True
                                logging.info(f"New content loaded: {items_before_click} → {items_after_count} items")
                                break  # Success! Exit retry loop and continue to next iteration
                            else:
                                logging.warning(f"No new items after click (still {items_after_count}). Retry {retry_count + 1}/{max_retries}")
                                retry_count += 1
                                time.sleep(3.0)  # Wait before retry
                        else:
                            logging.warning("JavaScript could not find '.list__viewmore .btn-viewmore' button")
                            break  # Button doesn't exist, stop retrying
                            
                    except Exception as e:
                        logging.error(f"Click attempt {retry_count + 1} failed: {e}")
                        retry_count += 1
                        time.sleep(2.0)

                if not button_found:
                    # Button truly doesn't exist - we've reached the end
                    logging.info("No more 'Xem thêm' button found. End of list reached.")
                    stop_crawling = True
                elif not new_content_loaded:
                    # Button exists but no new content after retries
                    logging.warning(f"Button clicked {retry_count} times but no new content. Assuming end of list.")
                    stop_crawling = True
            elif not stop_crawling and len(new_items) == 0:
                # No new items in this iteration, but we haven't reached date threshold
                # This could mean button wasn't clicked or content didn't load
                # Try one more time to click the button
                logging.warning("No new items found in this iteration. Will try to continue...")
                # Don't stop yet, let next iteration try
        print("\\nDone category.")

    def crawl_events(self, start_date, end_date):
        print("\\nStarting crawl events...")
        count = 0
        total_banks = len(self.specific_bank_keywords)
        
        for bank in self.specific_bank_keywords:
            count += 1
            ticker = bank['ticker']
            print(f"[{count}/{total_banks}] Crawling events for {ticker}...")
            
            url = f"https://cafef.vn/du-lieu/tin-doanh-nghiep/{ticker}/Event.chn"
            logging.info(f"Crawling Events for {ticker}")
            
            try:
                self.driver.get(url)
                time.sleep(2)
            except Exception as e:
                continue
                
            stop_evt = False
            page = 0
            while not stop_evt: # Removed page limit
                soup = BeautifulSoup(self.driver.page_source, 'html.parser')
                container = soup.select_one('#divEvents ul')
                if not container: break
                
                items = container.select('li')
                
                # For progress update in event list (check last item)
                if items:
                    last_evt_time_node = items[-1].select_one('.timeTitle')
                    if last_evt_time_node:
                        last_evt_date = self.parse_time(last_evt_time_node.get_text(strip=True))
                        if last_evt_date:
                            self._print_progress(last_evt_date, start_date, end_date)

                for item in items:
                    time_node = item.select_one('.timeTitle')
                    if not time_node: continue
                    pub_date = self.parse_time(time_node.get_text(strip=True))
                    if not pub_date: continue
                    if pub_date < start_date: 
                        stop_evt = True
                        break
                    if pub_date > end_date: continue
                    
                    title_node = item.select_one('a.docnhanhTitle')
                    if not title_node: continue
                    link = "https://cafef.vn" + title_node['href'] if title_node['href'].startswith('/') else title_node['href']
                    title = title_node.get_text(strip=True)
                    
                    content = None
                    
                    self.save_to_db({
                        'ticker': ticker,
                        'title': title,
                        'published_time': pub_date,
                        'url': link,
                        'summary': "",
                        'content_full': content,
                        'source_type': 'event'
                    })
                
                if stop_evt: break
                try:
                    next_btn = self.driver.find_element(By.ID, "aNext")
                    if next_btn.is_displayed():
                        next_btn.click()
                        page += 1
                        time.sleep(random.uniform(2.0, 3.5))
                    else: stop_evt = True
                except: stop_evt = True
        print("\\nDone events.")

    def export_debug_data(self, output_path="debug_all_articles.xlsx"):
        """
        Export all crawled articles when save_all=True.
        Useful for debugging to see what was actually crawled vs. filtered.
        """
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        df = pd.read_sql_query("""
            SELECT published_time, title, ticker, url, summary
            FROM news 
            ORDER BY published_time DESC
        """, conn)
        df.to_excel(output_path, index=False)
        conn.close()
        print(f"✓ Debug data exported to: {output_path}")
        return output_path
    
    def close(self):
        self.driver.quit()

if __name__ == "__main__":
    pass
