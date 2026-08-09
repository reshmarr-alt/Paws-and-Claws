# 🐾 Paws & Claws — Veterinary Hospital Management System

A complete veterinary hospital management web app built with **Flask (Python) + Oracle Database**, designed for a college DBMS project. It covers the full care journey — from registering a pet owner to printing an invoice with a QR code and viewing reports.

The app has two parts:

- **Public website** — Home, Services, Facilities, Veterinarians, About and Contact. Anyone can browse.
- **Staff area** — behind a single **Staff Login** (owners, pets, appointments, medical records, treatments, medicines, billing, facilities, reports, settings).

## Features

- **Public website** — services, facilities, team profiles and contact info
- **Staff login** — secure sessions with a "remember me" option (single login path)
- **Dashboard** — today's appointments, revenue, pending bills and quick actions
- **Owners & Pets** — register, search, edit and manage pet owners and their pets
- **Veterinarians** — four fictional doctor profiles (role, bio, specializations, availability)
- **Appointments** — book, reschedule and update status (Scheduled / Waiting / Completed / Cancelled)
- **Medical Records** — diagnosis, vitals, symptoms, follow-ups, full history timeline per pet
- **Treatments & Medicines** — treatment log with costs; inventory with stock and expiry tracking
- **Billing & Invoice** — itemised bills with live total, printable invoice and QR code
- **Facilities & Reports** — hospital amenities page and statistics (revenue, species mix, expiring medicines, top treatments)
- **Settings** — update your display name and change password

> **No demo credentials.** The first staff account is created from environment variables
> (see **Initial staff account** below). The database starts **empty** — no fake owners,
> pets, appointments or bills. You register real data as you use the system.

## Tech stack

| Layer      | Technology                                  |
|------------|---------------------------------------------|
| Backend    | Python 3.12, Flask 3.1                      |
| Database   | Oracle 23ai (Multitenant, PDB `FREEPDB1`) — production |
| Dev database | SQLite (local development only, `DB_ENGINE=sqlite`) |
| Driver     | python-oracledb 4 (thin mode — no client!)  |
| Frontend   | Jinja2, vanilla CSS + JS, inline SVG icons  |
| Extras     | `qrcode` for pet & invoice QR codes         |

## Project layout

```
paws-and-claws/
├── app.py                 # Flask application (all routes)
├── config.py              # Configuration (.env aware)
├── db.py                  # Database helper + Oracle↔SQLite translation
├── requirements.txt
├── .env.example           # Copy to .env to override defaults
├── start.sh / stop.sh     # Background start / stop helpers
├── database/
│   ├── schema.sql         # Table definitions + triggers + indexes (Oracle)
│   ├── sample_data.sql    # Reference data only (staff, 4 vets, facilities)
│   ├── queries.sql        # Useful example queries (for your report)
│   └── setup_db.py        # Creates schema + loads reference data
├── static/
│   ├── css/style.css      # Full design system
│   ├── js/main.js         # Sidebar, nav toggles, password toggle, confirm dialogs, etc.
│   └── images/            # SVG logo + pet illustrations
└── templates/             # Jinja2 templates (public + staff)
```

## Setup

### 1. Create the app environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

Copy the example config and fill in your own values:

```bash
cp .env.example .env
```

At minimum, set:

- `FLASK_SECRET_KEY` — a long random string (`python -c "import secrets; print(secrets.token_hex(32))"`)
- `STAFF_PASSWORD` — the initial staff account password
- Database settings (see below)

### 3a. Local development (SQLite, no Oracle needed)

```bash
DB_ENGINE=sqlite STAFF_PASSWORD=yourpassword .venv/bin/python app.py
```

The SQLite file (`paws_and_claws.db`, configurable via `SQLITE_PATH`) is created
automatically on first run, with the schema and reference data (4 veterinarians +
facilities). SQLite is **development only** — Oracle is the production database.

### 3b. Production (Oracle)

First build the schema on the Oracle server:

```bash
# connect as SYSDBA once, e.g. system/...@localhost:1521/FREEPDB1
CREATE USER paws IDENTIFIED BY <your-db-password>;
GRANT CONNECT, RESOURCE TO paws;
```

