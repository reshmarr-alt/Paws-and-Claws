-- ============================================================
--  PAWS & CLAWS - Veterinary Hospital Management System
--  Oracle Database Schema
--  Run this file as the PAWS user to create all tables.
--  Every table gets an auto-increment id using a SEQUENCE +
--  TRIGGER, which is the classic Oracle pattern.
-- ============================================================

-- ------------------------------------------------------------
-- 1. USERS  - hospital staff who can log in to the system
-- ------------------------------------------------------------
CREATE TABLE USERS (
    user_id       NUMBER(10)    PRIMARY KEY,
    username      VARCHAR2(30)  NOT NULL UNIQUE,
    password_hash VARCHAR2(255) NOT NULL,
    full_name     VARCHAR2(100) NOT NULL,
    role          VARCHAR2(30)  NOT NULL CHECK (role IN ('Receptionist', 'Veterinarian', 'Admin')),
    email         VARCHAR2(100) UNIQUE,
    phone         VARCHAR2(20),
    created_at    DATE          DEFAULT SYSDATE
);

CREATE SEQUENCE seq_users START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_users_id
BEFORE INSERT ON USERS
FOR EACH ROW
BEGIN
    SELECT seq_users.NEXTVAL INTO :NEW.user_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 2. OWNERS  - pet owners / guardians
-- ------------------------------------------------------------
CREATE TABLE OWNERS (
    owner_id          NUMBER(10)    PRIMARY KEY,
    name              VARCHAR2(100) NOT NULL,
    phone             VARCHAR2(20)  NOT NULL UNIQUE,
    email             VARCHAR2(100) UNIQUE,
    address           VARCHAR2(255),
    emergency_contact VARCHAR2(20),
    created_at        DATE          DEFAULT SYSDATE
);

CREATE SEQUENCE seq_owners START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_owners_id
BEFORE INSERT ON OWNERS
FOR EACH ROW
BEGIN
    SELECT seq_owners.NEXTVAL INTO :NEW.owner_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 3. PETS  - the animals treated at the hospital
-- ------------------------------------------------------------
CREATE TABLE PETS (
    pet_id             NUMBER(10)    PRIMARY KEY,
    name               VARCHAR2(50)  NOT NULL,
    species            VARCHAR2(30)  NOT NULL
                       CHECK (species IN ('Dog', 'Cat', 'Rabbit', 'Bird', 'Hamster', 'Turtle')),
    breed              VARCHAR2(50),
    gender             CHAR(1)       NOT NULL CHECK (gender IN ('M', 'F')),
    date_of_birth      DATE          NOT NULL,
    weight             NUMBER(6,2)   CHECK (weight > 0),
    color              VARCHAR2(30),
    owner_id           NUMBER(10)    NOT NULL
                       REFERENCES OWNERS(owner_id) ON DELETE CASCADE,
    vaccination_status VARCHAR2(30)  NOT NULL,
    created_at         DATE          DEFAULT SYSDATE
);

CREATE SEQUENCE seq_pets START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_pets_id
BEFORE INSERT ON PETS
FOR EACH ROW
BEGIN
    SELECT seq_pets.NEXTVAL INTO :NEW.pet_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 4. VETERINARIANS  - doctors working at the hospital
-- ------------------------------------------------------------
CREATE TABLE VETERINARIANS (
    vet_id         NUMBER(10)    PRIMARY KEY,
    name           VARCHAR2(100) NOT NULL,
    role           VARCHAR2(60),
    specialization VARCHAR2(50)  NOT NULL,
    phone          VARCHAR2(20)  NOT NULL UNIQUE,
    email          VARCHAR2(100) UNIQUE,
    availability   VARCHAR2(20)  NOT NULL
                   CHECK (availability IN ('Available', 'Busy', 'On Leave')),
    experience     NUMBER(3)     CHECK (experience >= 0),
    bio            VARCHAR2(600)
);

