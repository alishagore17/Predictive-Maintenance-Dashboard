# Deployment and Operations Runbook

## 1. Prerequisites

- GitHub Codespaces or a machine with Docker Engine and the Docker Compose plugin.
- Ports 5000 and 8000 available.
- Internet access for initial Python package installation and the dashboard's Chart.js CDN.
- Optional SMTP account or webhook receiver for notifications.

## 2. Deploy

From the directory containing `docker-compose.yml`:

```bash
docker compose build
docker compose up -d
docker compose ps
```

The model service creates the model directory, trains a Random Forest model if no saved model exists, and then starts its REST API. The dashboard and generator wait for the model service health check.

Open port 5000 in the Codespaces Ports tab. The API is available on port 8000.

## 3. Verify the system

```bash
docker compose ps
docker compose logs --tail=100 model-service
docker compose logs --tail=50 data-generator
curl http://localhost:8000/health
curl http://localhost:5000/health
curl http://localhost:8000/latest
```

Expected model health response includes `"status":"ok"` and `"model_loaded":true`. After a short wait, `/latest` should contain the five sensor metrics and a failure probability.

Submit a manual test reading:

```bash
curl -X POST http://localhost:8000/sensor-data \
  -H "Content-Type: application/json" \
  -d '{"temperature":115,"vibration":12,"pressure":4.5,"rpm":1100,"current":36}'
```

The prediction is model-dependent; do not assume a specific test reading will always cross the alert threshold.

## 4. Configure notifications

Set `ALERT_WEBHOOK_URL` and/or SMTP settings in `.env`. Keep `.env` private and out of source control. Recreate the service after changes:

```bash
docker compose up -d --force-recreate model-service
```

Check `docker compose logs -f model-service` for delivery errors. A threshold event is still recorded in the API even if delivery fails. If no destination is configured, the service logs a warning and reports `none_configured`.

## 5. Common troubleshooting

### Containers do not start

```bash
docker compose ps -a
docker compose logs --tail=200
```

Check Docker availability, file names, YAML indentation, and whether ports 5000/8000 are already occupied.

### Model service remains unhealthy

```bash
docker compose logs model-service
```

The first model training can take a short time. Check for dependency installation errors or insufficient memory. Confirm that `/app/models` is writable and that the `model-data` volume is mounted.

### Dashboard says service disconnected

Confirm `model-service` is healthy and that the dashboard uses `MODEL_SERVICE_URL=http://model-service:8000`. From inside the dashboard container, service-to-service traffic uses the Compose service name, not `localhost`.

### No live readings appear

```bash
docker compose logs -f data-generator
curl http://localhost:8000/history
```

Check the generator's `MODEL_SERVICE_URL`. A 400 response means a required metric is missing or non-numeric; a 503 response means the model is not ready.

### No alert email arrives

Check `ALERT_TO`, `ALERT_FROM`, SMTP host/port, username, app password, and TLS settings. Many providers require an app password. Inspect model-service logs for SMTP errors. Check spam/quarantine folders and provider outbound SMTP restrictions.

### Webhook notification fails

Verify the URL is reachable from the container, accepts POST requests with JSON, and does not require unsupported authentication. Inspect model-service logs and the `alert_delivery` field in the prediction response.

### Dashboard chart is blank

The chart library is loaded from jsDelivr. Check browser internet access and the browser developer console. The dashboard's sensor values are still available from the model API.

## 6. Stop, restart and reset

Stop containers but preserve the model:

```bash
docker compose down
```

Restart:

```bash
docker compose up -d
```

Remove containers and the trained-model volume (this forces retraining next start):

```bash
docker compose down -v
docker compose up --build -d
```

## 7. Operational notes

- Alert threshold defaults to 0.70 and is inclusive (`probability >= threshold`).
- Current telemetry and alert history are in-memory and reset when the model service restarts.
- The model file is persisted in the named Docker volume.
- This is an educational prototype. Validate against real labelled data and obtain engineering/safety approval before using predictions in production.
