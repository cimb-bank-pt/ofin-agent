"""Tracing turns on only with OTEL_EXPORT=gcp and keeps the ct.* attributes."""

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

from app import telemetry


class _MemoryExporter(SpanExporter):
    def __init__(self, project_id=None, resource_regex=None):
        self.resource_regex = resource_regex
        self.spans = []

    def export(self, spans):
        self.spans.extend(spans)
        return SpanExportResult.SUCCESS


def test_tracing_off_without_flag(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORT", raising=False)
    assert telemetry.setup_tracing(FastAPI()) is False


def test_tracing_on_reads_ct_attributes(monkeypatch):
    import opentelemetry.exporter.cloud_trace as cloud_trace

    made = []

    def fake_exporter(**kwargs):
        made.append(_MemoryExporter(**kwargs))
        return made[-1]

    monkeypatch.setattr(cloud_trace, "CloudTraceSpanExporter", fake_exporter)
    monkeypatch.setenv("OTEL_EXPORT", "gcp")
    monkeypatch.setenv("OTEL_RESOURCE_ATTRIBUTES", "ct.release_id=rel-1,ct.agent_identifier=ofin")

    assert telemetry.setup_tracing(FastAPI()) is True
    assert made[0].resource_regex == r"^ct\."
    resource = trace.get_tracer_provider().resource
    assert resource.attributes["ct.release_id"] == "rel-1"
    assert resource.attributes["ct.agent_identifier"] == "ofin"
