-- MySQL 8.0+. Create a scratch database first and select it with USE.
CREATE TABLE IF NOT EXISTS clean_trips (
    trip_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    pickup_at DATETIME NOT NULL,
    pickup_zone SMALLINT NOT NULL,
    dropoff_zone SMALLINT NOT NULL,
    duration_min DOUBLE NOT NULL,
    CHECK (duration_min BETWEEN 1 AND 180),
    CHECK (pickup_zone BETWEEN 1 AND 263),
    CHECK (dropoff_zone BETWEEN 1 AND 263),
    INDEX ix_route_time (pickup_zone, dropoff_zone, pickup_at)
);
-- Import data/mysql_clean_trips.csv from train.py through MySQL Workbench's
-- Table Data Import Wizard; map columns by name and leave trip_id unmapped.
-- Import once in a fresh table; re-importing the same CSV duplicates rows.
