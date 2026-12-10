from flask import Flask, jsonify, request
from decimal import Decimal
import mysql.connector
from mysql.connector import Error
from datetime import datetime, time, timedelta
from config import DB_CONFIG, PORT
from werkzeug.exceptions import HTTPException

app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def error_response(code, message, ststus_code):
    return jsonify({
        "error" :{
            "code" : code,
            "message" : message
        }
    }), ststus_code

def format_doctor(doctor):
    return{
        "doctor_id" :doctor["doctor_id"],
        "name" :doctor["name"],
        "specialty" :doctor["specialty"],
        "consultation_fee": float(Decimal(str(doctor["consultation_fee"]))),
        "room" :doctor["room"]
    }

def format_slots(slots):
    return{
        "slot_id" :slots["slot_id"],
        "doctor_id" :slots["doctor_id"],
        "slot_date" :slots["slot_date"].isoformat(),
        "start_time" :format_time(slots["start_time"]),
        "status" : slots["status"]
    }

def format_time(value):
    if isinstance(value, timedelta):
        total_seconds = int(value.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"

    if isinstance(value, (datetime, time)):
        return value.strftime("%H:%M")

    return str(value)[:5]


@app.route("/health", methods=["GET"])
def health():
    try: 
        conn =get_db_connection()
        conn.close()

        return jsonify({
            "service": "doctor",
            "status": "UP"
        }), 200

    except Error:
        return error_response(
            "SERVICE_UNAVAILABLE",
            "Cannot connect to the database",
            503
        )


@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor =conn.cursor(dictionary=True)
        specialty =request.args.get("specialty")

        if specialty:
            cursor.execute(
                """
                SELECT doctor_id, name, specialty, consultation_fee, room
                FROM doctors
                WHERE specialty = %s
                ORDER BY doctor_id
                """,
                (specialty,)
            )
        else:
            cursor.execute(
                """
                SELECT doctor_id, name, specialty, consultation_fee, room
                FROM doctors
                ORDER BY doctor_id
                """
            )
        
        doctors = cursor.fetchall()

        return jsonify([
            format_doctor(doctor) for doctor in doctors
        ]), 200

    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE",
                "Cannot connect to the database",
                503
            )

        return error_response(
            "DATABASE_ERROR",
            "Could not retrieve doctors",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/doctors/<int:doctor_id>", methods=["GET"])
def get_doctor(doctor_id):
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT doctor_id, name, specialty,
                   consultation_fee, room
            FROM doctors
            WHERE doctor_id = %s
            """,
            (doctor_id,)
        )

        doctor = cursor.fetchone()

        if not doctor:
            return error_response(
                "NOT_FOUND",
                f"Doctor {doctor_id} not found",
                404
            )

        return jsonify(format_doctor(doctor)), 200

    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE",
                "Cannot connect to the database",
                503
            )

        return error_response(
            "DATABASE_ERROR",
            "Could not retrieve doctors",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/doctors/<int:doctor_id>/slots", methods=["GET"])
def get_available_slots(doctor_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor =conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT doctor_id 
            From doctors 
            WHERE doctor_id =%s
            """ , (doctor_id,)
        )

        if not cursor.fetchone():
            return error_response(
                "NOT_FOUND",
                f"Doctor {doctor_id} not found",
                404
            )

        slot_date = request.args.get("date")

        if slot_date:
            try:
                datetime.strptime(slot_date, "%Y-%m-%d")
            except ValueError:
                return error_response(
                    "VALIDATION_ERROR",
                    "Date must be in YYYY-MM-DD format",
                    400
                )
            cursor.execute(
                """
                SELECT slot_id, doctor_id, slot_date, start_time, status
                FROM slots
                WHERE doctor_id = %s
                    AND status = 'AVAILABLE'
                    AND slot_date = %s
                ORDER BY slot_date, start_time
                """,
                (doctor_id, slot_date)
            )
        else: 
            cursor.execute(
                """
                SELECT slot_id, doctor_id, slot_date, start_time, status
                FROM slots
                WHERE doctor_id =%s
                    AND status = 'AVAILABLE'
                ORDER BY slot_date, start_time
                """,
                (doctor_id,)
            )

        slots = cursor.fetchall()

        return jsonify([
            format_slots(slot) for slot in slots
        ]), 200

    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE",
                "Cannot connect to the database",
                503
            )

        return error_response(
            "DATABASE_ERROR",
            "Could not retrieve available slots",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/slots/<int:slot_id>", methods=["GET"])
def get_slot(slot_id):
    conn = None
    cursor = None
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT slot_id, doctor_id, slot_date, start_time, status
            FROM slots
            WHERE slot_id= %s
            """,
            (slot_id,)
        )

        slot = cursor.fetchone()

        if not slot:
            return error_response(
                    "NOT_FOUND",
                    f"Slot {slot_id} not found",
                    404
                )

        return jsonify(format_slots(slot)), 200

    except Error:
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE",
                "Cannot connect to the database",
                503
            )

        return error_response(
            "DATABASE_ERROR",
            "Could not retrieve slot",
            500
        )
    

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/slots/<int:slot_id>/reserve", methods=["PUT"])
def reserve_slot(slot_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            UPDATE slots
            SET status ='BOOKED'
            WHERE slot_id =%s
                AND status = 'AVAILABLE'
            """,(slot_id,)
            
        )

        if cursor.rowcount == 0:
            conn.rollback()

            cursor.execute(
                """
                SELECT slot_id, doctor_id, slot_date, start_time, status
                FROM slots
                WHERE slot_id= %s
                """,
                (slot_id,)
            )
            
            slot = cursor.fetchone()

            if not slot:
                return error_response(
                    "NOT_FOUND",
                    f"Slot {slot_id} not found",
                    404
                )

            return error_response(
                "SLOT_NOT_AVAILABLE",
                f"Slot {slot_id} is already booked",
                409
            )
        conn.commit()

        cursor.execute(
            """
            SELECT slot_id, doctor_id, slot_date, start_time, status
            FROM slots
            WHERE slot_id= %s
            """,
            (slot_id,)
        )
        
        slot = cursor.fetchone()

        return jsonify({
            "message": "Slot reserved successfully",
            "slot": format_slots(slot)
        }),200

    except Error:
        if conn and conn.is_connected():
            conn.rollback()

        
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE",
                "Cannot connect to the database",
                503
            )

        return error_response(
            "DATABASE_ERROR",
            "Could not reserve slot",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


@app.route("/api/slots/<int:slot_id>/release", methods=["PUT"])
def release_slot(slot_id):
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            UPDATE slots
            SET status = 'AVAILABLE'
            WHERE slot_id =%s
                AND status = 'BOOKED'
            """,(slot_id,)
        )

        if cursor.rowcount==0:
            conn.rollback()

            cursor.execute(
                """
                SELECT slot_id, doctor_id, slot_date, start_time, status
                FROM slots
                WHERE slot_id= %s
                """,
                (slot_id,)
            )
            
            slot = cursor.fetchone()

            if not slot:
                return error_response(
                    "NOT_FOUND",
                    f"Slot {slot_id} not found",
                    404
                )

            return error_response(
                "INVALID_STATUS",
                f"Slot {slot_id} is not currently booked",
                409
            )
        
        conn.commit()

        cursor.execute(
            """
            SELECT slot_id, doctor_id, slot_date, start_time, status
            FROM slots
            WHERE slot_id= %s
            """,
            (slot_id,)
        )
        
        slot = cursor.fetchone()

        return jsonify({
            "message": "Slot released successfully",
            "slot": format_slots(slot)
        }),200
    
    except Error:
        if conn and conn.is_connected():
            conn.rollback()

        
        if conn is None:
            return error_response(
                "SERVICE_UNAVAILABLE",
                "Cannot connect to the database",
                503
            )

        return error_response(
            "DATABASE_ERROR",
            "Could not release slot",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()
        


@app.errorhandler(HTTPException)
def handle_http_error(e):
    codes = {400: "VALIDATION_ERROR", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
    return error_response(codes.get(e.code, "HTTP_ERROR"), e.description, e.code)

@app.errorhandler(Exception)
def handle_unexpected_error(e):
    return error_response("INTERNAL_ERROR", "Unexpected server error", 500)



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=True)
