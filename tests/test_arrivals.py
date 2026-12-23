import os

import pandas as pd
import pytest

from analysis import booth_effect, hour_profile, load, wavg

d, bad = load()


def test_every_row_is_accepted_or_rejected():
    assert len(d) + len(bad) == 12_935
    assert len(bad) == 3


def test_one_row_per_hour():
    assert not d.duplicated(["date", "hour", "TerminalName"]).any()


def test_weighted_average_by_hand():
    x = pd.DataFrame({"w": [10, 40], "passengers": [300, 100]})
    assert wavg(x, "w") == 17.5


def test_headline_finding_holds_in_both_years():
    """10:00 is slower than the busier 17:00 in each year, not just overall."""
    for _, y in d.groupby(d["date"] < "2025-12-22"):
        p = hour_profile(y)
        assert p.loc[10, "wait"] > p.loc[17, "wait"]
        assert p.loc[10, "passengers"] < p.loc[17, "passengers"]


def test_booth_effect_is_negative_with_confidence():
    assert booth_effect(d)["ci95"][1] < 0


@pytest.mark.skipif("MSSQL_USER" not in os.environ, reason="needs SQL Server")
def test_sql_server_matches_pandas():
    from load import connect
    cur = connect().cursor(as_dict=True)
    cur.execute("SELECT * FROM dbo.vw_hour_profile")
    sql = pd.DataFrame(cur.fetchall()).set_index("arrival_hour").astype(float)
    p = hour_profile(d)
    assert len(sql) == len(p)
    assert (sql["hours_observed"] - p["hours"]).abs().max() == 0
    assert (sql["avg_wait"] - p["wait"]).abs().max() <= 0.051
    assert (sql["passengers_per_booth"] - p["per_booth"]).abs().max() <= 0.051
    cur.execute("SELECT COUNT(*) AS n FROM dbo.arrivals_rejects")
    assert cur.fetchone()["n"] == len(bad)
    cur.execute("SELECT missing_date FROM dbo.vw_missing_days")
    assert [str(r["missing_date"])[:10] for r in cur.fetchall()] == ["2025-01-21"]
