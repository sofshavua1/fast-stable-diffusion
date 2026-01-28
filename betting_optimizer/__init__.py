"""
Betting Optimizer - A personal betting analysis tool.

This package provides tools for:
- Scraping odds from betting sites
- Analyzing bets using statistical methods
- Finding value betting opportunities
- Managing bankroll with Kelly Criterion
"""

from .scraper import WinnerScraper, BaseScraper
from .optimizer import BettingOptimizer, ValueFinder, BankrollManager
from .storage import Database, Game, Bet

__version__ = "1.0.0"
__all__ = [
    'WinnerScraper',
    'BaseScraper',
    'BettingOptimizer',
    'ValueFinder',
    'BankrollManager',
    'Database',
    'Game',
    'Bet',
]
