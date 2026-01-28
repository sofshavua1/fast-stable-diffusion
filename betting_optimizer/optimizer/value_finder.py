"""Value bet finder using statistical analysis."""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import logging
from datetime import datetime

import numpy as np
import pandas as pd
from scipy import stats

logger = logging.getLogger(__name__)


@dataclass
class TeamStats:
    """Statistics for a team."""
    name: str
    games_played: int
    wins: int
    draws: int
    losses: int
    goals_scored: float  # average per game
    goals_conceded: float  # average per game
    home_win_rate: float
    away_win_rate: float
    form: List[str]  # Last 5 results: W/D/L


class ValueFinder:
    """Find value bets using statistical analysis."""

    def __init__(self):
        self.team_stats: Dict[str, TeamStats] = {}
        self.historical_data: pd.DataFrame = pd.DataFrame()
        self.league_averages: Dict[str, Dict] = {}

    def load_historical_data(self, data: pd.DataFrame):
        """Load historical match data."""
        self.historical_data = data
        self._calculate_team_stats()
        self._calculate_league_averages()

    def _calculate_team_stats(self):
        """Calculate statistics for all teams from historical data."""
        if self.historical_data.empty:
            return

        teams = set(self.historical_data['home_team'].unique()) | set(self.historical_data['away_team'].unique())

        for team in teams:
            home_games = self.historical_data[self.historical_data['home_team'] == team]
            away_games = self.historical_data[self.historical_data['away_team'] == team]

            total_games = len(home_games) + len(away_games)
            if total_games == 0:
                continue

            # Home stats
            home_wins = len(home_games[home_games['home_score'] > home_games['away_score']])
            home_draws = len(home_games[home_games['home_score'] == home_games['away_score']])

            # Away stats
            away_wins = len(away_games[away_games['away_score'] > away_games['home_score']])
            away_draws = len(away_games[away_games['away_score'] == away_games['home_score']])

            total_wins = home_wins + away_wins
            total_draws = home_draws + away_draws
            total_losses = total_games - total_wins - total_draws

            # Goals
            goals_scored = (home_games['home_score'].sum() + away_games['away_score'].sum()) / total_games
            goals_conceded = (home_games['away_score'].sum() + away_games['home_score'].sum()) / total_games

            self.team_stats[team] = TeamStats(
                name=team,
                games_played=total_games,
                wins=total_wins,
                draws=total_draws,
                losses=total_losses,
                goals_scored=goals_scored,
                goals_conceded=goals_conceded,
                home_win_rate=home_wins / len(home_games) if len(home_games) > 0 else 0,
                away_win_rate=away_wins / len(away_games) if len(away_games) > 0 else 0,
                form=[]  # Would need to calculate from recent games
            )

    def _calculate_league_averages(self):
        """Calculate league-wide averages."""
        if self.historical_data.empty:
            return

        for league in self.historical_data['league'].unique():
            league_data = self.historical_data[self.historical_data['league'] == league]

            self.league_averages[league] = {
                'avg_home_goals': league_data['home_score'].mean(),
                'avg_away_goals': league_data['away_score'].mean(),
                'home_win_rate': (league_data['home_score'] > league_data['away_score']).mean(),
                'draw_rate': (league_data['home_score'] == league_data['away_score']).mean(),
                'away_win_rate': (league_data['home_score'] < league_data['away_score']).mean(),
            }

    def calculate_poisson_probabilities(self, home_team: str, away_team: str,
                                        league: str = None) -> Dict[str, float]:
        """
        Calculate match outcome probabilities using Poisson distribution.

        The Poisson model predicts the number of goals each team will score.
        """
        home_stats = self.team_stats.get(home_team)
        away_stats = self.team_stats.get(away_team)

        if not home_stats or not away_stats:
            # Return even probabilities if no data
            return {'home': 0.33, 'draw': 0.33, 'away': 0.34}

        # League averages
        league_avg = self.league_averages.get(league, {
            'avg_home_goals': 1.5,
            'avg_away_goals': 1.1
        })

        # Calculate attack and defense strengths
        avg_goals = (league_avg.get('avg_home_goals', 1.5) + league_avg.get('avg_away_goals', 1.1)) / 2

        home_attack = home_stats.goals_scored / avg_goals if avg_goals > 0 else 1
        home_defense = home_stats.goals_conceded / avg_goals if avg_goals > 0 else 1
        away_attack = away_stats.goals_scored / avg_goals if avg_goals > 0 else 1
        away_defense = away_stats.goals_conceded / avg_goals if avg_goals > 0 else 1

        # Expected goals
        home_expected = home_attack * away_defense * league_avg.get('avg_home_goals', 1.5)
        away_expected = away_attack * home_defense * league_avg.get('avg_away_goals', 1.1)

        # Calculate probabilities using Poisson distribution
        home_win_prob = 0.0
        draw_prob = 0.0
        away_win_prob = 0.0

        # Consider goals from 0 to 10
        for home_goals in range(11):
            for away_goals in range(11):
                prob = (stats.poisson.pmf(home_goals, home_expected) *
                       stats.poisson.pmf(away_goals, away_expected))

                if home_goals > away_goals:
                    home_win_prob += prob
                elif home_goals == away_goals:
                    draw_prob += prob
                else:
                    away_win_prob += prob

        # Normalize
        total = home_win_prob + draw_prob + away_win_prob
        if total > 0:
            home_win_prob /= total
            draw_prob /= total
            away_win_prob /= total

        return {
            'home': home_win_prob,
            'draw': draw_prob,
            'away': away_win_prob,
            'expected_home_goals': home_expected,
            'expected_away_goals': away_expected,
        }

    def calculate_elo_probabilities(self, home_elo: float, away_elo: float,
                                    home_advantage: float = 100) -> Dict[str, float]:
        """
        Calculate probabilities using Elo ratings.

        Args:
            home_elo: Home team Elo rating
            away_elo: Away team Elo rating
            home_advantage: Elo points to add for home advantage
        """
        # Adjust for home advantage
        adjusted_home = home_elo + home_advantage

        # Calculate win expectancy
        expected_home = 1 / (1 + 10 ** ((away_elo - adjusted_home) / 400))
        expected_away = 1 - expected_home

        # Estimate draw probability (roughly based on rating difference)
        rating_diff = abs(adjusted_home - away_elo)
        draw_prob = max(0.15, 0.30 - rating_diff / 1000)  # Higher for closer matchups

        # Adjust home/away for draws
        home_prob = expected_home * (1 - draw_prob)
        away_prob = expected_away * (1 - draw_prob)

        return {
            'home': home_prob,
            'draw': draw_prob,
            'away': away_prob
        }

    def find_value_opportunities(self, games: List[Dict],
                                 min_edge: float = 0.05) -> List[Dict]:
        """
        Find value betting opportunities.

        Args:
            games: List of games with odds
            min_edge: Minimum edge required (default 5%)

        Returns:
            List of value opportunities
        """
        opportunities = []

        for game in games:
            home_team = game.get('home_team')
            away_team = game.get('away_team')
            league = game.get('league')
            odds = game.get('odds', {})

            if not home_team or not away_team:
                continue

            # Calculate true probabilities
            probs = self.calculate_poisson_probabilities(home_team, away_team, league)

            for outcome in ['home', 'draw', 'away']:
                if outcome not in odds or odds[outcome] is None:
                    continue

                true_prob = probs.get(outcome, 0)
                offered_odds = odds[outcome]
                implied_prob = 1 / offered_odds if offered_odds > 0 else 1

                edge = true_prob - implied_prob

                if edge >= min_edge:
                    opportunities.append({
                        'game_id': game.get('id'),
                        'home_team': home_team,
                        'away_team': away_team,
                        'league': league,
                        'selection': outcome,
                        'odds': offered_odds,
                        'implied_probability': implied_prob,
                        'true_probability': true_prob,
                        'edge': edge,
                        'expected_value': (true_prob * offered_odds) - 1,
                    })

        # Sort by edge
        opportunities.sort(key=lambda x: x['edge'], reverse=True)
        return opportunities

    def calculate_over_under_probabilities(self, home_team: str, away_team: str,
                                           line: float = 2.5, league: str = None) -> Dict[str, float]:
        """
        Calculate over/under probabilities.

        Args:
            home_team: Home team name
            away_team: Away team name
            line: The total goals line (default 2.5)
            league: League name for averages
        """
        probs = self.calculate_poisson_probabilities(home_team, away_team, league)

        home_expected = probs.get('expected_home_goals', 1.5)
        away_expected = probs.get('expected_away_goals', 1.1)
        total_expected = home_expected + away_expected

        # Calculate over/under using Poisson
        over_prob = 0.0

        for home_goals in range(11):
            for away_goals in range(11):
                total = home_goals + away_goals
                prob = (stats.poisson.pmf(home_goals, home_expected) *
                       stats.poisson.pmf(away_goals, away_expected))

                if total > line:
                    over_prob += prob

        return {
            'over': over_prob,
            'under': 1 - over_prob,
            'expected_total': total_expected
        }
