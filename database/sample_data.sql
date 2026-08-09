-- ============================================================
--  PAWS & CLAWS - Veterinary Hospital Management System
--  Reference data
--
--  NOTE: The database intentionally starts EMPTY of patients.
--  There are NO owners, NO pets, NO appointments, NO medical
--  records, NO treatments, NO medicines and NO bills. Those are
--  added by hospital staff through the application.
--
--  Only the fixed reference data lives here:
--    1. The initial staff account (configured via environment)
--    2. Exactly four veterinarians (fictional team)
--    3. The ten hospital facilities
--
--  Run this AFTER schema.sql as the PAWS user.
-- ============================================================

-- ------------------------------------------------------------
-- 1. USERS - initial staff account
--    Username / password come from the environment variables
--    STAFF_USERNAME and STAFF_PASSWORD (see .env.example).
--    The password below is a placeholder hash; the setup script
--    replaces it with a real hash of the configured password.
-- ------------------------------------------------------------
INSERT INTO USERS (username, password_hash, full_name, role, email, phone)
VALUES (:staff_username,
        :staff_hash,
        :staff_full_name, :staff_role, :staff_email, :staff_phone);

-- ------------------------------------------------------------
-- 2. VETERINARIANS - exactly four, two chiefs + two juniors
-- ------------------------------------------------------------
INSERT INTO VETERINARIANS (name, role, specialization, phone, email, availability, experience, bio)
VALUES ('Dr. Rikashini', 'Chief Veterinarian', 'Internal Medicine', '9822000101',
        'rikashini@pawsandclaws.in', 'Available', 14,
        'Runs the hospital with a calm hand and a very long memory for every patient she has ever treated. If a dog''s tail-wag rate has changed, she notices.');

INSERT INTO VETERINARIANS (name, role, specialization, phone, email, availability, experience, bio)
VALUES ('Dr. Reshma', 'Chief Veterinarian', 'Surgery & Emergency Care', '9822000102',
        'reshma@pawsandclaws.in', 'Available', 12,
        'The steady hands in the operating theatre. Dr. Reshma has stitched everything from torn paws to brave little hamster knees, and still keeps every cage perfectly tidy.');

INSERT INTO VETERINARIANS (name, role, specialization, phone, email, availability, experience, bio)
VALUES ('Dr. Paw McFluff', 'Senior Veterinarian', 'Dermatology', '9822000103',
        'pawmcfluff@pawsandclaws.in', 'Available', 9,
        'Fluff inspector general. Specialises in itchy skin, mysterious rashes and the occasional glamorous grooming emergency. Believes every pet deserves a photo-worthy coat.');

INSERT INTO VETERINARIANS (name, role, specialization, phone, email, availability, experience, bio)
VALUES ('Dr. Barkster', 'Senior Veterinarian', 'Orthopedics', '9822000104',
        'barkster@pawsandclaws.in', 'Available', 10,
        'Chief of wobbly legs and dramatic limps. Dr. Barkster mends sprains, fixes fractures and has never once met a fetch injury he could not explain with great enthusiasm.');

-- ------------------------------------------------------------
-- 3. FACILITIES - the ten services the hospital offers
-- ------------------------------------------------------------
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('General Consultation', 'Complete physical examination and treatment for all pets.', 'Available', 'stethoscope');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Emergency Care', 'Urgent care for accidents and sudden illness.', '24x7', 'cross');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Vaccination', 'Core and lifestyle vaccinations for dogs, cats and other pets.', 'Available', 'syringe');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Laboratory', 'Blood tests, urine analysis and diagnostic laboratory services.', 'Available', 'microscope');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Surgery', 'Modern surgical facilities for soft tissue and orthopedic procedures.', 'By Appointment', 'scalpel');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Dental Care', 'Dental cleaning, scaling and oral health treatment.', 'By Appointment', 'tooth');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Pharmacy', 'In-house pharmacy with a wide range of veterinary medicines.', 'Available', 'pills');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Imaging', 'Digital X-ray and ultrasound imaging for accurate diagnosis.', 'By Appointment', 'scan');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Hospitalization', 'Comfortable in-patient wards with attentive nursing care.', 'Available', 'bed');
INSERT INTO FACILITIES (name, description, availability, icon)
VALUES ('Grooming', 'Bathing, fur care, nail trimming and gentle grooming.', 'By Appointment', 'grooming');
