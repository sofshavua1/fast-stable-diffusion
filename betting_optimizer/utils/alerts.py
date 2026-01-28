"""Alert system for betting notifications."""

from typing import Callable, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import logging
import json

logger = logging.getLogger(__name__)


class AlertType(Enum):
    VALUE_BET = "value_bet"
    ODDS_CHANGE = "odds_change"
    ARBITRAGE = "arbitrage"
    GAME_START = "game_start"
    BET_RESULT = "bet_result"
    BANKROLL_WARNING = "bankroll_warning"


class AlertPriority(Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Alert:
    """Represents an alert notification."""
    id: str
    type: AlertType
    priority: AlertPriority
    title: str
    message: str
    data: Dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    read: bool = False
    dismissed: bool = False

    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'type': self.type.value,
            'priority': self.priority.value,
            'title': self.title,
            'message': self.message,
            'data': self.data,
            'created_at': self.created_at.isoformat(),
            'read': self.read,
            'dismissed': self.dismissed,
        }


class AlertManager:
    """Manage alerts and notifications."""

    def __init__(self):
        self.alerts: List[Alert] = []
        self.handlers: Dict[AlertType, List[Callable]] = {}
        self.alert_count = 0

        # Default thresholds
        self.thresholds = {
            'min_edge_for_alert': 0.05,  # 5% edge
            'min_ev_for_alert': 0.03,  # 3% EV
            'odds_change_threshold': 0.05,  # 5% change
            'bankroll_warning_threshold': 0.2,  # 20% of initial
        }

    def register_handler(self, alert_type: AlertType, handler: Callable):
        """Register a handler for a specific alert type."""
        if alert_type not in self.handlers:
            self.handlers[alert_type] = []
        self.handlers[alert_type].append(handler)

    def create_alert(self, alert_type: AlertType, priority: AlertPriority,
                     title: str, message: str, data: Dict = None) -> Alert:
        """Create and dispatch an alert."""
        self.alert_count += 1
        alert = Alert(
            id=f"alert_{self.alert_count}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            type=alert_type,
            priority=priority,
            title=title,
            message=message,
            data=data or {}
        )

        self.alerts.append(alert)
        self._dispatch_alert(alert)

        logger.info(f"Alert created: [{priority.name}] {title}")
        return alert

    def _dispatch_alert(self, alert: Alert):
        """Dispatch alert to registered handlers."""
        handlers = self.handlers.get(alert.type, [])
        for handler in handlers:
            try:
                handler(alert)
            except Exception as e:
                logger.error(f"Error in alert handler: {e}")

    def check_value_bet(self, game_id: str, selection: str, odds: float,
                        true_probability: float, game_info: Dict = None):
        """Check and alert for value bet opportunity."""
        implied_prob = 1 / odds
        edge = true_probability - implied_prob
        ev = (true_probability * odds) - 1

        if edge >= self.thresholds['min_edge_for_alert']:
            priority = AlertPriority.HIGH if edge > 0.10 else AlertPriority.MEDIUM

            self.create_alert(
                alert_type=AlertType.VALUE_BET,
                priority=priority,
                title=f"Value Bet Found: {selection}",
                message=f"Edge: {edge*100:.1f}% | EV: {ev*100:.1f}% | Odds: {odds:.2f}",
                data={
                    'game_id': game_id,
                    'selection': selection,
                    'odds': odds,
                    'edge': edge,
                    'ev': ev,
                    'true_probability': true_probability,
                    'game_info': game_info
                }
            )

    def check_odds_change(self, game_id: str, old_odds: Dict, new_odds: Dict,
                          game_info: Dict = None):
        """Check and alert for significant odds changes."""
        for outcome in ['home', 'draw', 'away']:
            old = old_odds.get(outcome)
            new = new_odds.get(outcome)

            if old and new and old > 0:
                change = (new - old) / old

                if abs(change) >= self.thresholds['odds_change_threshold']:
                    direction = "increased" if change > 0 else "decreased"
                    priority = AlertPriority.MEDIUM

                    self.create_alert(
                        alert_type=AlertType.ODDS_CHANGE,
                        priority=priority,
                        title=f"Odds Change: {outcome.title()}",
                        message=f"Odds {direction} by {abs(change)*100:.1f}% ({old:.2f} -> {new:.2f})",
                        data={
                            'game_id': game_id,
                            'outcome': outcome,
                            'old_odds': old,
                            'new_odds': new,
                            'change_percent': change * 100,
                            'game_info': game_info
                        }
                    )

    def check_arbitrage(self, game_id: str, profit_margin: float,
                        stakes: Dict, bookmaker_info: Dict = None):
        """Alert for arbitrage opportunity."""
        if profit_margin > 0:
            self.create_alert(
                alert_type=AlertType.ARBITRAGE,
                priority=AlertPriority.CRITICAL,
                title=f"Arbitrage Found!",
                message=f"Guaranteed profit: {profit_margin:.2f}%",
                data={
                    'game_id': game_id,
                    'profit_margin': profit_margin,
                    'stakes': stakes,
                    'bookmaker_info': bookmaker_info
                }
            )

    def check_bankroll(self, current: float, initial: float):
        """Alert for low bankroll."""
        ratio = current / initial

        if ratio <= self.thresholds['bankroll_warning_threshold']:
            self.create_alert(
                alert_type=AlertType.BANKROLL_WARNING,
                priority=AlertPriority.CRITICAL,
                title="Low Bankroll Warning",
                message=f"Bankroll is at {ratio*100:.1f}% of initial ({current:.2f})",
                data={
                    'current_bankroll': current,
                    'initial_bankroll': initial,
                    'ratio': ratio
                }
            )

    def alert_bet_result(self, bet_id: str, won: bool, profit: float,
                         bet_info: Dict = None):
        """Alert for bet result."""
        priority = AlertPriority.LOW
        title = "Bet Won!" if won else "Bet Lost"
        message = f"{'Profit' if won else 'Loss'}: {abs(profit):.2f}"

        self.create_alert(
            alert_type=AlertType.BET_RESULT,
            priority=priority,
            title=title,
            message=message,
            data={
                'bet_id': bet_id,
                'won': won,
                'profit': profit,
                'bet_info': bet_info
            }
        )

    def get_unread_alerts(self) -> List[Alert]:
        """Get all unread alerts."""
        return [a for a in self.alerts if not a.read and not a.dismissed]

    def get_alerts_by_type(self, alert_type: AlertType) -> List[Alert]:
        """Get alerts of specific type."""
        return [a for a in self.alerts if a.type == alert_type]

    def get_alerts_by_priority(self, min_priority: AlertPriority) -> List[Alert]:
        """Get alerts at or above specified priority."""
        return [a for a in self.alerts if a.priority.value >= min_priority.value]

    def mark_read(self, alert_id: str):
        """Mark an alert as read."""
        for alert in self.alerts:
            if alert.id == alert_id:
                alert.read = True
                break

    def dismiss(self, alert_id: str):
        """Dismiss an alert."""
        for alert in self.alerts:
            if alert.id == alert_id:
                alert.dismissed = True
                break

    def clear_old_alerts(self, hours: int = 24):
        """Clear alerts older than specified hours."""
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(hours=hours)
        self.alerts = [a for a in self.alerts if a.created_at > cutoff]

    def export_alerts(self, filepath: str):
        """Export alerts to JSON file."""
        data = [a.to_dict() for a in self.alerts]
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)


# Console handler for alerts
def console_alert_handler(alert: Alert):
    """Print alert to console."""
    priority_symbols = {
        AlertPriority.LOW: "ℹ️",
        AlertPriority.MEDIUM: "⚠️",
        AlertPriority.HIGH: "🔔",
        AlertPriority.CRITICAL: "🚨",
    }

    symbol = priority_symbols.get(alert.priority, "")
    print(f"\n{symbol} [{alert.priority.name}] {alert.title}")
    print(f"   {alert.message}")
    print(f"   Time: {alert.created_at.strftime('%H:%M:%S')}")