CREATE SEQUENCE seq_vets START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_vets_id
BEFORE INSERT ON VETERINARIANS
FOR EACH ROW
BEGIN
    SELECT seq_vets.NEXTVAL INTO :NEW.vet_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 5. APPOINTMENTS  - bookings between pets and vets
-- ------------------------------------------------------------
CREATE TABLE APPOINTMENTS (
    appointment_id   NUMBER(10)   PRIMARY KEY,
    pet_id           NUMBER(10)   NOT NULL
                     REFERENCES PETS(pet_id) ON DELETE CASCADE,
    owner_id         NUMBER(10)   NOT NULL REFERENCES OWNERS(owner_id),
    vet_id           NUMBER(10)   NOT NULL REFERENCES VETERINARIANS(vet_id),
    appointment_date DATE         NOT NULL,
    appointment_time VARCHAR2(5)  NOT NULL CHECK (appointment_time LIKE '__:__'),
    reason           VARCHAR2(200),
    status           VARCHAR2(20) NOT NULL
                     CHECK (status IN ('Scheduled', 'Completed', 'Cancelled', 'Waiting')),
    created_at       DATE         DEFAULT SYSDATE
);

CREATE SEQUENCE seq_appointments START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_appointments_id
BEFORE INSERT ON APPOINTMENTS
FOR EACH ROW
BEGIN
    SELECT seq_appointments.NEXTVAL INTO :NEW.appointment_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 6. MEDICAL_RECORDS  - each pet visit / check-up history
-- ------------------------------------------------------------
CREATE TABLE MEDICAL_RECORDS (
    record_id     NUMBER(10)    PRIMARY KEY,
    pet_id        NUMBER(10)    NOT NULL
                  REFERENCES PETS(pet_id) ON DELETE CASCADE,
    vet_id        NUMBER(10)    NOT NULL REFERENCES VETERINARIANS(vet_id),
    visit_date    DATE          NOT NULL,
    symptoms      VARCHAR2(500) NOT NULL,
    diagnosis     VARCHAR2(500) NOT NULL,
    treatment     VARCHAR2(500),
    notes         VARCHAR2(500),
    weight        NUMBER(6,2),
    temperature   NUMBER(5,2)   CHECK (temperature BETWEEN 30 AND 45),
    follow_up_date DATE
);

CREATE SEQUENCE seq_medical START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_medical_id
BEFORE INSERT ON MEDICAL_RECORDS
FOR EACH ROW
BEGIN
    SELECT seq_medical.NEXTVAL INTO :NEW.record_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 7. TREATMENTS  - procedures performed on pets
-- ------------------------------------------------------------
CREATE TABLE TREATMENTS (
    treatment_id   NUMBER(10)    PRIMARY KEY,
    pet_id         NUMBER(10)    NOT NULL
                   REFERENCES PETS(pet_id) ON DELETE CASCADE,
    vet_id         NUMBER(10)    NOT NULL REFERENCES VETERINARIANS(vet_id),
    appointment_id NUMBER(10)    REFERENCES APPOINTMENTS(appointment_id) ON DELETE SET NULL,
    diagnosis      VARCHAR2(500),
    description    VARCHAR2(500) NOT NULL,
    treatment_date DATE          NOT NULL,
    cost           NUMBER(10,2)  NOT NULL CHECK (cost >= 0),
    notes          VARCHAR2(500)
);

CREATE SEQUENCE seq_treatments START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_treatments_id
BEFORE INSERT ON TREATMENTS
FOR EACH ROW
BEGIN
    SELECT seq_treatments.NEXTVAL INTO :NEW.treatment_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 8. MEDICINES  - pharmacy inventory
-- ------------------------------------------------------------
CREATE TABLE MEDICINES (
    medicine_id NUMBER(10)    PRIMARY KEY,
    name        VARCHAR2(100) NOT NULL UNIQUE,
    category    VARCHAR2(50)  NOT NULL,
    quantity    NUMBER(10)    NOT NULL CHECK (quantity >= 0),
    unit        VARCHAR2(20)  NOT NULL,
    price       NUMBER(10,2)  NOT NULL CHECK (price >= 0),
    expiry_date DATE          NOT NULL,
    supplier    VARCHAR2(100)
);

