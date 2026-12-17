import numpy as np
import pandas as pd
import pytest

from nwsl_data.transform import add_rolling_form, label_result, to_team_matches


@pytest.fixture
def matches_df():
    return pd.DataFrame({
        "date": pd.to_datetime([
            "2026-04-01",
            "2026-04-05",
            "2026-04-10",
            "2026-04-15",
            "2026-04-20",
            "2026-04-25",
        ]),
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
        "away_goals": [0, 1, 2, 2, 1, 3],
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
    # Average of Portland's previous 3 matches (goals: 1, 1, 0, 2, 2, 3);
    # NaN until a full window of 3 earlier matches exists
    expected_form = [np.nan, np.nan, np.nan, 2/3, 1.0, 4/3]
    np.testing.assert_allclose(portland_form.to_numpy(), expected_form)

def test_rolling_form_does_not_modify_input(matches_df):
    # to_team_matches output is not sorted by team/date, so an in-place
    # sort or added column would show up as a difference
    team_matches = to_team_matches(matches_df)
    original = team_matches.copy()
    add_rolling_form(team_matches, "goals_for", window=3)
    pd.testing.assert_frame_equal(team_matches, original)

def test_label_result_default_labels():
    goals_for = pd.Series([2, 0, 1])
    goals_against = pd.Series([1, 3, 1])
    result = label_result(goals_for, goals_against)
    assert result.tolist() == ["Win", "Loss", "Draw"]

def test_label_result_custom_labels():
    result = label_result(pd.Series([3, 1, 0]), pd.Series([0, 1, 2]), labels=("W", "L", "D"))
    assert result.tolist() == ["W", "D", "L"]

def test_label_result_on_team_matches(matches_df):
    team_matches = to_team_matches(matches_df)
    team_matches["result"] = label_result(team_matches["goals_for"], team_matches["goals_against"])
    # Each decided match gives one win and one loss; the 3-3 draw gives two draws
    assert team_matches["result"].value_counts().to_dict() == {"Win": 5, "Loss": 5, "Draw": 2}

