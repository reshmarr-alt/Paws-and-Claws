"""
=========================================================================
PAWS & CLAWS - Veterinary Hospital Management System
Flask application (single file, beginner-friendly, clearly sectioned)

Organisation:
  1. Imports + app setup + logging
  2. Helper functions (dates, money, validation, QR codes)
  3. Authentication (login / logout / login_required)
  4. Public website (home, services, facilities, vets, about, contact)
  5. Dashboard
  6. Owners
  7. Pets
  8. Veterinarians
  9. Appointments
  10. Medical records
  11. Treatments
  12. Medicines
  13. Billing + printable invoice
  14. QR codes
  15. Facilities
  16. Reports
  17. Settings
  18. Error handlers + run

The application NEVER lets a raw database / Python error reach the
browser. All database access goes through db.py, which raises
DatabaseUnavailable on failure; this file catches it and shows a
friendly page, while technical details are written to the log file.
=========================================================================
"""
import io
import logging
import os
import re
from datetime import datetime, timedelta

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
    Response,
)
from werkzeug.security import check_password_hash, generate_password_hash
import qrcode
from qrcode import constants as qr_constants
import qrcode.image.svg

import db
from db import DatabaseUnavailable
from config import Config

# ---------------------------------------------------------------------
# 1. APP SETUP + LOGGING
# ---------------------------------------------------------------------
app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

# Private logging: full technical details go to logs/app.log, never to the
# browser. Visitors only ever see friendly messages.
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"), exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "app.log"),
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("paws.app")

# Constants used by the whole app
SPECIES_LIST = ["Dog", "Cat", "Rabbit", "Bird", "Hamster", "Turtle"]
VET_SPECIALIZATIONS = [
    "Internal Medicine", "Surgery & Emergency Care", "Dermatology", "Orthopedics",
    "General Veterinary Care", "Surgery", "Dentistry", "Emergency Care",
]
APPOINTMENT_STATUSES = ["Scheduled", "Completed", "Cancelled", "Waiting"]
PAYMENT_STATUSES = ["Paid", "Pending"]
PAYMENT_METHODS = ["Cash", "Card", "UPI"]


# ---------------------------------------------------------------------
# 2. HELPER FUNCTIONS
# ---------------------------------------------------------------------
def format_date(value, fmt="%d %b %Y"):
    """Turn a database date into something friendly like 12 Aug 2026."""
    if not value:
        return "—"
    return value.strftime(fmt)


def format_time(value):
    if not value:
        return "—"
    return value.strftime("%I:%M %p").lstrip("0")


def money(value):
    """Turn a number into Indian currency text like Rs 1,240.00."""
    if value is None:
        value = 0
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = 0
    return f"Rs {value:,.2f}"


def pet_age(dob):
    """Return a human readable age like '3 years 2 months'."""
    if not dob:
        return "—"
    today = datetime.today()
    years = today.year - dob.year
    months = today.month - dob.month
    if today.day < dob.day:
        months -= 1
    if months < 0:
        years -= 1
        months += 12
    if years <= 0:
        return f"{months} months"
    if months == 0:
        return f"{years} years"
    return f"{years}y {months}m"


def qr_svg(data, color="#1f6b55"):
    """Generate a QR code as an SVG string (colours match the theme)."""
    qr = qrcode.QRCode(error_correction=qr_constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(
        image_factory=qrcode.image.svg.SvgPathImage,
        fill_color=color,
        back_color="white",
    )
    buffer = io.BytesIO()
    img.save(buffer)
    return buffer.getvalue().decode("utf-8")


def is_email(value):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value or ""))


def is_phone(value):
    """Accept a normal 10-digit Indian number (and a few formatting extras)."""
    digits = re.sub(r"\D", "", value or "")
    return 10 <= len(digits) <= 15


def is_positive_number(value):
    try:
        return float(value) >= 0
    except (TypeError, ValueError):
        return False


def is_int(value):
    try:
        int(value)
        return True
    except (TypeError, ValueError):
        return False


