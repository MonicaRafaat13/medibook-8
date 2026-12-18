TEAM_NUMBER = 8
SERVICE_NAME = "patient"

HOST = "0.0.0.0"
PORT = 5004
DEBUG = False


# Database settings
DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_NAME = "clinic_system"
DB_USER = "clinic_user"
DB_PASSWORD = "clinic123"

# Billing Service URL (used to verify insurance_plan_code on register)
BILLING_SERVICE_URL = "http://127.0.0.1:5003"
# Appointment Service URL (used by GET /api/patients/{id}/appointments)
APPOINTMENT_SERVICE_URL = "http://127.0.0.1:5001"
REQUEST_TIMEOUT = 3
