import logging
import os
import re
from datetime import date, datetime

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from supabase import Client, create_client
from supabase.lib.client_options import SyncClientOptions

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

BOOKING_TIMES = {
    "09:00", "09:30", "10:00", "10:30", "11:00", "11:30",
    "14:00", "14:30", "15:00", "15:30", "16:00", "16:30", "17:00",
}
DOCTOR_SPECIALTIES = {
    1: "cardiology", 2: "cardiology",
    3: "neurology", 4: "neurology",
    5: "orthopedics", 6: "orthopedics",
    7: "dentistry", 8: "dentistry",
    9: "ophthalmology", 10: "ophthalmology",
    11: "dermatology", 12: "dermatology",
}
INSURANCE_TYPES = {"social", "health", "military", "other"}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def get_supabase_client() -> Client:
    """Create a client only when deployment credentials are configured."""
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")
    if not supabase_url or not supabase_key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be configured")
    options = SyncClientOptions(
        postgrest_client_timeout=5,
        postgrest_client_retry=False,
    )
    return create_client(supabase_url, supabase_key, options=options)


def validate_appointment(data):
    if not isinstance(data, dict):
        return None, "A JSON object is required"

    required_fields = (
        "specialty", "doctor_id", "appointment_date", "appointment_time",
        "patient_name", "phone_number", "email", "national_id", "gender",
        "insurance_type",
    )
    for field in required_fields:
        if field == "doctor_id":
            continue
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            return None, "All required fields must be provided"

    doctor_id_value = data.get("doctor_id")
    if isinstance(doctor_id_value, bool) or not isinstance(doctor_id_value, (int, str)):
        return None, "The selected doctor is invalid"
    try:
        doctor_id = int(doctor_id_value)
    except ValueError:
        return None, "The selected doctor is invalid"

    specialty = data["specialty"].strip()
    if DOCTOR_SPECIALTIES.get(doctor_id) != specialty:
        return None, "The selected doctor does not match the specialty"

    appointment_date = data["appointment_date"].strip()
    try:
        parsed_date = datetime.strptime(appointment_date, "%Y-%m-%d").date()
    except ValueError:
        return None, "The appointment date must use YYYY-MM-DD format"
    if parsed_date.isoformat() != appointment_date:
        return None, "The appointment date must use YYYY-MM-DD format"
    if parsed_date < date.today():
        return None, "The appointment date cannot be in the past"

    appointment_time = data["appointment_time"].strip()
    if appointment_time not in BOOKING_TIMES:
        return None, "The selected appointment time is invalid"

    patient_name = data["patient_name"].strip()
    phone_number = data["phone_number"].strip()
    email = data["email"].strip()
    national_id = data["national_id"].strip()
    gender = data["gender"].strip()
    insurance_type = data["insurance_type"].strip()
    medical_history = data.get("medical_history", "")

    if len(patient_name) > 120 or len(phone_number) > 32:
        return None, "A patient field exceeds its maximum length"
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        return None, "A valid email address is required"
    if len(national_id) > 32:
        return None, "The national ID exceeds its maximum length"
    if gender not in {"male", "female"}:
        return None, "The selected gender is invalid"
    if insurance_type not in INSURANCE_TYPES:
        return None, "The selected insurance type is invalid"
    if not isinstance(medical_history, str) or len(medical_history) > 4000:
        return None, "The medical history exceeds its maximum length"

    appointment = {
        "specialty": specialty,
        "doctor_id": doctor_id,
        "appointment_date": appointment_date,
        "appointment_time": appointment_time,
        "patient_name": patient_name,
        "phone_number": phone_number,
        "email": email,
        "national_id": national_id,
        "gender": gender,
        "insurance_type": insurance_type,
        "medical_history": medical_history.strip(),
    }
    return appointment, None


@app.route("/")
@app.route("/scheduling")
def home():
    return render_template("reserve.html")


@app.get("/health")
def health_check():
    return jsonify({"status": "ok"})


@app.get("/check-availability")
def check_availability():
    doctor_id = request.args.get("doctor_id", type=int)
    appointment_date = request.args.get("date", "")
    if doctor_id not in DOCTOR_SPECIALTIES:
        return jsonify({"error": "A valid doctor_id is required"}), 400
    try:
        parsed_date = datetime.strptime(appointment_date, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "A valid date in YYYY-MM-DD format is required"}), 400
    if parsed_date.isoformat() != appointment_date:
        return jsonify({"error": "A valid date in YYYY-MM-DD format is required"}), 400
    if parsed_date < date.today():
        return jsonify({"error": "The appointment date cannot be in the past"}), 400

    try:
        response = (
            get_supabase_client()
            .table("appointments")
            .select("appointment_time")
            .eq("doctor_id", doctor_id)
            .eq("appointment_date", appointment_date)
            .execute()
        )
        return jsonify({
            "bookedTimes": [
                record["appointment_time"]
                for record in response.data
                if record.get("appointment_time") in BOOKING_TIMES
            ]
        })
    except Exception:
        logger.exception("Could not retrieve appointment availability")
        return jsonify({"error": "Appointment availability is temporarily unavailable"}), 503


