import json
import logging
from fastapi import FastAPI, Request
from collectors.prom_client import collect_metrics
from collectors.loki_client import collect_error_logs
from collectors.k8s_client import collect_k8s_context
from correlator import correlate_incident
from notifier import send_discord_report

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("incident-analyzer")

app = FastAPI(title="HRP SRE Incident Analyzer")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/webhook")
async def alertmanager_webhook(request: Request):
    payload = await request.json()
    alerts = payload.get("alerts", [])
    reports = []

    for alert in alerts:
        if alert.get("status") != "firing":
            continue

        labels = alert.get("labels", {})
        namespace = labels.get("namespace", "apps")
        pod = labels.get("pod")

        metrics = await collect_metrics(namespace=namespace, pod=pod)
        logs = await collect_error_logs(namespace=namespace)
        k8s = collect_k8s_context(namespace=namespace, pod_name=pod)

        report = correlate_incident(alert=alert, metrics=metrics, logs=logs, k8s=k8s)
        discord_sent = False
        try:
            discord_sent = await send_discord_report(report)
        except Exception as exc:
            logger.error(json.dumps({"event": "discord_notify_failed", "error": str(exc)}))

        logger.info(json.dumps({
            "event": "incident_analyzed",
            "alertname": report["alertname"],
            "severity": report["severity"],
            "root_cause": report["root_cause"],
            "job_ids": report["job_ids"],
            "trace_ids": report["trace_ids"],
            "discord_sent": discord_sent,
        }))
        reports.append({**report, "discord_sent": discord_sent})

    return {"processed": len(reports), "reports": reports}
