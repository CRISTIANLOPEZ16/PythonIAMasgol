# Skill: OpenTelemetry Distributed Tracing Best Practices for `payment-service`

## Objective

Add distributed tracing to `payment-service` using OpenTelemetry in a way that is production-ready, testable, secure, and aligned with microservice observability best practices.

The service must support:

* W3C TraceContext propagation through the `traceparent` header.
* Business-level spans for payment operations.
* OTLP gRPC span export to `localhost:4317`.
* Child spans for PostgreSQL and Redis async operations.
* Error recording using OpenTelemetry status codes.
* Basic test coverage for span creation.

---

## Core Best Practices

### 1. Keep Tracing Configuration Outside Business Logic

Tracing setup should live in a dedicated observability module, not inside endpoint handlers.

Recommended responsibility:

```txt
observability/tracing.py
```

This module should configure:

* `TracerProvider`
* `Resource`
* OTLP gRPC exporter
* Span processor
* FastAPI instrumentation
* asyncpg instrumentation
* Redis instrumentation

Endpoint code should only create business spans and add meaningful attributes.

---

### 2. Use Environment-Based Configuration

Do not hardcode service names or exporter endpoints.

Use existing environment variables:

```txt
OTEL_SERVICE_NAME=payment-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

This allows the same code to work across local, staging, and production environments.

Recommended resource attributes:

```txt
service.name
deployment.environment
service.version
```

---

### 3. Use Automatic Instrumentation for Infrastructure Spans

Use OpenTelemetry instrumentation for:

```txt
FastAPI
asyncpg
Redis
```

This ensures:

* Incoming HTTP requests create server spans.
* `traceparent` headers are extracted automatically.
* PostgreSQL queries appear as child spans.
* Redis calls appear as child spans.
* Trace context flows through async operations.

Instrumentation should happen before creating database pools or Redis clients.

---

### 4. Add Manual Business Spans for Payment Operations

Automatic instrumentation shows technical activity.
Manual spans explain business intent.

Each endpoint should create a clear business span:

```txt
payment.initiate
payment.status_check
payment.refund
```

These spans should wrap the important business operation, including DB and Redis calls, so downstream operations appear as children.

---

### 5. Use Consistent Span Attributes

Use stable, searchable attribute names.

Recommended attributes:

```txt
payment.id
payment.amount
payment.status
payment.refund.reason
cache.hit
error.type
error.message
```

Avoid changing names between endpoints.

Good:

```txt
payment.id
payment.status
```

Bad:

```txt
payment_id
paymentId
id_payment
status_payment
```

Consistency makes traces easier to query and correlate.

---

### 6. Avoid Sensitive Data in Spans

Because this is a fintech service, never add sensitive payment data to traces.

Do not record:

```txt
card_number
cvv
bank_account
routing_number
ssn
authorization_token
raw_request_body
full customer PII
```

Safe examples:

```txt
payment.id
payment.amount
payment.status
error.type
cache.hit
```

When in doubt, do not add the attribute.

---

### 7. Record Errors on the Active Span

Every exception inside a traced operation should be recorded in the active span.

Use:

```python
span.record_exception(exc)
span.set_status(Status(StatusCode.ERROR, str(exc)))
```

Also add structured error attributes:

```python
span.set_attribute("error.type", exc.__class__.__name__)
span.set_attribute("error.message", str(exc))
```

This allows failures to be visible in traces, not only in logs.

---

### 8. Keep Logs and Traces Complementary

Do not replace `structlog` with tracing.

Use both:

* Logs explain discrete application events.
* Traces explain request flow across services.
* Trace IDs can later be added to logs for correlation.

Recommended logging pattern:

```txt
Log the event with payment_id and status.
Record the exception on the span when there is a failure.
```

---

### 9. Use the Right Span Processor per Environment

For production:

```txt
BatchSpanProcessor
```

For tests:

```txt
SimpleSpanProcessor
InMemorySpanExporter
```

Reason:

* `BatchSpanProcessor` is more efficient in production.
* `SimpleSpanProcessor` makes tests deterministic.
* `InMemorySpanExporter` avoids dependency on Jaeger or an external collector during tests.

---

### 10. Make Tracing Testable

The tracing setup should allow injecting a test exporter.

This supports tests that validate:

* A business span was created.
* Expected attributes exist.
* Incoming `traceparent` trace id was preserved.
* Error spans are marked with `StatusCode.ERROR`.

Minimum useful test:

```txt
POST /payments/initiate
with traceparent header
assert span name == payment.initiate
assert payment.id exists
assert payment.amount exists
assert trace id matches incoming traceparent
```

---

### 11. Preserve W3C TraceContext

The service must accept upstream trace context from:

```txt
order-service
fraud-detection-service
```

Expected inbound header:

```txt
traceparent
```

The resulting spans in `payment-service` should share the same trace id from the upstream caller.

This enables end-to-end tracing across services.

---

### 12. Ensure Async Context Propagation

PostgreSQL and Redis calls must execute inside the active business span context.

Correct behavior:

```txt
HTTP server span
  └── payment.initiate
        └── PostgreSQL INSERT
