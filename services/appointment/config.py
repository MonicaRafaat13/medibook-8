SERVICE_NAME = "appointment"

HOST = "0.0.0.0"
PORT = 5001
DEBUG = True

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "clinic123",
    "database": "clinic_system",
}

PATIENT_SERVICE_URL = "http://localhost:5004"
DOCTOR_SERVICE_URL = "http://localhost:5002"
BILLING_SERVICE_URL = "http://localhost:5003"
NOTIFICATION_SERVICE_URL = "http://localhost:5005"
REQUEST_TIMEOUT = 3
