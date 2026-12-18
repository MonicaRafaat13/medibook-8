import time
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_HALF_UP

from flask import Flask, jsonify, request
import mysql.connector
from mysql.connector import Error
from werkzeug.exceptions import HTTPException
import requests

from config import (
    DB_CONFIG, PORT, SERVICE_NAME,
    BOOKING_FEE, LOYALTY_THRESHOLD, LOYALTY_DISCOUNT_PERCENT,
    DOCTOR_SERVICE_URL, PATIENT_SERVICE_URL, REQUEST_TIMEOUT,
)

app = Flask(__name__)

PLAN_CACHE = {}
PLAN_CACHE_TTL = 300


def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def error_response(code, message, status_code):
    return jsonify({"error": {"code": code, "message": message}}), status_code


CENTS = Decimal("0.01")


def money(value):
    return float(Decimal(str(value)).quantize(CENTS, rounding=ROUND_HALF_UP))


def format_plan(plan):
    return {
        "plan_code": plan["plan_code"],
        "plan_name": plan["plan_name"],
        "coverage_percent": money(plan["coverage_percent"]),
        "max_coverage": money(plan["max_coverage"]),
    }


def format_invoice(inv):
    created = inv.get("created_at")
    return {
        "invoice_id": inv["invoice_id"],
        "appointment_id": inv["appointment_id"],
        "patient_id": inv["patient_id"],
        "consultation_fee": money(inv["consultation_fee"]),
        "loyalty_discount": money(inv["loyalty_discount"]),
        "insurance_covered": money(inv["insurance_covered"]),
        "booking_fee": money(inv["booking_fee"]),
        "total": money(inv["total"]),
        "status": inv["status"],
        "created_at": created.isoformat(sep=" ") if created else None,
    }


def calculate_bill(patient, doctor, plan_row):
    fee = Decimal(str(doctor["consultation_fee"])).quantize(CENTS, rounding=ROUND_HALF_UP)

    if int(patient.get("completed_visits") or 0) >= LOYALTY_THRESHOLD:
        loyalty_discount = (
            fee * Decimal(str(LOYALTY_DISCOUNT_PERCENT)) / Decimal("100")
        ).quantize(CENTS, rounding=ROUND_HALF_UP)
    else:
        loyalty_discount = Decimal("0.00")

    after_discount = fee - loyalty_discount

    if plan_row is None:
        insurance_covered = Decimal("0.00")
    else:
        insurance_covered = (
            after_discount * Decimal(str(plan_row["coverage_percent"])) / Decimal("100")
        ).quantize(CENTS, rounding=ROUND_HALF_UP)
        cap = Decimal(str(plan_row["max_coverage"]))
        if insurance_covered > cap:
            insurance_covered = cap

    booking_fee = Decimal(str(BOOKING_FEE)).quantize(CENTS)
    total = after_discount - insurance_covered + booking_fee

    return {
        "consultation_fee": fee,
        "loyalty_discount": loyalty_discount,
        "insurance_covered": insurance_covered,
        "booking_fee": booking_fee,
        "total": total,
    }


