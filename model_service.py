"""REST model-serving and sensor-ingestion API."""
import os
import logging
import threading
from collections import deque
from datetime import datetime, timezone
from flask import Flask, jsonify, request
import joblib
import pandas as pd
from train_model import train_and_save, FEATURES
from alert import send_alert

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("model-service")
app = Flask(__name__)
MODEL_PATH = os.getenv("MODEL_PATH", "/app/models/failure_model.joblib")
THRESHOLD = float(os.getenv("ALERT_THRESHOLD", "0.7"))
HISTORY_LIMIT = int(os.getenv("HISTORY_LIMIT", "300"))
history = deque(maxlen=HISTORY_LIMIT)
alerts = deque(maxlen=100)
lock = threading.Lock()
model_bundle = None

def load_model():
    global model_bundle
    if not os.path.exists(MODEL_PATH):
        log.warning("Model not found; training synthetic historical model.")
        train_and_save()
    model_bundle = joblib.load(MODEL_PATH)
    log.info("Loaded model from %s", MODEL_PATH)

def validate_reading(payload):
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    reading = {}
    for feature in FEATURES:
        if feature not in payload:
            raise ValueError(f"Missing required sensor metric: {feature}")
        try:
            value = float(payload[feature])
        except (TypeError, ValueError):
            raise ValueError(f"Sensor metric '{feature}' must be numeric.")
        if not pd.notna(value):
            raise ValueError(f"Sensor metric '{feature}' must be finite.")
        reading[feature] = value
    reading["timestamp"] = payload.get("timestamp") or datetime.now(timezone.utc).isoformat()
    return reading

@app.get("/health")
def health():
    return jsonify({"status": "ok", "model_loaded": model_bundle is not None})

@app.get("/latest")
def latest():
    with lock:
        return jsonify(history[-1] if history else {})

@app.get("/history")
def get_history():
    with lock:
        return jsonify(list(history))

@app.get("/alerts")
def get_alerts():
    with lock:
        return jsonify(list(alerts))

@app.post("/sensor-data")
def sensor_data():
    try:
        reading = validate_reading(request.get_json(silent=True))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if model_bundle is None:
        return jsonify({"error": "Model is not loaded yet."}), 503

    features = pd.DataFrame([[reading[name] for name in FEATURES]], columns=FEATURES)
    probability = float(model_bundle["model"].predict_proba(features)[0][1])
    threshold = float(model_bundle.get("threshold", THRESHOLD))
    triggered = probability >= threshold
    record = {**reading, "failure_probability": round(probability, 5),
              "threshold": threshold, "alert_triggered": triggered,
              "alert_delivery": []}
    if triggered:
        record["alert_delivery"] = send_alert(reading, probability, threshold)
        record["alert_message"] = "Failure risk exceeded threshold"
        with lock:
            alerts.appendleft(record)
        log.warning("ALERT: failure probability %.3f >= %.3f", probability, threshold)
    with lock:
        history.append(record)
    return jsonify(record), 201

if __name__ == "__main__":
    load_model()
    app.run(host="0.0.0.0", port=int(os.getenv("MODEL_SERVICE_PORT", "8000")))
