#!/usr/bin/env python3
"""
PAWS & CLAWS - Database setup script.

For ORACLE (production / the real database):

  1. Connects to Oracle as the SYSTEM admin user.
  2. Creates the application user 'PAWS' (if it does not exist).
  3. Runs database/schema.sql to build all tables.
  4. Runs database/sample_data.sql to load the fixed reference data
     (staff account + the four veterinarians + facilities).

  The database intentionally starts with ZERO owners and ZERO pets -
  those are entered through the application.

Usage (from the project folder):
    .venv/bin/python database/setup_db.py

Environment variables used:

    ORACLE_USER / ORACLE_PASSWORD / ORACLE_DSN     -> app schema owner
    SETUP_SYSTEM_USER / SETUP_SYSTEM_PASSWORD / SETUP_SYSTEM_DSN
                                                   -> admin (SYSTEM) login
    STAFF_USERNAME / STAFF_PASSWORD / STAFF_FULL_NAME / STAFF_ROLE
                                                   -> initial staff account

The default SYSTEM credentials are for the local Docker Oracle:
    user: system      password: Oracle123      dsn: localhost:1521/FREEPDB1

For SQLITE (local development only), just run the app with DB_ENGINE=sqlite
- it creates and seeds the local file automatically.
"""
import os
import sys

import oracledb
from werkzeug.security import generate_password_hash

from config import Config

SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "schema.sql")
SAMPLE_FILE = os.path.join(os.path.dirname(__file__), "sample_data.sql")

APP_USER = os.getenv("ORACLE_USER", "paws")
APP_PASSWORD = os.getenv("ORACLE_PASSWORD", "")
APP_DSN = os.getenv("ORACLE_DSN", "localhost:1521/FREEPDB1")

SYSTEM_USER = os.getenv("SETUP_SYSTEM_USER", "system")
SYSTEM_PASSWORD = os.getenv("SETUP_SYSTEM_PASSWORD", "Oracle123")
SYSTEM_DSN = os.getenv("SETUP_SYSTEM_DSN", "localhost:1521/FREEPDB1")

# Initial staff account
STAFF_USERNAME = (os.getenv("STAFF_USERNAME") or "receptionist").strip()
STAFF_PASSWORD = os.getenv("STAFF_PASSWORD", "")
STAFF_FULL_NAME = os.getenv("STAFF_FULL_NAME") or "Paws & Claws Staff"
STAFF_ROLE = os.getenv("STAFF_ROLE") or "Receptionist"


def split_sql_statements(text):
    """Split a .sql file into separate statements.

    Handles plain SQL (ends with ';') and PL/SQL blocks such as
    triggers (created with CREATE ... TRIGGER and ended with '/').
    """
    statements = []
    buffer = []
    in_plsql = False

    for raw in text.splitlines():
        line = raw.strip()
        upper = line.upper()

        if not in_plsql and upper.startswith("CREATE") and any(
            keyword in upper for keyword in ("TRIGGER", "FUNCTION", "PROCEDURE", "PACKAGE")
        ):
            in_plsql = True

        if in_plsql:
            if line == "/":
                stmt = "\n".join(buffer).rstrip().strip()
                statements.append(stmt)
                buffer = []
                in_plsql = False
            else:
                buffer.append(raw)
        else:
            buffer.append(raw)
            if upper.endswith(";"):
                stmt = "\n".join(buffer).rstrip().rstrip(";").strip()
                statements.append(stmt)
                buffer = []

    return statements


def run_sql_file(connection, file_path, label, first_statement_params=None):
    """Run every statement in a .sql file and report the result."""
    with open(file_path, "r", encoding="utf-8") as handle:
        sql_text = handle.read()

    statements = split_sql_statements(sql_text)
    print(f"\n[{label}] {len(statements)} statements found in {os.path.basename(file_path)}")

    ok, failed = 0, 0
    cursor = connection.cursor()
    for idx, stmt in enumerate(statements):
        if not stmt:
            continue
        params = None
        if first_statement_params and idx == 0 and stmt.upper().startswith("INSERT INTO USERS"):
            params = first_statement_params
        try:
            cursor.execute(stmt, params or {})
            ok += 1
        except oracledb.DatabaseError as error:
            failed += 1
            print(f"  ERROR: {error}")
            print(f"  SQL  : {stmt[:120]}...")
    cursor.close()
    print(f"[{label}] executed: {ok}  failed: {failed}")
    return failed == 0


def main():
    print("=" * 60)
    print("  PAWS & CLAWS - Database Setup (Oracle)")
    print("=" * 60)

    if not STAFF_PASSWORD:
        print("\nSTAFF_PASSWORD is not set. Set it in the environment (or .env) first.")
        print("Example:  STAFF_PASSWORD='a-strong-password' .venv/bin/python database/setup_db.py")
        sys.exit(1)

    try:
        admin = oracledb.connect(user=SYSTEM_USER, password=SYSTEM_PASSWORD, dsn=SYSTEM_DSN)
    except oracledb.DatabaseError as error:
        print(f"\nCould not connect to Oracle as {SYSTEM_USER}.")
        print(f"Error: {error}")
        print("Check that the Oracle container is running:  docker ps")
        sys.exit(1)
    print(f"\nConnected to Oracle as {SYSTEM_USER}.")

    # --- 1. Create the PAWS application user if needed ---
    admin_cur = admin.cursor()
    admin_cur.execute("SELECT COUNT(*) FROM all_users WHERE username = :u", {"u": APP_USER.upper()})
    exists = admin_cur.fetchone()[0]
    if exists:
        print(f"User {APP_USER} already exists. Dropping it for a clean rebuild...")
        admin_cur.execute(f"DROP USER {APP_USER} CASCADE")
    admin_cur.execute(f'CREATE USER {APP_USER} IDENTIFIED BY "{APP_PASSWORD}"')
    admin_cur.execute(f"GRANT CONNECT, RESOURCE TO {APP_USER}")
    admin_cur.execute(f"ALTER USER {APP_USER} QUOTA UNLIMITED ON USERS")
    admin.commit()
    admin_cur.close()
    admin.close()
    print(f"User {APP_USER} created (or reset) with needed privileges.")

    # --- 2. Build schema and insert reference data as PAWS ---
    app = oracledb.connect(user=APP_USER, password=APP_PASSWORD, dsn=APP_DSN)
    schema_ok = run_sql_file(app, SCHEMA_FILE, "SCHEMA")
    if not schema_ok:
        print("\nSome schema statements failed. Fix the SQL and rerun this script.")
        app.close()
        sys.exit(1)

    staff_params = {
        "staff_username": STAFF_USERNAME,
        "staff_hash": generate_password_hash(STAFF_PASSWORD),
        "staff_full_name": STAFF_FULL_NAME,
        "staff_role": STAFF_ROLE,
        "staff_email": Config.HOSPITAL_EMAIL,
        "staff_phone": "0000000000",
    }
    data_ok = run_sql_file(app, SAMPLE_FILE, "REFERENCE DATA", first_statement_params=staff_params)
    app.commit()
    app.close()

    if not data_ok:
        print("\nSome reference data statements failed. Review the output above.")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("  Database setup complete!")
    print(f"  Staff account created : {STAFF_USERNAME} (role: {STAFF_ROLE})")
    print("  Owners / pets: 0 (added later through the application)")
    print("  Veterinarians : 4  Facilities: 10")
    print("=" * 60)


if __name__ == "__main__":
    main()