def fetch_patient(patient_id):
    try:
        REQ = requests.get(
            f"{PATIENT_SERVICE_URL}/api/patients/{patient_id}",
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException:
        return None, error_response(
            "SERVICE_UNAVAILABLE", "Patient service is unavailable", 503
        )

    if REQ.status_code == 404:
        return None, error_response(
            "NOT_FOUND", f"Patient {patient_id} not found", 404
        )
    if REQ.status_code != 200:
        return None, error_response(
            "SERVICE_UNAVAILABLE", "Patient service error", 503
        )
    try:
        data = REQ.json()
    except ValueError:
        return None, error_response(
            "SERVICE_UNAVAILABLE", "Patient service returned invalid data", 503
        )
    return data, None


def fetch_doctor(doctor_id):
    try:
        REQ = requests.get(
            f"{DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}",
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException:
        return None, error_response(
            "SERVICE_UNAVAILABLE", "Doctor service is unavailable", 503
        )

    if REQ.status_code == 404:
        return None, error_response(
            "NOT_FOUND", f"Doctor {doctor_id} not found", 404
        )
    if REQ.status_code != 200:
        return None, error_response(
            "SERVICE_UNAVAILABLE", "Doctor service error", 503
        )
    try:
        data = REQ.json()
    except ValueError:
        return None, error_response(
            "SERVICE_UNAVAILABLE", "Doctor service returned invalid data", 503
        )
    return data, None


def fetch_doctor_and_patient(doctor_id, patient_id):
    def run(fn, arg):
        with app.app_context():
            return fn(arg)

    with ThreadPoolExecutor(max_workers=2) as pool:
        doctor_future = pool.submit(run, fetch_doctor, doctor_id)
        patient_future = pool.submit(run, fetch_patient, patient_id)
        return doctor_future.result(), patient_future.result()


def load_plan(cursor, plan_code):
    key = plan_code.strip().upper()
    cached = PLAN_CACHE.get(key)
    if cached and cached["expires_at"] > time.time():
        return cached["plan"]
    cursor.execute(
        """
        SELECT plan_code, coverage_percent, max_coverage
        FROM insurance_plans
        WHERE plan_code = %s
        """,
        (key,),
    )
    plan = cursor.fetchone()
    if plan is not None:
        PLAN_CACHE[key] = {"plan": plan, "expires_at": time.time() + PLAN_CACHE_TTL}
    return plan


@app.route("/health", methods=["GET"])
def health():
    conn = None
    try:
        conn = get_db_connection()
        return jsonify({"service": SERVICE_NAME, "status": "UP"}), 200
    except Error:
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Cannot connect to the database",
            503
        )
    finally:
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/billing/plans/<plan_code>", methods=["GET"])
def get_plan(plan_code):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        plan = load_plan(cursor, plan_code)
        if not plan:
            return error_response("NOT_FOUND", f"Plan {plan_code} not found", 404)
        return jsonify(format_plan(plan)), 200
    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE", "Cannot connect to the database", 503
            )
        return error_response("DATABASE_ERROR", "Could not retrieve plan", 500)
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/billing/invoices", methods=["POST"])
def create_invoice():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Body must be valid JSON", 400)

    appointment_id = data.get("appointment_id")
    patient_id = data.get("patient_id")
    doctor_id = data.get("doctor_id")

    if not isinstance(appointment_id, int) or isinstance(appointment_id, bool) or appointment_id <= 0:
        return error_response("VALIDATION_ERROR", "appointment_id must be a positive integer", 400)
    if not isinstance(patient_id, int) or isinstance(patient_id, bool) or patient_id <= 0:
        return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
    if not isinstance(doctor_id, int) or isinstance(doctor_id, bool) or doctor_id <= 0:
        return error_response("VALIDATION_ERROR", "doctor_id must be a positive integer", 400)

    (doctor, doctor_err), (patient, patient_err) = fetch_doctor_and_patient(doctor_id, patient_id)
    if doctor_err:
        return doctor_err
    if patient_err:
        return patient_err

    plan_code = patient.get("insurance_plan_code")
    plan = None

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT invoice_id FROM invoices WHERE appointment_id = %s",
            (appointment_id,),
        )
        if cursor.fetchone():
            return error_response(
                "INVOICE_EXISTS",
                f"Appointment {appointment_id} already has an invoice",
                409,
            )

        if plan_code:
            plan = load_plan(cursor, plan_code)
            if not plan:
                return error_response("NOT_FOUND", f"Plan {plan_code} not found", 404)

        bill = calculate_bill(patient, doctor, plan)

        cursor.execute(
            """
            INSERT INTO invoices
                (appointment_id, patient_id, consultation_fee, loyalty_discount,
                 insurance_covered, booking_fee, total, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'ISSUED')
            """,
            (appointment_id, patient_id, bill["consultation_fee"], bill["loyalty_discount"],
             bill["insurance_covered"], bill["booking_fee"], bill["total"]),
        )
        conn.commit()

        cursor.execute(
            """
            SELECT invoice_id, appointment_id, patient_id, consultation_fee,
                   loyalty_discount, insurance_covered, booking_fee, total,
                   status, created_at
            FROM invoices
            WHERE appointment_id = %s
            """,
            (appointment_id,),
        )
        invoice = cursor.fetchone()
        return jsonify(format_invoice(invoice)), 201

    except Error as err:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE", "Cannot connect to the database", 503
            )
        conn.rollback()
        if err.errno == 1062:
            return error_response(
                "INVOICE_EXISTS",
                f"Appointment {appointment_id} already has an invoice",
                409,
            )
        return error_response("DATABASE_ERROR", "Could not create invoice", 500)

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/billing/quote", methods=["POST"])
def quote():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Body must be valid JSON", 400)

    patient_id = data.get("patient_id")
    doctor_id = data.get("doctor_id")

    if not isinstance(patient_id, int) or isinstance(patient_id, bool) or patient_id <= 0:
        return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
    if not isinstance(doctor_id, int) or isinstance(doctor_id, bool) or doctor_id <= 0:
        return error_response("VALIDATION_ERROR", "doctor_id must be a positive integer", 400)

    (doctor, doctor_err), (patient, patient_err) = fetch_doctor_and_patient(doctor_id, patient_id)
    if patient_err:
        return patient_err
    if doctor_err:
        return doctor_err

    plan_row = None
    if patient.get("insurance_plan_code"):
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            plan_row = load_plan(cursor, patient["insurance_plan_code"])
        except Error:
            if conn is None:
                return error_response(
                    "SERVICE_UNAVAILABLE", "Cannot connect to the database", 503
                )
            return error_response("DATABASE_ERROR", "Could not retrieve plan", 500)
        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()

    if patient.get("insurance_plan_code") and plan_row is None:
        return error_response(
            "NOT_FOUND", f"Plan {patient['insurance_plan_code']} not found", 404
        )

    bill = calculate_bill(patient, doctor, plan_row)

    return jsonify({
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "consultation_fee": money(bill["consultation_fee"]),
        "loyalty_discount": money(bill["loyalty_discount"]),
        "insurance_plan": plan_row["plan_code"] if plan_row else None,
        "insurance_covered": money(bill["insurance_covered"]),
        "booking_fee": money(bill["booking_fee"]),
        "total": money(bill["total"]),
    }), 200


