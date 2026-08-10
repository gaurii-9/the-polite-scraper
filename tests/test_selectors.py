import os
import unittest
from bs4 import BeautifulSoup
import sys

# Add src to path so we can import our scraper
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../src')))
from main import Scraper

class TestSelectors(unittest.TestCase):
    def setUp(self):
        self.scraper = Scraper()
        self.fixtures_dir = os.path.join(os.path.dirname(__file__), 'fixtures')

    def _read_fixture(self, filename):
        with open(os.path.join(self.fixtures_dir, filename), 'r', encoding='utf-8') as f:
            return f.read()

    def test_missing_description(self):
        # Override fetch_page to return our local fixture HTML
        html = self._read_fixture('book_missing_desc.html')
        self.scraper.fetch_page = lambda url: html
        
        record = self.scraper.extract_book_details('http://fakeurl.com', 'http://fakesource.com')
        self.assertIsNotNone(record)
        self.assertEqual(record['title'], 'The Book With No Description')
        self.assertEqual(record['price_text'], '£10.50')
        self.assertEqual(record['rating_text'], 'Two')
        self.assertIsNone(record['description'])

    def test_extra_whitespace(self):
        html = self._read_fixture('book_extra_whitespace.html')
        self.scraper.fetch_page = lambda url: html
        
        record = self.scraper.extract_book_details('http://fakeurl.com', 'http://fakesource.com')
        self.assertIsNotNone(record)
        self.assertEqual(record['title'], 'The Book With Whitespace')
        self.assertEqual(record['price_text'], '£99.99')
        self.assertEqual(record['availability_text'], 'In stock (1 available)')
        self.assertEqual(record['rating_text'], 'Five')
        self.assertEqual(record['description'], 'This description has lots of surrounding whitespace.')

if __name__ == '__main__':
    unittest.main()
