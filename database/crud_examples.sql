USE bike_rental;
-- Demo data is initialized automatically when the backend starts.
-- Insert one vehicle
INSERT INTO bicycles(bike_no,model,location,status)
VALUES ('BIKE-CRUD-001','实验车型','实验站','available');
-- Query
SELECT id,bike_no,location,status FROM bicycles WHERE bike_no='BIKE-CRUD-001';
-- Update
UPDATE bicycles SET location='新实验站' WHERE bike_no='BIKE-CRUD-001';
-- Delete: only delete a vehicle that has never been rented
DELETE FROM bicycles WHERE bike_no='BIKE-CRUD-001';
-- Multi-table join: user/cards/rentals/bicycles
SELECT u.full_name,c.card_no,b.bike_no,r.rented_at,r.amount
FROM rental_records AS r
JOIN rfid_cards AS c ON c.id = r.card_id
JOIN users AS u ON u.id = c.user_id
JOIN bicycles AS b ON b.id = r.bicycle_id
WHERE r.status='finished' AND r.rented_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
ORDER BY r.rented_at DESC LIMIT 100;
