# IAH International Arrivals

When do international passengers wait longest at Houston's Bush Intercontinental Airport, and does opening more booths help?

This project uses **real public data** from US Customs and Border Protection (CBP): every hour with arrivals from 22 December 2024 to 21 December 2026, covering 10.8 million passengers. It is a personal project, inspired by working in airport passenger services. It uses no employer data and is not affiliated with CBP.

![Passengers and average wait by arrival hour](reports/busy_vs_slow.png)

## Findings

1. **The busiest hours are not the slowest.** At 17:00, about 1,660 passengers arrive per hour and wait 19 minutes on average. At 10:00, about 890 arrive and wait 25 minutes. This holds in both years.
2. **More booths go with shorter waits.** Between hours with the same clock hour, weekday, month and similar traffic, each extra open booth goes with 0.4 fewer minutes of average wait (95% interval: 0.32 to 0.47).
3. **Visitors wait much longer than US citizens:** 26.5 minutes against 15.4.
4. **Long waits are uncommon.** 3.8% of passengers waited more than an hour.

![Average wait by number of open booths](reports/booths_vs_wait.png)

## What I would tell a shift manager

Check the 05:00 and 10:00 hours before the afternoon peak. At 05:00, about 1,030 passengers arrive for 12 to 13 open booths, the heaviest load per booth of the day, and they wait 24 minutes on average. At 10:00, about 890 arrive for 17 booths and wait 25.

I would trial a few extra booths in those two hours for a month, then compare the waits with the month before and with the same month last year. The data suggests a gain of about 0.4 minutes per booth on average, so I would not promise a big drop. The trial would show whether the effect is larger in these hours.

## How it works

| Step | File |
|---|---|
| Load the CSV as text into SQL Server | `load.py` |
| Type it, reject bad rows with a reason, add calendar columns | `sql/01_clean.sql` |
| Hour profile, monthly trend, same-volume comparison, hot spots, missing days | `sql/02_views.sql` |
| Regression and charts | `analysis.py` |
| Dashboard measures | `docs/power_bi_guide.md` |

On every push, GitHub runs the SQL on a real SQL Server 2022 and checks that it gives the same answers as a separate pandas version.

**Data quality:** 3 of 12,935 rows are rejected. Two have no booths recorded, and in one the wait bands do not add up. One day, 21 January 2025, has no rows.

## Run it

```bash
pip install -r requirements.txt
python analysis.py     # statistics and charts, no database needed
pytest

# With SQL Server: set MSSQL_HOST, MSSQL_USER, MSSQL_PASSWORD and MSSQL_DB, then
python load.py
```

## Limits

- The booth result is an association. Managers open booths when they expect queues, which can hide part of the real effect.
- The average wait CBP publishes is per hour, so this cannot follow one flight or one passenger.
- The model explains about a quarter of the variation in waits. Late flights, aircraft mix and officer experience are not in the data.

Source: [CBP Airport Wait Times](https://awt.cbp.gov/), exported 23 December 2026.
