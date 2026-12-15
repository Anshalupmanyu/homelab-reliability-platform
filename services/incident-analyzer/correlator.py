def correlate_incident(
    alert: dict,
    metrics: dict,
    logs: dict,
    k8s: dict,
) -> dict:
    """Apply deterministic SRE heuristics to synthesize a root-cause report."""
    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})
    alertname = labels.get("alertname", "UnknownAlert")
    severity = labels.get("severity", "warning")
    namespace = labels.get("namespace", "apps")
    pod = labels.get("pod")

    oom_pods = [
        p for p in k8s.get("pods", []) if p.get("last_terminated_reason") == "OOMKilled"
    ]
    crash_pods = [
        p for p in k8s.get("pods", []) if p.get("waiting_reason") == "CrashLoopBackOff"
    ]

    api_5xx = metrics.get("api_5xx_rate", 0.0)
    worker_fail = metrics.get("worker_fail_rate", 0.0)
    throttle_ratio = metrics.get("pod_cpu_throttle_ratio", 0.0)

    if oom_pods or alertname == "PodOOMKilled":
        target = oom_pods[0]["pod"] if oom_pods else (pod or "worker")
        root_cause = f"Container Memory Exhaustion (OOMKilled / Exit Code 137) on `{target}`."
        remediation = (
            f"Inspect memory-intensive tasks (`memory_leak`) or increase `resources.limits.memory` "
            f"on `{target}`. Check `kubectl describe pod {target} -n {namespace}`."
        )
    elif crash_pods or alertname == "PodCrashLooping":
        target = crash_pods[0]["pod"] if crash_pods else (pod or "unknown")
        root_cause = f"Pod `{target}` is stuck in `CrashLoopBackOff`."
        remediation = f"Check container logs: `kubectl logs {target} -n {namespace} --previous`."
    elif (isinstance(api_5xx, float) and api_5xx > 0.05) or alertname == "HighAPI5xxRate":
        root_cause = "FastAPI is returning 5xx/503 responses (likely downstream Redis unavailability)."
        remediation = f"Verify Redis endpoints: `kubectl get pods,endpoints -n {namespace} -l app=redis`."
    elif (isinstance(worker_fail, float) and worker_fail > 0) or alertname == "HighWorkerFailureRate":
        root_cause = "Background worker job failure rate exceeded 5%."
        remediation = "Inspect failed job_ids and trace_ids in Loki/Tempo for application exceptions."
    elif (isinstance(throttle_ratio, float) and throttle_ratio > 0.5) or alertname == "WorkerCPUThrottling":
        root_cause = "Worker pod is experiencing >50% CFS CPU throttling."
        remediation = "Check for CPU-bound tasks (`cpu_spike`) or raise `resources.limits.cpu`."
    else:
        root_cause = annotations.get("description") or f"Alert `{alertname}` fired in `{namespace}`."
        remediation = f"Inspect pods and events in `{namespace}` via `kubectl get events -n {namespace}`."

    return {
        "alertname": alertname,
        "severity": severity,
        "namespace": namespace,
        "pod": pod,
        "root_cause": root_cause,
        "remediation": remediation,
        "job_ids": logs.get("job_ids", []),
        "trace_ids": logs.get("trace_ids", []),
        "last_log": logs.get("entries", ["No recent ERROR logs found"])[0] if logs.get("entries") else "No recent ERROR logs found",
        "metrics": metrics,
        "k8s_warnings": k8s.get("warnings", []),
    }
