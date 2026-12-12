"""
Creates the test patients the project asks for (through the real register endpoint,
so passwords are hashed). Safe to run more than once.

Needs running: MySQL, Patient service (5004), Billing service (5003).
Run:  python tools/create_test_patients.py
"""
import requests

PATIENT = "http://localhost:5004"
LOYALTY_THRESHOLD = 5   # 3 + (8 mod 3) for team 8

PATIENTS = [
    {"name": "Test None",  "email": "none@example.com",  "phone": "01000000001", "password": "123456"},
    {"name": "Test Basic", "email": "basic@example.com", "phone": "01000000002", "password": "123456", "insurance_plan_code": "BASIC"},
    {"name": "Test Gold",  "email": "gold@example.com",  "phone": "01000000003", "password": "123456", "insurance_plan_code": "GOLD"},
    # This one gets enough completed visits to receive the loyalty discount.
    {"name": "Test Loyal Gold", "email": "loyal@example.com", "phone": "01000000004", "password": "123456", "insurance_plan_code": "GOLD"},
]


def get_or_create(p):
    r = requests.post(f"{PATIENT}/api/patients/register", json=p, timeout=5)
    if r.status_code == 201:
        return r.json()["patient_id"], "created"
    if r.status_code == 409:
        login = requests.post(f"{PATIENT}/api/patients/login",
                              json={"email": p["email"], "password": p["password"]}, timeout=5)
        return login.json()["patient_id"], "already existed"
    raise SystemExit(f"Failed to register {p['email']}: {r.status_code} {r.text}")


def main():
    ids = {}
    for p in PATIENTS:
        pid, state = get_or_create(p)
        ids[p["email"]] = pid
        print(f"patient_id={pid:<3} {p['email']:<20} plan={p.get('insurance_plan_code', '-'):<6} ({state})")

    loyal_id = ids["loyal@example.com"]
    visits = requests.get(f"{PATIENT}/api/patients/{loyal_id}", timeout=5).json()["completed_visits"]
    while visits < LOYALTY_THRESHOLD:
        visits = requests.put(f"{PATIENT}/api/patients/{loyal_id}/visits", timeout=5).json()["completed_visits"]
    print(f"\nloyal@example.com (id {loyal_id}) now has {visits} completed visits -> gets the 10% discount.")
    print("Login for all of them: password = 123456")


if __name__ == "__main__":
    main()
