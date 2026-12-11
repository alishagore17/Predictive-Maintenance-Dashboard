"""Generate historical labelled sensor records and train a Random Forest classifier."""
import os
import logging
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer

FEATURES = ["temperature", "vibration", "pressure", "rpm", "current"]
MODEL_PATH = os.getenv("MODEL_PATH", "/app/models/failure_model.joblib")
RANDOM_STATE = 42

def generate_historical_data(n_samples=12000, seed=RANDOM_STATE):
    rng = np.random.default_rng(seed)
    temperature = rng.normal(72, 12, n_samples).clip(35, 140)
    vibration = rng.normal(3.2, 1.5, n_samples).clip(0.2, 18)
    pressure = rng.normal(7, 1.1, n_samples).clip(2, 13)
    rpm = rng.normal(1500, 260, n_samples).clip(500, 2800)
    current = rng.normal(18, 4.5, n_samples).clip(4, 45)

    # A transparent synthetic failure process: elevated heat/vibration/current,
    # pressure deviations and abnormal RPM increase the chance of failure in 24h.
    score = (
        0.055 * (temperature - 80)
        + 0.62 * (vibration - 4.0)
        + 0.12 * np.abs(pressure - 7.0)
        + 0.0035 * np.abs(rpm - 1500)
        + 0.18 * (current - 20)
        - 1.8
    )
    probability = 1.0 / (1.0 + np.exp(-score))
    labels = rng.binomial(1, probability)
    frame = pd.DataFrame({
        "temperature": temperature, "vibration": vibration,
        "pressure": pressure, "rpm": rpm, "current": current,
        "failure_within_24h": labels
    })
    return frame

def train_and_save():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    os.makedirs(os.path.dirname(MODEL_PATH) or ".", exist_ok=True)
    data = generate_historical_data()
    X, y = data[FEATURES], data["failure_within_24h"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("classifier", RandomForestClassifier(
            n_estimators=250, max_depth=12, min_samples_leaf=3,
            class_weight="balanced", random_state=RANDOM_STATE, n_jobs=-1
        ))
    ])
    pipeline.fit(X_train, y_train)
    predictions = pipeline.predict(X_test)
    probabilities = pipeline.predict_proba(X_test)[:, 1]
    print("Holdout classification report:")
    print(classification_report(y_test, predictions, zero_division=0))
    try:
        print(f"Holdout ROC-AUC: {roc_auc_score(y_test, probabilities):.3f}")
    except ValueError:
        print("ROC-AUC unavailable for this split.")
    joblib.dump({"model": pipeline, "features": FEATURES,
                 "threshold": float(os.getenv("ALERT_THRESHOLD", "0.7"))}, MODEL_PATH)
    logging.info("Saved model to %s", MODEL_PATH)
    return pipeline

if __name__ == "__main__":
    train_and_save()