def parse_date(value):
    """Parse YYYY-MM-DD into a date or None if invalid."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def total_bill(consult, treatment, medicine, other):
    """Add the four parts of a bill together."""
    return round(
        (float(consult or 0) + float(treatment or 0) + float(medicine or 0) + float(other or 0)), 2
    )


def get_species_tone(species):
    """Give each species a soft colour so pet cards look alive."""
    tones = {
        "Dog": "green", "Cat": "blue", "Rabbit": "amber",
        "Bird": "sky", "Hamster": "coral", "Turtle": "mint",
    }
    return tones.get(species, "green")


def external_url(endpoint, **values):
    """Absolute URL for QR codes / safe public links.

    Uses SITE_URL when configured (deployment), otherwise builds the URL
    from the current request.
    """
    if Config.SITE_URL:
        path = url_for(endpoint, **values)
        return Config.SITE_URL + path
    return url_for(endpoint, _external=True, **values)


# ---------------------------------------------------------------------
# 3. AUTHENTICATION
# ---------------------------------------------------------------------
def login_required(view):
    """Decorator: if nobody is logged in, send them to the login page."""
    from functools import wraps

    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    # Already logged in? Go straight to the dashboard.
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        user = db.query_one(
            "SELECT user_id, username, password_hash, full_name, role "
            "FROM users WHERE LOWER(username) = LOWER(:u)",
            {"u": username},
        )

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            # "Remember me" makes the session last 30 days
            if request.form.get("remember"):
                session.permanent = True
            log.info("Staff login: %s", user["username"])
            flash(f"Welcome back, {user['full_name']}. 🐾", "success")
            return redirect(url_for("dashboard"))
        else:
            log.warning("Failed login attempt for username: %s", username)
            flash("Incorrect username or password. Please try again.", "error")

    return render_template("login.html", title="Staff Login")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out. See you soon!", "success")
    return redirect(url_for("login"))


@app.context_processor
def inject_globals():
    """Make a few things available on every page."""
    return {
        "current_user": {
            "full_name": session.get("full_name", ""),
            "username": session.get("username", ""),
            "role": session.get("role", ""),
        },
        "hospital": {
            "name": Config.HOSPITAL_NAME,
            "tagline": Config.HOSPITAL_TAGLINE,
            "address": Config.HOSPITAL_ADDRESS,
            "phone": Config.HOSPITAL_PHONE,
            "email": Config.HOSPITAL_EMAIL,
            "hours": Config.HOSPITAL_HOURS,
            "founded": Config.HOSPITAL_FOUNDED,
        },
        "now": datetime.now(),
        "money": money,
        "pet_age": pet_age,
        "format_date": format_date,
    }


# ---------------------------------------------------------------------
# 4. PUBLIC WEBSITE
# ---------------------------------------------------------------------
@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    try:
        facilities = db.query("SELECT * FROM facilities ORDER BY facility_id")
        vets = db.query("SELECT * FROM veterinarians ORDER BY vet_id")
    except DatabaseUnavailable:
        raise
    return render_template(
        "home.html", title="Veterinary Hospital",
        active="home", facilities=facilities, vets=vets,
    )


@app.route("/services")
def services():
    return render_template("services.html", title="Our Services", active="services")


@app.route("/facilities")
def public_facilities():
    facilities = db.query("SELECT * FROM facilities ORDER BY facility_id")
    return render_template(
        "facilities_public.html", title="Facilities", active="facilities", facilities=facilities
    )


@app.route("/veterinarians/public")
def public_veterinarians():
    vets = db.query("SELECT * FROM veterinarians ORDER BY vet_id")
    return render_template(
        "vets_public.html", title="Our Veterinarians", active="veterinarians", vets=vets
    )


@app.route("/about")
def about():
    try:
        vets = db.query("SELECT * FROM veterinarians ORDER BY vet_id")
        facilities = db.query("SELECT * FROM facilities ORDER BY facility_id")
    except DatabaseUnavailable:
        raise
    return render_template(
        "about.html", title="About", active="about", vets=vets, facilities=facilities
    )


@app.route("/contact")
def contact():
    return render_template("contact.html", title="Contact", active="contact")


@app.route("/pets/<int:pet_id>/public")
def pet_public(pet_id):
    """Safe public page for a pet (linked from its QR code).

    Shows only non-sensitive details - no owner contact information and
    no medical history.
    """
    pet = db.query_one(
        """SELECT p.pet_id, p.name, p.species, p.breed, p.gender, p.date_of_birth,
                  p.weight, p.color, p.vaccination_status, o.name AS owner_name
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id
           WHERE p.pet_id = :id""",
        {"id": pet_id},
    )
    if not pet:
        return render_template(
            "error_public.html", title="Not found",
            code=404, message="We could not find this pet.", reason="notfound",
        ), 404
    return render_template("pet_public.html", title=pet["name"], pet=pet)


# ---------------------------------------------------------------------
# 5. DASHBOARD
# ---------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    stats = {
        "pets": db.query_one("SELECT COUNT(*) AS n FROM pets")["n"],
        "owners": db.query_one("SELECT COUNT(*) AS n FROM owners")["n"],
        "vets": db.query_one("SELECT COUNT(*) AS n FROM veterinarians")["n"],
        "appointments_today": db.query_one(
            "SELECT COUNT(*) AS n FROM appointments WHERE appointment_date = TRUNC(SYSDATE)"
        )["n"],
        "medicines": db.query_one(
            "SELECT COUNT(*) AS n FROM medicines WHERE quantity > 0"
        )["n"],
        "pending_bills": db.query_one(
            "SELECT COUNT(*) AS n FROM bills WHERE payment_status = 'Pending'"
        )["n"],
        "pending_amount": db.query_one(
            "SELECT COALESCE(SUM(total), 0) AS n FROM bills WHERE payment_status = 'Pending'"
        )["n"],
        "revenue_today": db.query_one(
            "SELECT COALESCE(SUM(total), 0) AS n FROM bills "
            "WHERE payment_status = 'Paid' AND bill_date = TRUNC(SYSDATE)"
        )["n"],
    }

    today_appointments = db.query(
        """SELECT a.appointment_id, a.appointment_time, a.reason, a.status,
                  p.name AS pet_name, p.species, o.name AS owner_name, v.name AS vet_name
           FROM appointments a
           JOIN pets p          ON a.pet_id = p.pet_id
           JOIN owners o        ON a.owner_id = o.owner_id
           JOIN veterinarians v ON a.vet_id = v.vet_id
           WHERE a.appointment_date = TRUNC(SYSDATE)
           ORDER BY a.appointment_time"""
    )

    recent_patients = db.query(
        """SELECT m.record_id, m.visit_date, m.diagnosis, m.weight, m.temperature,
                  p.pet_id, p.name AS pet_name, p.species, o.name AS owner_name, v.name AS vet_name
           FROM medical_records m
           JOIN pets p          ON m.pet_id = p.pet_id
           JOIN owners o        ON p.owner_id = o.owner_id
           JOIN veterinarians v ON m.vet_id = v.vet_id
           ORDER BY m.visit_date DESC
           FETCH FIRST 6 ROWS ONLY"""
    )

    return render_template(
        "dashboard.html",
        title="Dashboard",
        active="dashboard",
        stats=stats,
        today_appointments=today_appointments,
        recent_patients=recent_patients,
    )


# ---------------------------------------------------------------------
# 6. OWNERS
# ---------------------------------------------------------------------
@app.route("/owners")
@login_required
def owners():
    q = (request.args.get("q") or "").strip()
    if q:
        rows = db.query(
            """SELECT * FROM owners
               WHERE LOWER(name) LIKE LOWER(:q)
                  OR phone LIKE :q2
                  OR LOWER(email) LIKE LOWER(:q3)
               ORDER BY name""",
            {"q": f"%{q}%", "q2": f"%{q}%", "q3": f"%{q}%"},
        )
    else:
        rows = db.query("SELECT * FROM owners ORDER BY name")
    return render_template("owners.html", title="Owners", active="owners", owners=rows, q=q)


@app.route("/owners/new", methods=["GET", "POST"])
@login_required
def owner_new():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        address = (request.form.get("address") or "").strip()
        emergency = (request.form.get("emergency_contact") or "").strip()

        if not name:
            flash("Please enter the owner's name.", "error")
        elif not phone:
            flash("Please enter a phone number.", "error")
        elif not is_phone(phone):
            flash("Please enter a valid 10-digit mobile number.", "error")
        elif email and not is_email(email):
            flash("Please enter a valid email address.", "error")
        elif db.query_one("SELECT owner_id FROM owners WHERE phone = :p", {"p": phone}):
            flash("An owner with this phone number already exists.", "error")
        else:
            db.execute(
                """INSERT INTO owners (name, phone, email, address, emergency_contact)
                   VALUES (:name, :phone, :email, :address, :emergency)""",
                {"name": name, "phone": phone, "email": email or None,
                 "address": address or None, "emergency": emergency or None},
            )
            flash(f"Owner '{name}' registered successfully!", "success")
            return redirect(url_for("owners"))
    return render_template("owner_form.html", title="Register Owner", active="owners", owner=None)


@app.route("/owners/<int:owner_id>/edit", methods=["GET", "POST"])
@login_required
def owner_edit(owner_id):
    owner = db.query_one("SELECT * FROM owners WHERE owner_id = :id", {"id": owner_id})
    if not owner:
        flash("Owner not found.", "error")
        return redirect(url_for("owners"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        address = (request.form.get("address") or "").strip()
        emergency = (request.form.get("emergency_contact") or "").strip()

        if not name or not phone:
            flash("Name and phone are required.", "error")
        elif not is_phone(phone):
            flash("Please enter a valid 10-digit mobile number.", "error")
        elif email and not is_email(email):
            flash("Please enter a valid email address.", "error")
        elif db.query_one(
            "SELECT owner_id FROM owners WHERE phone = :p AND owner_id != :id",
            {"p": phone, "id": owner_id},
        ):
            flash("Another owner already uses this phone number.", "error")
        else:
            db.execute(
                """UPDATE owners
                   SET name = :name, phone = :phone, email = :email,
                       address = :address, emergency_contact = :emergency
                   WHERE owner_id = :id""",
                {"name": name, "phone": phone, "email": email or None,
                 "address": address or None, "emergency": emergency or None, "id": owner_id},
            )
            flash("Owner updated successfully!", "success")
            return redirect(url_for("owner_profile", owner_id=owner_id))
    return render_template("owner_form.html", title="Edit Owner", active="owners", owner=owner)


@app.route("/owners/<int:owner_id>")
@login_required
def owner_profile(owner_id):
    owner = db.query_one("SELECT * FROM owners WHERE owner_id = :id", {"id": owner_id})
    if not owner:
        flash("Owner not found.", "error")
        return redirect(url_for("owners"))
    pets = db.query(
        """SELECT * FROM pets WHERE owner_id = :id ORDER BY name""", {"id": owner_id}
    )
    return render_template(
        "owner_profile.html", title=owner["name"], active="owners",
        owner=owner, pets=pets,
    )


@app.route("/owners/<int:owner_id>/delete", methods=["POST"])
@login_required
def owner_delete(owner_id):
    db.execute("DELETE FROM owners WHERE owner_id = :id", {"id": owner_id})
    flash("Owner deleted (their pets were deleted too).", "success")
    return redirect(url_for("owners"))


# ---------------------------------------------------------------------
# 7. PETS
# ---------------------------------------------------------------------
@app.route("/pets")
@login_required
def pets():
    q = (request.args.get("q") or "").strip()
    species = request.args.get("species") or ""
    base = """SELECT p.pet_id, p.name, p.species, p.breed, p.gender, p.date_of_birth,
                     p.weight, p.color, p.vaccination_status, o.name AS owner_name
              FROM pets p JOIN owners o ON p.owner_id = o.owner_id
              WHERE (:q IS NULL OR LOWER(p.name) LIKE LOWER(:q)
                     OR LOWER(p.breed) LIKE LOWER(:q2)
                     OR LOWER(o.name) LIKE LOWER(:q3))
                AND (:sp IS NULL OR p.species = :sp)
              ORDER BY p.name"""
    params = {"q": f"%{q}%" if q else None, "q2": f"%{q}%" if q else None,
              "q3": f"%{q}%" if q else None, "sp": species or None}
    rows = db.query(base, params)
    return render_template(
        "pets.html", title="Pets", active="pets", pets=rows,
        q=q, species=species, species_list=SPECIES_LIST,
    )


@app.route("/pets/new", methods=["GET", "POST"])
@login_required
def pet_new():
    owners = db.query("SELECT owner_id, name FROM owners ORDER BY name")
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        species = request.form.get("species") or ""
        breed = (request.form.get("breed") or "").strip()
        gender = request.form.get("gender") or ""
        dob = parse_date(request.form.get("date_of_birth"))
        weight = request.form.get("weight")
        color = (request.form.get("color") or "").strip()
        owner_id = request.form.get("owner_id")
        vaccination = (request.form.get("vaccination_status") or "").strip()

        if not name:
            flash("Please enter the pet's name.", "error")
        elif species not in SPECIES_LIST:
            flash("Please choose a valid species.", "error")
        elif gender not in ("M", "F"):
            flash("Please choose the pet's gender.", "error")
        elif not dob:
            flash("Please enter a valid date of birth.", "error")
        elif dob > datetime.today().date():
            flash("Date of birth cannot be in the future.", "error")
        elif not is_int(owner_id) or not db.query_one(
            "SELECT owner_id FROM owners WHERE owner_id = :id", {"id": int(owner_id or 0)}
        ):
            flash("Please choose a valid owner.", "error")
        elif weight and not is_positive_number(weight):
            flash("Weight must be a positive number.", "error")
        else:
            db.execute(
                """INSERT INTO pets (name, species, breed, gender, date_of_birth,
                                     weight, color, owner_id, vaccination_status)
                   VALUES (:name, :species, :breed, :gender, :dob, :weight,
                           :color, :owner_id, :vaccination)""",
                {"name": name, "species": species, "breed": breed or None,
                 "gender": gender, "dob": dob, "weight": float(weight) if weight else None,
                 "color": color or None, "owner_id": int(owner_id),
                 "vaccination": vaccination or "Up to date"},
            )
            new_id = db.last_inserted_id("pets", "pet_id")
            flash(f"{name} ({species}) registered successfully!", "success")
            return redirect(url_for("pet_profile", pet_id=new_id))
    return render_template("pet_form.html", title="Register Pet", active="pets",
                           pet=None, owners=owners, species_list=SPECIES_LIST)


@app.route("/pets/<int:pet_id>")
@login_required
def pet_profile(pet_id):
    pet = db.query_one(
        """SELECT p.*, o.name AS owner_name, o.phone AS owner_phone, o.email AS owner_email,
                  o.address AS owner_address
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id
           WHERE p.pet_id = :id""",
        {"id": pet_id},
    )
    if not pet:
        flash("Pet not found.", "error")
        return redirect(url_for("pets"))

    records = db.query(
        """SELECT m.*, v.name AS vet_name FROM medical_records m
           JOIN veterinarians v ON m.vet_id = v.vet_id
           WHERE m.pet_id = :id ORDER BY m.visit_date DESC""",
        {"id": pet_id},
    )
    appointments = db.query(
        """SELECT a.*, v.name AS vet_name FROM appointments a
           JOIN veterinarians v ON a.vet_id = v.vet_id
           WHERE a.pet_id = :id ORDER BY a.appointment_date DESC""",
        {"id": pet_id},
    )
    treatments = db.query(
        """SELECT t.*, v.name AS vet_name FROM treatments t
           JOIN veterinarians v ON t.vet_id = v.vet_id
           WHERE t.pet_id = :id ORDER BY t.treatment_date DESC""",
        {"id": pet_id},
    )
    bills = db.query(
        """SELECT * FROM bills WHERE pet_id = :id ORDER BY bill_date DESC""", {"id": pet_id}
    )
    return render_template(
        "pet_profile.html", title=pet["name"], active="pets", pet=pet,
        records=records, appointments=appointments, treatments=treatments, bills=bills,
    )


@app.route("/pets/<int:pet_id>/edit", methods=["GET", "POST"])
@login_required
def pet_edit(pet_id):
    pet = db.query_one("SELECT * FROM pets WHERE pet_id = :id", {"id": pet_id})
    if not pet:
        flash("Pet not found.", "error")
        return redirect(url_for("pets"))
    owners = db.query("SELECT owner_id, name FROM owners ORDER BY name")

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        species = request.form.get("species") or ""
        breed = (request.form.get("breed") or "").strip()
        gender = request.form.get("gender") or ""
        dob = parse_date(request.form.get("date_of_birth"))
        weight = request.form.get("weight")
        color = (request.form.get("color") or "").strip()
        owner_id = request.form.get("owner_id")
        vaccination = (request.form.get("vaccination_status") or "").strip()

        if not name or species not in SPECIES_LIST or gender not in ("M", "F"):
            flash("Please fill in the name, species and gender correctly.", "error")
        elif not dob:
            flash("Please enter a valid date of birth.", "error")
        elif not is_int(owner_id) or not db.query_one(
            "SELECT owner_id FROM owners WHERE owner_id = :id", {"id": int(owner_id or 0)}
        ):
            flash("Please choose a valid owner.", "error")
        else:
            db.execute(
                """UPDATE pets SET name = :name, species = :species, breed = :breed,
                        gender = :gender, date_of_birth = :dob, weight = :weight,
                        color = :color, owner_id = :owner_id, vaccination_status = :vaccination
                   WHERE pet_id = :id""",
                {"name": name, "species": species, "breed": breed or None,
                 "gender": gender, "dob": dob, "weight": float(weight) if weight else None,
                 "color": color or None, "owner_id": int(owner_id),
                 "vaccination": vaccination or "Up to date", "id": pet_id},
            )
            flash("Pet updated successfully!", "success")
            return redirect(url_for("pet_profile", pet_id=pet_id))
    return render_template("pet_form.html", title="Edit Pet", active="pets",
                           pet=pet, owners=owners, species_list=SPECIES_LIST)


@app.route("/pets/<int:pet_id>/delete", methods=["POST"])
@login_required
def pet_delete(pet_id):
    db.execute("DELETE FROM pets WHERE pet_id = :id", {"id": pet_id})
    flash("Pet record deleted.", "success")
    return redirect(url_for("pets"))


# ---------------------------------------------------------------------
# 8. VETERINARIANS
# ---------------------------------------------------------------------
@app.route("/veterinarians")
@login_required
def veterinarians():
    q = (request.args.get("q") or "").strip()
    if q:
        rows = db.query(
            """SELECT * FROM veterinarians
               WHERE LOWER(name) LIKE LOWER(:q) OR LOWER(specialization) LIKE LOWER(:q2)
               ORDER BY vet_id""",
            {"q": f"%{q}%", "q2": f"%{q}%"},
        )
    else:
        rows = db.query("SELECT * FROM veterinarians ORDER BY vet_id")
    return render_template(
        "veterinarians.html", title="Veterinarians", active="veterinarians", vets=rows, q=q
    )


@app.route("/veterinarians/new", methods=["GET", "POST"])
@login_required
def vet_new():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        role = (request.form.get("role") or "").strip()
        specialization = request.form.get("specialization") or ""
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        availability = request.form.get("availability") or ""
        experience = request.form.get("experience")
        bio = (request.form.get("bio") or "").strip()

        if not name or not specialization or not phone:
            flash("Name, specialization and phone are required.", "error")
        elif not is_phone(phone):
            flash("Please enter a valid phone number.", "error")
        elif availability not in ("Available", "Busy", "On Leave"):
            flash("Please choose a valid availability.", "error")
        elif not is_int(experience) or int(experience or 0) < 0:
            flash("Experience must be a positive number of years.", "error")
        elif db.query_one("SELECT vet_id FROM veterinarians WHERE phone = :p", {"p": phone}):
            flash("A veterinarian with this phone already exists.", "error")
        else:
            db.execute(
                """INSERT INTO veterinarians (name, role, specialization, phone, email, availability, experience, bio)
                   VALUES (:name, :role, :sp, :phone, :email, :avail, :exp, :bio)""",
                {"name": name, "role": role or None, "sp": specialization, "phone": phone,
                 "email": email or None, "avail": availability, "exp": int(experience),
                 "bio": bio or None},
            )
            flash(f"{name} added to the veterinary team!", "success")
            return redirect(url_for("veterinarians"))
    return render_template(
        "vet_form.html", title="Add Veterinarian", active="veterinarians",
        vet=None, specializations=VET_SPECIALIZATIONS,
    )


@app.route("/veterinarians/<int:vet_id>/edit", methods=["GET", "POST"])
@login_required
def vet_edit(vet_id):
    vet = db.query_one("SELECT * FROM veterinarians WHERE vet_id = :id", {"id": vet_id})
    if not vet:
        flash("Veterinarian not found.", "error")
        return redirect(url_for("veterinarians"))
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        role = (request.form.get("role") or "").strip()
        specialization = request.form.get("specialization") or ""
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        availability = request.form.get("availability") or ""
        experience = request.form.get("experience")
        bio = (request.form.get("bio") or "").strip()

        if not name or not specialization or not phone:
            flash("Name, specialization and phone are required.", "error")
        elif not is_phone(phone):
            flash("Please enter a valid phone number.", "error")
        elif availability not in ("Available", "Busy", "On Leave"):
            flash("Please choose a valid availability.", "error")
        else:
            db.execute(
                """UPDATE veterinarians SET name = :name, role = :role,
                        specialization = :sp, phone = :phone, email = :email,
                        availability = :avail, experience = :exp, bio = :bio
                   WHERE vet_id = :id""",
                {"name": name, "role": role or None, "sp": specialization,
                 "phone": phone, "email": email or None, "avail": availability,
                 "exp": int(experience or 0), "bio": bio or None, "id": vet_id},
            )
            flash("Veterinarian updated successfully!", "success")
            return redirect(url_for("veterinarians"))
    return render_template(
        "vet_form.html", title="Edit Veterinarian", active="veterinarians",
        vet=vet, specializations=VET_SPECIALIZATIONS,
    )


@app.route("/veterinarians/<int:vet_id>/delete", methods=["POST"])
@login_required
def vet_delete(vet_id):
    db.execute("DELETE FROM veterinarians WHERE vet_id = :id", {"id": vet_id})
    flash("Veterinarian removed.", "success")
    return redirect(url_for("veterinarians"))


# ---------------------------------------------------------------------
# 9. APPOINTMENTS
# ---------------------------------------------------------------------
@app.route("/appointments")
@login_required
def appointments():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status") or ""
    base = """SELECT a.appointment_id, a.pet_id, a.appointment_date, a.appointment_time, a.reason, a.status,
                     p.name AS pet_name, p.species, o.name AS owner_name, v.name AS vet_name
              FROM appointments a
              JOIN pets p          ON a.pet_id = p.pet_id
              JOIN owners o        ON a.owner_id = o.owner_id
              JOIN veterinarians v ON a.vet_id = v.vet_id
              WHERE (:q IS NULL OR LOWER(p.name) LIKE LOWER(:q) OR LOWER(o.name) LIKE LOWER(:q2)
                     OR LOWER(v.name) LIKE LOWER(:q3))
                AND (:st IS NULL OR a.status = :st)
              ORDER BY a.appointment_date DESC, a.appointment_time"""
    params = {"q": f"%{q}%" if q else None, "q2": f"%{q}%" if q else None,
              "q3": f"%{q}%" if q else None, "st": status or None}
    rows = db.query(base, params)
    return render_template(
        "appointments.html", title="Appointments", active="appointments",
        appointments=rows, q=q, status=status, statuses=APPOINTMENT_STATUSES,
    )


@app.route("/appointments/new", methods=["GET", "POST"])
@login_required
def appointment_new():
    pets_list = db.query(
        """SELECT p.pet_id, p.name AS pet_name, p.species, o.name AS owner_name, o.owner_id
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id ORDER BY p.name"""
    )
    vets = db.query("SELECT vet_id, name, specialization FROM veterinarians ORDER BY vet_id")

    if request.method == "POST":
        pet_id = request.form.get("pet_id")
        vet_id = request.form.get("vet_id")
        appt_date = parse_date(request.form.get("appointment_date"))
        appt_time = (request.form.get("appointment_time") or "").strip()
        reason = (request.form.get("reason") or "").strip()
        status = request.form.get("status") or "Scheduled"

        pet = db.query_one(
            "SELECT pet_id, owner_id FROM pets WHERE pet_id = :id", {"id": int(pet_id or 0)}
        ) if is_int(pet_id) else None
        vet = db.query_one(
            "SELECT vet_id FROM veterinarians WHERE vet_id = :id", {"id": int(vet_id or 0)}
        ) if is_int(vet_id) else None

        if not pet or not vet:
            flash("Please choose a valid pet and veterinarian.", "error")
        elif not appt_date:
            flash("Please enter a valid appointment date.", "error")
        elif not re.match(r"^\d{2}:\d{2}$", appt_time):
            flash("Please enter a valid time in HH:MM format.", "error")
        elif status not in APPOINTMENT_STATUSES:
            flash("Please choose a valid status.", "error")
        elif appt_date < datetime.today().date() and status in ("Scheduled", "Waiting"):
            flash("You cannot schedule an appointment in the past.", "error")
        elif db.query_one(
            """SELECT appointment_id FROM appointments
               WHERE vet_id = :v AND appointment_date = :d AND appointment_time = :t
                 AND status IN ('Scheduled', 'Waiting')""",
            {"v": vet["vet_id"], "d": appt_date, "t": appt_time},
        ):
            flash("That veterinarian is already booked at this time.", "error")
        else:
            db.execute(
                """INSERT INTO appointments (pet_id, owner_id, vet_id, appointment_date,
                                             appointment_time, reason, status)
                   VALUES (:pet, :owner, :vet, :d, :t, :reason, :status)""",
                {"pet": pet["pet_id"], "owner": pet["owner_id"], "vet": vet["vet_id"],
                 "d": appt_date, "t": appt_time, "reason": reason or None, "status": status},
            )
            flash("Appointment booked successfully!", "success")
            return redirect(url_for("appointments"))
    return render_template(
        "appointment_form.html", title="Book Appointment", active="appointments",
        appointment=None, pets=pets_list, vets=vets, statuses=APPOINTMENT_STATUSES,
    )


@app.route("/appointments/<int:appt_id>/edit", methods=["GET", "POST"])
@login_required
def appointment_edit(appt_id):
    appointment = db.query_one(
        """SELECT a.*, p.name AS pet_name, p.species, o.name AS owner_name, v.name AS vet_name
           FROM appointments a
           JOIN pets p ON a.pet_id = p.pet_id
           JOIN owners o ON a.owner_id = o.owner_id
           JOIN veterinarians v ON a.vet_id = v.vet_id
           WHERE a.appointment_id = :id""",
        {"id": appt_id},
    )
    if not appointment:
        flash("Appointment not found.", "error")
        return redirect(url_for("appointments"))

    pets_list = db.query(
        """SELECT p.pet_id, p.name AS pet_name, p.species, o.name AS owner_name, o.owner_id
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id ORDER BY p.name"""
    )
    vets = db.query("SELECT vet_id, name, specialization FROM veterinarians ORDER BY vet_id")

    if request.method == "POST":
        pet_id = request.form.get("pet_id")
        vet_id = request.form.get("vet_id")
        appt_date = parse_date(request.form.get("appointment_date"))
        appt_time = (request.form.get("appointment_time") or "").strip()
        reason = (request.form.get("reason") or "").strip()
        status = request.form.get("status") or "Scheduled"

        pet = db.query_one(
            "SELECT pet_id, owner_id FROM pets WHERE pet_id = :id", {"id": int(pet_id or 0)}
        ) if is_int(pet_id) else None
        vet = db.query_one(
            "SELECT vet_id FROM veterinarians WHERE vet_id = :id", {"id": int(vet_id or 0)}
        ) if is_int(vet_id) else None

        if not pet or not vet:
            flash("Please choose a valid pet and veterinarian.", "error")
        elif not appt_date or not re.match(r"^\d{2}:\d{2}$", appt_time):
            flash("Please enter a valid date and time.", "error")
        elif status not in APPOINTMENT_STATUSES:
            flash("Please choose a valid status.", "error")
        else:
            db.execute(
                """UPDATE appointments SET pet_id = :pet, owner_id = :owner, vet_id = :vet,
                        appointment_date = :d, appointment_time = :t, reason = :reason, status = :status
                   WHERE appointment_id = :id""",
                {"pet": pet["pet_id"], "owner": pet["owner_id"], "vet": vet["vet_id"],
                 "d": appt_date, "t": appt_time, "reason": reason or None,
                 "status": status, "id": appt_id},
            )
            flash("Appointment updated successfully!", "success")
            return redirect(url_for("appointments"))
    return render_template(
        "appointment_form.html", title="Edit Appointment", active="appointments",
        appointment=appointment, pets=pets_list, vets=vets, statuses=APPOINTMENT_STATUSES,
    )


@app.route("/appointments/<int:appt_id>/status", methods=["POST"])
@login_required
def appointment_status(appt_id):
    new_status = request.form.get("status")
    if new_status in APPOINTMENT_STATUSES:
        db.execute(
            "UPDATE appointments SET status = :s WHERE appointment_id = :id",
            {"s": new_status, "id": appt_id},
        )
        flash(f"Appointment marked as {new_status}.", "success")
    return redirect(url_for("appointments"))


@app.route("/appointments/<int:appt_id>/delete", methods=["POST"])
@login_required
def appointment_delete(appt_id):
    db.execute("DELETE FROM appointments WHERE appointment_id = :id", {"id": appt_id})
    flash("Appointment deleted.", "success")
    return redirect(url_for("appointments"))


# ---------------------------------------------------------------------
# 10. MEDICAL RECORDS
# ---------------------------------------------------------------------
@app.route("/medical-records")
@login_required
def medical_records():
    rows = db.query(
        """SELECT m.*, p.name AS pet_name, p.species, o.name AS owner_name, v.name AS vet_name
           FROM medical_records m
           JOIN pets p          ON m.pet_id = p.pet_id
           JOIN owners o        ON p.owner_id = o.owner_id
           JOIN veterinarians v ON m.vet_id = v.vet_id
           ORDER BY m.visit_date DESC"""
    )
    return render_template(
        "medical_records.html", title="Medical Records", active="medical_records", records=rows
    )


@app.route("/medical-records/new", methods=["GET", "POST"])
@login_required
def medical_record_new():
    pets_list = db.query(
        """SELECT p.pet_id, p.name AS pet_name, p.species, o.name AS owner_name
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id ORDER BY p.name"""
    )
    vets = db.query("SELECT vet_id, name FROM veterinarians ORDER BY vet_id")

    if request.method == "POST":
        pet_id = request.form.get("pet_id")
        vet_id = request.form.get("vet_id")
        visit_date = parse_date(request.form.get("visit_date"))
        symptoms = (request.form.get("symptoms") or "").strip()
        diagnosis = (request.form.get("diagnosis") or "").strip()
        treatment = (request.form.get("treatment") or "").strip()
        notes = (request.form.get("notes") or "").strip()
        weight = request.form.get("weight")
        temperature = request.form.get("temperature")
        follow_up = parse_date(request.form.get("follow_up_date"))

        pet = db.query_one(
            "SELECT pet_id FROM pets WHERE pet_id = :id", {"id": int(pet_id or 0)}
        ) if is_int(pet_id) else None
        vet = db.query_one(
            "SELECT vet_id FROM veterinarians WHERE vet_id = :id", {"id": int(vet_id or 0)}
        ) if is_int(vet_id) else None

        if not pet or not vet:
            flash("Please choose a valid pet and veterinarian.", "error")
        elif not visit_date:
            flash("Please enter a valid visit date.", "error")
        elif not symptoms or not diagnosis:
            flash("Symptoms and diagnosis are required.", "error")
        elif weight and not is_positive_number(weight):
            flash("Weight must be a positive number.", "error")
        elif temperature and (not is_positive_number(temperature) or float(temperature) > 45):
            flash("Temperature must be a sensible number (max 45).", "error")
        else:
            db.execute(
                """INSERT INTO medical_records (pet_id, vet_id, visit_date, symptoms, diagnosis,
                                                treatment, notes, weight, temperature, follow_up_date)
                   VALUES (:pet, :vet, :d, :sym, :diag, :tr, :notes, :w, :t, :fu)""",
                {"pet": pet["pet_id"], "vet": vet["vet_id"], "d": visit_date,
                 "sym": symptoms, "diag": diagnosis, "tr": treatment or None,
                 "notes": notes or None, "w": float(weight) if weight else None,
                 "t": float(temperature) if temperature else None, "fu": follow_up},
            )
            flash("Medical record added!", "success")
            return redirect(url_for("medical_records"))
    return render_template(
        "medical_record_form.html", title="Add Medical Record", active="medical_records",
        record=None, pets=pets_list, vets=vets,
    )


@app.route("/medical-records/<int:record_id>/delete", methods=["POST"])
@login_required
def medical_record_delete(record_id):
    db.execute("DELETE FROM medical_records WHERE record_id = :id", {"id": record_id})
    flash("Medical record deleted.", "success")
    return redirect(url_for("medical_records"))


# ---------------------------------------------------------------------
# 11. TREATMENTS
# ---------------------------------------------------------------------
@app.route("/treatments")
@login_required
def treatments():
    rows = db.query(
        """SELECT t.*, p.name AS pet_name, p.species, o.name AS owner_name, v.name AS vet_name
           FROM treatments t
           JOIN pets p          ON t.pet_id = p.pet_id
           JOIN owners o        ON p.owner_id = o.owner_id
           JOIN veterinarians v ON t.vet_id = v.vet_id
           ORDER BY t.treatment_date DESC"""
    )
    return render_template(
        "treatments.html", title="Treatments", active="treatments", treatments=rows
    )


@app.route("/treatments/new", methods=["GET", "POST"])
@login_required
def treatment_new():
    pets_list = db.query(
        """SELECT p.pet_id, p.name AS pet_name, p.species, o.name AS owner_name
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id ORDER BY p.name"""
    )
    vets = db.query("SELECT vet_id, name FROM veterinarians ORDER BY vet_id")

    if request.method == "POST":
        pet_id = request.form.get("pet_id")
        vet_id = request.form.get("vet_id")
        diagnosis = (request.form.get("diagnosis") or "").strip()
        description = (request.form.get("description") or "").strip()
        treatment_date = parse_date(request.form.get("treatment_date"))
        cost = request.form.get("cost")
        notes = (request.form.get("notes") or "").strip()

        pet = db.query_one(
            "SELECT pet_id FROM pets WHERE pet_id = :id", {"id": int(pet_id or 0)}
        ) if is_int(pet_id) else None
        vet = db.query_one(
            "SELECT vet_id FROM veterinarians WHERE vet_id = :id", {"id": int(vet_id or 0)}
        ) if is_int(vet_id) else None

        if not pet or not vet:
            flash("Please choose a valid pet and veterinarian.", "error")
        elif not treatment_date:
            flash("Please enter a valid treatment date.", "error")
        elif not description:
            flash("Please describe the treatment.", "error")
        elif not is_positive_number(cost):
            flash("Cost must be a positive number.", "error")
        else:
            db.execute(
                """INSERT INTO treatments (pet_id, vet_id, diagnosis, description,
                                           treatment_date, cost, notes)
                   VALUES (:p_pet, :p_vet, :p_diag, :p_desc, :p_date, :p_cost, :p_notes)""",
                {"p_pet": pet["pet_id"], "p_vet": vet["vet_id"], "p_diag": diagnosis or None,
                 "p_desc": description, "p_date": treatment_date, "p_cost": float(cost),
                 "p_notes": notes or None},
            )
            flash("Treatment recorded!", "success")
            return redirect(url_for("treatments"))
    return render_template(
        "treatment_form.html", title="Add Treatment", active="treatments",
        treatment=None, pets=pets_list, vets=vets,
    )


@app.route("/treatments/<int:treatment_id>/delete", methods=["POST"])
@login_required
def treatment_delete(treatment_id):
    db.execute("DELETE FROM treatments WHERE treatment_id = :id", {"id": treatment_id})
    flash("Treatment record deleted.", "success")
    return redirect(url_for("treatments"))


# ---------------------------------------------------------------------
# 12. MEDICINES
# ---------------------------------------------------------------------
def medicine_stock_level(quantity):
    """Return ('level', 'label') for the stock status badge."""
    if quantity <= 0:
        return ("out", "Out of Stock")
    if quantity < 20:
        return ("low", "Low Stock")
    return ("ok", "In Stock")


@app.route("/medicines")
@login_required
def medicines():
    q = (request.args.get("q") or "").strip()
    rows = db.query(
        """SELECT * FROM medicines
           WHERE (:q IS NULL OR LOWER(name) LIKE LOWER(:q) OR LOWER(category) LIKE LOWER(:q2))
           ORDER BY name""",
        {"q": f"%{q}%" if q else None, "q2": f"%{q}%" if q else None},
    )
    return render_template("medicines.html", title="Medicines", active="medicines",
                           medicines=rows, q=q)


@app.route("/medicines/new", methods=["GET", "POST"])
@login_required
def medicine_new():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        category = (request.form.get("category") or "").strip()
        quantity = request.form.get("quantity")
        unit = (request.form.get("unit") or "").strip()
        price = request.form.get("price")
        expiry = parse_date(request.form.get("expiry_date"))
        supplier = (request.form.get("supplier") or "").strip()

        if not name or not category or not unit:
            flash("Name, category and unit are required.", "error")
        elif not is_int(quantity) or int(quantity) < 0:
            flash("Quantity must be zero or more.", "error")
        elif not is_positive_number(price):
            flash("Price must be a positive number.", "error")
        elif not expiry:
            flash("Please enter a valid expiry date.", "error")
        elif db.query_one("SELECT medicine_id FROM medicines WHERE name = :n", {"n": name}):
            flash("A medicine with this name already exists.", "error")
        else:
            db.execute(
                """INSERT INTO medicines (name, category, quantity, unit, price, expiry_date, supplier)
                   VALUES (:name, :cat, :qty, :unit, :price, :exp, :sup)""",
                {"name": name, "cat": category, "qty": int(quantity), "unit": unit,
                 "price": float(price), "exp": expiry, "sup": supplier or None},
            )
            flash("Medicine added to inventory!", "success")
            return redirect(url_for("medicines"))
    return render_template("medicine_form.html", title="Add Medicine", active="medicines",
                           medicine=None)


@app.route("/medicines/<int:medicine_id>/edit", methods=["GET", "POST"])
@login_required
def medicine_edit(medicine_id):
    medicine = db.query_one("SELECT * FROM medicines WHERE medicine_id = :id", {"id": medicine_id})
    if not medicine:
        flash("Medicine not found.", "error")
        return redirect(url_for("medicines"))
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        category = (request.form.get("category") or "").strip()
        quantity = request.form.get("quantity")
        unit = (request.form.get("unit") or "").strip()
        price = request.form.get("price")
        expiry = parse_date(request.form.get("expiry_date"))
        supplier = (request.form.get("supplier") or "").strip()

        if not name or not category or not unit:
            flash("Name, category and unit are required.", "error")
        elif not is_int(quantity) or int(quantity) < 0:
            flash("Quantity must be zero or more.", "error")
        elif not is_positive_number(price):
            flash("Price must be a positive number.", "error")
        elif not expiry:
            flash("Please enter a valid expiry date.", "error")
        else:
            db.execute(
                """UPDATE medicines SET name = :name, category = :cat, quantity = :qty,
                        unit = :unit, price = :price, expiry_date = :exp, supplier = :sup
                   WHERE medicine_id = :id""",
                {"name": name, "cat": category, "qty": int(quantity), "unit": unit,
                 "price": float(price), "exp": expiry, "sup": supplier or None, "id": medicine_id},
            )
            flash("Medicine updated!", "success")
            return redirect(url_for("medicines"))
    return render_template("medicine_form.html", title="Edit Medicine", active="medicines",
                           medicine=medicine)


@app.route("/medicines/<int:medicine_id>/stock", methods=["POST"])
@login_required
def medicine_stock(medicine_id):
    change = request.form.get("change")
    if is_int(change):
        db.execute(
            "UPDATE medicines SET quantity = GREATEST(0, quantity + :c) WHERE medicine_id = :id",
            {"c": int(change), "id": medicine_id},
        )
        flash("Stock updated.", "success")
    return redirect(url_for("medicines"))


@app.route("/medicines/<int:medicine_id>/delete", methods=["POST"])
@login_required
def medicine_delete(medicine_id):
    db.execute("DELETE FROM medicines WHERE medicine_id = :id", {"id": medicine_id})
    flash("Medicine removed from inventory.", "success")
    return redirect(url_for("medicines"))


# ---------------------------------------------------------------------
# 13. BILLING
# ---------------------------------------------------------------------
@app.route("/billing")
@login_required
def billing():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status") or ""
    rows = db.query(
        """SELECT b.*, p.name AS pet_name, p.species, o.name AS owner_name
           FROM bills b
           JOIN pets p   ON b.pet_id = p.pet_id
           JOIN owners o ON b.owner_id = o.owner_id
           WHERE (:q IS NULL OR LOWER(p.name) LIKE LOWER(:q) OR LOWER(o.name) LIKE LOWER(:q2))
             AND (:st IS NULL OR b.payment_status = :st)
           ORDER BY b.bill_date DESC""",
        {"q": f"%{q}%" if q else None, "q2": f"%{q}%" if q else None, "st": status or None},
    )
    summary = db.query_one(
        """SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS amount FROM bills
           WHERE payment_status = 'Pending'"""
    )
    return render_template("billing.html", title="Billing", active="billing",
                           bills=rows, q=q, status=status,
                           pending_count=summary["n"], pending_amount=summary["amount"])


@app.route("/billing/new", methods=["GET", "POST"])
@login_required
def bill_new():
    pets_list = db.query(
        """SELECT p.pet_id, p.name AS pet_name, p.species, o.name AS owner_name, o.owner_id
           FROM pets p JOIN owners o ON p.owner_id = o.owner_id ORDER BY p.name"""
    )
    if request.method == "POST":
        pet_id = request.form.get("pet_id")
        appointment_id = request.form.get("appointment_id")
        consult = request.form.get("consultation_fee")
        treatment_charges = request.form.get("treatment_charges")
        medicine_charges = request.form.get("medicine_charges")
        other_charges = request.form.get("other_charges")
        payment_status = request.form.get("payment_status") or "Pending"
        payment_method = request.form.get("payment_method") or ""

        pet = db.query_one(
            "SELECT pet_id, owner_id FROM pets WHERE pet_id = :id", {"id": int(pet_id or 0)}
        ) if is_int(pet_id) else None

        if not pet:
            flash("Please choose a valid pet.", "error")
        elif not all(is_positive_number(x or 0) for x in
                     [consult, treatment_charges, medicine_charges, other_charges]):
            flash("All charge fields must be positive numbers.", "error")
        elif payment_status not in PAYMENT_STATUSES:
            flash("Please choose a valid payment status.", "error")
        elif payment_method and payment_method not in PAYMENT_METHODS:
            flash("Please choose a valid payment method.", "error")
        else:
            total = total_bill(consult, treatment_charges, medicine_charges, other_charges)
            db.execute(
                """INSERT INTO bills (pet_id, owner_id, appointment_id, consultation_fee,
                                      treatment_charges, medicine_charges, other_charges,
                                      total, payment_status, payment_method)
                   VALUES (:pet, :owner, :appt, :c, :t, :m, :o, :total, :st, :method)""",
                {"pet": pet["pet_id"], "owner": pet["owner_id"],
                 "appt": int(appointment_id) if is_int(appointment_id) else None,
                 "c": float(consult or 0), "t": float(treatment_charges or 0),
                 "m": float(medicine_charges or 0), "o": float(other_charges or 0),
                 "total": total, "st": payment_status, "method": payment_method or None},
            )
            bill_id = db.last_inserted_id("bills", "bill_id")
            flash("Bill generated successfully!", "success")
            return redirect(url_for("bill_invoice", bill_id=bill_id))
    return render_template(
        "bill_form.html", title="Generate Bill", active="billing", bill=None, pets=pets_list,
        statuses=PAYMENT_STATUSES, methods=PAYMENT_METHODS,
    )


@app.route("/billing/<int:bill_id>/invoice")
@login_required
def bill_invoice(bill_id):
    bill = db.query_one(
        """SELECT b.*, p.name AS pet_name, p.species, p.breed, p.color, p.date_of_birth,
                  o.name AS owner_name, o.phone AS owner_phone, o.email AS owner_email,
                  o.address AS owner_address, a.appointment_date, v.name AS vet_name
           FROM bills b
           JOIN pets p      ON b.pet_id = p.pet_id
           JOIN owners o    ON b.owner_id = o.owner_id
           LEFT JOIN appointments a ON b.appointment_id = a.appointment_id
           LEFT JOIN veterinarians v ON a.vet_id = v.vet_id
           WHERE b.bill_id = :id""",
        {"id": bill_id},
    )
    if not bill:
        flash("Bill not found.", "error")
        return redirect(url_for("billing"))
    return render_template("invoice.html", title="Invoice", active="billing", bill=bill)


@app.route("/billing/<int:bill_id>/mark-paid", methods=["POST"])
@login_required
def bill_mark_paid(bill_id):
    method = request.form.get("method")
    db.execute(
        "UPDATE bills SET payment_status = 'Paid', payment_method = :m WHERE bill_id = :id",
        {"m": method if method in PAYMENT_METHODS else None, "id": bill_id},
    )
    flash("Bill marked as Paid.", "success")
    return redirect(url_for("billing"))


@app.route("/billing/<int:bill_id>/delete", methods=["POST"])
@login_required
def bill_delete(bill_id):
    db.execute("DELETE FROM bills WHERE bill_id = :id", {"id": bill_id})
    flash("Bill deleted.", "success")
    return redirect(url_for("billing"))


# ---------------------------------------------------------------------
# 14. QR CODES
# ---------------------------------------------------------------------
@app.route("/pets/<int:pet_id>/qrcode")
@login_required
def pet_qrcode(pet_id):
    """QR code that points to the pet's SAFE public profile page."""
    pet = db.query_one("SELECT pet_id, name FROM pets WHERE pet_id = :id", {"id": pet_id})
    if not pet:
        return Response("Not found", status=404)
    data = external_url("pet_public", pet_id=pet["pet_id"])
    return Response(qr_svg(data), mimetype="image/svg+xml")