Then build the tables and reference data:

```bash
python database/setup_db.py
```

`setup_db.py` refuses to run unless `STAFF_PASSWORD` is set. It creates the schema,
then inserts the initial staff account (hashed) plus the 4 veterinarians and facilities.

### 4. Run the app

```bash
python app.py            # or: ./start.sh
```

Open http://localhost:5000 (the app binds to `HOST`/`PORT`, default `0.0.0.0:5000`).

Helper scripts:

```bash
./start.sh    # start the server in the background (reads .env)
./stop.sh     # stop it
```

> If Oracle is **down**, visitors see a friendly "We'll be right back" page —
> never a raw `DPY-6005` / traceback. Technical details go to the log only.

## Configuration

Copy `.env.example` to `.env` to override any setting:

| Variable                 | Default                        | Purpose                              |
|--------------------------|--------------------------------|--------------------------------------|
| `HOST`                   | `0.0.0.0`                      | Address the app binds to             |
| `PORT`                   | `5000`                         | Port the app listens on              |
| `FLASK_SECRET_KEY`       | random at runtime              | Session cookie signing               |
| `FLASK_DEBUG`            | `False`                        | Debug mode                           |
| `DB_ENGINE`              | `oracle`                       | `oracle` (prod) or `sqlite` (dev)    |
| `ORACLE_USER`            | `paws`                         | Database user                        |
| `ORACLE_PASSWORD`        | —                              | Database password                    |
| `ORACLE_DSN`             | `localhost:1521/FREEPDB1`      | Connect string (use the **PDB**)     |
| `ORACLE_CLIENT_LIB_DIR`  | (unset)                        | Optional Oracle Instant Client path  |
| `SQLITE_PATH`            | `paws_and_claws.db`            | SQLite dev database file             |
| `STAFF_USERNAME`         | `receptionist`                | Initial staff login username         |
| `STAFF_PASSWORD`         | —                              | Initial staff login password         |
| `STAFF_FULL_NAME`        | `Front Desk Receptionist`      | Display name                         |
| `STAFF_ROLE`             | `Receptionist`                 | Display role                         |
| `SITE_URL`               | `http://localhost:5000`        | Public site URL (QR codes)           |
| `HOSPITAL_NAME` etc.     | Paws & Claws defaults          | Branding on the public site          |

## Walkthrough

1. Open the **home page** (`/`) → explore Services, Facilities, Veterinarians, About
2. Click **Staff Login** (the only login link)
3. Log in with the staff account you created in `.env`
4. **Register an Owner** → **Register a Pet** (the pet gets a QR code)
5. **Book a Visit** (appointment) → update its status from the list
6. Add a **Medical Record** and **Treatment**
7. **Generate a Bill** — watch the total update live → open the **Invoice** (printable, with QR)
8. Check **Medicines** (stock levels) and **Facilities**
9. View **Reports** (revenue, species mix, expiring medicines)
10. **Logout**

## Deployment

- Set `FLASK_DEBUG=False`, a real `FLASK_SECRET_KEY`, and `SITE_URL` to your public address.
- Run behind a WSGI server (e.g. `gunicorn` or `waitress`) instead of Flask's dev server:

```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

- Put a reverse proxy (nginx/Caddy) in front for HTTPS.
- Use Oracle for production; SQLite is only a local convenience.

## Troubleshooting

- **`ORA-00942: table does not exist`** — you're connecting to the wrong PDB
  (must be `FREEPDB1`, not `FREE`) or the schema hasn't been built. Run `setup_db.py`.
- **`DPI-1047` / `DPY-6005`** — the driver runs in thin mode by default, so no client is
  needed. If you explicitly set `ORACLE_CLIENT_LIB_DIR`, make sure the instant client is
  installed. A friendly error page is shown to visitors; the log has the details.
- **Port already in use** — run `./stop.sh` or `pkill -f "python app.py"`.
- **Forgot the staff password** — it is stored hashed. Set a new `STAFF_PASSWORD`,
  delete the DB (dev) / re-run `setup_db.py`, or use Settings to change it while logged in.
