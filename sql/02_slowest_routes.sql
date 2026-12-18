-- Slowest pickup-zone × destination-zone × pickup-hour groups.
-- Run on the clean March test sample. The count floor avoids tiny groups.
SELECT pickup_zone, dropoff_zone, HOUR(pickup_at) AS pickup_hour,
       COUNT(*) AS trips, ROUND(AVG(duration_min), 2) AS mean_minutes
FROM clean_trips
GROUP BY pickup_zone, dropoff_zone, HOUR(pickup_at)
HAVING COUNT(*) >= 20
ORDER BY mean_minutes DESC, trips DESC, pickup_zone, dropoff_zone, pickup_hour
LIMIT 20;