@app.route("/hospital-qr")
def hospital_qr():
    """Public QR code with safe hospital contact details only."""
    contact = "\n".join([
        Config.HOSPITAL_NAME,
        "Veterinary Hospital",
        Config.HOSPITAL_ADDRESS,
        "Phone: " + Config.HOSPITAL_PHONE,
        "Email: " + Config.HOSPITAL_EMAIL,
    ])
    return Response(qr_svg(contact), mimetype="image/svg+xml")


# ---------------------------------------------------------------------
# 15. FACILITIES (staff view)
# ---------------------------------------------------------------------
@app.route("/facilities/staff")
@login_required
def facilities():
    rows = db.query("SELECT * FROM facilities ORDER BY facility_id")
    return render_template("facilities.html", title="Facilities", active="facilities",
                           facilities=rows)


# ---------------------------------------------------------------------
# 16. REPORTS  (charts always use LIVE database numbers)
# ---------------------------------------------------------------------
def last_months(n=6):
    """Return the last n month keys ('YYYY-MM') and friendly labels."""
    today = datetime.today()
    keys, labels = [], []
    for i in range(n - 1, -1, -1):
        d = today.replace(day=1) - timedelta(days=28 * i)
        keys.append(d.strftime("%Y-%m"))
        labels.append(d.strftime("%b %y"))
    return keys, labels


