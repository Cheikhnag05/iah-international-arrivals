-- stg.wait_times is loaded as text by load.py. This step types it, keeps rows that
-- fail a rule in a reject table, and adds the calendar columns used for reporting.
DROP TABLE IF EXISTS dbo.arrivals_rejects;
DROP TABLE IF EXISTS dbo.arrivals;
GO
WITH typed AS (
    SELECT
        TRY_CONVERT(date, FlightDate)                        AS flight_date,
        TRY_CONVERT(tinyint, LEFT(HourRange, 2))             AS arrival_hour,
        TerminalName                                         AS terminal,
        TRY_CONVERT(int, FlightCount)                        AS flights,
        TRY_CONVERT(int, BoothsUsed)                         AS booths,
        TRY_CONVERT(int, TotalPassengerCount)                AS passengers_total,
        TRY_CONVERT(int, ExcludedPassengerCount)             AS passengers_excluded,
        TRY_CONVERT(int, UsaPassengerCount)                  AS us_passengers,
        TRY_CONVERT(int, NonUsaPassengerCount)               AS non_us_passengers,
        TRY_CONVERT(int, AverageWait)                        AS avg_wait,
        TRY_CONVERT(int, MaxWait)                            AS max_wait,
        TRY_CONVERT(int, UsaPassengerAverageWait)            AS us_avg_wait,
        TRY_CONVERT(int, NonUsaPassengerAverageWait)         AS non_us_avg_wait,
        TRY_CONVERT(int, Average_0_15_PassengerCount)        AS w_0_15,
        TRY_CONVERT(int, Average_16_30_PassengerCount)       AS w_16_30,
        TRY_CONVERT(int, Average_31_45_PassengerCount)       AS w_31_45,
        TRY_CONVERT(int, Average_46_60_PassengerCount)       AS w_46_60,
        TRY_CONVERT(int, Average_61_90_PassengerCount)       AS w_61_90,
        TRY_CONVERT(int, Average_91_120_PassengerCount)      AS w_91_120,
        TRY_CONVERT(int, Average_121_PassengerCount)         AS w_121_plus,
        ROW_NUMBER() OVER (PARTITION BY FlightDate, HourRange, TerminalName
                           ORDER BY LastUpdated DESC)        AS copy_no
    FROM stg.wait_times
)
SELECT *,
       CASE
           WHEN flight_date IS NULL OR arrival_hour IS NULL OR arrival_hour > 23 THEN 'bad_key'
           WHEN copy_no > 1                                                      THEN 'duplicate_hour'
           WHEN booths IS NULL OR booths <= 0                                    THEN 'no_booths_recorded'
           WHEN max_wait < avg_wait                                              THEN 'max_below_average'
           WHEN us_passengers + non_us_passengers <> passengers_total            THEN 'citizenship_total_mismatch'
           WHEN w_0_15 + w_16_30 + w_31_45 + w_46_60 + w_61_90 + w_91_120 + w_121_plus
                + passengers_excluded <> passengers_total                        THEN 'wait_bands_mismatch'
       END AS reject_reason
INTO #checked
FROM typed;

SELECT * INTO dbo.arrivals_rejects FROM #checked WHERE reject_reason IS NOT NULL;

SELECT flight_date, arrival_hour, terminal, flights, booths,
       passengers_total - passengers_excluded                        AS passengers,
       us_passengers, non_us_passengers, avg_wait, max_wait, us_avg_wait, non_us_avg_wait,
       w_61_90 + w_91_120 + w_121_plus                               AS waited_over_60,
       DATENAME(weekday, flight_date)                                AS weekday_name,
       (DATEDIFF(day, '19000101', flight_date) % 7) + 1              AS weekday_no,  -- 1 = Monday, whatever the server settings
       DATEFROMPARTS(YEAR(flight_date), MONTH(flight_date), 1)       AS month_start
INTO dbo.arrivals
FROM #checked
WHERE reject_reason IS NULL;

DROP TABLE #checked;
GO
ALTER TABLE dbo.arrivals ALTER COLUMN flight_date  date    NOT NULL;
ALTER TABLE dbo.arrivals ALTER COLUMN arrival_hour tinyint NOT NULL;
ALTER TABLE dbo.arrivals ALTER COLUMN terminal     nvarchar(20) NOT NULL;
GO
ALTER TABLE dbo.arrivals ADD CONSTRAINT pk_arrivals PRIMARY KEY (flight_date, arrival_hour, terminal);
GO
