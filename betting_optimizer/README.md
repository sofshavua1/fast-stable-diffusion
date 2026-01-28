# Betting Optimizer

כלי אישי לניתוח הימורים ומציאת הזדמנויות בעלות ערך חיובי.

## התקנה

```bash
cd betting_optimizer
pip install -r requirements.txt
```

## שימוש

### סריקת משחקים
```bash
python -m betting_optimizer.main scan --sport football
python -m betting_optimizer.main scan --sport basketball --live
```

### ניתוח ערך
```bash
python -m betting_optimizer.main analyze --sport football
```

### ניטור סיכויים
```bash
python -m betting_optimizer.main monitor --interval 60
```

### סטטיסטיקות
```bash
python -m betting_optimizer.main stats
```

## מבנה הפרויקט

```
betting_optimizer/
├── scraper/           # Web scraping
│   ├── base_scraper.py
│   └── winner_scraper.py
├── optimizer/         # אלגוריתמים
│   ├── betting_optimizer.py  # Kelly Criterion
│   ├── value_finder.py       # Poisson model
│   └── bankroll_manager.py   # ניהול כספים
├── storage/           # Database
│   ├── database.py
│   └── models.py
├── utils/             # עזרים
│   ├── helpers.py     # המרת סיכויים
│   └── alerts.py      # התראות
├── main.py            # Entry point
└── config.py          # הגדרות
```

## תכונות עיקריות

- **Web Scraping**: איסוף סיכויים מאתרי הימורים
- **Kelly Criterion**: חישוב גודל הימור אופטימלי
- **Poisson Model**: הערכת הסתברויות לתוצאות משחקים
- **Value Betting**: זיהוי הימורים עם ערך צפוי חיובי
- **Bankroll Management**: ניהול הון בצורה מבוקרת
- **Real-time Alerts**: התראות על הזדמנויות

## שימוש כספרייה

```python
from betting_optimizer import WinnerScraper, BettingOptimizer, Database

# יצירת scraper
scraper = WinnerScraper(headless=True)

# קבלת משחקים
games = scraper.get_upcoming_games('football')

# ניתוח הימור
optimizer = BettingOptimizer(bankroll=1000)
recommendation = optimizer.analyze_bet(
    odds=2.5,
    true_probability=0.45,
    game_id="game_123",
    selection="home"
)

print(f"Expected Value: {recommendation.expected_value*100:.1f}%")
print(f"Recommended Stake: {recommendation.recommended_stake:.2f}")
```

## אזהרה

הכלי הזה מיועד לשימוש אישי ולמידה בלבד.
