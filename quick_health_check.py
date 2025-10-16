import requests, sys, json

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001/api/v1/health"
print("Checking:", URL)
try:
    r = requests.get(URL, timeout=10)
    print("Status:", r.status_code)
    print("Body:", r.text[:300])
except Exception as e:
    print("Request failed:", e)
