/*
# -------------------------
# Пример 1. Основные KPI транспортной системы
# -------------------------
 */
SELECT
    COUNT(*) AS total_trips,
    SUM(distance_km) AS total_distance_km,
    SUM(fuel_consumed) AS total_fuel_liters
FROM fact_trips;
/*# -------------------------
# Пример 2. Средний удельный расход топлива (л/км)
# -------------------------
 */
SELECT
    SUM(fuel_consumed) / SUM(distance_km) AS avg_fuel_per_km
FROM fact_trips
WHERE distance_km > 0;
/*# -------------------------
# Пример 3. Топ-5 водителей по пробегу
# -------------------------
 */
SELECT
    d.driver_id,
    d.name,
    SUM(f.distance_km) AS total_distance
FROM fact_trips f
JOIN dim_driver d ON f.driver_id = d.driver_id
GROUP BY d.driver_id, d.name
ORDER BY total_distance DESC
LIMIT 5;
/*# -------------------------
# Пример 4. Анализ задержек по маршрутам
# -------------------------
 */
SELECT
    r.route_id,
    r.route_name,
    AVG(f.delay_minutes) AS avg_delay_minutes
FROM fact_trips f
JOIN dim_route r ON f.route_id = r.route_id
GROUP BY r.route_id, r.route_name
ORDER BY avg_delay_minutes DESC;
/*# -------------------------
# Пример 5. Коэффициент успешных рейсов
# -------------------------
 */
SELECT
    ROUND(
        SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END)::numeric
        / COUNT(*) * 100,
        2
    ) AS completed_percentage
FROM fact_trips;
/*# -------------------------
# Пример 6. Финансовая эффективность перевозок
# -------------------------
 */
SELECT
    SUM(income - cost) AS total_profit,
    AVG(income - cost) AS avg_profit_per_trip
FROM fact_trips;
