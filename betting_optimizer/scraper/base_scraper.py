"""Base scraper class with common functionality."""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
import time
import random
import logging

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Abstract base class for all scrapers."""

    def __init__(self, use_selenium: bool = True, headless: bool = True):
        self.use_selenium = use_selenium
        self.headless = headless
        self.driver = None
        self.session = requests.Session()
        self._setup_session()

    def _setup_session(self):
        """Setup requests session with headers."""
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })

    def _init_driver(self) -> webdriver.Chrome:
        """Initialize Selenium Chrome driver."""
        options = Options()
        if self.headless:
            options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)

        driver = webdriver.Chrome(options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        return driver

    def get_driver(self) -> webdriver.Chrome:
        """Get or create Selenium driver."""
        if self.driver is None:
            self.driver = self._init_driver()
        return self.driver

    def close_driver(self):
        """Close Selenium driver."""
        if self.driver:
            self.driver.quit()
            self.driver = None

    def random_delay(self, min_sec: float = 1.0, max_sec: float = 3.0):
        """Add random delay to avoid detection."""
        time.sleep(random.uniform(min_sec, max_sec))

    def fetch_page(self, url: str, use_selenium: Optional[bool] = None) -> str:
        """Fetch page content."""
        use_selenium = use_selenium if use_selenium is not None else self.use_selenium

        if use_selenium:
            driver = self.get_driver()
            driver.get(url)
            self.random_delay(2, 4)
            return driver.page_source
        else:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            return response.text

    def parse_html(self, html: str) -> BeautifulSoup:
        """Parse HTML content."""
        return BeautifulSoup(html, 'html.parser')

    def wait_for_element(self, selector: str, by: By = By.CSS_SELECTOR, timeout: int = 10):
        """Wait for element to be present."""
        driver = self.get_driver()
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((by, selector))
        )

    @abstractmethod
    def get_live_games(self) -> List[Dict]:
        """Get list of live games with odds."""
        pass

    @abstractmethod
    def get_upcoming_games(self) -> List[Dict]:
        """Get list of upcoming games with odds."""
        pass

    @abstractmethod
    def get_game_details(self, game_id: str) -> Dict:
        """Get detailed information about a specific game."""
        pass