CREATE SEQUENCE seq_medicines START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_medicines_id
BEFORE INSERT ON MEDICINES
FOR EACH ROW
BEGIN
    SELECT seq_medicines.NEXTVAL INTO :NEW.medicine_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 9. BILLS  - invoices created for pet visits
-- ------------------------------------------------------------
CREATE TABLE BILLS (
    bill_id            NUMBER(10)    PRIMARY KEY,
    pet_id             NUMBER(10)    NOT NULL
                       REFERENCES PETS(pet_id) ON DELETE CASCADE,
    owner_id           NUMBER(10)    NOT NULL REFERENCES OWNERS(owner_id),
    appointment_id     NUMBER(10)    REFERENCES APPOINTMENTS(appointment_id) ON DELETE SET NULL,
    consultation_fee   NUMBER(10,2)  DEFAULT 0 CHECK (consultation_fee >= 0),
    treatment_charges  NUMBER(10,2)  DEFAULT 0 CHECK (treatment_charges >= 0),
    medicine_charges   NUMBER(10,2)  DEFAULT 0 CHECK (medicine_charges >= 0),
    other_charges      NUMBER(10,2)  DEFAULT 0 CHECK (other_charges >= 0),
    total              NUMBER(10,2)  NOT NULL CHECK (total >= 0),
    payment_status     VARCHAR2(10)  NOT NULL CHECK (payment_status IN ('Paid', 'Pending')),
    payment_method     VARCHAR2(10)  CHECK (payment_method IN ('Cash', 'Card', 'UPI')),
    bill_date          DATE          DEFAULT SYSDATE NOT NULL
);

CREATE SEQUENCE seq_bills START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_bills_id
BEFORE INSERT ON BILLS
FOR EACH ROW
BEGIN
    SELECT seq_bills.NEXTVAL INTO :NEW.bill_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- 10. FACILITIES  - services offered by the hospital
-- ------------------------------------------------------------
CREATE TABLE FACILITIES (
    facility_id  NUMBER(10)    PRIMARY KEY,
    name         VARCHAR2(60)  NOT NULL UNIQUE,
    description  VARCHAR2(500) NOT NULL,
    availability VARCHAR2(20)  NOT NULL
                 CHECK (availability IN ('Available', 'By Appointment', '24x7')),
    icon         VARCHAR2(30)
);

CREATE SEQUENCE seq_facilities START WITH 1 INCREMENT BY 1;

CREATE OR REPLACE TRIGGER trg_facilities_id
BEFORE INSERT ON FACILITIES
FOR EACH ROW
BEGIN
    SELECT seq_facilities.NEXTVAL INTO :NEW.facility_id FROM dual;
END;
/

-- ------------------------------------------------------------
-- Useful indexes to speed up the most common searches
-- ------------------------------------------------------------
CREATE INDEX idx_pets_owner   ON PETS(owner_id);
CREATE INDEX idx_pets_species ON PETS(species);
CREATE INDEX idx_appt_date    ON APPOINTMENTS(appointment_date);
CREATE INDEX idx_appt_pet     ON APPOINTMENTS(pet_id);
CREATE INDEX idx_appt_vet     ON APPOINTMENTS(vet_id);
CREATE INDEX idx_records_pet  ON MEDICAL_RECORDS(pet_id);
CREATE INDEX idx_treat_pet    ON TREATMENTS(pet_id);
CREATE INDEX idx_bills_pet    ON BILLS(pet_id);
CREATE INDEX idx_bills_date   ON BILLS(bill_date);

-- Optional: prevent double-booking the same vet at the same time
CREATE UNIQUE INDEX uq_appt_vet_time ON APPOINTMENTS(vet_id, appointment_date, appointment_time);
