-- MySQL 8.0: exact route medians, averaging the two middle rows if needed.
-- Analysis query only. Do NOT use March medians to score March predictions.
WITH ranked AS (
  SELECT pickup_zone, dropoff_zone, duration_min,
         ROW_NUMBER() OVER (
           PARTITION BY pickup_zone, dropoff_zone ORDER BY duration_min, trip_id
         ) AS rn,
         COUNT(*) OVER (PARTITION BY pickup_zone, dropoff_zone) AS n
  FROM clean_trips
)
SELECT pickup_zone, dropoff_zone, MAX(n) AS trips,
       ROUND(AVG(duration_min), 2) AS median_minutes
FROM ranked
WHERE rn IN (FLOOR((n+1)/2), FLOOR((n+2)/2))
GROUP BY pickup_zone, dropoff_zone
HAVING MAX(n) >= 15
ORDER BY median_minutes DESC, trips DESC, pickup_zone, dropoff_zone;
