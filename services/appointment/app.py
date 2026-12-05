from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

import config

app = Flask(__name__)


def error_response(status_code, code, message):
    return jsonify({
        "error": {
            "code": code,
            "message": message
        }
    }), status_code


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "service": config.SERVICE_NAME,
        "status": "UP"
    }), 200


@app.errorhandler(404)
def handle_not_found(error):
    return error_response(404, "NOT_FOUND", "Endpoint not found")


@app.errorhandler(405)
def handle_method_not_allowed(error):
    return error_response(405, "METHOD_NOT_ALLOWED",
                          "This HTTP method is not allowed on this endpoint")


@app.errorhandler(HTTPException)
def handle_http_exception(error):
    """Any other HTTP error (400, 415, ...) also answers in JSON, never HTML."""
    code = error.name.upper().replace(" ", "_")
    return error_response(error.code, code, error.description)


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    """Any unexpected crash answers with a clean JSON 500 instead of a stack trace."""
    app.logger.exception(error)
    return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred")


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
