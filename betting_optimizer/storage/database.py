"""SQLite database for storing betting data."""

import sqlite3
import json
from typing import Dict, List, Optional
from datetime import datetime
from pathlib import Path
import logging

from .models import Game, Bet, OddsHistory, Odds, GameStatus, BetStatus

logger = logging.getLogger(__name__)


class Database:
    """SQLite database manager for betting data."""

    def __init__(self, db_path: str = "betting_data.db"):
        self.db_path = db_path
        self.conn = None
        self._connect()
        self._create_tables()

    def _connect(self):
        """Establish database connection."""
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

    def _create_tables(self):
        """Create database tables."""
        cursor = self.conn.cursor()

        # Games table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS games (
                id TEXT PRIMARY KEY,
                home_team TEXT NOT NULL,
                away_team TEXT NOT NULL,
                league TEXT,
                sport TEXT DEFAULT 'football',
                start_time TEXT,
                status TEXT DEFAULT 'upcoming',
                odds_home REAL,
                odds_draw REAL,
                odds_away REAL,
                score_home INTEGER,
                score_away INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Odds history table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS odds_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id TEXT NOT NULL,
                odds_home REAL,
                odds_draw REAL,
                odds_away REAL,
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (game_id) REFERENCES games(id)
            )
        ''')

        # Bets table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bets (
                id TEXT PRIMARY KEY,
                game_id TEXT NOT NULL,
                selection TEXT NOT NULL,
                odds REAL NOT NULL,
                stake REAL NOT NULL,
                potential_return REAL,
                status TEXT DEFAULT 'pending',
                result REAL,
                placed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                settled_at TEXT,
                notes TEXT,
                FOREIGN KEY (game_id) REFERENCES games(id)
            )
        ''')

        # Team statistics table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS team_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                league TEXT,
                games_played INTEGER DEFAULT 0,
                wins INTEGER DEFAULT 0,
                draws INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                goals_scored INTEGER DEFAULT 0,
                goals_conceded INTEGER DEFAULT 0,
                home_wins INTEGER DEFAULT 0,
                home_games INTEGER DEFAULT 0,
                away_wins INTEGER DEFAULT 0,
                away_games INTEGER DEFAULT 0,
                last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(name, league)
            )
        ''')

        # Settings/Config table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        self.conn.commit()

    # Game operations
    def save_game(self, game: Game) -> bool:
        """Save or update a game."""
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO games
                (id, home_team, away_team, league, sport, start_time, status,
                 odds_home, odds_draw, odds_away, score_home, score_away, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                game.id,
                game.home_team,
                game.away_team,
                game.league,
                game.sport,
                game.start_time.isoformat() if game.start_time else None,
                game.status.value,
                game.odds.home,
                game.odds.draw,
                game.odds.away,
                game.score_home,
                game.score_away,
                datetime.now().isoformat()
            ))

            # Also save to odds history
            cursor.execute('''
                INSERT INTO odds_history (game_id, odds_home, odds_draw, odds_away)
                VALUES (?, ?, ?, ?)
            ''', (game.id, game.odds.home, game.odds.draw, game.odds.away))

            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error saving game: {e}")
            return False

    def get_game(self, game_id: str) -> Optional[Game]:
        """Get a game by ID."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM games WHERE id = ?', (game_id,))
        row = cursor.fetchone()

        if row:
            return self._row_to_game(row)
        return None

    def get_games(self, status: Optional[GameStatus] = None,
                  sport: Optional[str] = None,
                  league: Optional[str] = None,
                  limit: int = 100) -> List[Game]:
        """Get games with optional filters."""
        cursor = self.conn.cursor()

        query = 'SELECT * FROM games WHERE 1=1'
        params = []

        if status:
            query += ' AND status = ?'
            params.append(status.value)

        if sport:
            query += ' AND sport = ?'
            params.append(sport)

        if league:
            query += ' AND league = ?'
            params.append(league)

        query += ' ORDER BY start_time DESC LIMIT ?'
        params.append(limit)

        cursor.execute(query, params)
        return [self._row_to_game(row) for row in cursor.fetchall()]

    def _row_to_game(self, row) -> Game:
        """Convert database row to Game object."""
        return Game(
            id=row['id'],
            home_team=row['home_team'],
            away_team=row['away_team'],
            league=row['league'] or '',
            sport=row['sport'] or 'football',
            start_time=datetime.fromisoformat(row['start_time']) if row['start_time'] else None,
            status=GameStatus(row['status']),
            odds=Odds(
                home=row['odds_home'],
                draw=row['odds_draw'],
                away=row['odds_away']
            ),
            score_home=row['score_home'],
            score_away=row['score_away'],
        )

    # Bet operations
    def save_bet(self, bet: Bet) -> bool:
        """Save or update a bet."""
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO bets
                (id, game_id, selection, odds, stake, potential_return, status, result, placed_at, settled_at, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                bet.id,
                bet.game_id,
                bet.selection,
                bet.odds,
                bet.stake,
                bet.potential_return,
                bet.status.value,
                bet.result,
                bet.placed_at.isoformat(),
                bet.settled_at.isoformat() if bet.settled_at else None,
                bet.notes
            ))

            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"Error saving bet: {e}")
            return False

    def get_bet(self, bet_id: str) -> Optional[Bet]:
        """Get a bet by ID."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM bets WHERE id = ?', (bet_id,))
        row = cursor.fetchone()

        if row:
            return self._row_to_bet(row)
        return None

    def get_bets(self, status: Optional[BetStatus] = None,
                 game_id: Optional[str] = None,
                 limit: int = 100) -> List[Bet]:
        """Get bets with optional filters."""
        cursor = self.conn.cursor()

        query = 'SELECT * FROM bets WHERE 1=1'
        params = []

        if status:
            query += ' AND status = ?'
            params.append(status.value)

        if game_id:
            query += ' AND game_id = ?'
            params.append(game_id)

        query += ' ORDER BY placed_at DESC LIMIT ?'
        params.append(limit)

        cursor.execute(query, params)
        return [self._row_to_bet(row) for row in cursor.fetchall()]

    def _row_to_bet(self, row) -> Bet:
        """Convert database row to Bet object."""
        return Bet(
            id=row['id'],
            game_id=row['game_id'],
            selection=row['selection'],
            odds=row['odds'],
            stake=row['stake'],
            potential_return=row['potential_return'] or 0,
            status=BetStatus(row['status']),
            result=row['result'],
            placed_at=datetime.fromisoformat(row['placed_at']),
            settled_at=datetime.fromisoformat(row['settled_at']) if row['settled_at'] else None,
            notes=row['notes'] or ''
        )

    # Odds history
    def get_odds_history(self, game_id: str) -> List[OddsHistory]:
        """Get odds history for a game."""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT * FROM odds_history
            WHERE game_id = ?
            ORDER BY recorded_at DESC
        ''', (game_id,))

        history = []
        for row in cursor.fetchall():
            history.append(OddsHistory(
                id=row['id'],
                game_id=row['game_id'],
                odds=Odds(
                    home=row['odds_home'],
                    draw=row['odds_draw'],
                    away=row['odds_away']
                ),
                recorded_at=datetime.fromisoformat(row['recorded_at'])
            ))

        return history

    # Statistics
    def get_betting_statistics(self) -> Dict:
        """Get overall betting statistics."""
        cursor = self.conn.cursor()

        stats = {}

        # Total bets
        cursor.execute('SELECT COUNT(*) FROM bets')
        stats['total_bets'] = cursor.fetchone()[0]

        # Bets by status
        cursor.execute('''
            SELECT status, COUNT(*) as count
            FROM bets
            GROUP BY status
        ''')
        stats['by_status'] = {row['status']: row['count'] for row in cursor.fetchall()}

        # Win rate
        cursor.execute('''
            SELECT
                COUNT(CASE WHEN status = 'won' THEN 1 END) as wins,
                COUNT(CASE WHEN status IN ('won', 'lost') THEN 1 END) as settled
            FROM bets
        ''')
        row = cursor.fetchone()
        stats['win_rate'] = row['wins'] / row['settled'] if row['settled'] > 0 else 0

        # Profit/Loss
        cursor.execute('''
            SELECT
                SUM(CASE WHEN status = 'won' THEN (stake * odds) - stake ELSE 0 END) as winnings,
                SUM(CASE WHEN status = 'lost' THEN stake ELSE 0 END) as losses
            FROM bets
        ''')
        row = cursor.fetchone()
        stats['total_profit'] = (row['winnings'] or 0) - (row['losses'] or 0)

        # Total staked
        cursor.execute('SELECT SUM(stake) FROM bets WHERE status IN ("won", "lost")')
        stats['total_staked'] = cursor.fetchone()[0] or 0

        # ROI
        stats['roi'] = stats['total_profit'] / stats['total_staked'] if stats['total_staked'] > 0 else 0

        return stats

    # Settings
    def get_setting(self, key: str, default: str = None) -> Optional[str]:
        """Get a setting value."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
        row = cursor.fetchone()
        return row['value'] if row else default

    def set_setting(self, key: str, value: str):
        """Set a setting value."""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO settings (key, value, updated_at)
            VALUES (?, ?, ?)
        ''', (key, value, datetime.now().isoformat()))
        self.conn.commit()

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
