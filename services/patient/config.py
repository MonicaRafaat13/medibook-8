TEAM_NUMBER = 8
SERVICE_NAME = "patient"

HOST = "0.0.0.0"
PORT = 5004
DEBUG = True


# Database settings
DB_HOST = "localhost"
DB_PORT = 3306
DB_NAME = "clinic_system"
DB_USER = "clinic_user"
DB_PASSWORD = "choose_a_password"

# Billing Service URL (used to verify insurance_plan_code on register)
BILLING_SERVICE_URL = "http://localhost:5003"
REQUEST_TIMEOUT = 3