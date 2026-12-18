SERVICE_NAME = "appointment"

HOST = "0.0.0.0"
PORT = 5001
DEBUG = False

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "clinic_user",
    "password": "clinic123",
    "database": "clinic_system",
}

PATIENT_SERVICE_URL = "http://127.0.0.1:5004"
DOCTOR_SERVICE_URL = "http://127.0.0.1:5002"
BILLING_SERVICE_URL = "http://127.0.0.1:5003"
NOTIFICATION_SERVICE_URL = "http://127.0.0.1:5005"
REQUEST_TIMEOUT = 3
