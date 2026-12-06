# SQL results

_Auto-generated 2026-12-06 22:20 UTC by scripts/run_sql.py_


## Q1. Is flying getting safer? Average per year by 5-year period

```sql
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
|           1996 |                 2002 |              369 |              458 |                              5.28 |
|           2001 |                 1807 |              350 |              589 |                              4.49 |
|           2006 |                 1606 |              287 |              101 |                              2.67 |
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

| date       | operator                                                                     | aircraft                                   | place               |   deaths |
|:-----------|:-----------------------------------------------------------------------------|:-------------------------------------------|:--------------------|---------:|
| 2001-11-12 | American Airlines (flight 587)                                               | Airbus Industrie A300B4-605R               | Belle Harbor, NY    |      265 |
| 1996-07-18 | Trans World Airlines (TWA flight 800)                                        | Boeing 747-131                             | EAST MORICHES, NY   |      230 |
| 1996-05-11 | ValuJet (flight 592)                                                         | Douglas DC-9-32                            | MIAMI, FL           |      110 |
| 2001-09-11 | American Airlines                                                            | Boeing 767-200ER                           | New York City, NY   |       92 |
| 2000-02-01 | Alaska Airlines                                                              | Douglas MD-83                              | Port Hueneme, CA    |       88 |
| 2025-01-30 | PSA Airlines (as American Airlines flight 5342) / Army Department of Defense | BOMBARDIER INC CL-600-2C10 / SIKORSKY UH60 | Washington, DC      |       67 |
| 2001-09-11 | United Airlines                                                              | Boeing 767-200ER                           | New York City, NY   |       65 |
| 2001-09-11 | American Airlines                                                            | Boeing 757-200                             | Arlington, VA       |       64 |
| 2009-02-13 | Colgan Air (as Continental Connection)                                       | BOMBARDIER INC DHC-8-402                   | Clarence Center, NY |       50 |
| 2006-08-27 | Comair                                                                       | Bombardier, Inc. CRJ-100                   | Lexington, KY       |       49 |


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

| operator                |   accidents |   deaths |
|:------------------------|------------:|---------:|
| Southwest Airlines      |          68 |        1 |
| Delta Air Lines         |          65 |        0 |
| United Airlines         |          63 |        0 |
| American Airlines       |          49 |        0 |
| JetBlue Airways         |          11 |        0 |
| Spirit Airlines         |          10 |        0 |
| Frontier Airlines       |           8 |        0 |
| US Airways              |           8 |        0 |
| American Eagle Airlines |           7 |        0 |
| UPS                     |           6 |       16 |
