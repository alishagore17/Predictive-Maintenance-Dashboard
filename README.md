# Predictive Maintenance Dashboard

A runnable end-to-end demonstration that simulates industrial sensor telemetry, predicts whether equipment may fail within the next 24 hours, displays live readings, and sends alerts when predicted risk reaches **0.70**.

## Architecture

- `data_generator.py` simulates five metrics: temperature, vibration, pressure, RPM and current.
- `train_model.py` creates synthetic historical labelled data and trains a Random Forest binary classifier.
- `model_service.py` loads the model and exposes REST endpoints for prediction, telemetry history and alerts.
- `alert.py` delivers optional email and/or webhook notifications.
- `app.py` serves the interactive browser dashboard.
- Docker Compose runs the model API, dashboard and streaming generator as separate services.

This assignment uses a simulated stream over HTTP rather than Kafka, which satisfies the simulated data generator option. The generated training labels are synthetic and are intended for demonstrating the complete workflow, not for making real industrial safety decisions.

## Run in GitHub Codespaces

1. Upload or push all ten project files into one repository folder.
2. Open that folder in a Codespace with Docker available.
3. In the terminal, run:

   ```bash
   docker compose up --build
   ```

4. Wait for the model service health check to pass. The model service automatically trains and saves a model the first time it starts.
5. Open the **Ports** tab and visit port **5000** for the dashboard.
6. Port **8000** exposes the model API.

The generator sends one sensor reading approximately every two seconds. Dashboard charts and readings refresh every two seconds.

## Configure alerts

Alerts are disabled until at least one destination is configured. Create a local `.env` file (do not commit credentials):

```dotenv
ALERT_WEBHOOK_URL=https://your-webhook-endpoint
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USERNAME=your-account
SMTP_PASSWORD=your-app-password
SMTP_USE_TLS=true
ALERT_FROM=alerts@example.com
ALERT_TO=operator@example.com
```

You can configure webhook only, email only, or both. Restart after changing environment values:

```bash
docker compose up -d
```

The alert is triggered when predicted probability is greater than or equal to `ALERT_THRESHOLD` (default `0.7`). Set the same environment variable on the model service if you change the threshold.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Model service health |
| POST | `/sensor-data` | Submit a sensor reading and receive prediction |
| GET | `/latest` | Most recent reading |
| GET | `/history` | Recent telemetry and predictions |
| GET | `/alerts` | Recent triggered alerts |

Example request:

```bash
curl -X POST http://localhost:8000/sensor-data \
  -H "Content-Type: application/json" \
  -d '{"temperature":105,"vibration":9.2,"pressure":5.8,"rpm":1250,"current":31}'
```

All five numeric metrics are required. The response includes `failure_probability`, `threshold`, `alert_triggered` and `alert_delivery`.

## Model details

The model is a scikit-learn `RandomForestClassifier` trained on generated historical records. The binary target `failure_within_24h` represents whether a simulated failure occurs within a 24-hour prediction horizon. The training script prints a holdout classification report and ROC-AUC when available. The serialized model is stored in the Docker named volume `model-data`.

To retrain from scratch:

```bash
docker compose down
docker volume rm predictive_maintenance_dashboard_model-data
docker compose up --build
```

Docker Compose volume names are usually prefixed by the project directory name. If the command above does not find the volume, list volumes with `docker volume ls` and remove the matching `*_model-data` volume.

## Local development without Docker

Use Python 3.11:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python train_model.py
```

In separate terminals:

```bash
python model_service.py
python app.py
```

Then run the generator with:

```bash
MODEL_SERVICE_URL=http://localhost:8000 python data_generator.py
```

On Windows PowerShell, set the variable with `$env:MODEL_SERVICE_URL="http://localhost:8000"` before starting the generator.

## Important limitations

- The model is trained on synthetic data. Replace it with representative, quality-checked historical equipment records before operational use.
- The API keeps recent history and alerts in memory; restarting the service clears those records. The trained model persists in the Docker volume.
- For production, add authentication, TLS, durable storage, monitoring, alert deduplication/rate limiting, model validation and industrial controls review.
- The dashboard loads Chart.js from a public CDN, so charts require internet access in the browser. Numeric values and API services still run locally.
