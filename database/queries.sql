-- ============================================================
--  PAWS & CLAWS - Useful SQL Queries
--  Run these in Oracle to demonstrate DBMS concepts:
--  JOIN, WHERE, ORDER BY, GROUP BY, HAVING, aggregate functions
-- ============================================================

-- ------------------------------------------------------------
-- 1. All pets with their owner's name (JOIN)
-- ------------------------------------------------------------
SELECT p.pet_id, p.name AS pet_name, p.species, p.breed,
       o.name AS owner_name, o.phone AS owner_phone
FROM PETS p
JOIN OWNERS o ON p.owner_id = o.owner_id
ORDER BY o.name;

-- ------------------------------------------------------------
-- 2. Pets whose vaccination is due (WHERE)
-- ------------------------------------------------------------
SELECT name, species, breed, vaccination_status
FROM PETS
WHERE vaccination_status = 'Due'
ORDER BY species;

-- ------------------------------------------------------------
-- 3. Today's appointments (JOIN + WHERE + ORDER BY)
-- ------------------------------------------------------------
SELECT a.appointment_id, p.name AS pet, o.name AS owner,
       v.name AS vet, a.appointment_time, a.reason, a.status
FROM APPOINTMENTS a
JOIN PETS p          ON a.pet_id = p.pet_id
JOIN OWNERS o        ON a.owner_id = o.owner_id
JOIN VETERINARIANS v ON a.vet_id = v.vet_id
WHERE a.appointment_date = TRUNC(SYSDATE)
ORDER BY a.appointment_time;

-- ------------------------------------------------------------
-- 4. Number of pets per species (GROUP BY + COUNT)
-- ------------------------------------------------------------
SELECT species, COUNT(*) AS number_of_pets
FROM PETS
GROUP BY species
ORDER BY number_of_pets DESC;

-- ------------------------------------------------------------
-- 5. Appointments per veterinarian (GROUP BY + COUNT)
-- ------------------------------------------------------------
SELECT v.name AS vet, COUNT(a.appointment_id) AS total_appointments
FROM VETERINARIANS v
LEFT JOIN APPOINTMENTS a ON v.vet_id = a.vet_id
GROUP BY v.name
ORDER BY total_appointments DESC;

-- ------------------------------------------------------------
-- 6. Appointments per month (GROUP BY month, TRUNC)
-- ------------------------------------------------------------
SELECT TO_CHAR(appointment_date, 'YYYY-MM') AS month,
       COUNT(*) AS appointments
FROM APPOINTMENTS
GROUP BY TO_CHAR(appointment_date, 'YYYY-MM')
ORDER BY month;

-- ------------------------------------------------------------
-- 7. Medicines that are low in stock (WHERE + ORDER BY)
-- ------------------------------------------------------------
SELECT name, category, quantity, unit
FROM MEDICINES
WHERE quantity < 20
ORDER BY quantity;

-- ------------------------------------------------------------
-- 8. Medicines expiring within 60 days (WHERE + BETWEEN)
-- ------------------------------------------------------------
SELECT name, TO_CHAR(expiry_date, 'DD-MON-YYYY') AS expires_on
FROM MEDICINES
WHERE expiry_date BETWEEN TRUNC(SYSDATE) AND TRUNC(SYSDATE) + 60
ORDER BY expiry_date;

-- ------------------------------------------------------------
-- 9. Pending bills (JOIN + WHERE)
-- ------------------------------------------------------------
SELECT b.bill_id, p.name AS pet, o.name AS owner, b.total, b.payment_method
FROM BILLS b
JOIN PETS p   ON b.pet_id = p.pet_id
JOIN OWNERS o ON b.owner_id = o.owner_id
WHERE b.payment_status = 'Pending'
ORDER BY b.bill_date DESC;

-- ------------------------------------------------------------
-- 10. Total revenue per payment method (aggregate + GROUP BY)
-- ------------------------------------------------------------
SELECT payment_method, SUM(total) AS total_collected
FROM BILLS
WHERE payment_status = 'Paid'
GROUP BY payment_method
ORDER BY total_collected DESC;

-- ------------------------------------------------------------
-- 11. Revenue per month (GROUP BY + HAVING to show busy months)
-- ------------------------------------------------------------
SELECT TO_CHAR(bill_date, 'YYYY-MM') AS month,
       COUNT(*) AS bills, SUM(total) AS revenue
FROM BILLS
WHERE payment_status = 'Paid'
GROUP BY TO_CHAR(bill_date, 'YYYY-MM')
HAVING SUM(total) > 0
ORDER BY month;

-- ------------------------------------------------------------
-- 12. Pet owners with more than one pet (HAVING)
-- ------------------------------------------------------------
SELECT o.owner_id, o.name, COUNT(p.pet_id) AS number_of_pets
FROM OWNERS o
JOIN PETS p ON o.owner_id = p.owner_id
GROUP BY o.owner_id, o.name
HAVING COUNT(p.pet_id) > 1;

-- ------------------------------------------------------------
-- 13. Most expensive treatments (ORDER BY + TOP)
-- ------------------------------------------------------------
SELECT t.treatment_id, p.name AS pet, v.name AS vet,
       t.description, t.cost
FROM TREATMENTS t
JOIN PETS p          ON t.pet_id = p.pet_id
JOIN VETERINARIANS v ON t.vet_id = v.vet_id
ORDER BY t.cost DESC
FETCH FIRST 5 ROWS ONLY;

-- ------------------------------------------------------------
-- 14. Update: mark all past "Scheduled" appointments as Completed
-- ------------------------------------------------------------
-- UPDATE APPOINTMENTS
-- SET status = 'Completed'
-- WHERE appointment_date < TRUNC(SYSDATE) AND status = 'Scheduled';

-- ------------------------------------------------------------
-- 15. Update: reduce medicine stock after a sale
-- ------------------------------------------------------------
-- UPDATE MEDICINES
-- SET quantity = quantity - 1
-- WHERE name = 'Amoxicillin Tablets';

-- ------------------------------------------------------------
-- 16. Delete: remove an owner and all their pets (cascade)
-- ------------------------------------------------------------
-- DELETE FROM OWNERS WHERE owner_id = <owner_id>;

-- ------------------------------------------------------------
-- 17. Average treatment cost per veterinarian (aggregate)
-- ------------------------------------------------------------
SELECT v.name AS vet, AVG(t.cost) AS average_cost, MIN(t.cost) AS min_cost, MAX(t.cost) AS max_cost
FROM TREATMENTS t
JOIN VETERINARIANS v ON t.vet_id = v.vet_id
GROUP BY v.name;

-- ------------------------------------------------------------
-- 18. Vaccination status summary (GROUP BY)
-- ------------------------------------------------------------
SELECT vaccination_status, COUNT(*) AS number_of_pets
FROM PETS
GROUP BY vaccination_status;

-- ------------------------------------------------------------
-- 19. Full pet medical history (multi-JOIN)
-- ------------------------------------------------------------
SELECT p.name AS pet, v.name AS vet, m.visit_date, m.diagnosis, m.treatment
FROM MEDICAL_RECORDS m
JOIN PETS p          ON m.pet_id = p.pet_id
JOIN VETERINARIANS v ON m.vet_id = v.vet_id
ORDER BY m.visit_date DESC;

-- ------------------------------------------------------------
-- 20. All constraints in the schema (data dictionary)
-- ------------------------------------------------------------
SELECT table_name, constraint_name, constraint_type, status
FROM user_constraints
ORDER BY table_name;
