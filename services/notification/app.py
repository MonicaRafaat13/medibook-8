from flask import Flask, request, jsonify # type: ignore
import mysql.connector # type: ignore
import requests # type: ignore
import config

app = Flask(__name__)

VALID_TYPES = {"CONFIRMED", "CANCELLED", "COMPLETED", "RESCHEDULED"}

# Error response function to standardize error messages
def error_response(status_code, code, message):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status_code

# Function to connect to the database
def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)

# Helper function to call other microservices safely
def call_service(url, service_label):
    try:
        resp = requests.get(url, timeout=config.REQUEST_TIMEOUT)
    except requests.RequestException:
        return None, error_response(503, "SERVICE_UNAVAILABLE", f"{service_label} service is unavailable")

    if resp.status_code == 404:
        return None, error_response(404, "NOT_FOUND", f"Resource not found in {service_label} service")

    if resp.status_code >= 400:
        return None, error_response(503, "SERVICE_UNAVAILABLE", f"{service_label} service returned an error")

    return resp.json(), None

# Helper function to format EMAIL and SMS messages
def build_messages(notif_type, appt_id, patient_name, doctor_name, room, slot_date, start_time, total=None):
    clinic = config.CLINIC_NAME

    if notif_type == "CONFIRMED":
        amount_str = f"{float(total):.2f}"
        email_subject = f"[{clinic}] Appointment #{appt_id} confirmed"
        email_body = (
            f"Dear {patient_name}, your appointment with {doctor_name} "
            f"is on {slot_date} at {start_time}, room {room}. Amount due: {amount_str} EGP."
        )
        sms_text = f"{clinic}: Appt #{appt_id} confirmed {slot_date} {start_time}. Pay {amount_str} EGP."
    elif notif_type == "CANCELLED":
        email_subject = f"[{clinic}] Appointment #{appt_id} cancelled"
        email_body = (
            f"Dear {patient_name}, your appointment #{appt_id} with {doctor_name} "
            f"on {slot_date} at {start_time} has been cancelled."
        )
        sms_text = f"{clinic}: Appt #{appt_id} on {slot_date} {start_time} cancelled."
    elif notif_type == "COMPLETED":
        email_subject = f"[{clinic}] Appointment #{appt_id} completed"
        email_body = (
            f"Dear {patient_name}, thank you for visiting {clinic} with {doctor_name} on {slot_date}."
        )
        sms_text = f"{clinic}: Appt #{appt_id} completed. Thank you for visiting!"
    else:  # RESCHEDULED
        email_subject = f"[{clinic}] Appointment #{appt_id} rescheduled"
        email_body = (
            f"Dear {patient_name}, your appointment #{appt_id} with {doctor_name} "
            f"has been rescheduled to {slot_date} at {start_time}, room {room}."
        )
        sms_text = f"{clinic}: Appt #{appt_id} rescheduled to {slot_date} {start_time}."

    return email_subject, email_body, sms_text

# Main health check endpoint to verify the service is running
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

    # Validate inputs
    if not isinstance(appointment_id, int) or isinstance(appointment_id, bool) or appointment_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "appointment_id must be a positive integer")

    if notif_type not in VALID_TYPES:
        return error_response(400, "VALIDATION_ERROR", f"type must be one of {sorted(VALID_TYPES)}")

    # 1. Fetch appointment details
    appt, err = call_service(f"{config.APPOINTMENT_SERVICE_URL}/api/appointments/{appointment_id}", "Appointment")
    if err:
        return err

    patient_id = appt["patient_id"]
    doctor_id = appt["doctor_id"]
    slot_id = appt["slot_id"]

    # 2. Fetch patient details
    patient, err = call_service(f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}", "Patient")
    if err:
        return err

    # 3. Fetch doctor and slot details
    doctor, err = call_service(f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}", "Doctor")
    if err:
        return err

    slot, err = call_service(f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}", "Doctor & Schedule")
    if err:
        return err

    # 4. Fetch invoice total if CONFIRMED
    total = None
    if notif_type == "CONFIRMED":
        invoice, err = call_service(f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}", "Billing")
        if err:
            return err
        total = invoice["total"]

    # 5. Build and print messages to console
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

    print(f"EMAIL TO: {patient['email']}")
    print(f"Subject: {email_subject}")
    print(f"Body: {email_body}")
    print(f"SMS TO: {patient['phone']} | {sms_text}")

    # 6. Insert 2 rows (EMAIL + SMS) into notification_log
    full_email_log = f"Subject: {email_subject} | {email_body}"
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        sql = """
            INSERT INTO notification_log (appointment_id, patient_id, channel, type, message)
            VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(sql, (appointment_id, patient_id, "EMAIL", notif_type, full_email_log))
        cursor.execute(sql, (appointment_id, patient_id, "SMS", notif_type, sms_text))
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    return jsonify({"logged": 2}), 201

# Endpoint 2: Get notification history for a patient
@app.route("/api/notifications", methods=["GET"])
def get_notifications():
    patient_id_raw = request.args.get("patient_id")
    if not patient_id_raw or not patient_id_raw.isdigit() or int(patient_id_raw) <= 0:
        return error_response(400, "VALIDATION_ERROR", "patient_id query parameter is required and must be a positive integer")

    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        sql = """
            SELECT notification_id, appointment_id, patient_id, channel, type, message, sent_at
            FROM notification_log
            WHERE patient_id = %s
            ORDER BY sent_at DESC, notification_id DESC
        """
        cursor.execute(sql, (int(patient_id_raw),))
        rows = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    for row in rows:
        if row.get("sent_at"):
            row["sent_at"] = row["sent_at"].isoformat()

    return jsonify(rows), 200

# Error handlers
@app.errorhandler(404)
def not_found(e):
    return error_response(404, "NOT_FOUND", "Endpoint not found")

@app.errorhandler(500)
def internal_error(e):
    return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=True)