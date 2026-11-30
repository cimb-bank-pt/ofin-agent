"""Traces to Cloud Trace (on only when OTEL_EXPORT=gcp).

The deploy pipeline puts the Control Tower attributes (ct.release_id,
ct.agent_identifier, ct.risk_tier, ...) into OTEL_RESOURCE_ATTRIBUTES.
`Resource.create()` reads that variable. The exporter copies the `ct.*`
resource attributes onto every span as labels, so the Control Tower sanity
check can find this agent's traces.
"""

import os

from fastapi import FastAPI

from app.config import settings


def setup_tracing(app: FastAPI) -> bool:
    """Send spans to Cloud Trace. Return False when tracing is off."""
    if os.environ.get("OTEL_EXPORT", "").lower() != "gcp":
        return False

    from opentelemetry import trace
    from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider(resource=Resource.create({"service.name": settings.APP_NAME}))
    exporter = CloudTraceSpanExporter(project_id=settings.PROJECT_ID, resource_regex=r"^ct\.")
    provider.add_span_processor(BatchSpanProcessor(exporter))
    # ADK and the FastAPI instrumentation both use this global provider.
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,healthz")
    return True
