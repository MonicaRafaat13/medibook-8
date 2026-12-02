
CLINIC_NAME = f"MediBook-8"

# Service Configuration
SERVICE_NAME = "notification"
PORT = 5005

# Database Configuration (Same credentials(username & password) as the team will use in MySQL)
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "choose_a_password",
    "database": "clinic_system"
}

#Services URLs
APPOINTMENT_SERVICE_URL = "http://localhost:5001"
DOCTOR_SERVICE_URL = "http://localhost:5002"
BILLING_SERVICE_URL = "http://localhost:5003"
PATIENT_SERVICE_URL = "http://localhost:5004"

#Timeout for requests to other services (in seconds)
REQUEST_TIMEOUT = 3