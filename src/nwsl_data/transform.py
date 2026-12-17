import numpy as np 
import pandas as pd


def to_team_matches(matches):
    """Reshape one-row-per-match into one row per team per match (2 rows per match)."""
    home = (matches[["date", "season", "home", "away", "home_goals", "away_goals"]]
            .rename(columns={"home": "team", "away": "opponent",
                             "home_goals": "goals_for", "away_goals": "goals_against"})
            .assign(is_home=True))
    away = (matches[["date", "season", "away", "home", "away_goals", "home_goals"]]
            .rename(columns={"away": "team", "home": "opponent",
                             "away_goals": "goals_for", "home_goals": "goals_against"})
            .assign(is_home=False))
    return pd.concat([home, away], ignore_index=True)


def label_result(goals_for, goals_against, labels=("Win", "Loss", "Draw")):
    """Return an array of result labels: labels[0] if goals_for wins,
    labels[1] if it loses, labels[2] if it's a draw."""
    win, loss, draw = labels
    conditions = [goals_for > goals_against, goals_for < goals_against]
    return np.select(conditions, [win, loss], default=draw)


def add_rolling_form(df, col, window):
    """Add a column with each team's average of `col` over its previous
    `window` matches (excluding the current one)."""
    df = df.sort_values(["team", "date"]).reset_index(drop=True)
    df[f"form_{col}_last{window}"] = (
        df.groupby("team")[col]
          .transform(lambda s: s.shift(1).rolling(window).mean())
    )
    return df