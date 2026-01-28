"""Winner.co.il scraper implementation."""

import re
import json
from typing import Dict, List, Optional
from datetime import datetime
import logging

from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from .base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class WinnerScraper(BaseScraper):
    """Scraper for Winner.co.il betting site."""

    BASE_URL = "https://www.winner.co.il"
    SPORTS_URL = f"{BASE_URL}/sports"
    LIVE_URL = f"{BASE_URL}/live"

    # Sport IDs (may need adjustment based on actual site structure)
    SPORT_IDS = {
        'football': 1,
        'basketball': 2,
        'tennis': 3,
        'hockey': 4,
        'volleyball': 5,
    }

    def __init__(self, use_selenium: bool = True, headless: bool = True):
        super().__init__(use_selenium, headless)
        self.logged_in = False

    def _parse_odds(self, odds_str: str) -> Optional[float]:
        """Parse odds string to float."""
        try:
            # Remove any non-numeric characters except decimal point
            cleaned = re.sub(r'[^\d.]', '', odds_str)
            return float(cleaned) if cleaned else None
        except (ValueError, TypeError):
            return None

    def _parse_game_element(self, element) -> Optional[Dict]:
        """Parse a game element from the page."""
        try:
            game_data = {
                'id': None,
                'home_team': None,
                'away_team': None,
                'league': None,
                'start_time': None,
                'odds': {
                    'home': None,
                    'draw': None,
                    'away': None,
                },
                'score': None,
                'is_live': False,
                'scraped_at': datetime.now().isoformat(),
            }

            # Try to extract game ID
            game_id = element.get('data-event-id') or element.get('data-game-id')
            if game_id:
                game_data['id'] = str(game_id)

            # Try to find team names
            team_elements = element.select('.team-name, .participant-name, .competitor')
            if len(team_elements) >= 2:
                game_data['home_team'] = team_elements[0].get_text(strip=True)
                game_data['away_team'] = team_elements[1].get_text(strip=True)

            # Try to find league
            league_element = element.select_one('.league-name, .competition-name, .tournament')
            if league_element:
                game_data['league'] = league_element.get_text(strip=True)

            # Try to find odds
            odds_elements = element.select('.odd-value, .odds-button, .bet-btn, .price')
            if len(odds_elements) >= 3:
                game_data['odds']['home'] = self._parse_odds(odds_elements[0].get_text())
                game_data['odds']['draw'] = self._parse_odds(odds_elements[1].get_text())
                game_data['odds']['away'] = self._parse_odds(odds_elements[2].get_text())
            elif len(odds_elements) >= 2:
                # For sports without draw (basketball, tennis)
                game_data['odds']['home'] = self._parse_odds(odds_elements[0].get_text())
                game_data['odds']['away'] = self._parse_odds(odds_elements[1].get_text())

            # Try to find score (for live games)
            score_element = element.select_one('.score, .live-score, .result')
            if score_element:
                game_data['score'] = score_element.get_text(strip=True)
                game_data['is_live'] = True

            # Try to find start time
            time_element = element.select_one('.event-time, .start-time, .date-time')
            if time_element:
                game_data['start_time'] = time_element.get_text(strip=True)

            # Validate that we have minimum required data
            if game_data['home_team'] and game_data['away_team']:
                return game_data

            return None

        except Exception as e:
            logger.warning(f"Failed to parse game element: {e}")
            return None

    def get_live_games(self, sport: str = 'football') -> List[Dict]:
        """Get list of live games with odds."""
        logger.info(f"Fetching live {sport} games...")
        games = []

        try:
            url = f"{self.LIVE_URL}/{sport}"
            html = self.fetch_page(url)
            soup = self.parse_html(html)

            # Try multiple selectors for game containers
            game_selectors = [
                '.event-row',
                '.game-item',
                '.match-row',
                '.event-container',
                '[data-event-id]',
            ]

            game_elements = []
            for selector in game_selectors:
                game_elements = soup.select(selector)
                if game_elements:
                    break

            for element in game_elements:
                game_data = self._parse_game_element(element)
                if game_data:
                    game_data['is_live'] = True
                    game_data['sport'] = sport
                    games.append(game_data)

            logger.info(f"Found {len(games)} live games")

        except Exception as e:
            logger.error(f"Error fetching live games: {e}")

        return games

    def get_upcoming_games(self, sport: str = 'football', days_ahead: int = 1) -> List[Dict]:
        """Get list of upcoming games with odds."""
        logger.info(f"Fetching upcoming {sport} games...")
        games = []

        try:
            url = f"{self.SPORTS_URL}/{sport}"
            html = self.fetch_page(url)
            soup = self.parse_html(html)

            # Try multiple selectors for game containers
            game_selectors = [
                '.event-row',
                '.game-item',
                '.match-row',
                '.event-container',
                '[data-event-id]',
            ]

            game_elements = []
            for selector in game_selectors:
                game_elements = soup.select(selector)
                if game_elements:
                    break

            for element in game_elements:
                game_data = self._parse_game_element(element)
                if game_data:
                    game_data['is_live'] = False
                    game_data['sport'] = sport
                    games.append(game_data)

            logger.info(f"Found {len(games)} upcoming games")

        except Exception as e:
            logger.error(f"Error fetching upcoming games: {e}")

        return games

    def get_game_details(self, game_id: str) -> Dict:
        """Get detailed information about a specific game."""
        logger.info(f"Fetching details for game {game_id}...")

        try:
            url = f"{self.BASE_URL}/event/{game_id}"
            html = self.fetch_page(url)
            soup = self.parse_html(html)

            details = {
                'id': game_id,
                'markets': [],
                'statistics': {},
                'scraped_at': datetime.now().isoformat(),
            }

            # Try to find all betting markets
            market_elements = soup.select('.market-group, .bet-market, .odds-group')
            for market in market_elements:
                market_name = market.select_one('.market-name, .market-title')
                if market_name:
                    market_data = {
                        'name': market_name.get_text(strip=True),
                        'selections': []
                    }

                    selections = market.select('.selection, .odd-button, .bet-option')
                    for sel in selections:
                        name_el = sel.select_one('.selection-name, .option-name')
                        odds_el = sel.select_one('.odds-value, .price')

                        if name_el and odds_el:
                            market_data['selections'].append({
                                'name': name_el.get_text(strip=True),
                                'odds': self._parse_odds(odds_el.get_text())
                            })

                    if market_data['selections']:
                        details['markets'].append(market_data)

            return details

        except Exception as e:
            logger.error(f"Error fetching game details: {e}")
            return {'id': game_id, 'error': str(e)}

    def get_all_sports_games(self) -> Dict[str, List[Dict]]:
        """Get games from all supported sports."""
        all_games = {}

        for sport in self.SPORT_IDS.keys():
            self.random_delay(2, 4)
            games = self.get_upcoming_games(sport)
            if games:
                all_games[sport] = games

        return all_games

    def monitor_odds_changes(self, game_ids: List[str], interval_seconds: int = 60):
        """Monitor odds changes for specific games (generator)."""
        import time

        previous_odds = {}

        while True:
            for game_id in game_ids:
                current = self.get_game_details(game_id)

                if game_id in previous_odds:
                    # Check for changes
                    prev = previous_odds[game_id]
                    if current.get('markets') != prev.get('markets'):
                        yield {
                            'game_id': game_id,
                            'previous': prev,
                            'current': current,
                            'timestamp': datetime.now().isoformat()
                        }

                previous_odds[game_id] = current
                self.random_delay(1, 2)

            time.sleep(interval_seconds)
