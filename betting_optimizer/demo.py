#!/usr/bin/env python3
"""
Demo mode with mock data to test the optimizer.
"""

from datetime import datetime, timedelta
import random

from .optimizer import BettingOptimizer, ValueFinder, BankrollManager
from .storage import Database, Game, Bet
from .storage.models import Odds, GameStatus
from .utils import calculate_margin, remove_margin
from .utils.alerts import AlertManager, console_alert_handler, AlertType


def generate_mock_games(count: int = 10) -> list:
    """Generate mock game data with some value opportunities."""
    teams = [
        ("מכבי תל אביב", "הפועל באר שבע"),
        ("מכבי חיפה", "בית\"ר ירושלים"),
        ("הפועל תל אביב", "בני יהודה"),
        ("מנצ'סטר יונייטד", "ליברפול"),
        ("ברצלונה", "ריאל מדריד"),
        ("באיירן מינכן", "דורטמונד"),
        ("יובנטוס", "אינטר מילאן"),
        ("פריז סן ז'רמן", "מרסיי"),
        ("צ'לסי", "ארסנל"),
        ("מנצ'סטר סיטי", "טוטנהאם"),
    ]

    leagues = ["ליגת העל", "Premier League", "La Liga", "Serie A", "Bundesliga"]

    games = []
    for i in range(min(count, len(teams))):
        home, away = teams[i]

        # Generate true probabilities
        home_strength = random.uniform(0.35, 0.50)
        away_strength = random.uniform(0.25, 0.40)
        draw_prob = 1 - home_strength - away_strength

        # Bookmaker odds with margin AND some mispricing (value opportunities)
        margin = random.uniform(0.05, 0.10)

        # Intentionally misprice some games (bookmaker error simulation)
        if random.random() < 0.4:  # 40% chance of value opportunity
            mispricing = random.uniform(0.05, 0.12)  # 5-12% mispricing
            outcome = random.choice(['home', 'draw', 'away'])
        else:
            mispricing = 0
            outcome = None

        # Calculate odds with margin
        home_implied = home_strength * (1 + margin/3)
        draw_implied = draw_prob * (1 + margin/3)
        away_implied = away_strength * (1 + margin/3)

        # Apply mispricing (makes odds too high = value)
        if outcome == 'home':
            home_implied -= mispricing
        elif outcome == 'draw':
            draw_implied -= mispricing
        elif outcome == 'away':
            away_implied -= mispricing

        home_odds = round(1 / max(0.1, home_implied), 2)
        draw_odds = round(1 / max(0.1, draw_implied), 2)
        away_odds = round(1 / max(0.1, away_implied), 2)

        games.append({
            'id': f'game_{i+1}',
            'home_team': home,
            'away_team': away,
            'league': random.choice(leagues),
            'sport': 'football',
            'start_time': (datetime.now() + timedelta(hours=random.randint(1, 48))).isoformat(),
            'odds': {
                'home': home_odds,
                'draw': draw_odds,
                'away': away_odds,
            },
            'true_probabilities': {
                'home': home_strength,
                'draw': draw_prob,
                'away': away_strength,
            }
        })

    return games


