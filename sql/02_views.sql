-- Averages are weighted by passengers. A plain average would count a 6-passenger
-- hour as much as a 3,000-passenger hour.
CREATE OR ALTER VIEW dbo.vw_hour_profile AS
SELECT arrival_hour,
       COUNT(*)                                                               AS hours_observed,
       CAST(AVG(1.0 * passengers) AS decimal(9, 1))                           AS passengers_per_hour,
       CAST(AVG(1.0 * booths) AS decimal(9, 1))                               AS booths_open,
       CAST(1.0 * SUM(passengers) / SUM(booths) AS decimal(9, 1))             AS passengers_per_booth,
       CAST(1.0 * SUM(avg_wait * passengers) / NULLIF(SUM(passengers), 0) AS decimal(9, 1)) AS avg_wait,
       CAST(1.0 * SUM(us_avg_wait * us_passengers) / NULLIF(SUM(us_passengers), 0) AS decimal(9, 1)) AS us_avg_wait,
       CAST(1.0 * SUM(non_us_avg_wait * non_us_passengers) / NULLIF(SUM(non_us_passengers), 0) AS decimal(9, 1)) AS non_us_avg_wait,
       CAST(100.0 * SUM(waited_over_60) / NULLIF(SUM(passengers), 0) AS decimal(9, 2)) AS pct_over_60_min
FROM dbo.arrivals
GROUP BY arrival_hour;
GO
CREATE OR ALTER VIEW dbo.vw_monthly_trend AS
WITH m AS (
    SELECT month_start, SUM(passengers) AS passengers,
           1.0 * SUM(avg_wait * passengers) / SUM(passengers) AS avg_wait,
           AVG(1.0 * booths) AS booths_open
    FROM dbo.arrivals
    GROUP BY month_start
)
SELECT month_start, passengers,
       CAST(booths_open AS decimal(9, 1)) AS booths_open,
       CAST(avg_wait AS decimal(9, 1))    AS avg_wait,
       CAST(avg_wait - LAG(avg_wait, 12) OVER (ORDER BY month_start) AS decimal(9, 1)) AS vs_last_year
FROM m;
GO
-- Same passenger volume, different staffing: does the queue move faster with more booths?
CREATE OR ALTER VIEW dbo.vw_same_volume AS
WITH banded AS (
    SELECT *, CASE WHEN passengers < 500  THEN '1: under 500'
                   WHEN passengers < 1000 THEN '2: 500-999'
                   WHEN passengers < 1500 THEN '3: 1000-1499'
                   ELSE '4: 1500 and over' END AS volume_band
    FROM dbo.arrivals
),
ranked AS (
    SELECT *, NTILE(4) OVER (PARTITION BY volume_band ORDER BY booths, flight_date, arrival_hour) AS staffing_quarter
    FROM banded
)
SELECT volume_band, staffing_quarter, COUNT(*) AS hours_observed,
       CAST(AVG(1.0 * passengers) AS decimal(9, 1)) AS passengers_per_hour,
       CAST(AVG(1.0 * booths) AS decimal(9, 1))     AS booths_open,
       CAST(1.0 * SUM(avg_wait * passengers) / SUM(passengers) AS decimal(9, 1)) AS avg_wait
FROM ranked
GROUP BY volume_band, staffing_quarter;
GO
-- Weekday and hour slots ranked by wait: the list a shift manager would start from.
CREATE OR ALTER VIEW dbo.vw_hot_spots AS
SELECT weekday_no, weekday_name, arrival_hour, COUNT(*) AS hours_observed,
       CAST(AVG(1.0 * passengers) AS decimal(9, 1)) AS passengers_per_hour,
       CAST(AVG(1.0 * booths) AS decimal(9, 1))     AS booths_open,
       CAST(1.0 * SUM(avg_wait * passengers) / SUM(passengers) AS decimal(9, 1)) AS avg_wait,
       RANK() OVER (ORDER BY 1.0 * SUM(avg_wait * passengers) / SUM(passengers) DESC) AS wait_rank
FROM dbo.arrivals
GROUP BY weekday_no, weekday_name, arrival_hour
HAVING COUNT(*) >= 50;
GO
-- Days with no rows at all, found with a calendar rather than by eye.
CREATE OR ALTER VIEW dbo.vw_missing_days AS
WITH bounds AS (SELECT MIN(flight_date) AS d0, MAX(flight_date) AS d1 FROM dbo.arrivals),
digits AS (SELECT v FROM (VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8),(9)) AS t(v)),
n AS (SELECT a.v + 10 * b.v + 100 * c.v + 1000 * d.v AS i FROM digits a CROSS JOIN digits b CROSS JOIN digits c CROSS JOIN digits d)
SELECT DATEADD(day, n.i, b.d0) AS missing_date
FROM bounds b
JOIN n ON n.i <= DATEDIFF(day, b.d0, b.d1)
WHERE NOT EXISTS (SELECT 1 FROM dbo.arrivals a WHERE a.flight_date = DATEADD(day, n.i, b.d0));
GO