```

```txt
HTTP server span
  └── payment.status_check
        ├── Redis GET
        └── PostgreSQL SELECT
```

```txt
HTTP server span
  └── payment.refund
        ├── PostgreSQL UPDATE
        └── Redis PUBLISH
```

If DB or Redis spans appear as independent traces, context propagation is broken.

---

### 13. Use Clear Span Names

Span names should be low-cardinality and stable.

Good:

```txt
payment.initiate
payment.status_check
payment.refund
```

Bad:

```txt
payment.pay_abc123.initiate
refund_for_payment_pay_abc123
status_check_completed_payment_123
```

Never include dynamic IDs in span names.
Use attributes for dynamic values.

---

### 14. Follow Open/Closed Design

The tracing setup should be easy to extend without changing endpoint logic.

Future additions may include:

```txt
HTTP client instrumentation
Kafka instrumentation
Celery instrumentation
Message queue instrumentation
```

This supports future distributed tracing across more service boundaries.

---

## Acceptance Criteria

The implementation follows this skill when:

* Tracing setup is isolated from endpoint business logic.
* FastAPI extracts `traceparent` automatically.
* Each endpoint creates a meaningful business span.
* Spans include consistent payment attributes.
* PostgreSQL and Redis operations appear as child spans.
* Exceptions are recorded on spans with `StatusCode.ERROR`.
* OTLP gRPC exports spans to `localhost:4317`.
* Tests validate span creation and trace context propagation.
* Sensitive fintech data is not added to traces.
* Span names remain stable and low-cardinality.

---

## PR Review Checklist

Before submitting the change, verify:

```txt
[ ] Tracing setup is centralized.
[ ] OTLP endpoint comes from environment variables.
[ ] FastAPI instrumentation is enabled.
[ ] asyncpg instrumentation is enabled before DB pool creation.
[ ] Redis instrumentation is enabled before Redis client creation.
[ ] Business spans exist for all payment endpoints.
[ ] Span names do not contain dynamic IDs.
[ ] Attributes use consistent names.
[ ] No sensitive payment data is recorded.
[ ] Exceptions are recorded on spans.
[ ] Error spans use StatusCode.ERROR.
[ ] Test uses InMemorySpanExporter.
[ ] Test validates traceparent propagation.
```

---

## Suggested AI Prompt for Implementation

Use this prompt with an AI coding tool:

```txt
Add OpenTelemetry distributed tracing to payment-service following these practices:

- Keep tracing setup in a dedicated observability module.
- Use OTEL_SERVICE_NAME and OTEL_EXPORTER_OTLP_ENDPOINT from environment variables.
- Configure OTLP gRPC exporter for localhost:4317.
- Instrument FastAPI, asyncpg, and Redis.
- Ensure instrumentation happens before database and Redis clients are created.
- Add manual business spans for:
  - payment.initiate
  - payment.status_check
  - payment.refund
- Add consistent span attributes:
  - payment.id
  - payment.amount
  - payment.status
  - payment.refund.reason
  - cache.hit
  - error.type
  - error.message
- Do not record sensitive fintech data such as card numbers, CVV, tokens, raw request bodies, or customer PII.
- Record exceptions with span.record_exception(exc).
- Mark failed spans with StatusCode.ERROR.
- Preserve W3C TraceContext propagation from incoming traceparent headers.
- Add a basic test using InMemorySpanExporter that validates span creation and trace id propagation for POST /payments/initiate.
```
