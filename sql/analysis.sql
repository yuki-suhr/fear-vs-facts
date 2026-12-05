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
GROUP BY 1 ORDER BY 1;

-- Q2. Deadliest US airline crashes since 1996
SELECT date, operator, aircraft, place, deaths
FROM crashes WHERE deaths > 0
ORDER BY deaths DESC LIMIT 10;

-- Q3. Was 2025 unusual? Compare with the previous 10-year average
SELECT year, airline_accidents, airline_deaths,
       ROUND(AVG(airline_deaths) OVER (ORDER BY year ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING), 1) AS prev_10yr_avg_deaths
FROM yearly WHERE year BETWEEN 2015 AND 2025 ORDER BY year;

-- Q4. Which airlines appear most often in NTSB accident records (2008+)?
SELECT operator, COUNT(*) AS accidents, SUM(deaths) AS deaths
FROM crashes WHERE date >= '2008-01-01' AND operator <> ''
GROUP BY operator ORDER BY accidents DESC LIMIT 10;
