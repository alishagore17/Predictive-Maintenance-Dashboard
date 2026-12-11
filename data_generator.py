"""Simulated industrial sensor stream. Sends one reading every INTERVAL_SECONDS."""
import os
import time
import random
import logging
import requests
from datetime import datetime, timezone

API_URL = os.getenv("MODEL_SERVICE_URL", "http://model-service:8000").rstrip("/")
INTERVAL_SECONDS = float(os.getenv("INTERVAL_SECONDS", "2"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "5"))

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("data-generator")

# Slowly changing operating state with occasional abnormal readings.
state = {
    "temperature": 72.0,
    "vibration": 3.2,
    "pressure": 7.0,
    "rpm": 1500.0,
    "current": 18.0,
}

def make_reading():
    global state
    drift = random.random() < 0.035
    if drift:
        # Simulate a developing fault: multiple metrics move toward unsafe ranges.
        state["temperature"] += random.uniform(1.0, 3.5)
        state["vibration"] += random.uniform(0.25, 0.8)
        state["pressure"] += random.uniform(-0.5, 0.5)
        state["rpm"] += random.uniform(-90, 90)
        state["current"] += random.uniform(0.7, 1.8)
    else:
        # Normal operation gently returns toward baseline.
        baselines = {"temperature": 72, "vibration": 3.2, "pressure": 7,
                     "rpm": 1500, "current": 18}
        for key, baseline in baselines.items():
            state[key] += (baseline - state[key]) * 0.035

    reading = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "temperature": round(max(20, min(150, state["temperature"] + random.gauss(0, 1.2))), 2),
        "vibration": round(max(0.1, min(25, state["vibration"] + random.gauss(0, 0.18))), 3),
        "pressure": round(max(0.1, min(20, state["pressure"] + random.gauss(0, 0.12))), 3),
        "rpm": round(max(100, min(4000, state["rpm"] + random.gauss(0, 25))), 1),
        "current": round(max(0.1, min(80, state["current"] + random.gauss(0, 0.5))), 2),
    }
    return reading

def main():
    log.info("Streaming sensor data to %s", API_URL)
    while True:
        reading = make_reading()
        try:
            response = requests.post(f"{API_URL}/sensor-data", json=reading,
                                     timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            result = response.json()
            log.info("Sent reading | failure probability=%.3f | alert=%s",
                     result.get("failure_probability", 0),
                     result.get("alert_triggered", False))
        except requests.RequestException as exc:
            log.warning("Could not send sensor reading: %s", exc)
        time.sleep(INTERVAL_SECONDS)

if __name__ == "__main__":
    main()
