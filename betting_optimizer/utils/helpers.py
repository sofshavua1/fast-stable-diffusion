"""Helper utilities for odds conversion and calculations."""

from typing import Tuple, Dict, List
from fractions import Fraction


def decimal_to_fractional(decimal_odds: float) -> str:
    """
    Convert decimal odds to fractional odds.

    Example: 2.5 -> "3/2"
    """
    if decimal_odds <= 1:
        return "0/1"

    profit = decimal_odds - 1

    # Convert to fraction and simplify
    frac = Fraction(profit).limit_denominator(100)
    return f"{frac.numerator}/{frac.denominator}"


def fractional_to_decimal(fractional: str) -> float:
    """
    Convert fractional odds to decimal odds.

    Example: "3/2" -> 2.5
    """
    try:
        parts = fractional.split('/')
        if len(parts) == 2:
            numerator = float(parts[0])
            denominator = float(parts[1])
            return (numerator / denominator) + 1
        return float(fractional)
    except (ValueError, ZeroDivisionError):
        return 1.0


def american_to_decimal(american_odds: int) -> float:
    """
    Convert American odds to decimal odds.

    Positive odds (underdog): +150 -> 2.5
    Negative odds (favorite): -150 -> 1.67
    """
    if american_odds > 0:
        return (american_odds / 100) + 1
    elif american_odds < 0:
        return (100 / abs(american_odds)) + 1
    else:
        return 1.0


def decimal_to_american(decimal_odds: float) -> int:
    """
    Convert decimal odds to American odds.

    Example: 2.5 -> +150
    Example: 1.5 -> -200
    """
    if decimal_odds >= 2.0:
        return int((decimal_odds - 1) * 100)
    elif decimal_odds > 1.0:
        return int(-100 / (decimal_odds - 1))
    else:
        return 0


def calculate_margin(odds: Dict[str, float]) -> float:
    """
    Calculate bookmaker's margin (overround) from odds.

    A fair market has 0% margin. Typical bookmaker margin is 2-10%.

    Args:
        odds: Dictionary with odds for each outcome

    Returns:
        Margin as percentage (e.g., 0.05 for 5%)
    """
    if not odds:
        return 0.0

    total_implied = sum(1 / o for o in odds.values() if o and o > 0)
    return total_implied - 1


def remove_margin(odds: Dict[str, float], method: str = "multiplicative") -> Dict[str, float]:
    """
    Remove bookmaker margin to get fair odds.

    Args:
        odds: Dictionary with bookmaker odds
        method: 'multiplicative' or 'additive'

    Returns:
        Fair odds with margin removed
    """
    if not odds:
        return {}

    margin = calculate_margin(odds)
    if margin <= 0:
        return odds.copy()

    fair_odds = {}

    if method == "multiplicative":
        # Most common method - proportionally adjust all odds
        for key, value in odds.items():
            if value and value > 0:
                implied = 1 / value
                fair_implied = implied / (1 + margin)
                fair_odds[key] = 1 / fair_implied
    else:
        # Additive method - subtract equal amount from each
        n = len([o for o in odds.values() if o and o > 0])
        adjustment = margin / n
        for key, value in odds.items():
            if value and value > 0:
                implied = 1 / value
                fair_implied = implied - adjustment
                fair_odds[key] = 1 / fair_implied if fair_implied > 0 else value

    return fair_odds


def calculate_true_probability(odds: Dict[str, float]) -> Dict[str, float]:
    """
    Calculate true probabilities from odds (margin removed).

    Returns probabilities that sum to 1.
    """
    fair_odds = remove_margin(odds)

    probabilities = {}
    for key, value in fair_odds.items():
        if value and value > 0:
            probabilities[key] = 1 / value

    # Normalize to sum to 1
    total = sum(probabilities.values())
    if total > 0:
        probabilities = {k: v / total for k, v in probabilities.items()}

    return probabilities


def odds_comparison(odds_list: List[Dict[str, float]]) -> Dict[str, Dict]:
    """
    Compare odds from multiple bookmakers.

    Args:
        odds_list: List of odds dictionaries from different bookmakers

    Returns:
        Best odds for each outcome and which bookmaker offers them
    """
    if not odds_list:
        return {}

    outcomes = set()
    for odds in odds_list:
        outcomes.update(odds.keys())

    comparison = {}
    for outcome in outcomes:
        best_odds = 0
        best_index = -1

        for i, odds in enumerate(odds_list):
            if outcome in odds and odds[outcome] and odds[outcome] > best_odds:
                best_odds = odds[outcome]
                best_index = i

        comparison[outcome] = {
            'best_odds': best_odds,
            'bookmaker_index': best_index,
            'all_odds': [odds.get(outcome) for odds in odds_list]
        }

    return comparison


def find_arbitrage(odds_list: List[Dict[str, float]]) -> Dict:
    """
    Find arbitrage opportunities across multiple bookmakers.

    Returns arbitrage opportunity if exists, with stakes for guaranteed profit.
    """
    comparison = odds_comparison(odds_list)

    # Get best odds for each outcome
    best_odds = {k: v['best_odds'] for k, v in comparison.items()}

    # Calculate total implied probability with best odds
    total_implied = sum(1 / o for o in best_odds.values() if o and o > 0)

    if total_implied < 1.0:
        # Arbitrage exists!
        profit_margin = 1 - total_implied

        # Calculate stakes for $100 total stake
        total_stake = 100
        stakes = {}
        returns = {}

        for outcome, odds in best_odds.items():
            if odds and odds > 0:
                stake = total_stake * (1 / odds) / total_implied
                stakes[outcome] = round(stake, 2)
                returns[outcome] = round(stake * odds, 2)

        return {
            'exists': True,
            'profit_margin': round(profit_margin * 100, 2),
            'stakes': stakes,
            'guaranteed_return': min(returns.values()),
            'guaranteed_profit': round(min(returns.values()) - total_stake, 2),
            'best_odds': best_odds,
            'bookmaker_indices': {k: v['bookmaker_index'] for k, v in comparison.items()}
        }

    return {
        'exists': False,
        'margin': round((total_implied - 1) * 100, 2),
        'best_odds': best_odds
    }


def format_odds(decimal_odds: float, format_type: str = "decimal") -> str:
    """
    Format odds in different representations.

    Args:
        decimal_odds: The odds in decimal format
        format_type: 'decimal', 'fractional', 'american', or 'all'
    """
    if format_type == "decimal":
        return f"{decimal_odds:.2f}"
    elif format_type == "fractional":
        return decimal_to_fractional(decimal_odds)
    elif format_type == "american":
        american = decimal_to_american(decimal_odds)
        return f"+{american}" if american > 0 else str(american)
    elif format_type == "all":
        american = decimal_to_american(decimal_odds)
        return (f"Decimal: {decimal_odds:.2f} | "
                f"Fractional: {decimal_to_fractional(decimal_odds)} | "
                f"American: {'+' if american > 0 else ''}{american}")
    else:
        return str(decimal_odds)
