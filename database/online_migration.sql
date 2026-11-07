USE bike_rental;
-- Online schema change demonstration. Execute once, after backing up data.
ALTER TABLE bicycles ADD COLUMN maintenance_note VARCHAR(255) NULL;
-- Validation
SHOW COLUMNS FROM bicycles;
SELECT COUNT(*) AS total_rows, COUNT(DISTINCT bike_no) AS unique_bike_numbers FROM bicycles;
SELECT COUNT(*) AS orphan_rentals FROM rental_records AS r
LEFT JOIN bicycles AS b ON b.id=r.bicycle_id WHERE b.id IS NULL;
-- Rollback the schema change if required:
-- ALTER TABLE bicycles DROP COLUMN maintenance_note;
