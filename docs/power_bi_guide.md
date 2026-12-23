# Building the Power BI dashboard

Load `data/powerbi/arrivals.csv` (Get data, then Text/CSV). One row is one hour at IAH.

## Measures

A plain average of `avg_wait` would be wrong, because it counts a 6-passenger hour as much as a 3,000-passenger hour. Weight by passengers:

```dax
Passengers = SUM ( arrivals[passengers] )
Average wait (min) = DIVIDE ( SUMX ( arrivals, arrivals[avg_wait] * arrivals[passengers] ), [Passengers] )
Wait, US citizens = DIVIDE ( SUMX ( arrivals, arrivals[us_avg_wait] * arrivals[us_passengers] ), SUM ( arrivals[us_passengers] ) )
Wait, other visitors = DIVIDE ( SUMX ( arrivals, arrivals[non_us_avg_wait] * arrivals[non_us_passengers] ), SUM ( arrivals[non_us_passengers] ) )
Waited over 60 min % = DIVIDE ( SUM ( arrivals[waited_over_60] ), [Passengers] )
Passengers per booth = DIVIDE ( [Passengers], SUM ( arrivals[booths] ) )
```

Check them against these totals before building: 10,799,528 passengers, 19.8 minutes average wait, 15.4 for US citizens, 26.5 for other visitors.

## Suggested page

1. Cards: average wait, share over 60 minutes, passengers.
2. Matrix: weekday (sorted by `weekday_no`) by `arrival_hour`, coloured by average wait. This is the staffing view.
3. Columns and line: passengers per hour with average wait on top.
4. Slicers: month and weekday.
