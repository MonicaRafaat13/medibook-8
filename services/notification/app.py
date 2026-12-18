from flask import Flask, request, jsonify
from concurrent.futures import ThreadPoolExecutor
import mysql.connector
import requests
import config

app = Flask(__name__)

VALID_TYPES = {"CONFIRMED", "CANCELLED", "COMPLETED", "RESCHEDULED"}


# Standard error response
def error_response(status_code, code, message):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status_code


# Database connection
def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)


# Safely call another microservice
def call_service(url, service_label):
    try:
        resp = requests.get(
            url,
            timeout=config.REQUEST_TIMEOUT
        )

    except requests.RequestException:
        app.logger.exception("%s service request failed", service_label)

        return None, error_response(
            503,
            "SERVICE_UNAVAILABLE",
            f"{service_label} service is unavailable"
        )

    if resp.status_code == 404:
        return None, error_response(
            404,
            "NOT_FOUND",
            f"Resource not found in {service_label} service"
        )

    if resp.status_code >= 400:
        return None, error_response(
            503,
            "SERVICE_UNAVAILABLE",
            f"{service_label} service returned an error"
        )

    try:
        return resp.json(), None

    except ValueError:
        app.logger.error("%s service returned invalid JSON", service_label)

        return None, error_response(
            503,
            "INVALID_SERVICE_RESPONSE",
            f"{service_label} service returned an invalid response"
        )


# Build EMAIL and SMS messages
def build_messages(
    notif_type,
    appt_id,
    patient_name,
    doctor_name,
    room,
    slot_date,
    start_time,
    total=None
):
    clinic = config.CLINIC_NAME

    if notif_type == "CONFIRMED":
        amount_str = f"{float(total):.2f}"

        email_subject = (
            f"[{clinic}] Appointment #{appt_id} confirmed"
        )

        email_body = (
            f"Dear {patient_name}, your appointment with {doctor_name} "
            f"is on {slot_date} at {start_time}, room {room}. "
            f"Amount due: {amount_str} EGP."
        )

        sms_text = (
            f"{clinic}: Appt #{appt_id} confirmed "
            f"{slot_date} {start_time}. Pay {amount_str} EGP."
        )

    elif notif_type == "CANCELLED":
        email_subject = (
            f"[{clinic}] Appointment #{appt_id} cancelled"
        )

        email_body = (
            f"Dear {patient_name}, your appointment #{appt_id} "
            f"with {doctor_name} on {slot_date} at {start_time} "
            f"has been cancelled."
        )

        sms_text = (
            f"{clinic}: Appt #{appt_id} on "
            f"{slot_date} {start_time} cancelled."
        )

    elif notif_type == "COMPLETED":
        email_subject = (
            f"[{clinic}] Appointment #{appt_id} completed"
        )

        email_body = (
            f"Dear {patient_name}, thank you for visiting "
            f"{clinic} with {doctor_name} on {slot_date}."
        )

        sms_text = (
            f"{clinic}: Appt #{appt_id} completed. "
            f"Thank you for visiting!"
        )

    else:  # RESCHEDULED
        email_subject = (
            f"[{clinic}] Appointment #{appt_id} rescheduled"
        )

        email_body = (
            f"Dear {patient_name}, your appointment #{appt_id} "
            f"with {doctor_name} has been rescheduled to "
            f"{slot_date} at {start_time}, room {room}."
        )

        sms_text = (
            f"{clinic}: Appt #{appt_id} rescheduled to "
            f"{slot_date} {start_time}."
        )

    return email_subject, email_body, sms_text


# Health check
@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP"
    }), 200


