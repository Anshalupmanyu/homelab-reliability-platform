from correlator import correlate_incident


def test_correlate_oomkilled():
    alert = {
        "labels": {
            "alertname": "PodOOMKilled",
            "severity": "critical",
            "namespace": "apps",
            "pod": "worker-1",
        }
    }
    k8s = {
        "pods": [{"pod": "worker-1", "last_terminated_reason": "OOMKilled"}],
        "warnings": [],
    }
    report = correlate_incident(
        alert=alert,
        metrics={},
        logs={"entries": [], "job_ids": ["j1"], "trace_ids": ["t1"]},
        k8s=k8s,
    )

    assert "OOMKilled" in report["root_cause"]
    assert report["job_ids"] == ["j1"]


def test_correlate_redis_outage():
    alert = {
        "labels": {
            "alertname": "HighAPI5xxRate",
            "severity": "critical",
            "namespace": "apps",
        }
    }
    metrics = {"api_5xx_rate": 0.5}
    report = correlate_incident(
        alert=alert,
        metrics=metrics,
        logs={"entries": []},
        k8s={"pods": [], "warnings": []},
    )

    assert "Redis" in report["root_cause"]
