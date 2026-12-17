import numpy as np
import pandas as pd
import pytest

from nwsl_data.transform import to_team_matches, label_result, add_rolling_form

@pytest.fixture
def matches_df():
    return pd.DataFrame({
        "date": [
            "2026-04-01",
            "2026-04-05",
            "2026-04-10",
            "2026-04-15",
            "2026-04-20",
            "2026-04-25",
        ],
        "season": [2026] * 6,
        "home": [
            "Portland", "Seattle", "Portland",
            "Chicago", "Portland", "Orlando"
        ],
        "away": [
            "Seattle", "Portland", "Chicago",
            "Portland", "Orlando", "Portland"
        ],
        "home_goals": [1, 2, 0, 1, 2, 3],
        "away_goals": [0, 1, 2, 2, 1, 1],
    })

def test_to_team_matches_doubles_rows(matches_df):
    team_matches = to_team_matches(matches_df)
    assert len(team_matches) == 12  # 2 rows per match
    assert set(team_matches.columns) == {
        "date", "season", "team", "opponent",
        "goals_for", "goals_against", "is_home"
    }

def test_rolling_form_portland(matches_df):
    team_matches = to_team_matches(matches_df)
    team_matches = add_rolling_form(team_matches, "goals_for", window=3)
    portland_form = team_matches.loc[team_matches["team"] == "Portland", "form_goals_for_last3"]
    # Average of Portland's previous 3 matches (goals: 1, 1, 0, 2, 2, 1);
    # NaN until a full window of 3 earlier matches exists
    expected_form = [np.nan, np.nan, np.nan, 2/3, 1.0, 4/3]
    np.testing.assert_allclose(portland_form.to_numpy(), expected_form)

