"""
Calls GET /health on all 5 services and prints which ones are UP.
Run:  python tools/check_services.py
"""
import requests

SERVICES = {
    "appointment": 5001,
    "doctor": 5002,
    "billing": 5003,
    "patient": 5004,
    "notification": 5005,
}

for name, port in SERVICES.items():
    try:
        r = requests.get(f"http://localhost:{port}/health", timeout=3)
        print(f"{'UP  ' if r.status_code == 200 else 'FAIL'} {name:<13} :{port}  {r.status_code} {r.text.strip()[:60]}")
    except requests.RequestException:
        print(f"DOWN {name:<13} :{port}  not reachable")