@app.route("/reports")
@login_required
def reports():
    # 1. Pets by species (bar chart)
    pets_by_species = db.query(
        "SELECT species, COUNT(*) AS n FROM pets GROUP BY species ORDER BY n DESC"
    )
    species_counts = {r["species"]: r["n"] for r in pets_by_species}
    species_data = [
        {"species": s, "count": species_counts.get(s, 0)} for s in SPECIES_LIST
    ]
    max_species = max([d["count"] for d in species_data] or [1]) or 1

    # 2. Appointments per vet
    appts_by_vet = db.query(
        """SELECT v.name AS vet, COUNT(a.appointment_id) AS n
           FROM veterinarians v LEFT JOIN appointments a ON v.vet_id = a.vet_id
           GROUP BY v.name ORDER BY n DESC"""
    )
    max_vet = max([r["n"] for r in appts_by_vet] or [1]) or 1

    # 3. Appointments by month (last 6 months)
    appts_by_month_raw = db.query(
        """SELECT TO_CHAR(appointment_date, 'YYYY-MM') AS ym, COUNT(*) AS n
           FROM appointments GROUP BY TO_CHAR(appointment_date, 'YYYY-MM')"""
    )
    month_map = {r["ym"]: r["n"] for r in appts_by_month_raw}
    month_keys, month_labels = last_months(6)
    month_data = [{"label": lab, "count": month_map.get(key, 0)} for key, lab in zip(month_keys, month_labels)]
    max_month = max([d["count"] for d in month_data] or [1]) or 1

    # 4. Revenue by month (last 6 months, only paid)
    revenue_raw = db.query(
        """SELECT TO_CHAR(bill_date, 'YYYY-MM') AS ym, COALESCE(SUM(total), 0) AS amount
           FROM bills WHERE payment_status = 'Paid'
           GROUP BY TO_CHAR(bill_date, 'YYYY-MM')"""
    )
    revenue_map = {r["ym"]: float(r["amount"]) for r in revenue_raw}
    revenue_data = [
        {"label": lab, "amount": revenue_map.get(key, 0.0)}
        for key, lab in zip(month_keys, month_labels)
    ]
    max_revenue = max([d["amount"] for d in revenue_data] or [1]) or 1

    # 5. Medicine summary
    med_total = db.query_one("SELECT COUNT(*) AS n, COALESCE(SUM(quantity), 0) AS qty FROM medicines")
    med_status = {
        "ok": db.query_one("SELECT COUNT(*) AS n FROM medicines WHERE quantity >= 20")["n"],
        "low": db.query_one("SELECT COUNT(*) AS n FROM medicines WHERE quantity > 0 AND quantity < 20")["n"],
        "out": db.query_one("SELECT COUNT(*) AS n FROM medicines WHERE quantity = 0")["n"],
    }
    expiring_soon = db.query(
        """SELECT name, expiry_date FROM medicines
           WHERE expiry_date BETWEEN TRUNC(SYSDATE) AND TRUNC(SYSDATE) + 60
           ORDER BY expiry_date"""
    )

    # 6. Pending bills
    pending_bills = db.query(
        """SELECT b.bill_id, p.name AS pet_name, o.name AS owner_name, b.total, b.bill_date
           FROM bills b JOIN pets p ON b.pet_id = p.pet_id JOIN owners o ON b.owner_id = o.owner_id
           WHERE b.payment_status = 'Pending' ORDER BY b.bill_date"""
    )
    pending_total = sum(float(r["total"]) for r in pending_bills)

    # 7. Revenue summary
    revenue_summary = db.query_one(
        """SELECT COUNT(*) AS bills, COALESCE(SUM(total), 0) AS total,
                  COALESCE(AVG(total), 0) AS avg_bill
           FROM bills WHERE payment_status = 'Paid'"""
    )
    revenue_by_method = db.query(
        """SELECT COALESCE(payment_method, 'Not set') AS method, SUM(total) AS amount
           FROM bills WHERE payment_status = 'Paid'
           GROUP BY COALESCE(payment_method, 'Not set') ORDER BY amount DESC"""
    )

    # 8. Recent treatment history
    recent_treatments = db.query(
        """SELECT t.treatment_id, p.name AS pet_name, p.species, v.name AS vet_name,
                  t.description, t.cost, t.treatment_date
           FROM treatments t JOIN pets p ON t.pet_id = p.pet_id
           JOIN veterinarians v ON t.vet_id = v.vet_id
           ORDER BY t.treatment_date DESC FETCH FIRST 8 ROWS ONLY"""
    )

    # Totals for the summary cards
    totals = {
        "pets": db.query_one("SELECT COUNT(*) AS n FROM pets")["n"],
        "appointments": db.query_one("SELECT COUNT(*) AS n FROM appointments")["n"],
        "paid_bills": revenue_summary["bills"],
        "revenue": float(revenue_summary["total"]),
        "avg_bill": float(revenue_summary["avg_bill"]),
    }

    return render_template(
        "reports.html", title="Reports", active="reports",
        species_data=species_data, max_species=max_species,
        appts_by_vet=appts_by_vet, max_vet=max_vet,
        month_data=month_data, max_month=max_month,
        revenue_data=revenue_data, max_revenue=max_revenue,
        med_total=med_total, med_status=med_status, expiring_soon=expiring_soon,
        pending_bills=pending_bills, pending_total=pending_total,
        revenue_summary=revenue_summary, revenue_by_method=revenue_by_method,
        recent_treatments=recent_treatments, totals=totals,
    )


