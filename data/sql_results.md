# SQL results

_Auto-generated 2026-12-05 23:16 UTC by scripts/run_sql.py_


## Q1. Is flying getting safer? Average per year by 5-year period

```sql
-- Fear vs. Facts: SQL analysis (DuckDB). Run: python scripts/run_sql.py
-- Tables: yearly(year, all_accidents, fatal_accidents, airline_accidents, airline_deaths, us_departures, ...)
--         crashes(ntsb_no, date, time, place, operator, aircraft, deaths, cause)   -- US airline (Part 121) accidents

-- Q1. Is flying getting safer? Average per year by 5-year period
SELECT (year - 1996) // 5 * 5 + 1996                        AS period_start,
       ROUND(AVG(all_accidents))                            AS accidents_per_year,
       ROUND(AVG(fatal_accidents))                          AS fatal_per_year,
       SUM(airline_deaths)                                  AS airline_deaths,
       ROUND(SUM(airline_accidents) * 1e6 / SUM(us_departures), 2) AS airline_accidents_per_m_flights
FROM yearly WHERE year <= 2025
GROUP BY 1 ORDER BY 1
```

|   period_start |   accidents_per_year |   fatal_per_year |   airline_deaths |   airline_accidents_per_m_flights |
|---------------:|---------------------:|-----------------:|-----------------:|----------------------------------:|
|           1996 |                 1983 |              362 |              457 |                              4.98 |
|           2001 |                 1804 |              348 |              589 |                              4.4  |
|           2006 |                 1605 |              286 |              101 |                              2.67 |
|           2011 |                 1387 |              251 |                2 |                              2.57 |
|           2016 |                 1279 |              216 |                5 |                              2.91 |
|           2021 |                 1199 |              193 |               82 |                              3    |


## Q2. Deadliest US airline crashes since 1996

```sql
-- Q2. Deadliest US airline crashes since 1996
SELECT date, operator, aircraft, place, deaths
FROM crashes WHERE deaths > 0
ORDER BY deaths DESC LIMIT 10
```

| date       | operator                                  | aircraft                                   | place               |   deaths |
|:-----------|:------------------------------------------|:-------------------------------------------|:--------------------|---------:|
| 2001-11-12 |                                           | Airbus Industrie A300B4-605R               |                     |      265 |
| 1996-07-17 |                                           | Boeing 747-131                             |                     |      230 |
| 1996-05-11 |                                           | Douglas DC-9-32                            |                     |      110 |
| 2001-09-11 |                                           | Boeing 767-200ER                           |                     |       92 |
| 2000-01-31 |                                           | Douglas MD-83                              |                     |       88 |
| 2025-01-30 | PSA Airlines / Army Department of Defense | BOMBARDIER INC CL-600-2C10 / SIKORSKY UH60 | Washington, DC      |       67 |
| 2001-09-11 |                                           | Boeing 767-200ER                           |                     |       65 |
| 2001-09-11 |                                           | Boeing 757-200                             |                     |       64 |
| 2009-02-13 | COLGAN AIR INC                            | BOMBARDIER INC DHC-8-402                   | Clarence Center, NY |       50 |
| 2006-08-27 |                                           | Bombardier, Inc. CRJ-100                   |                     |       49 |


## Q3. Was 2025 unusual? Compare with the previous 10-year average

```sql
-- Q3. Was 2025 unusual? Compare with the previous 10-year average
SELECT year, airline_accidents, airline_deaths,
       ROUND(AVG(airline_deaths) OVER (ORDER BY year ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING), 1) AS prev_10yr_avg_deaths
FROM yearly WHERE year BETWEEN 2015 AND 2025 ORDER BY year
```

|   year |   airline_accidents |   airline_deaths |   prev_10yr_avg_deaths |
|-------:|--------------------:|-----------------:|-----------------------:|
|   2015 |                  26 |                0 |                  nan   |
|   2016 |                  26 |                0 |                    0   |
|   2017 |                  29 |                0 |                    0   |
|   2018 |                  26 |                1 |                    0   |
|   2019 |                  39 |                4 |                    0.3 |
|   2020 |                  12 |                0 |                    1   |
|   2021 |                  23 |                0 |                    0.8 |
|   2022 |                  19 |                1 |                    0.7 |
|   2023 |                  29 |                0 |                    0.8 |
|   2024 |                  28 |                0 |                    0.7 |
|   2025 |                  35 |               81 |                    0.6 |


## Q4. Which airlines appear most often in NTSB accident records (2008+)?

```sql
-- Q4. Which airlines appear most often in NTSB accident records (2008+)?
SELECT operator, COUNT(*) AS accidents, SUM(deaths) AS deaths
FROM crashes WHERE date >= '2008-01-01' AND operator <> ''
GROUP BY operator ORDER BY accidents DESC LIMIT 10
```

| operator              |   accidents |   deaths |
|:----------------------|------------:|---------:|
| SOUTHWEST AIRLINES CO |          47 |        1 |
| DELTA AIR LINES INC   |          27 |        0 |
| UNITED AIRLINES INC   |          25 |        0 |
| AMERICAN AIRLINES INC |          22 |        0 |
| United Airlines       |          22 |        0 |
| American Airlines     |          22 |        0 |
| Delta Air Lines       |          21 |        0 |
| Southwest Airlines    |          18 |        0 |
| UNITED AIR LINES INC  |          12 |        0 |
| JETBLUE AIRWAYS CORP  |           9 |        0 |
