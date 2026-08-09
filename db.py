# ============================================================
#  PAWS & CLAWS - Database helper functions
#
#  The application talks to the database ONLY through this file.
#  Two engines are supported, chosen with the DB_ENGINE setting:
#
#    DB_ENGINE=oracle  (default)  -> Oracle Database (production)
#    DB_ENGINE=sqlite  (dev only) -> local file, for trying the app
#                                    without installing Oracle.
#
#  Every database call is wrapped so that a failed connection never
#  bubbles a raw Oracle/OS traceback up to the browser. Instead a
#  DatabaseUnavailable exception is raised; the Flask app catches it
#  and shows a friendly page, while the real technical details are
#  written to the application log for developers.
# ============================================================
import datetime
import logging
import os
import re
import sqlite3

import oracledb
from werkzeug.security import generate_password_hash

from config import Config

log = logging.getLogger("paws.db")

ENGINE = Config.DB_ENGINE

if ENGINE not in ("oracle", "sqlite"):
    raise ValueError(
        f"Unknown DB_ENGINE '{ENGINE}'. Use 'oracle' (production) or 'sqlite' (local development)."
    )

# ------------------------------------------------------------------
# Oracle thick mode (optional, only if Instant Client is installed)
# ------------------------------------------------------------------
if ENGINE == "oracle" and Config.ORACLE_CLIENT_LIB_DIR:
    oracledb.init_oracle_client(lib_dir=Config.ORACLE_CLIENT_LIB_DIR)


class DatabaseUnavailable(Exception):
    """Raised when the database cannot be reached.

    Carries a short user-safe reason only. Full technical details are
    logged separately and never shown to visitors.
    """

    def __init__(self, reason="The database is temporarily unavailable."):
        self.reason = reason
        super().__init__(reason)


# ------------------------------------------------------------------
# SQL translation (Oracle -> SQLite) for the local development engine
# ------------------------------------------------------------------
_FETCH_FIRST = re.compile(r"FETCH\s+FIRST\s+(\d+)\s+ROWS\s+ONLY", re.IGNORECASE)
_TO_CHAR_YM = re.compile(r"TO_CHAR\(\s*([\w.]+)\s*,\s*'YYYY-MM'\s*\)", re.IGNORECASE)
_TO_CHAR_YM2 = re.compile(r"TO_CHAR\(\s*([\w.]+)\s*,\s*'MM'\s*\)", re.IGNORECASE)


def _translate_sql(sql):
    """Turn the few Oracle-isms used by the app into SQLite equivalents."""
    if ENGINE == "oracle":
        return sql
    translated = sql
    translated = _FETCH_FIRST.sub(r"LIMIT \1", translated)
    translated = _TO_CHAR_YM.sub(r"strftime('%Y-%m', \1)", translated)
    translated = _TO_CHAR_YM2.sub(r"strftime('%m', \1)", translated)
    translated = translated.replace("TRUNC(SYSDATE)", "date('now')")
    translated = translated.replace("TRUNC(SYSDATE, 'MM')", "date('now', 'start of month')")
    translated = translated.replace("GREATEST(", "MAX(")
    translated = translated.replace("SYSDATE", "datetime('now', 'localtime')")
    return translated


