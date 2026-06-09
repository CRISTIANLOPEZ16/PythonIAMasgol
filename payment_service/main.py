import structlog
from fastapi import FastAPI, Query

from payment_service.models import PaymentResponse, PaymentTelemetryInput
from payment_service.service import PaymentService
from payment_service.telemetry import (
    configure_logging,
    configure_telemetry,
    current_trace_id,
    injectable_trace_headers,
)


configure_logging()

logger = structlog.get_logger()
app = FastAPI(title="payment-service telemetry exercise")
configure_telemetry(app)
payment_service = PaymentService()


def to_response(result: PaymentTelemetryInput) -> PaymentResponse:
    return PaymentResponse(
        payment_id=result.payment_id,
        amount=result.amount,
        status=result.status,
        trace_id=current_trace_id(),
        downstream_trace_headers=injectable_trace_headers(),
    )


@app.post("/payments/initiate", response_model=PaymentResponse)
async def initiate_payment(payload: PaymentTelemetryInput) -> PaymentResponse:
    logger.info(
        "payment.initiated",
        payment_id=payload.payment_id,
        amount=payload.amount,
        status=payload.status,
        error_details=payload.error_details,
    )
    result = await payment_service.initiate(payload)
    return to_response(result)


@app.get("/payments/{payment_id}/status", response_model=PaymentResponse)
async def get_payment_status(
    payment_id: str,
    amount: float = Query(..., ge=0),
    status: str = Query(...),
    error_details: str | None = Query(default=None),
) -> PaymentResponse:
    payload = PaymentTelemetryInput(
        payment_id=payment_id,
        amount=amount,
        status=status,
        error_details=error_details,
    )
    logger.info(
        "payment.status_check",
        payment_id=payload.payment_id,
        amount=payload.amount,
        status=payload.status,
        error_details=payload.error_details,
    )
    result = await payment_service.status(payload)
    return to_response(result)


@app.post("/payments/{payment_id}/refund", response_model=PaymentResponse)
async def process_refund(
    payment_id: str,
    payload: PaymentTelemetryInput,
) -> PaymentResponse:
    payload = payload.model_copy(update={"payment_id": payment_id})
    logger.info(
        "payment.refund",
        payment_id=payload.payment_id,
        amount=payload.amount,
        status=payload.status,
        error_details=payload.error_details,
    )
    result = await payment_service.refund(payload)
    return to_response(result)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
