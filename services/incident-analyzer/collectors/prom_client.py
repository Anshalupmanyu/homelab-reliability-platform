import os
import httpx

PROMETHEUS_URL = os.getenv(
    "PROMETHEUS_URL",
    "http://kube-prometheus-stack-prometheus.monitoring.svc.cluster.local:9090",
)


async def _instant_query(client: httpx.AsyncClient, promql: str) -> list[dict]:
    try:
        resp = await client.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params={"query": promql},
            timeout=5.0,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("status") == "success":
            return data.get("data", {}).get("result", [])
    except Exception as exc:
        return [{"error": str(exc)}]
    return []


async def collect_metrics(namespace: str, pod: str | None = None) -> dict:
    """Query Prometheus for memory usage, CPU throttling, and error rates."""
    pod_filter = f',pod="{pod}"' if pod else ""
    queries = {
        "api_5xx_rate": f'sum(rate(http_requests_total{{namespace="{namespace}",status="5xx"}}[2m]))',
        "worker_fail_rate": f'sum(rate(worker_jobs_processed_total{{namespace="{namespace}",status="failed"}}[2m]))',
        "pod_memory_bytes": f'sum(container_memory_working_set_bytes{{namespace="{namespace}",container!=""{pod_filter}}}) by (pod)',
        "pod_cpu_throttle_ratio": (
            f'sum(rate(container_cpu_cfs_throttled_periods_total{{namespace="{namespace}"{pod_filter}}}[2m])) '
            f'/ clamp_min(sum(rate(container_cpu_cfs_periods_total{{namespace="{namespace}"{pod_filter}}}[2m])), 0.001)'
        ),
    }

    results: dict = {}
    async with httpx.AsyncClient() as client:
        for key, expr in queries.items():
            series = await _instant_query(client, expr)
            if series and "value" in series[0]:
                results[key] = float(series[0]["value"][1])
            elif series and "error" in series[0]:
                results[key] = f"query_error: {series[0]['error']}"
            else:
                results[key] = 0.0
    return results
