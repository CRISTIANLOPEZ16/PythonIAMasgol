import logging
import os
from typing import Any

import structlog
from fastapi import FastAPI
from opentelemetry import propagate, trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.propagators.composite import CompositePropagator
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Span, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator


SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "payment-service")
OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
IN_MEMORY_SPAN_EXPORTER: InMemorySpanExporter | None = None


def configure_telemetry(app: FastAPI) -> None:
    global IN_MEMORY_SPAN_EXPORTER

    resource = Resource.create(
        {
            "service.name": SERVICE_NAME,
            "deployment.environment": os.getenv("ENVIRONMENT", "local"),
        }
    )

    provider = TracerProvider(resource=resource)
    if os.getenv("PAYMENT_SERVICE_IN_MEMORY_EXPORTER") == "true":
        IN_MEMORY_SPAN_EXPORTER = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(IN_MEMORY_SPAN_EXPORTER))
    else:
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=OTLP_ENDPOINT, insecure=True))
        )

    trace.set_tracer_provider(provider)
    propagate.set_global_textmap(
        CompositePropagator([TraceContextTextMapPropagator()])
    )

    instrument_optional_dependencies(provider)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)


def instrument_optional_dependencies(provider: TracerProvider) -> None:
    try:
        from opentelemetry.instrumentation.asyncpg import AsyncPGInstrumentor

        AsyncPGInstrumentor().instrument(tracer_provider=provider)
    except ImportError:
        logging.getLogger(__name__).warning(
            "asyncpg instrumentation skipped; install asyncpg to enable DB spans"
        )

    try:
        from opentelemetry.instrumentation.redis import RedisInstrumentor

        RedisInstrumentor().instrument(tracer_provider=provider)
    except ImportError:
        logging.getLogger(__name__).warning(
            "Redis instrumentation skipped; install redis to enable cache spans"
        )


def get_in_memory_span_exporter() -> InMemorySpanExporter:
    if IN_MEMORY_SPAN_EXPORTER is None:
        raise RuntimeError("In-memory span exporter is not enabled")
    return IN_MEMORY_SPAN_EXPORTER


def configure_logging() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    structlog.configure(
        processors=[
            add_trace_context,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        cache_logger_on_first_use=True,
    )


def add_trace_context(
    _logger: Any,
    _method_name: str,
    event_dict: dict[str, Any],
) -> dict[str, Any]:
    span_context = trace.get_current_span().get_span_context()
    if span_context.is_valid:
        event_dict["trace_id"] = f"{span_context.trace_id:032x}"
        event_dict["span_id"] = f"{span_context.span_id:016x}"
    event_dict["service.name"] = SERVICE_NAME
    return event_dict


def current_trace_id() -> str:
    span_context = trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return ""
    return f"{span_context.trace_id:032x}"


def record_payment_attributes(
    span: Span,
    *,
    operation: str,
    payment_id: str,
    amount: float,
    status: str,
    error_details: str | None,
) -> None:
    span.set_attribute("payment.id", payment_id)
    span.set_attribute("payment.amount", amount)
    span.set_attribute("payment.status", status)
    span.set_attribute("payment.operation", operation)

    if error_details:
        span.set_attribute("payment.error_details", error_details)
        span.set_status(Status(StatusCode.ERROR, error_details))


def injectable_trace_headers() -> dict[str, str]:
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    return {
        key: value
        for key, value in carrier.items()
        if key.lower() in {"traceparent", "tracestate"}
    }
