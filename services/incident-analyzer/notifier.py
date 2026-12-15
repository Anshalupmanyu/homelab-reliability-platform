import os
import httpx


async def send_discord_report(report: dict) -> bool:
    """Post a rich diagnostic embed to Discord if DISCORD_WEBHOOK_URL is configured."""
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return False

    color = 0xE74C3C if report["severity"] == "critical" else 0xF39C12
    job_ids = ", ".join(report["job_ids"]) or "N/A"
    trace_ids = ", ".join(report["trace_ids"]) or "N/A"
    warnings = "\n".join(report["k8s_warnings"][:3]) or "None"

    payload = {
        "username": "HRP SRE Incident Analyzer",
        "embeds": [
            {
                "title": f"[{report['severity'].upper()}] {report['alertname']}",
                "color": color,
                "fields": [
                    {"name": "Root Cause Hypothesis", "value": report["root_cause"], "inline": False},
                    {"name": "Namespace / Pod", "value": f"`{report['namespace']}` / `{report.get('pod') or 'N/A'}`", "inline": True},
                    {"name": "Offending Job IDs", "value": f"`{job_ids}`", "inline": True},
                    {"name": "Trace IDs", "value": f"`{trace_ids}`", "inline": False},
                    {"name": "Recent K8s Warnings", "value": f"```{warnings[:900]}```", "inline": False},
                    {"name": "Last Error Log", "value": f"```{report['last_log'][:900]}```", "inline": False},
                    {"name": "Recommended Remediation", "value": report["remediation"], "inline": False},
                ],
            }
        ],
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(webhook_url, json=payload, timeout=5.0)
        resp.raise_for_status()
    return True
