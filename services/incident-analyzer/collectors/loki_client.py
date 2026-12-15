import json
import os
import time
import httpx

LOKI_URL = os.getenv(
    "LOKI_URL",
    "http://loki.monitoring.svc.cluster.local:3100",
)


async def collect_error_logs(namespace: str, lookback_seconds: int = 300) -> dict:
    """Query Loki for recent ERROR logs in the target namespace and extract job_id/trace_id."""
    end_ns = int(time.time() * 1e9)
    start_ns = end_ns - (lookback_seconds * 1_000_000_000)

    logql = f'{{job="fluentbit"}} |= "\\"namespace_name\\":\\"{namespace}\\"" |= "ERROR"'
    entries: list[str] = []
    job_ids: list[str] = []
    trace_ids: list[str] = []

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{LOKI_URL}/loki/api/v1/query_range",
                params={
                    "query": logql,
                    "start": str(start_ns),
                    "end": str(end_ns),
                    "limit": "15",
                    "direction": "BACKWARD",
                },
                timeout=5.0,
            )
            resp.raise_for_status()
            streams = resp.json().get("data", {}).get("result", [])
            for stream in streams:
                for _, line in stream.get("values", []):
                    try:
                        parsed = json.loads(line)
                        log_obj = parsed.get("message") or parsed.get("log") or parsed
                        if isinstance(log_obj, str):
                            log_obj = json.loads(log_obj)
                        if isinstance(log_obj, dict):
                            entries.append(json.dumps(log_obj)[:400])
                            if log_obj.get("job_id"):
                                job_ids.append(log_obj["job_id"])
                            if log_obj.get("trace_id"):
                                trace_ids.append(log_obj["trace_id"])
                        else:
                            entries.append(line[:400])
                    except Exception:
                        entries.append(line[:400])
    except Exception as exc:
        return {"error": str(exc), "entries": [], "job_ids": [], "trace_ids": []}

    return {
        "entries": entries[:5],
        "job_ids": list(dict.fromkeys(job_ids))[:5],
        "trace_ids": list(dict.fromkeys(trace_ids))[:5],
    }
