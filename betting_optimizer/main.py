#!/usr/bin/env python3
"""
Main application entry point for Betting Optimizer.

Usage:
    python -m betting_optimizer.main [command] [options]

Commands:
    scan        - Scan for current games and odds
    analyze     - Analyze games for value bets
    monitor     - Monitor odds changes in real-time
    stats       - Show betting statistics
    history     - Show betting history
"""

import argparse
import sys
import time
import logging
from datetime import datetime
from typing import Dict, List

from .scraper import WinnerScraper
from .optimizer import BettingOptimizer, ValueFinder, BankrollManager
from .storage import Database, Game, Bet
from .storage.models import Odds, GameStatus, BetStatus
from .utils import calculate_margin, remove_margin
from .utils.alerts import AlertManager, console_alert_handler, AlertType

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BettingApp:
    """Main application class."""

    def __init__(self, config: Dict = None):
        self.config = config or {}

        # Initialize components
        self.db = Database(self.config.get('db_path', 'betting_data.db'))
        self.scraper = WinnerScraper(
            use_selenium=self.config.get('use_selenium', True),
            headless=self.config.get('headless', True)
        )
        self.optimizer = BettingOptimizer(
            bankroll=self.config.get('bankroll', 1000.0),
            max_kelly_fraction=self.config.get('max_kelly_fraction', 0.25)
        )
        self.value_finder = ValueFinder()
        self.bankroll_manager = BankrollManager(
            initial_bankroll=self.config.get('bankroll', 1000.0)
        )
        self.alert_manager = AlertManager()

        # Register alert handlers
        self.alert_manager.register_handler(AlertType.VALUE_BET, console_alert_handler)
        self.alert_manager.register_handler(AlertType.ARBITRAGE, console_alert_handler)
        self.alert_manager.register_handler(AlertType.ODDS_CHANGE, console_alert_handler)

    def scan_games(self, sport: str = 'football', live: bool = False) -> List[Dict]:
        """Scan for games and save to database."""
        logger.info(f"Scanning {'live' if live else 'upcoming'} {sport} games...")

        try:
            if live:
                games_data = self.scraper.get_live_games(sport)
            else:
                games_data = self.scraper.get_upcoming_games(sport)

            games = []
            for data in games_data:
                game = Game(
                    id=data.get('id', f"game_{datetime.now().timestamp()}"),
                    home_team=data.get('home_team', 'Unknown'),
                    away_team=data.get('away_team', 'Unknown'),
                    league=data.get('league', ''),
                    sport=sport,
                    status=GameStatus.LIVE if live else GameStatus.UPCOMING,
                    odds=Odds(
                        home=data.get('odds', {}).get('home'),
                        draw=data.get('odds', {}).get('draw'),
                        away=data.get('odds', {}).get('away'),
                    )
                )
                self.db.save_game(game)
                games.append(data)

            logger.info(f"Found {len(games)} games")
            return games

        except Exception as e:
            logger.error(f"Error scanning games: {e}")
            return []

    def analyze_games(self, games: List[Dict] = None, min_edge: float = 0.05) -> List[Dict]:
        """Analyze games for value bets."""
        if games is None:
            db_games = self.db.get_games(status=GameStatus.UPCOMING, limit=50)
            games = [g.to_dict() for g in db_games]

        logger.info(f"Analyzing {len(games)} games for value bets...")

        value_bets = []

        for game in games:
            odds = game.get('odds', {})
            if not odds:
                continue

            # Calculate margin
            odds_dict = {
                'home': odds.get('home'),
                'draw': odds.get('draw'),
                'away': odds.get('away')
            }
            odds_dict = {k: v for k, v in odds_dict.items() if v}

            if not odds_dict:
                continue

            margin = calculate_margin(odds_dict)
            fair_odds = remove_margin(odds_dict)

            # Check for value (compare with fair odds)
            for outcome, current_odds in odds_dict.items():
                if current_odds and fair_odds.get(outcome):
                    fair = fair_odds[outcome]
                    implied_prob = 1 / current_odds
                    fair_prob = 1 / fair

                    edge = fair_prob - implied_prob

                    if edge >= min_edge:
                        recommendation = self.optimizer.analyze_bet(
                            odds=current_odds,
                            true_probability=fair_prob,
                            game_id=game.get('id', ''),
                            selection=outcome
                        )

                        value_bet = {
                            'game': game,
                            'selection': outcome,
                            'odds': current_odds,
                            'fair_odds': fair,
                            'edge': edge,
                            'ev': recommendation.expected_value,
                            'kelly': recommendation.kelly_fraction,
                            'recommended_stake': recommendation.recommended_stake,
                            'confidence': recommendation.confidence,
                        }
                        value_bets.append(value_bet)

                        # Create alert
                        self.alert_manager.check_value_bet(
                            game_id=game.get('id', ''),
                            selection=outcome,
                            odds=current_odds,
                            true_probability=fair_prob,
                            game_info=game
                        )

        # Sort by edge
        value_bets.sort(key=lambda x: x['edge'], reverse=True)

        logger.info(f"Found {len(value_bets)} value bets")
        return value_bets

    def monitor_odds(self, game_ids: List[str] = None, interval: int = 60):
        """Monitor odds changes in real-time."""
        if not game_ids:
            games = self.db.get_games(status=GameStatus.UPCOMING, limit=10)
            game_ids = [g.id for g in games]

        if not game_ids:
            logger.warning("No games to monitor")
            return

        logger.info(f"Monitoring {len(game_ids)} games (interval: {interval}s)")
        logger.info("Press Ctrl+C to stop")

        previous_odds = {}

        try:
            while True:
                for game_id in game_ids:
                    game = self.db.get_game(game_id)
                    if not game:
                        continue

                    current_odds = {
                        'home': game.odds.home,
                        'draw': game.odds.draw,
                        'away': game.odds.away
                    }

                    if game_id in previous_odds:
                        self.alert_manager.check_odds_change(
                            game_id=game_id,
                            old_odds=previous_odds[game_id],
                            new_odds=current_odds,
                            game_info=game.to_dict()
                        )

                    previous_odds[game_id] = current_odds

                # Refresh data from source
                self.scan_games()

                time.sleep(interval)

        except KeyboardInterrupt:
            logger.info("Monitoring stopped")

    def show_statistics(self) -> Dict:
        """Show betting statistics."""
        stats = self.db.get_betting_statistics()

        print("\n" + "="*50)
        print("BETTING STATISTICS")
        print("="*50)
        print(f"Total Bets:    {stats.get('total_bets', 0)}")
        print(f"Win Rate:      {stats.get('win_rate', 0)*100:.1f}%")
        print(f"Total Profit:  {stats.get('total_profit', 0):.2f}")
        print(f"Total Staked:  {stats.get('total_staked', 0):.2f}")
        print(f"ROI:           {stats.get('roi', 0)*100:.1f}%")
        print("="*50 + "\n")

        return stats

    def record_bet(self, game_id: str, selection: str, odds: float, stake: float):
        """Record a new bet."""
        bet = Bet(
            id=f"bet_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            game_id=game_id,
            selection=selection,
            odds=odds,
            stake=stake,
            potential_return=stake * odds,
            status=BetStatus.PENDING
        )

        self.db.save_bet(bet)
        logger.info(f"Recorded bet: {bet.id}")
        return bet

    def settle_bet(self, bet_id: str, won: bool):
        """Settle a bet."""
        bet = self.db.get_bet(bet_id)
        if not bet:
            logger.error(f"Bet not found: {bet_id}")
            return

        bet.status = BetStatus.WON if won else BetStatus.LOST
        bet.result = (bet.stake * bet.odds - bet.stake) if won else -bet.stake
        bet.settled_at = datetime.now()

        self.db.save_bet(bet)

        self.alert_manager.alert_bet_result(
            bet_id=bet_id,
            won=won,
            profit=bet.result,
            bet_info=bet.to_dict()
        )

        logger.info(f"Settled bet {bet_id}: {'WON' if won else 'LOST'} ({bet.result:+.2f})")

    def cleanup(self):
        """Cleanup resources."""
        self.scraper.close_driver()
        self.db.close()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Betting Optimizer')
    parser.add_argument('command', nargs='?', default='scan',
                       choices=['scan', 'analyze', 'monitor', 'stats', 'bet', 'settle'],
                       help='Command to run')
    parser.add_argument('--sport', '-s', default='football',
                       help='Sport to scan (default: football)')
    parser.add_argument('--live', '-l', action='store_true',
                       help='Scan live games')
    parser.add_argument('--interval', '-i', type=int, default=60,
                       help='Monitor interval in seconds')
    parser.add_argument('--bankroll', '-b', type=float, default=1000.0,
                       help='Initial bankroll')
    parser.add_argument('--no-selenium', action='store_true',
                       help='Use requests instead of Selenium')

    args = parser.parse_args()

    config = {
        'bankroll': args.bankroll,
        'use_selenium': not args.no_selenium,
        'headless': True,
    }

    app = BettingApp(config)

    try:
        if args.command == 'scan':
            games = app.scan_games(sport=args.sport, live=args.live)
            print(f"\nFound {len(games)} games:")
            for game in games[:10]:
                print(f"  {game.get('home_team')} vs {game.get('away_team')}")
                odds = game.get('odds', {})
                print(f"    Odds: H:{odds.get('home')} D:{odds.get('draw')} A:{odds.get('away')}")

        elif args.command == 'analyze':
            games = app.scan_games(sport=args.sport)
            value_bets = app.analyze_games(games)
            print(f"\nFound {len(value_bets)} value bets:")
            for vb in value_bets[:5]:
                game = vb['game']
                print(f"\n  {game.get('home_team')} vs {game.get('away_team')}")
                print(f"    Selection: {vb['selection']} @ {vb['odds']:.2f}")
                print(f"    Edge: {vb['edge']*100:.1f}% | EV: {vb['ev']*100:.1f}%")
                print(f"    Recommended stake: {vb['recommended_stake']:.2f}")

        elif args.command == 'monitor':
            app.monitor_odds(interval=args.interval)

        elif args.command == 'stats':
            app.show_statistics()

    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)

    finally:
        app.cleanup()


if __name__ == '__main__':
    main()
