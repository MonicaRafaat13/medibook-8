
from flask import Flask, jsonify # type: ignore
import mysql.connector # type: ignore
import config

app = Flask(__name__)

#Error response function to standardize error messages
def error_response(status_code, code, message):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status_code

# Function to connect to the database (Phase 2)
def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)

#main health check endpoint to verify the service is running
@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP"
    }), 200

# Error handlers
@app.errorhandler(404)
def not_found(e):
    return error_response(404, "NOT_FOUND", "Endpoint not found")

@app.errorhandler(500)
def internal_error(e):
    return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=True)