# Endpoint 1: Send and log EMAIL + SMS notifications
@app.route("/api/notifications/send", methods=["POST"])
def send_notification():

    data = request.get_json(silent=True) or {}

    appointment_id = data.get("appointment_id")
    notif_type = data.get("type")

    # Validate appointment ID
    if (
        not isinstance(appointment_id, int)
        or isinstance(appointment_id, bool)
        or appointment_id <= 0
    ):
        return error_response(
            400,
            "VALIDATION_ERROR",
            "appointment_id must be a positive integer"
        )

    # Validate notification type
    if notif_type not in VALID_TYPES:
        return error_response(
            400,
            "VALIDATION_ERROR",
            f"type must be one of {sorted(VALID_TYPES)}"
        )

    # 1. Fetch appointment details first
    appt, err = call_service(
        f"{config.APPOINTMENT_SERVICE_URL}/api/appointments/{appointment_id}",
        "Appointment"
    )

    if err:
        return err

    patient_id = appt["patient_id"]
    doctor_id = appt["doctor_id"]
    slot_id = appt["slot_id"]

    # 2. Fetch independent service details in parallel
    total = None

    with ThreadPoolExecutor(max_workers=4) as executor:

        # Fetch patient details
        patient_future = executor.submit(
            call_service,
            f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}",
            "Patient"
        )

        # Fetch doctor details
        doctor_future = executor.submit(
            call_service,
            f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}",
            "Doctor"
        )

        # Fetch slot details
        slot_future = executor.submit(
            call_service,
            f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}",
            "Doctor & Schedule"
        )

        # Fetch invoice only for confirmed appointments
        invoice_future = None

        if notif_type == "CONFIRMED":
            invoice_future = executor.submit(
                call_service,
                f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}",
                "Billing"
            )

        # Get patient result
        patient, err = patient_future.result()

        if err:
            return err

        # Get doctor result
        doctor, err = doctor_future.result()

        if err:
            return err

        # Get slot result
        slot, err = slot_future.result()

        if err:
            return err

        # Get invoice result
        if invoice_future is not None:

            invoice, err = invoice_future.result()

            if err:
                return err

            total = invoice["total"]

    # 3. Build messages
    email_subject, email_body, sms_text = build_messages(
        notif_type=notif_type,
        appt_id=appointment_id,
        patient_name=patient["name"],
        doctor_name=doctor["name"],
        room=doctor.get("room", ""),
        slot_date=slot["slot_date"],
        start_time=slot["start_time"],
        total=total
    )

    # 4. Print messages
    print(f"EMAIL TO: {patient['email']}")
    print(f"Subject: {email_subject}")
    print(f"Body: {email_body}")
    print(f"SMS TO: {patient['phone']} | {sms_text}")

    # 5. Save EMAIL and SMS in database
    full_email_log = f"Subject: {email_subject} | {email_body}"

    conn = None
    cursor = None

    try:
        conn = get_db_connection()

        cursor = conn.cursor()

        sql = """
            INSERT INTO notification_log
            (appointment_id, patient_id, channel, type, message)
            VALUES (%s, %s, %s, %s, %s)
        """

        cursor.execute(
            sql,
            (
                appointment_id,
                patient_id,
                "EMAIL",
                notif_type,
                full_email_log
            )
        )

        cursor.execute(
            sql,
            (
                appointment_id,
                patient_id,
                "SMS",
                notif_type,
                sms_text
            )
        )

        conn.commit()

        return jsonify({
            "logged": 2
        }), 201

    except mysql.connector.Error:
        if conn:
            conn.rollback()

        app.logger.exception(
            "Database error while saving notifications"
        )

        return error_response(
            500,
            "DATABASE_ERROR",
            "Failed to save notification records"
        )

    except Exception:
        if conn:
            conn.rollback()

        app.logger.exception(
            "Unexpected error while sending notification"
        )

        return error_response(
            500,
            "INTERNAL_ERROR",
            "An unexpected error occurred"
        )

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# Endpoint 2: Get notification history for a patient
@app.route("/api/notifications", methods=["GET"])
def get_notifications():

    patient_id_raw = request.args.get("patient_id")

    if (
        not patient_id_raw
        or not patient_id_raw.isdigit()
        or int(patient_id_raw) <= 0
    ):
        return error_response(
            400,
            "VALIDATION_ERROR",
            "patient_id query parameter is required and must be a positive integer"
        )

    conn = None
    cursor = None

    try:
        conn = get_db_connection()

        cursor = conn.cursor(dictionary=True)

        sql = """
            SELECT
                notification_id,
                appointment_id,
                patient_id,
                channel,
                type,
                message,
                sent_at
            FROM notification_log
            WHERE patient_id = %s
            ORDER BY sent_at DESC, notification_id DESC
        """

        cursor.execute(sql, (int(patient_id_raw),))

        rows = cursor.fetchall()

        for row in rows:
            if row.get("sent_at"):
                row["sent_at"] = row["sent_at"].isoformat()

        return jsonify(rows), 200

    except mysql.connector.Error:
        app.logger.exception(
            "Database error while retrieving notifications"
        )

        return error_response(
            500,
            "DATABASE_ERROR",
            "Failed to retrieve notifications"
        )

    finally:
        if cursor:
            cursor.close()

        if conn and conn.is_connected():
            conn.close()


# 404 Error handler
@app.errorhandler(404)
def not_found(e):
    return error_response(
        404,
        "NOT_FOUND",
        "Endpoint not found"
    )


# 500 Error handler
@app.errorhandler(500)
def internal_error(e):
    app.logger.exception("Internal server error")

    return error_response(
        500,
        "INTERNAL_ERROR",
        "An unexpected error occurred"
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=config.PORT,
        debug=True
    )