# ---------------------------------------------------------------------
# 17. SETTINGS
# ---------------------------------------------------------------------
@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    user = db.query_one(
        "SELECT * FROM users WHERE user_id = :id", {"id": session["user_id"]}
    )
    if request.method == "POST":
        current_pw = request.form.get("current_password") or ""
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""
        full_name = (request.form.get("full_name") or "").strip()

        if full_name:
            db.execute(
                "UPDATE users SET full_name = :n WHERE user_id = :id",
                {"n": full_name, "id": session["user_id"]},
            )
            session["full_name"] = full_name
            flash("Your name was updated.", "success")

        if new_pw:
            if not check_password_hash(user["password_hash"], current_pw):
                flash("Current password is incorrect.", "error")
            elif len(new_pw) < 8:
                flash("New password must be at least 8 characters.", "error")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "error")
            else:
                db.execute(
                    "UPDATE users SET password_hash = :h WHERE user_id = :id",
                    {"h": generate_password_hash(new_pw), "id": session["user_id"]},
                )
                log.info("Password changed for user %s", session.get("username"))
                flash("Password changed successfully!", "success")
        return redirect(url_for("settings"))
    return render_template("settings.html", title="Settings", active="settings", user=user)


# ---------------------------------------------------------------------
# 18. ERROR HANDLERS + RUN
# ---------------------------------------------------------------------
@app.errorhandler(DatabaseUnavailable)
def database_unavailable(error):
    """Show a friendly page when the database cannot be reached.

    The technical details were already logged by db.py - visitors only
    ever see a warm, simple message. No traceback, no DPY-6005, nothing.
    """
    log.error("Database unavailable for %s: %s", request.path, error)
    return render_template(
        "db_error.html",
        title="Temporarily unavailable",
        message="Sorry, we're having trouble connecting to the hospital database. "
                "Please try again in a moment.",
    ), 503