# ------------------------------------------------------------------
# SQLite local-development schema + seed data
# ------------------------------------------------------------------
_SQLITE_TABLES = """
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('Receptionist', 'Veterinarian', 'Admin')),
    email         TEXT UNIQUE,
    phone         TEXT,
    created_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS owners (
    owner_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name              TEXT NOT NULL,
    phone             TEXT NOT NULL UNIQUE,
    email             TEXT UNIQUE,
    address           TEXT,
    emergency_contact TEXT,
    created_at        TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS pets (
    pet_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL,
    species            TEXT NOT NULL,
    breed              TEXT,
    gender             TEXT NOT NULL CHECK (gender IN ('M', 'F')),
    date_of_birth      TEXT NOT NULL,
    weight             REAL,
    color              TEXT,
    owner_id           INTEGER NOT NULL REFERENCES owners(owner_id) ON DELETE CASCADE,
    vaccination_status TEXT NOT NULL,
    created_at         TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS veterinarians (
    vet_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL,
    role           TEXT,
    specialization TEXT NOT NULL,
    phone          TEXT NOT NULL UNIQUE,
    email          TEXT UNIQUE,
    availability   TEXT NOT NULL CHECK (availability IN ('Available', 'Busy', 'On Leave')),
    experience     INTEGER CHECK (experience >= 0),
    bio            TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    appointment_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id           INTEGER NOT NULL REFERENCES pets(pet_id) ON DELETE CASCADE,
    owner_id         INTEGER NOT NULL REFERENCES owners(owner_id),
    vet_id           INTEGER NOT NULL REFERENCES veterinarians(vet_id),
    appointment_date TEXT NOT NULL,
    appointment_time TEXT NOT NULL,
    reason           TEXT,
    status           TEXT NOT NULL CHECK (status IN ('Scheduled', 'Completed', 'Cancelled', 'Waiting')),
    created_at       TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS medical_records (
    record_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id        INTEGER NOT NULL REFERENCES pets(pet_id) ON DELETE CASCADE,
    vet_id        INTEGER NOT NULL REFERENCES veterinarians(vet_id),
    visit_date    TEXT NOT NULL,
    symptoms      TEXT NOT NULL,
    diagnosis     TEXT NOT NULL,
    treatment     TEXT,
    notes         TEXT,
    weight        REAL,
    temperature   REAL CHECK (temperature BETWEEN 30 AND 45),
    follow_up_date TEXT
);

CREATE TABLE IF NOT EXISTS treatments (
    treatment_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id         INTEGER NOT NULL REFERENCES pets(pet_id) ON DELETE CASCADE,
    vet_id         INTEGER NOT NULL REFERENCES veterinarians(vet_id),
    appointment_id INTEGER REFERENCES appointments(appointment_id) ON DELETE SET NULL,
    diagnosis      TEXT,
    description    TEXT NOT NULL,
    treatment_date TEXT NOT NULL,
    cost           REAL NOT NULL CHECK (cost >= 0),
    notes          TEXT
);

CREATE TABLE IF NOT EXISTS medicines (
    medicine_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    category    TEXT NOT NULL,
    quantity    INTEGER NOT NULL CHECK (quantity >= 0),
    unit        TEXT NOT NULL,
    price       REAL NOT NULL CHECK (price >= 0),
    expiry_date TEXT NOT NULL,
    supplier    TEXT
);

CREATE TABLE IF NOT EXISTS bills (
    bill_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id             INTEGER NOT NULL REFERENCES pets(pet_id) ON DELETE CASCADE,
    owner_id           INTEGER NOT NULL REFERENCES owners(owner_id),
    appointment_id     INTEGER REFERENCES appointments(appointment_id) ON DELETE SET NULL,
    consultation_fee   REAL DEFAULT 0,
    treatment_charges  REAL DEFAULT 0,
    medicine_charges   REAL DEFAULT 0,
    other_charges      REAL DEFAULT 0,
    total              REAL NOT NULL CHECK (total >= 0),
    payment_status     TEXT NOT NULL CHECK (payment_status IN ('Paid', 'Pending')),
    payment_method     TEXT CHECK (payment_method IN ('Cash', 'Card', 'UPI')),
    bill_date          TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS facilities (
    facility_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL UNIQUE,
    description  TEXT NOT NULL,
    availability TEXT NOT NULL CHECK (availability IN ('Available', 'By Appointment', '24x7')),
    icon         TEXT
);

CREATE INDEX IF NOT EXISTS idx_pets_owner   ON pets(owner_id);
CREATE INDEX IF NOT EXISTS idx_appt_date    ON appointments(appointment_date);
CREATE INDEX IF NOT EXISTS idx_records_pet  ON medical_records(pet_id);
CREATE INDEX IF NOT EXISTS idx_treat_pet    ON treatments(pet_id);
CREATE INDEX IF NOT EXISTS idx_bills_pet    ON bills(pet_id);
"""

