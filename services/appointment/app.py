from datetime import datetime

from flask import Flask, jsonify, request
from mysql.connector import Error as MySQLError
import mysql.connector
import requests
from werkzeug.exceptions import HTTPException

import config

app = Flask(__name__)


def error_response(status_code, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status_code


def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)


def call_service(method, base_url, path, service_name, **kwargs):
    try:
        response = requests.request(
            method, f"{base_url.rstrip('/')}{path}",
            timeout=config.REQUEST_TIMEOUT, **kwargs
        )
    except requests.RequestException as exc:
        app.logger.warning("%s service request failed: %s", service_name, exc)
        return None, error_response(503, "SERVICE_UNAVAILABLE", f"{service_name} service is unavailable")
    except Exception:
        # Keep unexpected transport/configuration errors from escaping a route.
        # All outbound calls use this helper, so dependencies fail as JSON 503s.
        app.logger.exception("Unexpected error calling %s service", service_name)
        return None, error_response(503, "SERVICE_UNAVAILABLE", f"{service_name} service is unavailable")

    try:
        payload = response.json() if response.content else None
    except ValueError:
        payload = None
        app.logger.warning(
            "%s returned non-JSON content (HTTP %s): %s",
            service_name, response.status_code, response.text[:500]
        )
    return (response, payload), None


def json_error_from_service(response, payload, default_status=503):
    error = payload.get("error") if isinstance(payload, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    status = response.status_code
    if status >= 500:
        return error_response(503, "SERVICE_UNAVAILABLE", message or "A dependent service returned an error")
    if status in (400, 404, 409):
        return error_response(status, code or "SERVICE_ERROR", message or "A dependent service rejected the request")
    return error_response(default_status, "SERVICE_UNAVAILABLE", message or "A dependent service returned an unexpected response")


def positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def appointment_json(row):
    result = dict(row)
    for key in ("created_at", "updated_at"):
        if result.get(key) is not None:
            result[key] = result[key].isoformat()
    return result


def load_appointment(appointment_id):
    conn = cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """SELECT appointment_id, patient_id, doctor_id, slot_id, reason,
                      status, created_at, updated_at
               FROM appointments WHERE appointment_id = %s""",
            (appointment_id,),
        )
        return cursor.fetchone(), None
    except MySQLError:
        app.logger.exception("Database error while fetching appointment")
        return None, error_response(500, "INTERNAL_ERROR", "Database error while fetching appointment")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()



def update_appointment_status(appointment_id, new_status):
    """Atomically move a CONFIRMED appointment to a terminal status."""
    conn = cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = 'CONFIRMED'",
            (new_status, appointment_id),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            cursor.execute(
                "SELECT appointment_id, status FROM appointments WHERE appointment_id = %s",
                (appointment_id,),
            )
            current = cursor.fetchone()
            if not current:
                return None, error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
            return None, error_response(
                409,
                "INVALID_STATUS",
                f"Appointment {appointment_id} is {current['status']} and cannot be changed to {new_status}",
            )

        conn.commit()
        cursor.execute(
            """SELECT appointment_id, patient_id, doctor_id, slot_id, reason,
                      status, created_at, updated_at
               FROM appointments WHERE appointment_id = %s""",
            (appointment_id,),
        )
        row = cursor.fetchone()
        return (appointment_json(row) if row else None), None
    except MySQLError:
        if conn:
            conn.rollback()
        app.logger.exception("Database error while updating appointment status")
        return None, error_response(500, "INTERNAL_ERROR", "Database error while updating appointment")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def restore_confirmed_status(appointment_id, expected_status):
    """Best-effort saga compensation after a dependent-service failure."""
    conn = cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE appointments SET status = 'CONFIRMED' WHERE appointment_id = %s AND status = %s",
            (appointment_id, expected_status),
        )
        changed = cursor.rowcount == 1
        if changed:
            conn.commit()
        else:
            conn.rollback()
            app.logger.error(
                "Could not restore appointment %s from %s to CONFIRMED",
                appointment_id, expected_status,
            )
        return changed
    except MySQLError:
        if conn:
            conn.rollback()
        app.logger.exception("Could not restore appointment %s during compensation", appointment_id)
        return False
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def send_notification_best_effort(appointment_id, notification_type):
    result, err = call_service(
        "POST", config.NOTIFICATION_SERVICE_URL, "/api/notifications/send", "Notification",
        json={"appointment_id": appointment_id, "type": notification_type},
    )
    if err is not None:
        app.logger.warning("%s notification failed for appointment %s", notification_type, appointment_id)
        return
    if result is None or result[0].status_code != 201:
        status = result[0].status_code if result else "no response"
        app.logger.warning(
            "%s notification returned %s for appointment %s",
            notification_type, status, appointment_id,
        )


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"}), 200


