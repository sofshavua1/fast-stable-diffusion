"""Bankroll management for betting."""

from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import json
import logging

logger = logging.getLogger(__name__)


class StakingMethod(Enum):
    """Different staking methods."""
    FLAT = "flat"  # Fixed stake amount
    PERCENTAGE = "percentage"  # Percentage of bankroll
    KELLY = "kelly"  # Kelly criterion
    FRACTIONAL_KELLY = "fractional_kelly"  # Fraction of Kelly


@dataclass
class Bet:
    """Represents a placed bet."""
    id: str
    game_id: str
    selection: str
    odds: float
    stake: float
    placed_at: datetime
    status: str = "pending"  # pending, won, lost, void
    result: Optional[float] = None
    settled_at: Optional[datetime] = None


@dataclass
class BankrollState:
    """Current state of bankroll."""
    total: float
    available: float  # Not tied up in pending bets
    pending_bets_value: float
    profit_loss: float
    timestamp: datetime = field(default_factory=datetime.now)


class BankrollManager:
    """Manage betting bankroll."""

    def __init__(self, initial_bankroll: float,
                 staking_method: StakingMethod = StakingMethod.FRACTIONAL_KELLY,
                 max_stake_percentage: float = 0.05,
                 kelly_fraction: float = 0.25):
        """
        Initialize bankroll manager.

        Args:
            initial_bankroll: Starting bankroll amount
            staking_method: Method for calculating stakes
            max_stake_percentage: Maximum stake as percentage of bankroll
            kelly_fraction: Fraction of Kelly to use (for fractional_kelly method)
        """
        self.initial_bankroll = initial_bankroll
        self.current_bankroll = initial_bankroll
        self.staking_method = staking_method
        self.max_stake_percentage = max_stake_percentage
        self.kelly_fraction = kelly_fraction

        self.bets: List[Bet] = []
        self.bankroll_history: List[BankrollState] = []
        self.daily_limits: Dict[str, float] = {}

        self._record_state()

    def _record_state(self):
        """Record current bankroll state."""
        pending_value = sum(b.stake for b in self.bets if b.status == "pending")

        self.bankroll_history.append(BankrollState(
            total=self.current_bankroll,
            available=self.current_bankroll - pending_value,
            pending_bets_value=pending_value,
            profit_loss=self.current_bankroll - self.initial_bankroll
        ))

    def calculate_stake(self, odds: float, probability: float,
                       confidence: str = "medium") -> float:
        """
        Calculate recommended stake based on staking method.

        Args:
            odds: Decimal odds
            probability: Estimated probability of winning
            confidence: Confidence level (low, medium, high)

        Returns:
            Recommended stake amount
        """
        available = self.get_available_bankroll()

        if self.staking_method == StakingMethod.FLAT:
            # Fixed percentage of initial bankroll
            base_stake = self.initial_bankroll * 0.02

        elif self.staking_method == StakingMethod.PERCENTAGE:
            # Percentage of current bankroll
            base_stake = available * 0.02

        elif self.staking_method == StakingMethod.KELLY:
            # Full Kelly
            b = odds - 1
            q = 1 - probability
            kelly = (b * probability - q) / b if b > 0 else 0
            base_stake = available * max(0, kelly)

        elif self.staking_method == StakingMethod.FRACTIONAL_KELLY:
            # Fractional Kelly (safer)
            b = odds - 1
            q = 1 - probability
            kelly = (b * probability - q) / b if b > 0 else 0
            base_stake = available * max(0, kelly) * self.kelly_fraction

        else:
            base_stake = available * 0.02

        # Adjust for confidence
        confidence_multipliers = {
            'low': 0.5,
            'medium': 1.0,
            'high': 1.5
        }
        multiplier = confidence_multipliers.get(confidence, 1.0)
        stake = base_stake * multiplier

        # Apply maximum stake limit
        max_stake = available * self.max_stake_percentage
        stake = min(stake, max_stake)

        # Round to reasonable amount
        stake = round(stake, 2)

        return max(0, stake)

    def get_available_bankroll(self) -> float:
        """Get bankroll not tied up in pending bets."""
        pending_value = sum(b.stake for b in self.bets if b.status == "pending")
        return self.current_bankroll - pending_value

    def can_place_bet(self, stake: float) -> Tuple[bool, str]:
        """Check if a bet can be placed."""
        available = self.get_available_bankroll()

        if stake > available:
            return False, f"Insufficient funds. Available: {available:.2f}"

        if stake > self.current_bankroll * self.max_stake_percentage:
            return False, f"Stake exceeds maximum ({self.max_stake_percentage*100}% of bankroll)"

        # Check daily limits if set
        today = datetime.now().strftime("%Y-%m-%d")
        if today in self.daily_limits:
            today_bets = [b for b in self.bets
                         if b.placed_at.strftime("%Y-%m-%d") == today]
            today_stakes = sum(b.stake for b in today_bets)

            if today_stakes + stake > self.daily_limits[today]:
                return False, "Daily betting limit reached"

        return True, "OK"

    def place_bet(self, game_id: str, selection: str, odds: float,
                  stake: float) -> Optional[Bet]:
        """
        Place a bet.

        Returns:
            Bet object if successful, None if failed
        """
        can_bet, reason = self.can_place_bet(stake)
        if not can_bet:
            logger.warning(f"Cannot place bet: {reason}")
            return None

        bet = Bet(
            id=f"bet_{len(self.bets)+1}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            game_id=game_id,
            selection=selection,
            odds=odds,
            stake=stake,
            placed_at=datetime.now()
        )

        self.bets.append(bet)
        self._record_state()

        logger.info(f"Placed bet: {bet.id} - {selection} @ {odds} for {stake}")
        return bet

    def settle_bet(self, bet_id: str, won: bool, void: bool = False):
        """
        Settle a bet.

        Args:
            bet_id: ID of the bet to settle
            won: Whether the bet won
            void: Whether the bet was voided (refunded)
        """
        bet = next((b for b in self.bets if b.id == bet_id), None)
        if not bet:
            logger.error(f"Bet not found: {bet_id}")
            return

        if bet.status != "pending":
            logger.warning(f"Bet already settled: {bet_id}")
            return

        bet.settled_at = datetime.now()

        if void:
            bet.status = "void"
            bet.result = 0  # Stake returned
        elif won:
            bet.status = "won"
            bet.result = bet.stake * (bet.odds - 1)  # Profit
            self.current_bankroll += bet.result + bet.stake  # Return stake + profit
        else:
            bet.status = "lost"
            bet.result = -bet.stake
            # Stake already deducted when bet was placed

        self._record_state()
        logger.info(f"Settled bet {bet_id}: {bet.status}, result: {bet.result}")

    def set_daily_limit(self, limit: float, date: str = None):
        """Set daily betting limit."""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        self.daily_limits[date] = limit

    def get_statistics(self) -> Dict:
        """Get betting statistics."""
        settled_bets = [b for b in self.bets if b.status in ("won", "lost")]

        if not settled_bets:
            return {
                'total_bets': len(self.bets),
                'pending_bets': len([b for b in self.bets if b.status == "pending"]),
                'settled_bets': 0,
                'current_bankroll': self.current_bankroll,
                'profit_loss': self.current_bankroll - self.initial_bankroll,
            }

        won_bets = [b for b in settled_bets if b.status == "won"]

        total_staked = sum(b.stake for b in settled_bets)
        total_returned = sum(b.stake + b.result for b in won_bets)

        return {
            'total_bets': len(self.bets),
            'pending_bets': len([b for b in self.bets if b.status == "pending"]),
            'settled_bets': len(settled_bets),
            'won': len(won_bets),
            'lost': len(settled_bets) - len(won_bets),
            'win_rate': len(won_bets) / len(settled_bets) if settled_bets else 0,
            'total_staked': total_staked,
            'total_returned': total_returned,
            'profit_loss': self.current_bankroll - self.initial_bankroll,
            'roi': (self.current_bankroll - self.initial_bankroll) / total_staked if total_staked > 0 else 0,
            'current_bankroll': self.current_bankroll,
            'average_odds': sum(b.odds for b in settled_bets) / len(settled_bets),
            'average_stake': sum(b.stake for b in settled_bets) / len(settled_bets),
        }

    def get_recent_bets(self, days: int = 7) -> List[Bet]:
        """Get bets from recent days."""
        cutoff = datetime.now() - timedelta(days=days)
        return [b for b in self.bets if b.placed_at >= cutoff]

    def export_history(self, filepath: str):
        """Export betting history to JSON file."""
        data = {
            'initial_bankroll': self.initial_bankroll,
            'current_bankroll': self.current_bankroll,
            'bets': [
                {
                    'id': b.id,
                    'game_id': b.game_id,
                    'selection': b.selection,
                    'odds': b.odds,
                    'stake': b.stake,
                    'status': b.status,
                    'result': b.result,
                    'placed_at': b.placed_at.isoformat(),
                    'settled_at': b.settled_at.isoformat() if b.settled_at else None,
                }
                for b in self.bets
            ],
            'statistics': self.get_statistics()
        }

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)


# Type hint fix
from typing import Tuple
