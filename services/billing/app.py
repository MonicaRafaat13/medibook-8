
from flask import Flask, jsonify
import mysql.connector
from mysql.connector import Error
from werkzeug.exceptions import HTTPException
from config import DB_CONFIG, PORT

app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


def error_response(code, message, status_code):
    return jsonify({"error": {"code": code, "message": message}}), status_code


def format_plan(plan):
    return {
        "plan_code": plan["plan_code"],
        "plan_name": plan["plan_name"],
        "coverage_percent": round(float(plan["coverage_percent"]), 2),
        "max_coverage": round(float(plan["max_coverage"]), 2),
    }



@app.route("/health", methods=["GET"])
def health():
    conn = None
    try:
        conn = get_db_connection()
        return jsonify({"service": "billing", "status": "UP"}), 200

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

        cursor.execute(
            """
            SELECT plan_code, plan_name, coverage_percent, max_coverage
            FROM insurance_plans
            WHERE plan_code = %s
            """,
            (plan_code.strip().upper(),),
        )
        plan = cursor.fetchone()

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


@app.errorhandler(HTTPException)
def handle_http_error(e):
    codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 400: "VALIDATION_ERROR"}
    return error_response(codes.get(e.code, "HTTP_ERROR"), e.description, e.code)


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    return error_response("INTERNAL_ERROR", "Unexpected server error", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