@app.post("/submit-appointment")
def submit_appointment():
    appointment, validation_error = validate_appointment(request.get_json(silent=True))
    if validation_error:
        return jsonify({"error": validation_error}), 400

    try:
        response = get_supabase_client().table("appointments").insert(appointment).execute()
        return jsonify({
            "message": "Appointment successfully added",
            "id": response.data[0].get("id") if response.data else None,
        }), 201
    except Exception as error:
        if getattr(error, "code", None) == "23505":
            return jsonify({"error": "That appointment time has already been booked"}), 409
        logger.exception("Could not save appointment")
        return jsonify({"error": "Appointment registration is temporarily unavailable"}), 503


@app.get("/api/specialties")
def get_specialties():
    return jsonify([
        {"id": "cardiology", "name": "قلب و عروق", "icon": "fa-heartbeat"},
        {"id": "neurology", "name": "مغز و اعصاب", "icon": "fa-brain"},
        {"id": "orthopedics", "name": "ارتوپدی", "icon": "fa-bone"},
        {"id": "dentistry", "name": "دندانپزشکی", "icon": "fa-tooth"},
        {"id": "ophthalmology", "name": "چشم پزشکی", "icon": "fa-eye"},
        {"id": "dermatology", "name": "پوست و مو", "icon": "fa-allergies"},
    ])


@app.get("/api/doctors")
def get_doctors():
    specialty = request.args.get("specialty")
    all_doctors = {
        "cardiology": [
            {"id": 1, "name": "دکتر محمد حسینی", "expertise": "متخصص قلب", "image": "https://i.imgur.com/zVGddRs.jpg"},
            {"id": 2, "name": "دکتر سارا کریمی", "expertise": "فوق تخصص آریتمی قلب", "image": "https://i.imgur.com/zURjRt5.jpg"},
        ],
        "neurology": [
            {"id": 3, "name": "دکتر علی رضایی", "expertise": "متخصص مغز و اعصاب", "image": "https://i.imgur.com/yJeNlLI.jpg"},
            {"id": 4, "name": "دکتر فاطمه موسوی", "expertise": "فوق تخصص جراحی مغز", "image": "https://i.imgur.com/Y1xoVqD.jpg"},
        ],
        "orthopedics": [
            {"id": 5, "name": "دکتر امیر احمدی", "expertise": "متخصص ارتوپدی", "image": "https://i.imgur.com/yDqP4V6.jpg"},
            {"id": 6, "name": "دکتر مینا نادری", "expertise": "فوق تخصص جراحی زانو", "image": "https://i.imgur.com/3TLn1hd.jpg"},
        ],
        "dentistry": [
            {"id": 7, "name": "دکتر رضا محمدی", "expertise": "دندانپزشک عمومی", "image": "https://i.imgur.com/RfvFFBl.jpg"},
            {"id": 8, "name": "دکتر نیلوفر صادقی", "expertise": "متخصص ارتودنسی", "image": "https://i.imgur.com/BVtlxvT.jpg"},
        ],
        "ophthalmology": [
            {"id": 9, "name": "دکتر ناصر جعفری", "expertise": "متخصص چشم", "image": "https://i.imgur.com/3ZCHrWH.jpg"},
            {"id": 10, "name": "دکتر زهرا حبیبی", "expertise": "فوق تخصص قرنیه", "image": "https://i.imgur.com/1EQNPQW.jpg"},
        ],
        "dermatology": [
            {"id": 11, "name": "دکتر مهدی تهرانی", "expertise": "متخصص پوست و مو", "image": "https://i.imgur.com/T1G9Rch.jpg"},
            {"id": 12, "name": "دکتر لیلا کاظمی", "expertise": "متخصص زیبایی پوست", "image": "https://i.imgur.com/YFFA9sQ.jpg"},
        ],
    }
    if specialty:
        return jsonify(all_doctors.get(specialty, []))
    return jsonify(all_doctors)


@app.errorhandler(404)
def page_not_found(error):
    if request.path.startswith("/api/") or request.path.startswith("/check-") or request.path.startswith("/submit-"):
        return jsonify({"error": "Not found"}), 404
    return render_template("reserve.html"), 404


@app.errorhandler(413)
def request_too_large(error):
    return jsonify({"error": "Request payload is too large"}), 413


@app.errorhandler(500)
def server_error(error):
    logger.exception("Unhandled server error")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"},
    )
