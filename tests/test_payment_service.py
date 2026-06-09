import os

os.environ["PAYMENT_SERVICE_IN_MEMORY_EXPORTER"] = "true"
os.environ["OTEL_SERVICE_NAME"] = "payment-service"

from fastapi.testclient import TestClient
from opentelemetry.trace import StatusCode

from payment_service.main import app
from payment_service.telemetry import get_in_memory_span_exporter


INBOUND_TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"


def client() -> TestClient:
    get_in_memory_span_exporter().clear()
    return TestClient(app)


def span_by_name(name: str):
    spans = get_in_memory_span_exporter().get_finished_spans()
    matches = [span for span in spans if span.name == name]
    assert matches, f"Expected span {name!r}, got {[span.name for span in spans]}"
    return matches[-1]


def test_initiate_payment_uses_inbound_trace_context_and_injects_downstream_headers() -> None:
    response = client().post(
        "/payments/initiate",
        headers={"traceparent": f"00-{INBOUND_TRACE_ID}-00f067aa0ba902b7-01"},
        json={
            "payment_id": "pay_abc123",
            "amount": 149.99,
            "status": "pending",
            "error_details": None,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["payment_id"] == "pay_abc123"
    assert body["trace_id"] == INBOUND_TRACE_ID
    assert body["downstream_trace_headers"]["traceparent"].startswith(
        f"00-{INBOUND_TRACE_ID}-"
    )

    span = span_by_name("payment.initiate")
    assert f"{span.context.trace_id:032x}" == INBOUND_TRACE_ID
    assert span.attributes["payment.id"] == "pay_abc123"
    assert span.attributes["payment.amount"] == 149.99
    assert span.attributes["payment.status"] == "pending"
    assert span.attributes["payment.operation"] == "initiate"


def test_status_endpoint_creates_business_span_with_required_fields() -> None:
    response = client().get(
        "/payments/pay_abc123/status",
        params={"amount": 149.99, "status": "completed"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"

    span = span_by_name("payment.status_check")
    assert span.attributes["payment.id"] == "pay_abc123"
    assert span.attributes["payment.amount"] == 149.99
    assert span.attributes["payment.status"] == "completed"
    assert span.attributes["payment.operation"] == "status_check"


def test_refund_endpoint_creates_stable_span_name_without_dynamic_ids() -> None:
    response = client().post(
        "/payments/pay_abc123/refund",
        json={
            "payment_id": "ignored_by_path",
            "amount": 149.99,
            "status": "refunded",
            "error_details": None,
        },
    )

    assert response.status_code == 200
    assert response.json()["payment_id"] == "pay_abc123"

    span = span_by_name("payment.refund")
    assert span.name == "payment.refund"
    assert "pay_abc123" not in span.name
    assert span.attributes["payment.id"] == "pay_abc123"
    assert span.attributes["payment.operation"] == "refund"


def test_error_details_marks_business_span_as_error_without_sensitive_fields() -> None:
    response = client().post(
        "/payments/initiate",
        json={
            "payment_id": "pay_failed",
            "amount": 35.0,
            "status": "failed",
            "error_details": "issuer_timeout",
            "card_number": "4111111111111111",
            "cvv": "123",
            "token": "secret-token",
        },
    )

    assert response.status_code == 200

    span = span_by_name("payment.initiate")
    assert span.status.status_code == StatusCode.ERROR
    assert span.attributes["payment.error_details"] == "issuer_timeout"
    assert "card_number" not in span.attributes
    assert "cvv" not in span.attributes
    assert "token" not in span.attributes
