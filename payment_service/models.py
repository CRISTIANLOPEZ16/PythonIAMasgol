from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PaymentTelemetryInput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    payment_id: str = Field(..., examples=["pay_abc123"])
    amount: float = Field(..., ge=0, examples=[149.99])
    status: str = Field(..., examples=["pending"])
    error_details: Optional[str] = Field(
        default=None,
        description="Non-sensitive error detail for observability and support.",
        examples=["issuer_timeout"],
    )


class PaymentResponse(BaseModel):
    payment_id: str
    amount: float
    status: str
    trace_id: str
    downstream_trace_headers: dict[str, str]
