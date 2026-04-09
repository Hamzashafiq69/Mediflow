-- =============================================================================
-- MediFlow Hospital Management System
-- Database Schema — PostgreSQL 14+
-- Fully normalized (3NF) schema for a multi-department hospital
-- =============================================================================

-- Drop tables in reverse dependency order for clean re-runs
DROP TABLE IF EXISTS inventory       CASCADE;
DROP TABLE IF EXISTS lab_tests       CASCADE;
DROP TABLE IF EXISTS billing         CASCADE;
DROP TABLE IF EXISTS prescriptions   CASCADE;
DROP TABLE IF EXISTS medications     CASCADE;
DROP TABLE IF EXISTS medical_records CASCADE;
DROP TABLE IF EXISTS appointments    CASCADE;
DROP TABLE IF EXISTS patients        CASCADE;
DROP TABLE IF EXISTS doctors         CASCADE;
DROP TABLE IF EXISTS departments     CASCADE;

-- =============================================================================
-- TABLE: departments
-- Represents hospital departments (e.g. Cardiology, Neurology).
-- head_doctor_id is nullable and updated after doctors are inserted.
-- =============================================================================
CREATE TABLE departments (
    department_id   SERIAL          PRIMARY KEY,
    name            VARCHAR(100)    NOT NULL UNIQUE,
    floor_number    INT,
    head_doctor_id  INT,                          -- FK added after doctors exist
    created_at      TIMESTAMP       DEFAULT NOW()
);

COMMENT ON TABLE departments IS 'Hospital departments with their floor location and designated head doctor.';

-- =============================================================================
-- TABLE: doctors
-- Stores all physician profiles linked to a department.
-- =============================================================================
CREATE TABLE doctors (
    doctor_id       SERIAL          PRIMARY KEY,
    first_name      VARCHAR(60)     NOT NULL,
    last_name       VARCHAR(60)     NOT NULL,
    specialization  VARCHAR(100),
    department_id   INT             REFERENCES departments(department_id) ON DELETE SET NULL,
    email           VARCHAR(150)    UNIQUE,
    phone           VARCHAR(20),
    hire_date       DATE,
    salary          NUMERIC(10, 2)  CHECK (salary > 0),
    is_active       BOOLEAN         DEFAULT TRUE
);

COMMENT ON TABLE doctors IS 'Physician profiles, specializations, and employment details per department.';

-- Add deferred FK from departments → doctors for head_doctor_id
ALTER TABLE departments
    ADD CONSTRAINT fk_dept_head_doctor
    FOREIGN KEY (head_doctor_id) REFERENCES doctors(doctor_id) ON DELETE SET NULL;

