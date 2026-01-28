"""Core betting optimization algorithms."""

import math
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class BetRecommendation:
    """Represents a betting recommendation."""
    game_id: str
    selection: str
    odds: float
    probability: float
    expected_value: float
    kelly_fraction: float
    recommended_stake: float
    confidence: str  # 'low', 'medium', 'high'
    reasoning: str


class BettingOptimizer:
    """Core optimizer for betting decisions."""

    def __init__(self, bankroll: float = 1000.0, max_kelly_fraction: float = 0.25):
        """
        Initialize the optimizer.

        Args:
            bankroll: Total available bankroll
            max_kelly_fraction: Maximum fraction of bankroll to bet (default 25% of Kelly)
        """
        self.bankroll = bankroll
        self.max_kelly_fraction = max_kelly_fraction
        self.bet_history: List[Dict] = []

    def odds_to_probability(self, decimal_odds: float) -> float:
        """Convert decimal odds to implied probability."""
        if decimal_odds <= 1:
            return 1.0
        return 1 / decimal_odds

    def probability_to_odds(self, probability: float) -> float:
        """Convert probability to decimal odds."""
        if probability <= 0:
            return float('inf')
        if probability >= 1:
            return 1.0
        return 1 / probability

    def calculate_expected_value(self, odds: float, true_probability: float) -> float:
        """
        Calculate expected value of a bet.

        EV = (probability * profit) - (1 - probability) * stake
        For a 1 unit stake: EV = (p * (odds - 1)) - (1 - p)
        Simplified: EV = p * odds - 1

        Args:
            odds: Decimal odds offered
            true_probability: Estimated true probability of outcome

        Returns:
            Expected value as a fraction of stake
        """
        return (true_probability * odds) - 1

    def calculate_kelly_criterion(self, odds: float, true_probability: float) -> float:
        """
        Calculate optimal bet size using Kelly Criterion.

        Kelly formula: f* = (bp - q) / b
        Where:
            f* = fraction of bankroll to bet
            b = decimal odds - 1 (net odds)
            p = probability of winning
            q = probability of losing (1 - p)

        Args:
            odds: Decimal odds offered
            true_probability: Estimated true probability

        Returns:
            Optimal fraction of bankroll to bet
        """
        b = odds - 1  # net odds
        p = true_probability
        q = 1 - p

        if b <= 0:
            return 0.0

        kelly = (b * p - q) / b

        # Never return negative (don't bet on negative EV)
        return max(0.0, kelly)

    def calculate_fractional_kelly(self, odds: float, true_probability: float,
                                   fraction: float = 0.25) -> float:
        """
        Calculate fractional Kelly for more conservative betting.

        Full Kelly is too aggressive for most situations.
        Using 1/4 Kelly is common practice.

        Args:
            odds: Decimal odds
            true_probability: Estimated probability
            fraction: Fraction of Kelly to use (default 0.25)

        Returns:
            Recommended stake as fraction of bankroll
        """
        full_kelly = self.calculate_kelly_criterion(odds, true_probability)
        fractional = full_kelly * fraction

        # Cap at max_kelly_fraction of bankroll
        return min(fractional, self.max_kelly_fraction)

    def analyze_bet(self, odds: float, true_probability: float,
                    game_id: str = "", selection: str = "") -> BetRecommendation:
        """
        Analyze a potential bet and return recommendation.

        Args:
            odds: Decimal odds offered
            true_probability: Your estimated probability
            game_id: Identifier for the game
            selection: What you're betting on

        Returns:
            BetRecommendation with analysis
        """
        ev = self.calculate_expected_value(odds, true_probability)
        kelly = self.calculate_kelly_criterion(odds, true_probability)
        fractional_kelly = self.calculate_fractional_kelly(odds, true_probability)
        recommended_stake = fractional_kelly * self.bankroll

        # Determine confidence level
        implied_prob = self.odds_to_probability(odds)
        edge = true_probability - implied_prob

        if edge > 0.10:
            confidence = 'high'
        elif edge > 0.05:
            confidence = 'medium'
        elif edge > 0:
            confidence = 'low'
        else:
            confidence = 'none'

        # Generate reasoning
        reasoning_parts = []
        if ev > 0:
            reasoning_parts.append(f"Positive EV of {ev*100:.1f}%")
            reasoning_parts.append(f"Edge of {edge*100:.1f}% over bookmaker")
        else:
            reasoning_parts.append(f"Negative EV of {ev*100:.1f}% - DO NOT BET")

        return BetRecommendation(
            game_id=game_id,
            selection=selection,
            odds=odds,
            probability=true_probability,
            expected_value=ev,
            kelly_fraction=kelly,
            recommended_stake=recommended_stake if ev > 0 else 0,
            confidence=confidence,
            reasoning="; ".join(reasoning_parts)
        )

    def find_value_bets(self, games: List[Dict],
                        probability_estimates: Dict[str, Dict[str, float]],
                        min_ev: float = 0.02) -> List[BetRecommendation]:
        """
        Find all value bets from a list of games.

        Args:
            games: List of game dictionaries with odds
            probability_estimates: Dict mapping game_id to outcome probabilities
            min_ev: Minimum expected value to consider (default 2%)

        Returns:
            List of BetRecommendation for value bets
        """
        value_bets = []

        for game in games:
            game_id = game.get('id', '')
            if game_id not in probability_estimates:
                continue

            probs = probability_estimates[game_id]
            odds = game.get('odds', {})

            for outcome in ['home', 'draw', 'away']:
                if outcome in odds and outcome in probs:
                    outcome_odds = odds[outcome]
                    true_prob = probs[outcome]

                    if outcome_odds and true_prob:
                        recommendation = self.analyze_bet(
                            odds=outcome_odds,
                            true_probability=true_prob,
                            game_id=game_id,
                            selection=outcome
                        )

                        if recommendation.expected_value >= min_ev:
                            value_bets.append(recommendation)

        # Sort by expected value
        value_bets.sort(key=lambda x: x.expected_value, reverse=True)
        return value_bets

    def calculate_parlay_ev(self, selections: List[Tuple[float, float]]) -> float:
        """
        Calculate expected value of a parlay bet.

        Args:
            selections: List of (odds, true_probability) tuples

        Returns:
            Expected value of the parlay
        """
        combined_odds = 1.0
        combined_probability = 1.0

        for odds, prob in selections:
            combined_odds *= odds
            combined_probability *= prob

        return self.calculate_expected_value(combined_odds, combined_probability)

    def simulate_strategy(self, bets: List[Dict], simulations: int = 10000) -> Dict:
        """
        Monte Carlo simulation of betting strategy.

        Args:
            bets: List of dicts with 'odds', 'probability', 'stake'
            simulations: Number of simulations to run

        Returns:
            Statistics about strategy performance
        """
        results = []

        for _ in range(simulations):
            bankroll = self.bankroll

            for bet in bets:
                odds = bet['odds']
                prob = bet['probability']
                stake = bet['stake']

                # Simulate outcome
                if np.random.random() < prob:
                    # Win
                    bankroll += stake * (odds - 1)
                else:
                    # Lose
                    bankroll -= stake

            results.append(bankroll)

        results = np.array(results)

        return {
            'mean_return': np.mean(results),
            'median_return': np.median(results),
            'std_dev': np.std(results),
            'min_return': np.min(results),
            'max_return': np.max(results),
            'probability_profit': np.mean(results > self.bankroll),
            'probability_ruin': np.mean(results <= 0),
            'sharpe_ratio': (np.mean(results) - self.bankroll) / np.std(results) if np.std(results) > 0 else 0,
        }

    def update_bankroll(self, result: float):
        """Update bankroll after a bet result."""
        self.bankroll += result

    def record_bet(self, bet: Dict, result: float, won: bool):
        """Record a bet in history."""
        self.bet_history.append({
            **bet,
            'result': result,
            'won': won,
            'timestamp': datetime.now().isoformat(),
            'bankroll_after': self.bankroll
        })

    def get_statistics(self) -> Dict:
        """Get betting statistics."""
        if not self.bet_history:
            return {'total_bets': 0}

        df = pd.DataFrame(self.bet_history)

        return {
            'total_bets': len(df),
            'wins': df['won'].sum(),
            'losses': len(df) - df['won'].sum(),
            'win_rate': df['won'].mean(),
            'total_profit': df['result'].sum(),
            'average_odds': df['odds'].mean() if 'odds' in df else None,
            'roi': df['result'].sum() / df['stake'].sum() if 'stake' in df and df['stake'].sum() > 0 else 0,
        }
