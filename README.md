# Polite Scraper Pipeline

This project is a polite web scraper built to fetch book details from the first three catalogue pages of **Books to Scrape**. It demonstrates best practices for scraping, including politeness, classification, schema validation, fault tolerance, and comprehensive reporting.

## Target Classification

* **Target Site**: [Books to Scrape](http://books.toscrape.com/)
* **Why**: The site explicitly states it is a sandbox built for people to practice scraping on. This serves as our permission to automate data collection from it.
* **Scope**: We are scraping the first 3 catalogue pages, extracting details from approximately 60 book pages.
* **Data Collected**: We collect the book title, product URL, price, availability, rating, and description, along with metadata (source page and fetch timestamp).
* **Appropriateness**: Extracting this data is appropriate here as the site is designed precisely for scraping practice.
* **Ethics Pledge**: I will not reuse this code on another site without checking its rules and terms first. I will use official APIs when available, never bypass logins or paywalls, and collect only the data I need.

## Robots.txt Result

Requested `https://books.toscrape.com/robots.txt` on 2026-08-10.
Result: **no robots file found** (Returned 404 Not Found). A missing file is not permission, but given the site's explicit text that it is a sandbox, we proceed.

## Record Schema

We validate the scraped data using Pydantic before storing it. The schema is:

```python
{
    "title": str,
    "product_url": str, # Validated as absolute URL
    "price_gbp": float, # Cleaned from price_text
    "price_text": str,
    "availability_text": str,
    "rating_text": str,
    "description": Optional[str],
    "source_page": str,
    "fetched_at": str # ISO format timestamp
}
```

## Politeness Rules Followed

1. **User-Agent**: We send an honest user-agent (`FlyRankInternship-A9/1.0 (+https://github.com/dummy-repo)`) so the site owner knows who we are.
2. **Delay**: We wait at least 0.5 seconds between real network requests.
3. **Timeout**: We enforce a strict timeout on every HTTP request so we never hang the connection indefinitely.
4. **Cache**: We cache all fetched HTML pages locally to `cache/`. Re-runs read from disk instead of hammering the site.
5. **Retries with Backoff**: We retry 5xx server errors and timeouts using exponential backoff with jitter and respect `Retry-After` headers if present. We do *not* retry 403 or 404 errors.

## Limitations

* **Limitation**: This scraper is tightly coupled to the exact HTML structure of `books.toscrape.com` as of August 2026. If the site redesigns its CSS classes or HTML layout, the CSS selectors in this scraper will fail.

## Browser Note

**Why this assignment needed no browser**: The data we need is already present in the static HTML the server sends back upon an initial HTTP GET request. A headless browser (like Puppeteer or Playwright) would unnecessarily execute JavaScript, render CSS, and use significant compute resources, adding cost without any benefit.

## Installation and Execution (Python Lane)

### Prerequisites
- Python 3.10+

### Installation
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Run Command
```bash
python3 src/main.py
```

After running, check `output/books.json`, `output/run-report.json`, and `output/dashboard.html` for results.

## Sample Run Report

```json
{
  "start_time": "2026-08-10T16:39:08.002401+00:00",
  "duration_seconds": 76.72,
  "pages_fetched": 63,
  "cache_hits": 0,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 1
}
```
