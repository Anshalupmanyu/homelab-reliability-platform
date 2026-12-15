from kubernetes import client, config


def _get_core_v1() -> client.CoreV1Api:
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()
    return client.CoreV1Api()


def collect_k8s_context(namespace: str, pod_name: str | None = None) -> dict:
    """Inspect pod termination reasons, restart counts, and recent warning events."""
    try:
        v1 = _get_core_v1()
        pods = v1.list_namespaced_pod(namespace=namespace).items
        events = v1.list_namespaced_event(namespace=namespace).items
    except Exception as exc:
        return {"error": str(exc), "pods": [], "warnings": []}

    pod_summaries = []
    for p in pods:
        if pod_name and p.metadata.name != pod_name:
            continue
        statuses = p.status.container_statuses or []
        for cs in statuses:
            last_term = cs.last_state.terminated if cs.last_state else None
            waiting = cs.state.waiting if cs.state else None
            pod_summaries.append({
                "pod": p.metadata.name,
                "container": cs.name,
                "restarts": cs.restart_count,
                "ready": cs.ready,
                "last_terminated_reason": last_term.reason if last_term else None,
                "last_exit_code": last_term.exit_code if last_term else None,
                "waiting_reason": waiting.reason if waiting else None,
            })

    warnings = [
        f"{e.involved_object.name}: {e.reason} — {e.message}"
        for e in events
        if e.type == "Warning"
    ][-5:]

    return {"pods": pod_summaries, "warnings": warnings}
