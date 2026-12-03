import json
import time
import urllib.request

PICO_URL = "http://10.20.6.141/"
FIREBASE_URL = "https://iece-lab-default-rtdb.asia-southeast1.firebasedatabase.app/seat1.json"

print("Relaying", PICO_URL, "->", FIREBASE_URL)
while True:
    try:
        with urllib.request.urlopen(PICO_URL, timeout=5) as resp:
            data = resp.read()
        json.loads(data)  # verify valid JSON
        req = urllib.request.Request(
            FIREBASE_URL,
            data=data,
            method="PUT",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5):
            pass
        print("Updated:", data.decode())
    except Exception as e:
        print("Error:", e)
    time.sleep(2)