@app.errorhandler(404)
def page_not_found(error):
    if "user_id" in session:
        return render_template(
            "error.html", title="Page not found",
            code=404, message="The page you are looking for does not exist.",
        ), 404
    return render_template(
        "error_public.html", title="Page not found",
        code=404, message="The page you are looking for does not exist.",
    ), 404


@app.errorhandler(403)
def forbidden(error):
    if "user_id" in session:
        return render_template(
            "error.html", title="Access denied",
            code=403, message="You do not have permission to view this page.",
        ), 403
    return render_template(
        "error_public.html", title="Access denied",
        code=403, message="You do not have permission to view this page.",
    ), 403


@app.errorhandler(500)
def server_error(error):
    """Never leak internals. Log everything, show something friendly."""
    log.error("Unhandled error on %s", request.path, exc_info=True)
    if "user_id" in session:
        return render_template(
            "error.html", title="Something went wrong",
            code=500, message="Something went wrong. Please try again in a moment.",
        ), 500
    return render_template(
        "error_public.html", title="Something went wrong",
        code=500, message="Something went wrong. Please try again in a moment.",
    ), 500


if __name__ == "__main__":
    log.info("Starting Paws & Claws (engine=%s, debug=%s) on %s:%s",
             Config.DB_ENGINE, Config.DEBUG, Config.HOST, Config.PORT)
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