# The fictional veterinary team. Exactly four members.
VETERINARIANS_SEED = [
    {
        "name": "Dr. Rikashini",
        "role": "Chief Veterinarian",
        "specialization": "Internal Medicine",
        "phone": "9822000101",
        "email": "rikashini@pawsandclaws.in",
        "availability": "Available",
        "experience": 14,
        "bio": (
            "Runs the hospital with a calm hand and a very long memory for "
            "every patient she has ever treated. If a dog's tail-wag rate has "
            "changed, she notices."
        ),
    },
    {
        "name": "Dr. Reshma",
        "role": "Chief Veterinarian",
        "specialization": "Surgery & Emergency Care",
        "phone": "9822000102",
        "email": "reshma@pawsandclaws.in",
        "availability": "Available",
        "experience": 12,
        "bio": (
            "The steady hands in the operating theatre. Dr. Reshma has stitched "
            "everything from torn paws to brave little hamster knees, and still "
            "finds time to keep every cage in the hospital perfectly tidy."
        ),
    },
    {
        "name": "Dr. Paw McFluff",
        "role": "Senior Veterinarian",
        "specialization": "Dermatology",
        "phone": "9822000103",
        "email": "pawmcfluff@pawsandclaws.in",
        "availability": "Available",
        "experience": 9,
        "bio": (
            "Fluff inspector general. Specialises in itchy skin, mysterious rashes "
            "and the occasional glamorous grooming emergency. Believes every pet "
            "deserves a photo-worthy coat."
        ),
    },
    {
        "name": "Dr. Barkster",
        "role": "Senior Veterinarian",
        "specialization": "Orthopedics",
        "phone": "9822000104",
        "email": "barkster@pawsandclaws.in",
        "availability": "Available",
        "experience": 10,
        "bio": (
            "Chief of wobbly legs and dramatic limps. Dr. Barkster mends sprains, "
            "fixes fractures and has never once met a fetch injury he could not "
            "explain with great enthusiasm."
        ),
    },
]

# Fictional facilities offered by the hospital (used by both engines).
FACILITIES_SEED = [
    ("General Consultation", "Complete physical examination and treatment for all pets.", "Available", "stethoscope"),
    ("Emergency Care", "Urgent care for accidents and sudden illness.", "24x7", "cross"),
    ("Vaccination", "Core and lifestyle vaccinations for dogs, cats and other pets.", "Available", "syringe"),
    ("Laboratory", "Blood tests, urine analysis and diagnostic laboratory services.", "Available", "microscope"),
    ("Surgery", "Modern surgical facilities for soft tissue and orthopedic procedures.", "By Appointment", "scalpel"),
    ("Dental Care", "Dental cleaning, scaling and oral health treatment.", "By Appointment", "tooth"),
    ("Pharmacy", "In-house pharmacy with a wide range of veterinary medicines.", "Available", "pills"),
    ("Imaging", "Digital X-ray and ultrasound imaging for accurate diagnosis.", "By Appointment", "scan"),
    ("Hospitalization", "Comfortable in-patient wards with attentive nursing care.", "Available", "bed"),
    ("Grooming", "Bathing, fur care, nail trimming and gentle grooming.", "By Appointment", "grooming"),
]


# ------------------------------------------------------------------
# SQLite adapters / row conversion
# ------------------------------------------------------------------
def _register_sqlite_adapters():
    sqlite3.register_adapter(datetime.datetime, lambda d: d.strftime("%Y-%m-%d %H:%M:%S"))
    sqlite3.register_adapter(datetime.date, lambda d: d.isoformat())
    sqlite3.register_adapter(float, lambda f: str(f))


def _sqlite_convert(value):
    """Turn SQLite TEXT dates back into date/datetime objects."""
    if isinstance(value, str):
        if re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$", value):
            return datetime.datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        if re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    return value


