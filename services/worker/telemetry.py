import os
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, Histogram, start_http_server

JOBS_PROCESSED = Counter(
    "worker_jobs_processed_total",
    "Total number of jobs processed by the worker",
    ["task", "status"],
)

JOB_DURATION = Histogram(
    "worker_job_duration_seconds",
    "Time spent processing each job",
    ["task"],
)


def setup_worker_telemetry(service_name: str = "hrp-worker", metrics_port: int = 8001) -> trace.Tracer:
    """Configure OTLP HTTP tracing and start Prometheus /metrics HTTP server."""
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)

    otlp_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if otlp_endpoint:
        exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))

    trace.set_tracer_provider(provider)
    start_http_server(metrics_port)
    return trace.get_tracer(service_name)
