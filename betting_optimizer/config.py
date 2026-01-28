"""Configuration for Betting Optimizer."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class ScraperConfig:
    """Configuration for web scraper."""
    use_selenium: bool = True
    headless: bool = True
    timeout: int = 30
    delay_min: float = 1.0
    delay_max: float = 3.0
    max_retries: int = 3
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


@dataclass
class BettingConfig:
    """Configuration for betting optimization."""
    initial_bankroll: float = 1000.0
    max_kelly_fraction: float = 0.25  # Use quarter Kelly
    max_stake_percentage: float = 0.05  # Max 5% of bankroll per bet
    min_edge_threshold: float = 0.05  # Min 5% edge for value bet
    min_ev_threshold: float = 0.02  # Min 2% expected value


@dataclass
class AlertConfig:
    """Configuration for alerts."""
    enable_console_alerts: bool = True
    enable_sound_alerts: bool = False
    min_edge_for_alert: float = 0.05
    odds_change_threshold: float = 0.05
    bankroll_warning_threshold: float = 0.20


@dataclass
class DatabaseConfig:
    """Configuration for database."""
    db_path: str = "betting_data.db"
    backup_enabled: bool = True
    backup_interval_hours: int = 24


@dataclass
class Config:
    """Main configuration class."""
    scraper: ScraperConfig = field(default_factory=ScraperConfig)
    betting: BettingConfig = field(default_factory=BettingConfig)
    alerts: AlertConfig = field(default_factory=AlertConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)

    # Supported sports
    sports: List[str] = field(default_factory=lambda: [
        'football',
        'basketball',
        'tennis',
        'hockey',
        'volleyball',
    ])

    def to_dict(self) -> Dict:
        """Convert config to dictionary."""
        return {
            'scraper': {
                'use_selenium': self.scraper.use_selenium,
                'headless': self.scraper.headless,
                'timeout': self.scraper.timeout,
                'delay_min': self.scraper.delay_min,
                'delay_max': self.scraper.delay_max,
            },
            'betting': {
                'initial_bankroll': self.betting.initial_bankroll,
                'max_kelly_fraction': self.betting.max_kelly_fraction,
                'max_stake_percentage': self.betting.max_stake_percentage,
                'min_edge_threshold': self.betting.min_edge_threshold,
            },
            'alerts': {
                'enable_console_alerts': self.alerts.enable_console_alerts,
                'min_edge_for_alert': self.alerts.min_edge_for_alert,
                'odds_change_threshold': self.alerts.odds_change_threshold,
            },
            'database': {
                'db_path': self.database.db_path,
            },
            'sports': self.sports,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Config':
        """Create config from dictionary."""
        config = cls()

        if 'scraper' in data:
            for key, value in data['scraper'].items():
                if hasattr(config.scraper, key):
                    setattr(config.scraper, key, value)

        if 'betting' in data:
            for key, value in data['betting'].items():
                if hasattr(config.betting, key):
                    setattr(config.betting, key, value)

        if 'alerts' in data:
            for key, value in data['alerts'].items():
                if hasattr(config.alerts, key):
                    setattr(config.alerts, key, value)

        if 'database' in data:
            for key, value in data['database'].items():
                if hasattr(config.database, key):
                    setattr(config.database, key, value)

        if 'sports' in data:
            config.sports = data['sports']

        return config

    @classmethod
    def from_env(cls) -> 'Config':
        """Create config from environment variables."""
        config = cls()

        # Override from environment
        if os.getenv('BETTING_BANKROLL'):
            config.betting.initial_bankroll = float(os.getenv('BETTING_BANKROLL'))

        if os.getenv('BETTING_DB_PATH'):
            config.database.db_path = os.getenv('BETTING_DB_PATH')

        if os.getenv('BETTING_HEADLESS'):
            config.scraper.headless = os.getenv('BETTING_HEADLESS').lower() == 'true'

        return config


# Default configuration instance
default_config = Config()
