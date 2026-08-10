import os
import json
import time
import hashlib
import logging
import random
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, HttpUrl, ValidationError

# Setup structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}'
)
logger = logging.getLogger(__name__)

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/dummy-repo)"
BASE_URL = "https://books.toscrape.com/catalogue/page-1.html"
CACHE_DIR = "cache"
OUTPUT_DIR = "output"
TIMEOUT = 10  # seconds

os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

class BookRecord(BaseModel):
    title: str
    product_url: HttpUrl
    price_gbp: float
    price_text: str
    availability_text: str
    rating_text: str
    description: str | None
    source_page: HttpUrl
    fetched_at: str

class Scraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.stats = {
            "start_time": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": 0.0,
            "pages_fetched": 0,
            "cache_hits": 0,
            "valid_records": 0,
            "invalid_records": 0,
            "failed_pages": 0
        }

    def get_cache_path(self, url):
        # Create a safe filename using a hash of the URL
        url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()
        return os.path.join(CACHE_DIR, f"{url_hash}.html")

    def fetch_page(self, url, delay=0.5):
        cache_path = self.get_cache_path(url)
        if os.path.exists(cache_path):
            with open(cache_path, 'r', encoding='utf-8') as f:
                html = f.read()
            self.stats["cache_hits"] += 1
            print(f"CACHE HIT: {url} ({len(html)} bytes)")
            return html

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                time.sleep(delay)
                response = self.session.get(url, timeout=TIMEOUT)
                
                if response.status_code == 200:
                    html = response.text
                    with open(cache_path, 'w', encoding='utf-8') as f:
                        f.write(html)
                    self.stats["pages_fetched"] += 1
                    print(f"FETCH: {url} ({len(html)} bytes)")
                    return html
                
                if response.status_code in (404, 403):
                    logger.error(f"Permanent error {response.status_code} for {url}. Skipping.")
                    self.stats["failed_pages"] += 1
                    return None
                    
                if response.status_code >= 500:
                    logger.warning(f"Server error {response.status_code} for {url}. Attempt {attempt}/{max_attempts}.")
                    if "Retry-After" in response.headers:
                        retry_after = int(response.headers["Retry-After"])
                        time.sleep(retry_after)
                    else:
                        time.sleep(min(2 ** attempt + random.uniform(0, 1), 60))
                    continue

                # For other codes like 400
                logger.error(f"Unexpected status {response.status_code} for {url}. Skipping.")
                self.stats["failed_pages"] += 1
                return None

            except requests.RequestException as e:
                logger.warning(f"Request failed: {e}. Attempt {attempt}/{max_attempts}")
                time.sleep(min(2 ** attempt + random.uniform(0, 1), 60))

        logger.error(f"Failed to fetch {url} after {max_attempts} attempts.")
        self.stats["failed_pages"] += 1
        return None

    def discover_catalogue_pages(self, max_pages=3):
        discovered_links = set()
        current_page_url = BASE_URL
        pages_processed = 0

        while current_page_url and pages_processed < max_pages:
            html = self.fetch_page(current_page_url)
            if not html:
                break
                
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract book links
            for article in soup.select('article.product_pod'):
                a_tag = article.select_one('h3 a')
                if a_tag and 'href' in a_tag.attrs:
                    href = a_tag['href']
                    absolute_url = urljoin(current_page_url, href)
                    discovered_links.add(absolute_url)
            
            pages_processed += 1
            
            # Find next page
            next_li = soup.select_one('li.next a')
            if next_li and 'href' in next_li.attrs:
                next_href = next_li['href']
                current_page_url = urljoin(current_page_url, next_href)
            else:
                current_page_url = None

        print(f"catalogue_pages={pages_processed}, discovered={len(discovered_links)}, unique_urls={len(discovered_links)}")
        return list(discovered_links)

    def extract_book_details(self, url, source_page):
        html = self.fetch_page(url)
        if not html:
            return None
            
        soup = BeautifulSoup(html, 'html.parser')
        
        # We aim our selectors at the product area (article.product_page)
        product_main = soup.select_one('article.product_page')
        if not product_main:
            return None
            
        title_tag = product_main.select_one('div.product_main h1')
        title = title_tag.text.strip() if title_tag else ""
        
        price_tag = product_main.select_one('div.product_main p.price_color')
        price_text = price_tag.text.strip() if price_tag else ""
        
        availability_tag = product_main.select_one('div.product_main p.instock.availability')
        availability_text = availability_tag.text.strip() if availability_tag else ""
        
        rating_p = product_main.select_one('div.product_main p.star-rating')
        rating_text = ""
        if rating_p:
            classes = rating_p.get('class', [])
            for c in classes:
                if c != 'star-rating':
                    rating_text = c
                    break
                    
        desc_p = product_main.select_one('div#product_description ~ p')
        description = desc_p.text.strip() if desc_p else None

        fetched_at = datetime.now(timezone.utc).isoformat()
        
        return {
            "title": title,
            "product_url": url,
            "price_text": price_text,
            "availability_text": availability_text,
            "rating_text": rating_text,
            "description": description,
            "source_page": source_page,
            "fetched_at": fetched_at
        }

    def clean_price(self, price_text):
        # Turn "£51.77" into 51.77
        match = re.search(r'[\d\.]+', price_text)
        if match:
            return float(match.group())
        return 0.0

    def run(self, max_pages=3):
        start_time = time.time()
        book_urls = self.discover_catalogue_pages(max_pages)
        
        # Intentionally inject one fake URL to prove fault tolerance
        book_urls.append("https://books.toscrape.com/catalogue/made-up-book-does-not-exist_9999/index.html")

        valid_records = []
        invalid_records = []
        
        for idx, url in enumerate(book_urls):
            source_page = f"https://books.toscrape.com/catalogue/page-{(idx // 20) + 1}.html"
            raw_record = self.extract_book_details(url, source_page)
            if not raw_record:
                # the page failed to fetch (logged inside fetch_page)
                continue
                
            # Stage 4: Clean and Validate
            raw_record['price_gbp'] = self.clean_price(raw_record['price_text'])
            
            try:
                # Validate against schema
                record = BookRecord(**raw_record)
                
                # Check for duplicates (idempotency step)
                if not any(r['product_url'] == str(record.product_url) for r in valid_records):
                    valid_records.append(json.loads(record.model_dump_json()))
                
                self.stats["valid_records"] += 1
            except ValidationError as e:
                logger.error(f"Validation error for {url}: {e}")
                self.stats["invalid_records"] += 1
                invalid_records.append({
                    "url": url,
                    "record": raw_record,
                    "errors": e.errors()
                })

        # Save output
        with open(os.path.join(OUTPUT_DIR, 'books.json'), 'w', encoding='utf-8') as f:
            json.dump(valid_records, f, indent=2)
            
        with open(os.path.join(OUTPUT_DIR, 'errors.json'), 'w', encoding='utf-8') as f:
            json.dump(invalid_records, f, indent=2)

        self.stats["duration_seconds"] = round(time.time() - start_time, 2)
        
        with open(os.path.join(OUTPUT_DIR, 'run-report.json'), 'w', encoding='utf-8') as f:
            json.dump(self.stats, f, indent=2)

        print(f"Run finished in {self.stats['duration_seconds']}s.")
        print(f"Valid records: {len(valid_records)}")
        print(f"Failed pages: {self.stats['failed_pages']}")
        
        # Generate Tiny Dashboard
        self.generate_dashboard(valid_records)

    def generate_dashboard(self, records):
        prices = [r['price_gbp'] for r in records if r.get('price_gbp')]
        min_price = min(prices) if prices else 0
        max_price = max(prices) if prices else 0
        
        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Scraper Dashboard</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; max-width: 800px; margin: 40px auto; padding: 20px; background-color: #f9f9f9; }}
        .card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }}
        h1, h2 {{ color: #333; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; }}
        .stat-box {{ padding: 15px; background: #eef2f5; border-radius: 8px; text-align: center; }}
        .stat-value {{ font-size: 24px; font-weight: bold; color: #0056b3; }}
    </style>
</head>
<body>
    <h1>📚 Scraper Dashboard</h1>
    <div class="card">
        <h2>Run Summary</h2>
        <div class="stats-grid">
            <div class="stat-box">
                <div>Valid Records</div>
                <div class="stat-value">{len(records)}</div>
            </div>
            <div class="stat-box">
                <div>Failed Pages</div>
                <div class="stat-value">{self.stats['failed_pages']}</div>
            </div>
            <div class="stat-box">
                <div>Price Range</div>
                <div class="stat-value">£{min_price:.2f} - £{max_price:.2f}</div>
            </div>
            <div class="stat-box">
                <div>Duration</div>
                <div class="stat-value">{self.stats['duration_seconds']}s</div>
            </div>
        </div>
        <p><small>Last run: {self.stats['start_time']}</small></p>
    </div>
</body>
</html>"""
        with open(os.path.join(OUTPUT_DIR, 'dashboard.html'), 'w', encoding='utf-8') as f:
            f.write(html_content)

if __name__ == "__main__":
    scraper = Scraper()
    scraper.run(max_pages=3)
