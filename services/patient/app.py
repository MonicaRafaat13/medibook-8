import re
from flask import Flask, jsonify, request
import mysql.connector
from mysql.connector import Error as MySQLError
import requests
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import config

app = Flask(__name__)


def error_response(status_code, code, message):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status_code

def get_db_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        database=config.DB_NAME,
        user=config.DB_USER,
        password=config.DB_PASSWORD
    )

def serialize_patient(row):
    return {
        "patient_id": row["patient_id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "insurance_plan_code": row["insurance_plan_code"],
        "completed_visits": row["completed_visits"],
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None
    }

@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP"
    }), 200

@app.route("/api/patients/register", methods=["POST"])
def register_patient():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(400, "VALIDATION_ERROR", "Request body must be valid JSON")

    name = str(data.get("name") or "").strip()
    email = str(data.get("email") or "").strip()
    phone = str(data.get("phone") or "").strip()
    password = data.get("password")
    insurance_plan_code = data.get("insurance_plan_code")

    if not name:
        return error_response(400, "VALIDATION_ERROR", "Name is required and cannot be empty")

    if not email or "@" not in email:
        return error_response(400, "VALIDATION_ERROR", "Valid email containing '@' is required")

    if not re.fullmatch(r"01\d{9}", phone):
        return error_response(400, "VALIDATION_ERROR", "Phone must be 11 digits starting with 01")

    if not isinstance(password, str) or len(password) < 6:
        return error_response(400, "VALIDATION_ERROR", "Password must be at least 6 characters")

    plan_code = None
    if insurance_plan_code is not None and str(insurance_plan_code).strip() != "":
        plan_code = str(insurance_plan_code).strip()
        try:
            resp = requests.get(
                f"{config.BILLING_SERVICE_URL}/api/billing/plans/{plan_code}",
                timeout=config.REQUEST_TIMEOUT
            )
        except requests.RequestException:
            return error_response(503, "SERVICE_UNAVAILABLE", "Billing service is temporarily unavailable")

        if resp.status_code == 404:
            return error_response(400, "VALIDATION_ERROR", f"Insurance plan '{plan_code}' does not exist")
        if resp.status_code >= 500:
            return error_response(503, "SERVICE_UNAVAILABLE", "Billing service error")
        if resp.status_code != 200:
            return error_response(400, "VALIDATION_ERROR", f"Invalid insurance plan '{plan_code}'")

    password_hash = generate_password_hash(password)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT patient_id FROM patients WHERE email = %s", (email,))
        if cursor.fetchone():
            return error_response(409, "EMAIL_EXISTS", "An account with this email already exists")

        cursor.execute(
            """
            INSERT INTO patients (name, email, phone, password_hash, insurance_plan_code, completed_visits)
            VALUES (%s, %s, %s, %s, %s, 0)
            """,
            (name, email, phone, password_hash, plan_code)
        )
        conn.commit()

        new_id = cursor.lastrowid
        cursor.execute(
            """
            SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits, created_at
            FROM patients WHERE patient_id = %s
            """,
            (new_id,)
        )
        patient = cursor.fetchone()
        return jsonify(serialize_patient(patient)), 201

    except MySQLError as err:
        if conn:
            conn.rollback()
        if err.errno == 1062:
            return error_response(409, "EMAIL_EXISTS", "An account with this email already exists")
        app.logger.exception(err)
        return error_response(500, "INTERNAL_ERROR", "Database error while registering patient")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route("/api/patients/login", methods=["POST"])
def login_patient():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(400, "VALIDATION_ERROR", "Request body must be valid JSON")

    email = str(data.get("email") or "").strip()
    password = data.get("password")

    if not email or not isinstance(password, str) or not password:
        return error_response(400, "VALIDATION_ERROR", "Email and password are required")

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT patient_id, name, password_hash FROM patients WHERE email = %s",
            (email,)
        )
        patient = cursor.fetchone()

        if not patient or not check_password_hash(patient["password_hash"], password):
            return error_response(401, "INVALID_CREDENTIALS", "Invalid email or password")

        return jsonify({
            "patient_id": patient["patient_id"],
            "name": patient["name"]
        }), 200

    except MySQLError as err:
        app.logger.exception(err)
        return error_response(500, "INTERNAL_ERROR", "Database error during login")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route("/api/patients/<int:patient_id>", methods=["GET"])
def get_patient_profile(patient_id):
    if patient_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "Invalid patient_id")

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits, created_at
            FROM patients WHERE patient_id = %s
            """,
            (patient_id,)
        )
        patient = cursor.fetchone()

        if not patient:
            return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")

        return jsonify(serialize_patient(patient)), 200

    except MySQLError as err:
        app.logger.exception(err)
        return error_response(500, "INTERNAL_ERROR", "Database error while fetching patient")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route("/api/patients/<int:patient_id>/visits", methods=["PUT"])
def increment_patient_visits(patient_id):
    if patient_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "Invalid patient_id")

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "UPDATE patients SET completed_visits = completed_visits + 1 WHERE patient_id = %s",
            (patient_id,)
        )
        conn.commit()

        if cursor.rowcount == 0:
            return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")

        cursor.execute(
            """
            SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits, created_at
            FROM patients WHERE patient_id = %s
            """,
            (patient_id,)
        )
        patient = cursor.fetchone()
        return jsonify(serialize_patient(patient)), 200

    except MySQLError as err:
        if conn:
            conn.rollback()
        app.logger.exception(err)
        return error_response(500, "INTERNAL_ERROR", "Database error while updating visits")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

@app.route("/api/patients/<int:patient_id>/appointments", methods=["GET"])
def get_patient_appointments(patient_id):
    if patient_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "Invalid patient_id")

    # Step 1: load the patient from OUR OWN table.
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits, created_at
            FROM patients WHERE patient_id = %s
            """,
            (patient_id,)
        )
        patient = cursor.fetchone()
    except MySQLError as err:
        app.logger.exception(err)
        return error_response(500, "INTERNAL_ERROR", "Database error while fetching patient")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    if not patient:
        return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")

    # Step 2: appointments belong to the Appointment Service, so we ask it through its API.
    try:
        resp = requests.get(
            f"{config.APPOINTMENT_SERVICE_URL}/api/appointments",
            params={"patient_id": patient_id},
            timeout=config.REQUEST_TIMEOUT
        )
    except requests.RequestException:
        return error_response(503, "SERVICE_UNAVAILABLE", "Appointment service is temporarily unavailable")

    if resp.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Appointment service error")

    try:
        appointments = resp.json()
    except ValueError:
        return error_response(503, "SERVICE_UNAVAILABLE", "Appointment service returned an invalid response")

    # Step 3: profile + list of appointments.
    result = serialize_patient(patient)
    result["appointments"] = appointments
    return jsonify(result), 200

@app.errorhandler(404)
def handle_not_found(error):
    return error_response(404, "NOT_FOUND", "Endpoint not found")

@app.errorhandler(405)
def handle_method_not_allowed(error):
    return error_response(405, "METHOD_NOT_ALLOWED", "This HTTP method is not allowed on this endpoint")

@app.errorhandler(HTTPException)
def handle_http_exception(error):
    code = error.name.upper().replace(" ", "_")
    return error_response(error.code, code, error.description)

@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.exception(error)
    return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred")

if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