def run_demo():
    """Run interactive demo."""
    print("\n" + "="*60)
    print("🎰  BETTING OPTIMIZER - DEMO MODE")
    print("="*60)

    # Initialize
    bankroll = 1000.0
    optimizer = BettingOptimizer(bankroll=bankroll)
    alert_manager = AlertManager()
    alert_manager.register_handler(AlertType.VALUE_BET, console_alert_handler)

    # Generate mock games
    print("\n📊 Generating mock games...")
    games = generate_mock_games(10)

    print(f"\n📋 Found {len(games)} games:\n")
    print("-"*60)

    for game in games:
        odds = game['odds']
        margin = calculate_margin(odds)

        print(f"⚽ {game['home_team']} vs {game['away_team']}")
        print(f"   League: {game['league']}")
        print(f"   Odds: 1={odds['home']:.2f}  X={odds['draw']:.2f}  2={odds['away']:.2f}")
        print(f"   Margin: {margin*100:.1f}%")
        print()

    # Find value bets
    print("\n" + "="*60)
    print("🔍 ANALYZING FOR VALUE BETS...")
    print("="*60)

    value_bets = []

    for game in games:
        odds = game['odds']
        true_probs = game['true_probabilities']

        for outcome in ['home', 'draw', 'away']:
            offered_odds = odds[outcome]
            true_prob = true_probs[outcome]

            recommendation = optimizer.analyze_bet(
                odds=offered_odds,
                true_probability=true_prob,
                game_id=game['id'],
                selection=outcome
            )

            if recommendation.expected_value > 0.02:  # 2% EV threshold
                value_bets.append({
                    'game': game,
                    'selection': outcome,
                    'odds': offered_odds,
                    'true_prob': true_prob,
                    'ev': recommendation.expected_value,
                    'kelly': recommendation.kelly_fraction,
                    'stake': recommendation.recommended_stake,
                    'confidence': recommendation.confidence,
                })

    # Sort by EV
    value_bets.sort(key=lambda x: x['ev'], reverse=True)

    if value_bets:
        print(f"\n✅ Found {len(value_bets)} value bets:\n")

        for i, vb in enumerate(value_bets[:5], 1):
            game = vb['game']
            selection_map = {'home': '1', 'draw': 'X', 'away': '2'}

            print(f"{i}. {game['home_team']} vs {game['away_team']}")
            print(f"   📌 Selection: {selection_map[vb['selection']]} ({vb['selection'].title()})")
            print(f"   💰 Odds: {vb['odds']:.2f}")
            print(f"   📈 True Probability: {vb['true_prob']*100:.1f}%")
            print(f"   ⭐ Expected Value: +{vb['ev']*100:.1f}%")
            print(f"   📊 Kelly: {vb['kelly']*100:.1f}%")
            print(f"   💵 Recommended Stake: ₪{vb['stake']:.2f}")
            print(f"   🎯 Confidence: {vb['confidence'].upper()}")
            print()
    else:
        print("\n❌ No value bets found above threshold")

    # Simulate betting
    print("\n" + "="*60)
    print("🎲 SIMULATING BETS...")
    print("="*60)

    if value_bets:
        bankroll_manager = BankrollManager(initial_bankroll=bankroll)
        total_staked = 0
        wins = 0
        losses = 0

        print(f"\nStarting Bankroll: ₪{bankroll:.2f}\n")

        for vb in value_bets[:3]:  # Bet on top 3
            stake = min(vb['stake'], 50)  # Cap at 50
            game = vb['game']

            # Simulate result
            won = random.random() < vb['true_prob']

            if won:
                profit = stake * (vb['odds'] - 1)
                wins += 1
                result_emoji = "✅"
            else:
                profit = -stake
                losses += 1
                result_emoji = "❌"

            total_staked += stake
            bankroll_manager.current_bankroll += profit

            print(f"{result_emoji} {game['home_team']} vs {game['away_team']}")
            print(f"   Bet: {vb['selection']} @ {vb['odds']:.2f}")
            print(f"   Stake: ₪{stake:.2f} → Result: {'WON' if won else 'LOST'} ({profit:+.2f})")
            print()

        print("-"*60)
        print(f"📊 Results: {wins}W - {losses}L")
        print(f"💰 Total Staked: ₪{total_staked:.2f}")
        print(f"💵 Final Bankroll: ₪{bankroll_manager.current_bankroll:.2f}")
        print(f"📈 Profit/Loss: {bankroll_manager.current_bankroll - bankroll:+.2f}")
        print(f"📊 ROI: {((bankroll_manager.current_bankroll - bankroll) / total_staked * 100):+.1f}%")

    print("\n" + "="*60)
    print("Demo completed!")
    print("="*60 + "\n")


if __name__ == '__main__':
    run_demo()
