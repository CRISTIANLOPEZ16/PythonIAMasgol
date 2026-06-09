from opentelemetry import trace

from payment_service.models import PaymentTelemetryInput
from payment_service.telemetry import record_payment_attributes


tracer = trace.get_tracer("payment-service.application")


class PaymentService:
    async def initiate(self, payload: PaymentTelemetryInput) -> PaymentTelemetryInput:
        with tracer.start_as_current_span("payment.initiate") as span:
            record_payment_attributes(span, operation="initiate", **payload.model_dump())
            return payload.model_copy(update={"status": payload.status or "pending"})

    async def status(self, payload: PaymentTelemetryInput) -> PaymentTelemetryInput:
        with tracer.start_as_current_span("payment.status_check") as span:
            record_payment_attributes(span, operation="status_check", **payload.model_dump())
            return payload

    async def refund(self, payload: PaymentTelemetryInput) -> PaymentTelemetryInput:
        with tracer.start_as_current_span("payment.refund") as span:
            record_payment_attributes(span, operation="refund", **payload.model_dump())
            return payload.model_copy(update={"status": payload.status or "refunded"})