-- =============================================================================
-- TABLE: patients
-- Stores patient demographic and contact information.
-- =============================================================================
CREATE TABLE patients (
    patient_id      SERIAL          PRIMARY KEY,
    first_name      VARCHAR(60)     NOT NULL,
    last_name       VARCHAR(60)     NOT NULL,
    date_of_birth   DATE,
    gender          VARCHAR(10)     CHECK (gender IN ('male', 'female', 'other')),
    email           VARCHAR(150)    UNIQUE,
    phone           VARCHAR(20),
    address         TEXT,
    blood_type      VARCHAR(5)      CHECK (blood_type IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    registered_at   TIMESTAMP       DEFAULT NOW(),
    is_active       BOOLEAN         DEFAULT TRUE
);

COMMENT ON TABLE patients IS 'Patient registry with demographics, contact info, and medical identifiers.';

-- =============================================================================
-- TABLE: appointments
-- Tracks every scheduled patient-doctor interaction.
-- =============================================================================
CREATE TABLE appointments (
    appointment_id  SERIAL          PRIMARY KEY,
    patient_id      INT             NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id       INT             NOT NULL REFERENCES doctors(doctor_id)  ON DELETE RESTRICT,
    department_id   INT             NOT NULL REFERENCES departments(department_id) ON DELETE RESTRICT,
    scheduled_at    TIMESTAMP       NOT NULL,
    status          VARCHAR(20)     NOT NULL DEFAULT 'scheduled'
                                    CHECK (status IN ('scheduled','completed','cancelled','no_show')),
    reason          TEXT,
    notes           TEXT,
    created_at      TIMESTAMP       DEFAULT NOW()
);

COMMENT ON TABLE appointments IS 'Appointment lifecycle tracking — links patients, doctors, and departments with scheduling status.';

-- =============================================================================
-- TABLE: medical_records
-- Clinical encounter notes tied to a completed appointment.
-- One record per appointment (UNIQUE constraint on appointment_id).
-- =============================================================================
CREATE TABLE medical_records (
    record_id       SERIAL          PRIMARY KEY,
    patient_id      INT             NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id       INT             NOT NULL REFERENCES doctors(doctor_id)   ON DELETE RESTRICT,
    appointment_id  INT             NOT NULL UNIQUE
                                    REFERENCES appointments(appointment_id)  ON DELETE CASCADE,
    diagnosis       TEXT            NOT NULL,
    treatment_plan  TEXT,
    follow_up_date  DATE,
    created_at      TIMESTAMP       DEFAULT NOW()
);

COMMENT ON TABLE medical_records IS 'Clinical records per completed appointment: diagnosis, treatment plan, and follow-up scheduling.';

-- =============================================================================
-- TABLE: medications
-- Master catalog of drugs with pricing and inventory metadata.
-- =============================================================================
CREATE TABLE medications (
    medication_id   SERIAL          PRIMARY KEY,
    name            VARCHAR(150)    NOT NULL UNIQUE,
    category        VARCHAR(80)     NOT NULL,   -- e.g. Antibiotic, Analgesic, Cardiac
    unit_price      NUMERIC(8, 2)   CHECK (unit_price >= 0),
    stock_quantity  INT             NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    manufacturer    VARCHAR(120)
);

COMMENT ON TABLE medications IS 'Drug master list with categorization, pricing, and current stock levels.';

-- =============================================================================
-- TABLE: prescriptions
-- Links a clinical record to one or more prescribed medications.
-- =============================================================================
CREATE TABLE prescriptions (
    prescription_id     SERIAL      PRIMARY KEY,
    record_id           INT         NOT NULL REFERENCES medical_records(record_id) ON DELETE CASCADE,
    medication_id       INT         NOT NULL REFERENCES medications(medication_id) ON DELETE RESTRICT,
    dosage              VARCHAR(80),
    duration_days       INT         CHECK (duration_days > 0),
    quantity_prescribed INT         CHECK (quantity_prescribed > 0),
    prescribed_at       TIMESTAMP   DEFAULT NOW()
);

COMMENT ON TABLE prescriptions IS 'Medication orders issued within a medical record — links diagnosis to dispensed drugs.';

-- =============================================================================
-- TABLE: billing
-- Financial record per appointment. Total amount is auto-computed.
-- =============================================================================
CREATE TABLE billing (
    bill_id             SERIAL          PRIMARY KEY,
    patient_id          INT             NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    appointment_id      INT             NOT NULL UNIQUE
                                        REFERENCES appointments(appointment_id) ON DELETE CASCADE,
    consultation_fee    NUMERIC(10, 2)  NOT NULL DEFAULT 0 CHECK (consultation_fee >= 0),
    medication_cost     NUMERIC(10, 2)  NOT NULL DEFAULT 0 CHECK (medication_cost >= 0),
    lab_cost            NUMERIC(10, 2)  NOT NULL DEFAULT 0 CHECK (lab_cost >= 0),
    total_amount        NUMERIC(10, 2)  GENERATED ALWAYS AS
                            (consultation_fee + medication_cost + lab_cost) STORED,
    payment_status      VARCHAR(20)     NOT NULL DEFAULT 'pending'
                                        CHECK (payment_status IN ('paid','pending','insurance','waived')),
    payment_method      VARCHAR(20)     CHECK (payment_method IN ('cash','card','insurance','online')),
    billed_at           TIMESTAMP       DEFAULT NOW()
);

COMMENT ON TABLE billing IS 'Billing records per appointment with computed totals; tracks payment status and method.';

-- =============================================================================
-- TABLE: lab_tests
-- Laboratory orders attached to a medical record.
-- =============================================================================
CREATE TABLE lab_tests (
    test_id     SERIAL          PRIMARY KEY,
    record_id   INT             NOT NULL REFERENCES medical_records(record_id) ON DELETE CASCADE,
    test_name   VARCHAR(150)    NOT NULL,
    test_cost   NUMERIC(8, 2)   CHECK (test_cost >= 0),
    result      TEXT,
    tested_at   TIMESTAMP,
    status      VARCHAR(20)     NOT NULL DEFAULT 'pending'
                                CHECK (status IN ('pending','completed','reviewed'))
);

COMMENT ON TABLE lab_tests IS 'Lab test orders, results, and processing status attached to clinical records.';

-- =============================================================================
-- TABLE: inventory
-- Tracks reorder levels and supplier information for each medication.
-- =============================================================================
CREATE TABLE inventory (
    inventory_id        SERIAL      PRIMARY KEY,
    medication_id       INT         NOT NULL UNIQUE
                                    REFERENCES medications(medication_id) ON DELETE CASCADE,
    reorder_level       INT         NOT NULL DEFAULT 50 CHECK (reorder_level >= 0),
    last_restocked_at   TIMESTAMP,
    supplier_name       VARCHAR(120)
);

COMMENT ON TABLE inventory IS 'Inventory management per medication: reorder thresholds and supplier tracking.';

-- =============================================================================
-- INDEXES
-- Optimized for the most common query patterns in analytics and dashboards.
-- =============================================================================

-- Single-column indexes for frequent FK lookups and filter conditions
CREATE INDEX idx_doctors_department_id     ON doctors(department_id);
CREATE INDEX idx_appointments_patient_id   ON appointments(patient_id);
CREATE INDEX idx_appointments_doctor_id    ON appointments(doctor_id);
CREATE INDEX idx_appointments_department_id ON appointments(department_id);
CREATE INDEX idx_appointments_scheduled_at ON appointments(scheduled_at);
CREATE INDEX idx_appointments_status       ON appointments(status);
CREATE INDEX idx_medical_records_patient_id ON medical_records(patient_id);
CREATE INDEX idx_medical_records_doctor_id  ON medical_records(doctor_id);
CREATE INDEX idx_billing_patient_id        ON billing(patient_id);
CREATE INDEX idx_billing_payment_status    ON billing(payment_status);
CREATE INDEX idx_billing_billed_at         ON billing(billed_at);
CREATE INDEX idx_prescriptions_record_id   ON prescriptions(record_id);
CREATE INDEX idx_prescriptions_medication_id ON prescriptions(medication_id);
CREATE INDEX idx_lab_tests_record_id       ON lab_tests(record_id);

-- Composite indexes for workload and billing history analytics
CREATE INDEX idx_appointments_doctor_schedule ON appointments(doctor_id, scheduled_at);
CREATE INDEX idx_billing_patient_date         ON billing(patient_id, billed_at);
