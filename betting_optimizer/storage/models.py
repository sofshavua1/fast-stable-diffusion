"""Data models for the betting optimizer."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
from enum import Enum


class BetStatus(Enum):
    PENDING = "pending"
    WON = "won"
    LOST = "lost"
    VOID = "void"


class GameStatus(Enum):
    UPCOMING = "upcoming"
    LIVE = "live"
    FINISHED = "finished"
    CANCELLED = "cancelled"


@dataclass
class Odds:
    """Odds for a match."""
    home: Optional[float] = None
    draw: Optional[float] = None
    away: Optional[float] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            'home': self.home,
            'draw': self.draw,
            'away': self.away,
            'timestamp': self.timestamp.isoformat()
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Odds':
        return cls(
            home=data.get('home'),
            draw=data.get('draw'),
            away=data.get('away'),
            timestamp=datetime.fromisoformat(data['timestamp']) if 'timestamp' in data else datetime.now()
        )


@dataclass
class Game:
    """Represents a betting game/match."""
    id: str
    home_team: str
    away_team: str
    league: str
    sport: str
    start_time: Optional[datetime] = None
    status: GameStatus = GameStatus.UPCOMING
    odds: Odds = field(default_factory=Odds)
    score_home: Optional[int] = None
    score_away: Optional[int] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'home_team': self.home_team,
            'away_team': self.away_team,
            'league': self.league,
            'sport': self.sport,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'status': self.status.value,
            'odds': self.odds.to_dict(),
            'score_home': self.score_home,
            'score_away': self.score_away,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Game':
        return cls(
            id=data['id'],
            home_team=data['home_team'],
            away_team=data['away_team'],
            league=data.get('league', ''),
            sport=data.get('sport', 'football'),
            start_time=datetime.fromisoformat(data['start_time']) if data.get('start_time') else None,
            status=GameStatus(data.get('status', 'upcoming')),
            odds=Odds.from_dict(data['odds']) if 'odds' in data else Odds(),
            score_home=data.get('score_home'),
            score_away=data.get('score_away'),
        )


@dataclass
class OddsHistory:
    """Historical odds record."""
    id: int
    game_id: str
    odds: Odds
    recorded_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'game_id': self.game_id,
            'odds': self.odds.to_dict(),
            'recorded_at': self.recorded_at.isoformat(),
        }


@dataclass
class Bet:
    """Represents a placed bet."""
    id: str
    game_id: str
    selection: str  # home, draw, away, over, under, etc.
    odds: float
    stake: float
    potential_return: float
    status: BetStatus = BetStatus.PENDING
    result: Optional[float] = None
    placed_at: datetime = field(default_factory=datetime.now)
    settled_at: Optional[datetime] = None
    notes: str = ""

    def __post_init__(self):
        if self.potential_return == 0:
            self.potential_return = self.stake * self.odds

    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'game_id': self.game_id,
            'selection': self.selection,
            'odds': self.odds,
            'stake': self.stake,
            'potential_return': self.potential_return,
            'status': self.status.value,
            'result': self.result,
            'placed_at': self.placed_at.isoformat(),
            'settled_at': self.settled_at.isoformat() if self.settled_at else None,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Bet':
        return cls(
            id=data['id'],
            game_id=data['game_id'],
            selection=data['selection'],
            odds=data['odds'],
            stake=data['stake'],
            potential_return=data.get('potential_return', 0),
            status=BetStatus(data.get('status', 'pending')),
            result=data.get('result'),
            placed_at=datetime.fromisoformat(data['placed_at']) if 'placed_at' in data else datetime.now(),
            settled_at=datetime.fromisoformat(data['settled_at']) if data.get('settled_at') else None,
            notes=data.get('notes', ''),
        )


@dataclass
class TeamStatistics:
    """Statistics for a team."""
    name: str
    league: str
    games_played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_scored: int = 0
    goals_conceded: int = 0
    home_wins: int = 0
    home_games: int = 0
    away_wins: int = 0
    away_games: int = 0
    last_updated: datetime = field(default_factory=datetime.now)

    @property
    def win_rate(self) -> float:
        return self.wins / self.games_played if self.games_played > 0 else 0

    @property
    def goals_per_game(self) -> float:
        return self.goals_scored / self.games_played if self.games_played > 0 else 0

    @property
    def goals_conceded_per_game(self) -> float:
        return self.goals_conceded / self.games_played if self.games_played > 0 else 0

    @property
    def home_win_rate(self) -> float:
        return self.home_wins / self.home_games if self.home_games > 0 else 0

    @property
    def away_win_rate(self) -> float:
        return self.away_wins / self.away_games if self.away_games > 0 else 0

    def to_dict(self) -> Dict:
        return {
            'name': self.name,
            'league': self.league,
            'games_played': self.games_played,
            'wins': self.wins,
            'draws': self.draws,
            'losses': self.losses,
            'goals_scored': self.goals_scored,
            'goals_conceded': self.goals_conceded,
            'home_wins': self.home_wins,
            'home_games': self.home_games,
            'away_wins': self.away_wins,
            'away_games': self.away_games,
            'win_rate': self.win_rate,
            'goals_per_game': self.goals_per_game,
            'home_win_rate': self.home_win_rate,
            'away_win_rate': self.away_win_rate,
        }
