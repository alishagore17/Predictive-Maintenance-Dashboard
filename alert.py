"""Alert delivery through optional SMTP email and/or HTTP webhook."""
import os
import json
import logging
import smtplib
from email.message import EmailMessage
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

log = logging.getLogger("alerts")

def send_alert(reading, probability, threshold):
    """Send configured notifications. Returns a delivery summary.

    Configure SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD,
    ALERT_FROM, ALERT_TO, SMTP_USE_TLS and/or ALERT_WEBHOOK_URL.
    Missing destinations are intentionally treated as disabled.
    """
    message = {
        "event": "predictive_maintenance_failure_risk",
        "failure_probability": round(float(probability), 4),
        "threshold": float(threshold),
        "timestamp": reading.get("timestamp"),
        "sensors": {k: reading.get(k) for k in
                    ("temperature", "vibration", "pressure", "rpm", "current")}
    }
    outcomes = []
    webhook = os.getenv("ALERT_WEBHOOK_URL", "").strip()
    if webhook:
        try:
            payload = json.dumps(message).encode("utf-8")
            request = Request(webhook, data=payload,
                              headers={"Content-Type": "application/json"},
                              method="POST")
            with urlopen(request, timeout=8) as response:
                outcomes.append({"channel": "webhook", "success": 200 <= response.status < 300})
        except (URLError, HTTPError, TimeoutError, OSError) as exc:
            log.exception("Webhook alert failed")
            outcomes.append({"channel": "webhook", "success": False, "error": str(exc)})

    host = os.getenv("SMTP_HOST", "").strip()
    to_addr = os.getenv("ALERT_TO", "").strip()
    from_addr = os.getenv("ALERT_FROM", "").strip() or os.getenv("SMTP_USERNAME", "").strip()
    if host and to_addr and from_addr:
        try:
            email = EmailMessage()
            email["Subject"] = f"Predictive maintenance alert: {probability:.0%} failure risk"
            email["From"] = from_addr
            email["To"] = to_addr
            email.set_content(
                "Failure risk exceeded the configured threshold.\n\n"
                + json.dumps(message, indent=2)
            )
            port = int(os.getenv("SMTP_PORT", "587"))
            with smtplib.SMTP(host, port, timeout=10) as server:
                if os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes"):
                    server.starttls()
                username = os.getenv("SMTP_USERNAME", "")
                password = os.getenv("SMTP_PASSWORD", "")
                if username:
                    server.login(username, password)
                server.send_message(email)
            outcomes.append({"channel": "email", "success": True})
        except Exception as exc:
            log.exception("Email alert failed")
            outcomes.append({"channel": "email", "success": False, "error": str(exc)})

    if not outcomes:
        log.warning("Risk threshold exceeded, but no alert destination is configured.")
        outcomes.append({"channel": "none_configured", "success": False})
    return outcomes
