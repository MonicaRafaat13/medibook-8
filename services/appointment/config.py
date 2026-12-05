# Central configuration for the Appointment Service.
# Every setting lives here so app.py never hard-codes values (ground rule 6).

# Team number T (section 3 of the assignment): keep it in this one constant.
TEAM_NUMBER = 8

# Service identity, returned by GET /health
SERVICE_NAME = "appointment"

# Network settings: the Appointment Service listens on port 5001
HOST = "0.0.0.0"
PORT = 5001

# Flask debug mode (auto-reload and detailed console logs while developing)
DEBUG = True