@app.route("/api/appointments/book", methods=["POST"])
def book_appointment():
    data = request.get_json(silent=True)
    required = ("patient_id", "doctor_id", "slot_id", "reason")
    if not isinstance(data, dict) or any(key not in data for key in required):
        return error_response(400, "VALIDATION_ERROR", "patient_id, doctor_id, slot_id, and reason are required")
    if any(not positive_int(data[key]) for key in required[:3]):
        return error_response(400, "VALIDATION_ERROR", "patient_id, doctor_id, and slot_id must be positive integers")
    reason = data["reason"]
    if reason is not None and (not isinstance(reason, str) or len(reason) > 255):
        return error_response(400, "VALIDATION_ERROR", "reason must be a string of at most 255 characters or null")

    patient_id, doctor_id, slot_id = data["patient_id"], data["doctor_id"], data["slot_id"]
    result, err = call_service("GET", config.PATIENT_SERVICE_URL, f"/api/patients/{patient_id}", "Patient")
    if err:
        return err
    response, patient = result
    if response.status_code != 200:
        return json_error_from_service(response, patient)

    result, err = call_service("GET", config.DOCTOR_SERVICE_URL, f"/api/slots/{slot_id}", "Doctor & Schedule")
    if err:
        return err
    response, slot = result
    if response.status_code != 200:
        return json_error_from_service(response, slot)
    if not isinstance(slot, dict) or slot.get("doctor_id") != doctor_id:
        return error_response(400, "VALIDATION_ERROR", "The slot does not belong to the requested doctor")

    result, err = call_service("PUT", config.DOCTOR_SERVICE_URL, f"/api/slots/{slot_id}/reserve", "Doctor & Schedule")
    if err:
        return err
    response, reserve_result = result
    if response.status_code != 200:
        return json_error_from_service(response, reserve_result)

    conn = cursor = None
    appointment_id = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status)
               VALUES (%s, %s, %s, %s, 'CONFIRMED')""",
            (patient_id, doctor_id, slot_id, reason),
        )
        appointment_id = cursor.lastrowid
        conn.commit()
    except MySQLError:
        if conn:
            conn.rollback()
        app.logger.exception("Database error while creating appointment")
        call_service("PUT", config.DOCTOR_SERVICE_URL, f"/api/slots/{slot_id}/release", "Doctor & Schedule")
        return error_response(500, "INTERNAL_ERROR", "Could not save appointment")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    billing_body = {"appointment_id": appointment_id, "patient_id": patient_id, "doctor_id": doctor_id}
    billing_result, billing_err = call_service(
        "POST", config.BILLING_SERVICE_URL, "/api/billing/invoices", "Billing", json=billing_body
    )
    invoice = None
    billing_status = None
    if billing_result is not None:
        billing_response, billing_payload = billing_result
        billing_status = billing_response.status_code
        app.logger.info(
            "Billing invoice response: status=%s body=%s",
            billing_status, billing_response.text[:1000]
        )
        if (
            billing_status in (200, 201)
            and isinstance(billing_payload, dict)
            and billing_payload.get("appointment_id") == appointment_id
            and "total" in billing_payload
        ):
            invoice = billing_payload
        elif billing_status in (200, 201):
            app.logger.warning("Billing returned HTTP %s without a JSON invoice; fetching invoice %s", billing_status, appointment_id)

    # Billing may commit the invoice before its response is lost or malformed.
    # Read it back by appointment ID before treating the booking as failed.
    if invoice is None and billing_status in (200, 201):
        invoice_result, invoice_err = call_service(
            "GET", config.BILLING_SERVICE_URL,
            f"/api/billing/invoices/{appointment_id}", "Billing"
        )
        if invoice_err is None and invoice_result is not None:
            invoice_response, invoice_payload = invoice_result
            if (
                invoice_response.status_code == 200
                and isinstance(invoice_payload, dict)
                and invoice_payload.get("appointment_id") == appointment_id
                and "total" in invoice_payload
            ):
                invoice = invoice_payload
        if invoice is None:
            app.logger.error("Could not retrieve invoice %s after Billing returned HTTP %s", appointment_id, billing_status)

    # A successful create status means Billing committed the invoice. If its JSON
    # cannot be decoded and the read-back also fails, do not undo a committed invoice.
    if invoice is None and billing_status in (200, 201):
        invoice = {"appointment_id": appointment_id}
        app.logger.error(
            "Billing created invoice for appointment %s, but invoice details could not be read",
            appointment_id,
        )

    if billing_err is not None or billing_result is None or billing_status not in (200, 201):
        if billing_err is not None:
            app.logger.error("Billing request failed: %s", billing_err[0].get_json(silent=True))
        elif billing_result is None:
            app.logger.error("Billing request returned no response")
        elif billing_status not in (200, 201):
            app.logger.error("Billing invoice creation failed: status=%s body=%s", billing_status, billing_result[0].text[:1000])

        compensation_errors = []
        # A timeout or bad response can happen after Billing committed. Cancel any
        # invoice found for this appointment before cancelling the appointment.
        cancel_result, cancel_err = call_service(
            "PUT", config.BILLING_SERVICE_URL,
            f"/api/billing/invoices/{appointment_id}/cancel", "Billing"
        )
        if cancel_err is not None:
            app.logger.error("Could not verify/cancel invoice %s during compensation", appointment_id)
            compensation_errors.append("invoice cancellation")
        elif cancel_result is not None and cancel_result[0].status_code not in (200, 404, 409):
            app.logger.error(
                "Invoice compensation returned status=%s body=%s",
                cancel_result[0].status_code, cancel_result[0].text[:500]
            )
            compensation_errors.append("invoice cancellation")

        _, release_err = call_service("PUT", config.DOCTOR_SERVICE_URL, f"/api/slots/{slot_id}/release", "Doctor & Schedule")
        if release_err:
            compensation_errors.append("slot release")
        conn = cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE appointments SET status = 'CANCELLED' WHERE appointment_id = %s", (appointment_id,))
            conn.commit()
        except MySQLError:
            if conn:
                conn.rollback()
            app.logger.exception("Could not cancel appointment during billing compensation")
            compensation_errors.append("appointment cancellation")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        if compensation_errors:
            app.logger.error("Billing compensation incomplete: %s", ", ".join(compensation_errors))
        return error_response(503, "SERVICE_UNAVAILABLE", "Billing failed; the appointment was rolled back")
    result, notification_err = call_service(
        "POST", config.NOTIFICATION_SERVICE_URL, "/api/notifications/send", "Notification",
        json={"appointment_id": appointment_id, "type": "CONFIRMED"}
    )
    notification_status = "SENT" if not notification_err and result[0].status_code == 201 else "FAILED"
    if notification_status == "FAILED":
        app.logger.warning("Confirmation notification failed for appointment %s", appointment_id)

    doctor_result, doctor_err = call_service("GET", config.DOCTOR_SERVICE_URL, f"/api/doctors/{doctor_id}", "Doctor & Schedule")
    doctor = doctor_result[1] if not doctor_err and doctor_result[0].status_code == 200 else {"doctor_id": doctor_id, "name": None, "room": None}
    return jsonify({
        "appointment_id": appointment_id,
        "status": "CONFIRMED",
        "doctor": {"doctor_id": doctor_id, "name": doctor.get("name"), "room": doctor.get("room")},
        "slot": {"slot_id": slot_id, "slot_date": slot.get("slot_date"), "start_time": slot.get("start_time")},
        "invoice": {
            "total": invoice.get("total"),
            "insurance_covered": invoice.get("insurance_covered"),
            "booking_fee": invoice.get("booking_fee"),
        },
        "notification": notification_status,
    }), 201


@app.route("/api/appointments/<int:appointment_id>", methods=["GET"])
def get_appointment(appointment_id):
    if appointment_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "appointment_id must be positive")
    row, err = load_appointment(appointment_id)
    if err:
        return err
    if not row:
        return error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
    return jsonify(appointment_json(row)), 200


@app.route("/api/appointments", methods=["GET"])
def get_appointments():
    patient_id_raw = request.args.get("patient_id")
    doctor_id_raw = request.args.get("doctor_id")
    date_raw = request.args.get("date")

    if patient_id_raw is not None:
        if doctor_id_raw is not None or date_raw is not None:
            return error_response(400, "VALIDATION_ERROR", "Use patient_id or the doctor_id and date filters, not both")
        if not patient_id_raw.isdigit() or int(patient_id_raw) <= 0:
            return error_response(400, "VALIDATION_ERROR", "patient_id query parameter must be a positive integer")
        conn = cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                """SELECT appointment_id, patient_id, doctor_id, slot_id, reason,
                          status, created_at, updated_at
                   FROM appointments WHERE patient_id = %s
                   ORDER BY created_at DESC, appointment_id DESC""",
                (int(patient_id_raw),),
            )
            rows = cursor.fetchall()
            return jsonify([appointment_json(row) for row in rows]), 200
        except MySQLError:
            app.logger.exception("Database error while listing patient appointments")
            return error_response(500, "INTERNAL_ERROR", "Database error while listing appointments")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    if doctor_id_raw is None and date_raw is None:
        return error_response(400, "VALIDATION_ERROR", "patient_id or both doctor_id and date are required")
    if doctor_id_raw is None or date_raw is None:
        return error_response(400, "VALIDATION_ERROR", "doctor_id and date must be provided together")
    if not doctor_id_raw.isdigit() or int(doctor_id_raw) <= 0:
        return error_response(400, "VALIDATION_ERROR", "doctor_id must be a positive integer")
    try:
        parsed_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
        if parsed_date.isoformat() != date_raw:
            raise ValueError("Date is not in YYYY-MM-DD format")
    except ValueError:
        return error_response(400, "VALIDATION_ERROR", "date must be a valid date in YYYY-MM-DD format")

    doctor_id = int(doctor_id_raw)
    doctor_result, doctor_err = call_service(
        "GET", config.DOCTOR_SERVICE_URL, f"/api/doctors/{doctor_id}", "Doctor & Schedule"
    )
    if doctor_err is not None:
        return doctor_err
    if doctor_result is None or doctor_result[0].status_code != 200:
        if doctor_result is None:
            return error_response(503, "SERVICE_UNAVAILABLE", "Doctor & Schedule service returned no response")
        return json_error_from_service(doctor_result[0], doctor_result[1])
    if not isinstance(doctor_result[1], dict) or doctor_result[1].get("doctor_id") != doctor_id:
        return error_response(503, "SERVICE_UNAVAILABLE", "Doctor & Schedule returned inconsistent doctor data")

    conn = cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """SELECT appointment_id, patient_id, doctor_id, slot_id, reason,
                      status, created_at, updated_at
               FROM appointments WHERE doctor_id = %s
               ORDER BY created_at DESC, appointment_id DESC""",
            (doctor_id,),
        )
        rows = cursor.fetchall()
    except MySQLError:
        app.logger.exception("Database error while loading doctor appointments")
        return error_response(500, "INTERNAL_ERROR", "Database error while loading appointments")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

    appointments_for_date = []
    patient_cache = {}
    for row in rows:
        slot_result, slot_err = call_service(
            "GET", config.DOCTOR_SERVICE_URL, f"/api/slots/{row['slot_id']}", "Doctor & Schedule"
        )
        if slot_err is not None:
            return slot_err
        if slot_result is None or slot_result[0].status_code != 200:
            if slot_result is None:
                return error_response(503, "SERVICE_UNAVAILABLE", "Doctor & Schedule service returned no response")
            return json_error_from_service(slot_result[0], slot_result[1])
        slot = slot_result[1]
        if not isinstance(slot, dict) or slot.get("doctor_id") != doctor_id:
            return error_response(503, "SERVICE_UNAVAILABLE", "Doctor & Schedule returned inconsistent slot data")
        if slot.get("slot_date") != date_raw:
            continue

        patient_id = row["patient_id"]
        if patient_id not in patient_cache:
            patient_result, patient_err = call_service(
                "GET", config.PATIENT_SERVICE_URL, f"/api/patients/{patient_id}", "Patient"
            )
            if patient_err is not None:
                return patient_err
            if patient_result is None or patient_result[0].status_code != 200:
                if patient_result is None:
                    return error_response(503, "SERVICE_UNAVAILABLE", "Patient service returned no response")
                return json_error_from_service(patient_result[0], patient_result[1])
            if not isinstance(patient_result[1], dict) or not patient_result[1].get("name"):
                return error_response(503, "SERVICE_UNAVAILABLE", "Patient service returned incomplete patient data")
            patient_cache[patient_id] = patient_result[1]

        result = appointment_json(row)
        result["patient_name"] = patient_cache[patient_id].get("name")
        result["slot_date"] = slot["slot_date"]
        result["start_time"] = slot["start_time"]
        appointments_for_date.append(result)

    return jsonify(appointments_for_date), 200


@app.route("/api/appointments/<int:appointment_id>/cancel", methods=["PUT"])
def cancel_appointment(appointment_id):
    if appointment_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "appointment_id must be positive")

    appointment, err = load_appointment(appointment_id)
    if err is not None:
        return err
    if not appointment:
        return error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
    if appointment["status"] != "CONFIRMED":
        return error_response(409, "INVALID_STATUS", f"Appointment {appointment_id} is {appointment['status']}")

    updated, err = update_appointment_status(appointment_id, "CANCELLED")
    if err is not None:
        return err

    release_result, release_err = call_service(
        "PUT", config.DOCTOR_SERVICE_URL,
        f"/api/slots/{appointment['slot_id']}/release", "Doctor & Schedule",
    )
    slot_released = False
    if release_err is None and release_result is not None:
        release_response, release_payload = release_result
        release_code = release_payload.get("error", {}).get("code") if isinstance(release_payload, dict) else None
        slot_released = (
            release_response.status_code == 200
            or (release_response.status_code == 409 and release_code == "INVALID_STATUS")
        )

    if not slot_released:
        # A timed-out release may have committed. Read the slot before deciding
        # whether to restore the appointment or continue the cancellation saga.
        slot_check, slot_check_err = call_service(
            "GET", config.DOCTOR_SERVICE_URL,
            f"/api/slots/{appointment['slot_id']}", "Doctor & Schedule",
        )
        if slot_check_err is None and slot_check is not None and slot_check[0].status_code == 200:
            slot_data = slot_check[1]
            slot_released = isinstance(slot_data, dict) and slot_data.get("status") == "AVAILABLE"
        if not slot_released:
            restore_confirmed_status(appointment_id, "CANCELLED")
            if release_err is not None:
                return release_err
            if release_result is not None:
                return json_error_from_service(release_result[0], release_result[1])
            return error_response(503, "SERVICE_UNAVAILABLE", "Doctor & Schedule service did not release the slot")

    billing_result, billing_err = call_service(
        "PUT", config.BILLING_SERVICE_URL,
        f"/api/billing/invoices/{appointment_id}/cancel", "Billing",
    )
    invoice_cancelled = False
    if billing_err is None and billing_result is not None:
        billing_response, billing_payload = billing_result
        billing_code = billing_payload.get("error", {}).get("code") if isinstance(billing_payload, dict) else None
        invoice_cancelled = (
            billing_response.status_code == 200
            or (billing_response.status_code == 409 and billing_code == "INVALID_STATUS")
        )

    if not invoice_cancelled:
        # The request can time out after Billing commits. Read back the invoice
        # before compensating so a completed cancellation is not undone locally.
        invoice_check, invoice_check_err = call_service(
            "GET", config.BILLING_SERVICE_URL,
            f"/api/billing/invoices/{appointment_id}", "Billing",
        )
        if (
            invoice_check_err is None
            and invoice_check is not None
            and invoice_check[0].status_code == 200
            and isinstance(invoice_check[1], dict)
            and invoice_check[1].get("status") == "CANCELLED"
        ):
            invoice_cancelled = True

    if not invoice_cancelled:
        # Restore the pre-cancel state only if the slot can be reserved again.
        reserve_result, reserve_err = call_service(
            "PUT", config.DOCTOR_SERVICE_URL,
            f"/api/slots/{appointment['slot_id']}/reserve", "Doctor & Schedule",
        )
        slot_rebooked = reserve_err is None and reserve_result is not None and reserve_result[0].status_code == 200
        if slot_rebooked:
            restore_confirmed_status(appointment_id, "CANCELLED")
        else:
            app.logger.error(
                "Cancellation compensation incomplete for appointment %s; could not re-reserve slot %s",
                appointment_id, appointment["slot_id"],
            )
        if billing_err is not None:
            return billing_err
        if billing_result is not None:
            return json_error_from_service(billing_result[0], billing_result[1])
        return error_response(503, "SERVICE_UNAVAILABLE", "Billing service returned no response")

    send_notification_best_effort(appointment_id, "CANCELLED")
    return jsonify(updated), 200


@app.route("/api/appointments/<int:appointment_id>/complete", methods=["PUT"])
def complete_appointment(appointment_id):
    if appointment_id <= 0:
        return error_response(400, "VALIDATION_ERROR", "appointment_id must be positive")

    appointment, err = load_appointment(appointment_id)
    if err is not None:
        return err
    if not appointment:
        return error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
    if appointment["status"] != "CONFIRMED":
        return error_response(409, "INVALID_STATUS", f"Appointment {appointment_id} is {appointment['status']}")

    updated, err = update_appointment_status(appointment_id, "COMPLETED")
    if err is not None:
        return err

    visits_result, visits_err = call_service(
        "PUT", config.PATIENT_SERVICE_URL,
        f"/api/patients/{appointment['patient_id']}/visits", "Patient",
    )
    visits_updated = visits_err is None and visits_result is not None and visits_result[0].status_code == 200
    if not visits_updated:
        restore_confirmed_status(appointment_id, "COMPLETED")
        if visits_err is not None:
            return visits_err
        if visits_result is not None:
            return json_error_from_service(visits_result[0], visits_result[1])
        return error_response(503, "SERVICE_UNAVAILABLE", "Patient service returned no response")

    send_notification_best_effort(appointment_id, "COMPLETED")
    return jsonify(updated), 200


@app.errorhandler(404)
def handle_not_found(error):
    return error_response(404, "NOT_FOUND", "Endpoint not found")


@app.errorhandler(405)
def handle_method_not_allowed(error):
    return error_response(405, "METHOD_NOT_ALLOWED", "This HTTP method is not allowed on this endpoint")


@app.errorhandler(HTTPException)
def handle_http_exception(error):
    return error_response(error.code, error.name.upper().replace(" ", "_"), error.description)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.exception(error)
    return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred")


if __name__ == "__main__":
<<<<<<< HEAD
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
=======
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
>>>>>>> faf173095dfafee5f8e682581276a3e24860a225
