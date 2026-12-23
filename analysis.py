"""Statistics and charts. Needs only the CSV, no database. Run: python analysis.py"""
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).parent
BANDS = [f"Average_{b}_PassengerCount" for b in ("0_15", "16_30", "31_45", "46_60", "61_90", "91_120", "121")]


def load(path=ROOT / "data/raw/iah_wait_times.csv") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Same rules as sql/01_clean.sql. Returns (accepted, rejected)."""
    d = pd.read_csv(path)
    d["date"] = pd.to_datetime(d["FlightDate"])
    d["hour"] = d["HourRange"].str[:2].astype(int)
    ok = (d["BoothsUsed"] > 0) & (d["MaxWait"] >= d["AverageWait"]) \
        & (d["UsaPassengerCount"] + d["NonUsaPassengerCount"] == d["TotalPassengerCount"]) \
        & (d[BANDS].sum(axis=1) + d["ExcludedPassengerCount"] == d["TotalPassengerCount"]) \
        & ~d.duplicated(["FlightDate", "HourRange", "TerminalName"])
    d["passengers"] = d["TotalPassengerCount"] - d["ExcludedPassengerCount"]
    d["non_us_share"] = d["NonUsaPassengerCount"] / d["TotalPassengerCount"]
    d["over_60"] = d[BANDS[4:]].sum(axis=1)
    return d[ok].copy(), d[~ok].copy()


def wavg(d, value, weight="passengers"):
    return float((d[value] * d[weight]).sum() / d[weight].sum())


def hour_profile(d) -> pd.DataFrame:
    return pd.DataFrame({h: {"hours": len(g), "passengers": g["passengers"].mean(), "booths": g["BoothsUsed"].mean(),
                             "per_booth": g["passengers"].sum() / g["BoothsUsed"].sum(), "wait": wavg(g, "AverageWait")}
                         for h, g in d.groupby("hour")}).T


def booth_effect(d) -> dict:
    """Minutes per extra booth, comparing hours with the same clock hour, weekday, month and volume."""
    m = d.assign(pax100=d["passengers"] / 100, dow=d["date"].dt.dayofweek, month=d["date"].dt.strftime("%Y-%m"))
    fit = smf.ols("AverageWait ~ BoothsUsed + pax100 + FlightCount + non_us_share + C(hour) + C(dow) + C(month)", m) \
        .fit(cov_type="cluster", cov_kwds={"groups": m["date"].astype("int64")})
    lo, hi = fit.conf_int().loc["BoothsUsed"]
    return {"minutes_per_extra_booth": round(fit.params["BoothsUsed"], 2), "ci95": [round(lo, 2), round(hi, 2)],
            "minutes_per_extra_100_passengers": round(fit.params["pax100"], 2), "r_squared": round(fit.rsquared, 2)}


def export_for_dashboards(d) -> None:
    """One tidy table for Power BI and Excel."""
    t = pd.DataFrame({"flight_date": d["date"].dt.date, "arrival_hour": d["hour"], "weekday": d["date"].dt.day_name(),
                      "weekday_no": d["date"].dt.dayofweek + 1, "flights": d["FlightCount"], "booths": d["BoothsUsed"],
                      "passengers": d["passengers"], "us_passengers": d["UsaPassengerCount"],
                      "non_us_passengers": d["NonUsaPassengerCount"], "avg_wait": d["AverageWait"], "max_wait": d["MaxWait"],
                      "us_avg_wait": d["UsaPassengerAverageWait"], "non_us_avg_wait": d["NonUsaPassengerAverageWait"],
                      "waited_over_60": d["over_60"]})
    (ROOT / "data/powerbi").mkdir(parents=True, exist_ok=True)
    t.to_csv(ROOT / "data/powerbi/arrivals.csv", index=False)


def main():
    d, bad = load()
    export_for_dashboards(d)
    p = hour_profile(d)
    p = p[p["hours"] >= 100]
    days = pd.date_range(d["date"].min(), d["date"].max())
    out = {"rows": len(d) + len(bad), "accepted": len(d), "rejected": len(bad),
           "missing_days": [str(x.date()) for x in days.difference(d["date"])],
           "passengers": int(d["passengers"].sum()), "avg_wait": round(wavg(d, "AverageWait"), 1),
           "us_avg_wait": round(wavg(d, "UsaPassengerAverageWait", "UsaPassengerCount"), 1),
           "non_us_avg_wait": round(wavg(d, "NonUsaPassengerAverageWait", "NonUsaPassengerCount"), 1),
           "pct_over_60": round(100 * d["over_60"].sum() / d["passengers"].sum(), 1),
           "longest_wait_hours": p["wait"].nlargest(3).round(1).to_dict(),
           "busiest_hours": p["passengers"].nlargest(3).round().to_dict(),
           "highest_load_hours": p["per_booth"].nlargest(3).round(1).to_dict(),
           "hour_10": p.loc[10].round(1).to_dict(), "hour_17": p.loc[17].round(1).to_dict(),
           "booths": booth_effect(d)}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports/results.json").write_text(json.dumps(out, indent=2))

    fig, ax = plt.subplots(2, 1, figsize=(9.5, 6), sharex=True)
    hot = set(p["wait"].nlargest(3).index)
    ax[0].bar(p.index, p["passengers"], color="#adb5bd")
    ax[0].set(ylabel="Passengers per hour", title="The busiest hours are not the slowest")
    ax[1].bar(p.index, p["wait"], color=["#c92a2a" if h in hot else "#0b7285" for h in p.index])
    ax[1].set(ylabel="Average wait, minutes", xlabel="Arrival hour at IAH (red: three longest waits)", xticks=list(p.index))
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / "reports/busy_vs_slow.png", dpi=130)

    fig, a = plt.subplots(figsize=(8, 4))
    for (lo, hi), c in zip([(500, 1000), (1000, 1500), (1500, 9999)], ["#74c0fc", "#1c7ed6", "#0b3d5c"]):
        s = d[(d["passengers"] >= lo) & (d["passengers"] < hi)]
        g = s.groupby(pd.cut(s["BoothsUsed"], np.arange(6, 34, 3)), observed=True).filter(lambda x: len(x) >= 30)
        g = g.groupby(pd.cut(g["BoothsUsed"], np.arange(6, 34, 3)), observed=True)
        a.plot([k.mid for k in g.groups], [wavg(x, "AverageWait") for _, x in g], marker="o", color=c, lw=2,
               label=f"{lo:,}-{hi - 1:,} passengers" if hi < 9999 else f"{lo:,}+ passengers")
    a.set(xlabel="Booths open", ylabel="Average wait, minutes", title="At similar volume, more open booths go with shorter waits", ylim=(0, None))
    a.legend(frameon=False)
    a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / "reports/booths_vs_wait.png", dpi=130)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