@app.route("/api/billing/invoices/<int:appointment_id>", methods=["GET"])
def get_invoice(appointment_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT invoice_id, appointment_id, patient_id, consultation_fee,
                   loyalty_discount, insurance_covered, booking_fee, total,
                   status, created_at
            FROM invoices
            WHERE appointment_id = %s
            """,
            (appointment_id,),
        )
        invoice = cursor.fetchone()
        if not invoice:
            return error_response(
                "NOT_FOUND", f"Invoice for appointment {appointment_id} not found", 404
            )
        return jsonify(format_invoice(invoice)), 200
    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE", "Cannot connect to the database", 503
            )
        return error_response("DATABASE_ERROR", "Could not retrieve invoice", 500)
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/billing/invoices/<int:appointment_id>/cancel", methods=["PUT"])
def cancel_invoice(appointment_id):
    if appointment_id <= 0:
        return error_response("VALIDATION_ERROR", "Invalid appointment_id", 400)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            UPDATE invoices SET status = 'CANCELLED'
            WHERE appointment_id = %s AND status = 'ISSUED'
            """,
            (appointment_id,),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            cursor.execute(
                "SELECT status FROM invoices WHERE appointment_id = %s",
                (appointment_id,),
            )
            row = cursor.fetchone()
            if not row:
                return error_response(
                    "NOT_FOUND",
                    f"Invoice for appointment {appointment_id} not found",
                    404,
                )
            return error_response(
                "INVALID_STATUS",
                f"Invoice for appointment {appointment_id} is already CANCELLED",
                409,
            )
        conn.commit()

        cursor.execute(
            """
            SELECT invoice_id, appointment_id, patient_id, consultation_fee,
                   loyalty_discount, insurance_covered, booking_fee, total,
                   status, created_at
            FROM invoices WHERE appointment_id = %s
            """,
            (appointment_id,),
        )
        return jsonify(format_invoice(cursor.fetchone())), 200
    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE", "Cannot connect to the database", 503
            )
        if conn.is_connected():
            conn.rollback()
        return error_response("DATABASE_ERROR", "Could not cancel invoice", 500)
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.errorhandler(HTTPException)
def handle_http_error(e):
    codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 400: "VALIDATION_ERROR"}
    return error_response(codes.get(e.code, "HTTP_ERROR"), e.description, e.code)


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    return error_response("INTERNAL_ERROR", "Unexpected server error", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
