# ============================================================
#  PAWS & CLAWS - Application configuration
#  Loads all settings from environment variables / .env file.
#
#  The application is designed to be deployment-ready. Every
#  value below can be overridden with an environment variable,
#  so the same code runs locally and on a public server.
# ============================================================
import os
import secrets

from dotenv import load_dotenv

# Load the .env file if it exists (keeps secrets out of the code)
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    # ------------------------------------------------------------------
    # Web server
    # ------------------------------------------------------------------
    # On a public server use HOST=0.0.0.0 and set PORT to the port your
    # process manager (waitress / gunicorn) is listening on.
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "5000"))

    # Secret key used to sign session cookies. There is intentionally NO
    # baked-in default: if you do not set one, the app generates a random
    # key each time it starts (which signs visitors out on restart).
    # For production, ALWAYS set FLASK_SECRET_KEY to a long random string.
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)

    # "True" in development, "False" in production. Never run debug mode
    # on a public server - it exposes the interactive error console.
    DEBUG = os.getenv("FLASK_DEBUG", "True") == "True"

    # How long a "Remember me" session lasts (30 days).
    PERMANENT_SESSION_LIFETIME = 30 * 24 * 60 * 60

    # ------------------------------------------------------------------
    # Database
    # ------------------------------------------------------------------
    # DB_ENGINE = "oracle"  -> production database (Oracle Database)
    # DB_ENGINE = "sqlite"  -> LOCAL DEVELOPMENT ONLY. Uses a simple local
    #                          file so the app can be tried without Oracle.
    #                          Production deployments must use "oracle".
    DB_ENGINE = os.getenv("DB_ENGINE", "oracle").strip().lower()

    # --- Oracle Database settings (used when DB_ENGINE=oracle) ---
    ORACLE_USER = os.getenv("ORACLE_USER", "paws")
    ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD", "")
    # Connect string. Use the PDB name (e.g. localhost:1521/FREEPDB1).
    ORACLE_DSN = os.getenv("ORACLE_DSN", "localhost:1521/FREEPDB1")

    # --- Optional Oracle thick mode (only if you have Instant Client) ---
    ORACLE_CLIENT_LIB_DIR = os.getenv("ORACLE_CLIENT_LIB_DIR", "")

    # --- SQLite local-development file (only when DB_ENGINE=sqlite) ---
    SQLITE_PATH = os.getenv("SQLITE_PATH", os.path.join(BASE_DIR, "database", "paws_dev.db"))

    # ------------------------------------------------------------------
    # Initial staff account
    # ------------------------------------------------------------------
    # The very first staff account is created by the database setup step
    # from these values. Set them with environment variables - never
    # hard-code real passwords in source files.
    STAFF_USERNAME = os.getenv("STAFF_USERNAME", "receptionist")
    STAFF_PASSWORD = os.getenv("STAFF_PASSWORD", "")   # must be set by the developer
    STAFF_FULL_NAME = os.getenv("STAFF_FULL_NAME", "Paws & Claws Staff")
    STAFF_ROLE = os.getenv("STAFF_ROLE", "Receptionist")

    # ------------------------------------------------------------------
    # Hospital branding (used on the public website, invoices, QR codes)
    # ------------------------------------------------------------------
    HOSPITAL_NAME = os.getenv("HOSPITAL_NAME", "Paws & Claws")
    HOSPITAL_TAGLINE = os.getenv("HOSPITAL_TAGLINE", "Compassionate care for every paw and claw.")
    HOSPITAL_ADDRESS = os.getenv("HOSPITAL_ADDRESS", "Paws & Claws Veterinary Hospital")
    HOSPITAL_PHONE = os.getenv("HOSPITAL_PHONE", "+91 98765 43210")
    HOSPITAL_EMAIL = os.getenv("HOSPITAL_EMAIL", "care@pawsandclaws.in")
    HOSPITAL_HOURS = os.getenv("HOSPITAL_HOURS", "Mon – Sat, 9 AM – 8 PM")
    HOSPITAL_FOUNDED = os.getenv("HOSPITAL_FOUNDED", "")

    # Public base URL (no trailing slash). Used to build absolute links in
    # QR codes. Leave empty to auto-detect from the incoming request.
    SITE_URL = os.getenv("SITE_URL", "").rstrip("/")