def _sqlite_connect():
    if not os.path.isdir(os.path.dirname(Config.SQLITE_PATH)):
        os.makedirs(os.path.dirname(Config.SQLITE_PATH), exist_ok=True)
    conn = sqlite3.connect(Config.SQLITE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    _register_sqlite_adapters()
    _ensure_sqlite_ready(conn)
    return conn


def _ensure_sqlite_ready(conn):
    """Create tables + seed the fixed reference data on first run."""
    has_users = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
    ).fetchone()
    if has_users:
        return

    log.info("SQLite development database not found - creating schema.")
    conn.executescript(_SQLITE_TABLES)

    # Initial staff account from configuration
    username = Config.STAFF_USERNAME.strip() or "receptionist"
    password = Config.STAFF_PASSWORD
    if not password:
        password = os.urandom(18).hex()
        print("=" * 62)
        print("  No STAFF_PASSWORD was set - a random one was generated.")
        print(f"  Username : {username}")
        print(f"  Password : {password}")
        print("  Change it after logging in (Settings) or set STAFF_PASSWORD.")
        print("=" * 62)
        log.warning("STAFF_PASSWORD not set; generated a random password for first login.")
    conn.execute(
        """INSERT INTO users (username, password_hash, full_name, role, email, phone)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            username,
            generate_password_hash(password),
            Config.STAFF_FULL_NAME or "Paws & Claws Staff",
            Config.STAFF_ROLE or "Receptionist",
            Config.HOSPITAL_EMAIL,
            "0000000000",
        ),
    )

    # Exactly four veterinarians
    for v in VETERINARIANS_SEED:
        conn.execute(
            """INSERT INTO veterinarians
               (name, role, specialization, phone, email, availability, experience, bio)
               VALUES (:name, :role, :specialization, :phone, :email, :availability, :experience, :bio)""",
            v,
        )

    # Facilities
    conn.executemany(
        """INSERT INTO facilities (name, description, availability, icon)
           VALUES (?, ?, ?, ?)""",
        FACILITIES_SEED,
    )
    conn.commit()
    log.info("SQLite development database seeded (staff account + 4 veterinarians + facilities).")


# ------------------------------------------------------------------
# Connections
# ------------------------------------------------------------------
def _connect():
    """Open a connection. On failure raise DatabaseUnavailable (never a raw error)."""
    if ENGINE == "sqlite":
        try:
            return _sqlite_connect()
        except sqlite3.Error as error:
            log.error("SQLite connection failed: %s", error, exc_info=True)
            raise DatabaseUnavailable("The local database file could not be opened.") from error

    try:
        return oracledb.connect(
            user=Config.ORACLE_USER,
            password=Config.ORACLE_PASSWORD,
            dsn=Config.ORACLE_DSN,
        )
    except oracledb.Error as error:
        log.error(
            "Oracle connection failed (user=%s dsn=%s): %s",
            Config.ORACLE_USER, Config.ORACLE_DSN, error, exc_info=True,
        )
        raise DatabaseUnavailable(
            "The hospital database is temporarily unavailable."
        ) from error


def _row_to_dict(row, description):
    """Turn one row into a dict with lowercase keys."""
    cols = [d[0].lower() for d in description]
    return dict(zip(cols, row))


def _execute_sqlite(conn, sql, params):
    sql = _translate_sql(sql)
    cur = conn.cursor()
    try:
        cur.execute(sql, params or {})
    except sqlite3.Error as error:
        conn.rollback()
        log.error("SQLite error on statement: %s\nParams: %s\nError: %s", sql, params, error, exc_info=True)
        raise DatabaseUnavailable("The database could not complete your request.") from error
    return cur


def _execute_oracle(conn, sql, params):
    cur = conn.cursor()
    try:
        cur.execute(sql, params or {})
    except oracledb.Error as error:
        conn.rollback()
        log.error("Oracle error on statement: %s\nParams: %s\nError: %s", sql, params, error, exc_info=True)
        raise DatabaseUnavailable("The database could not complete your request.") from error
    return cur


def query(sql, params=None):
    """Run a SELECT and return a list of dictionaries."""
    conn = _connect()
    try:
        if ENGINE == "sqlite":
            cur = _execute_sqlite(conn, sql, params)
            rows = [
                _row_to_dict([_sqlite_convert(row[i]) for i in range(len(row))], cur.description)
                for row in cur.fetchall()
            ]
            cur.close()
            return rows
        cur = _execute_oracle(conn, sql, params)
        rows = [_row_to_dict(r, cur.description) for r in cur.fetchall()]
        cur.close()
        return rows
    finally:
        conn.close()


def query_one(sql, params=None):
    """Run a SELECT and return the first row as a dict (or None)."""
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=None):
    """Run an INSERT / UPDATE / DELETE and COMMIT. Returns rows affected."""
    conn = _connect()
    try:
        if ENGINE == "sqlite":
            cur = _execute_sqlite(conn, sql, params)
            affected = cur.rowcount
            conn.commit()
            cur.close()
            return affected
        cur = _execute_oracle(conn, sql, params)
        affected = cur.rowcount
        conn.commit()
        cur.close()
        return affected
    finally:
        conn.close()


def last_inserted_id(table_name, id_column):
    """Return the newest id for a table (used right after an INSERT)."""
    return query_one(f"SELECT MAX({id_column}) AS new_id FROM {table_name}")["new_id"]


def health():
    """Return True if the database answers a trivial query, else False."""
    try:
        query_one("SELECT 1 AS ok FROM dual" if ENGINE == "oracle" else "SELECT 1 AS ok")
        return True
    except DatabaseUnavailable:
        return False
