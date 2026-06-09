# payment-service distributed tracing

Ejercicio para agregar trazabilidad distribuida basada en OpenTelemetry a `payment-service`.

## Objetivo

Usando herramientas de IA, se agrego tracing distribuido para que:

- Cada request entrante propague contexto desde servicios upstream usando W3C TraceContext headers, especialmente `traceparent`.
- Cada endpoint cree spans con atributos significativos: `payment_id`, `amount`, `status` y `error_details`.
- Los spans se exporten al backend OTLP gRPC en `localhost:4317`.
- El contexto de traza se propague a operaciones async downstream: queries PostgreSQL y llamadas Redis deben aparecer como spans hijos cuando esas dependencias reales existan.
- Errores y excepciones queden registrados en spans con status OpenTelemetry apropiado.
- Exista al menos un test basico que valide la creacion de spans para un endpoint.

## Herramientas y sistemas utilizados

- Codex, como asistente de IA para revisar el contexto, aplicar el skill local y generar la implementacion.
- Skill local `Microservices Telemetry, SOLID, and Good Practices`, ubicado en `skills/SKILL.md`.
- FastAPI para exponer los endpoints HTTP del servicio.
- OpenTelemetry Python SDK para crear `TracerProvider`, recursos, processors y spans.
- W3C Trace Context para extraer e inyectar `traceparent` y `tracestate`.
- OTLP gRPC exporter para enviar trazas a `http://localhost:4317`.
- `opentelemetry-instrumentation-fastapi` para spans HTTP server.
- `opentelemetry-instrumentation-asyncpg` para spans de PostgreSQL cuando se use `asyncpg`.
- `opentelemetry-instrumentation-redis` para spans de Redis cuando se use `redis`.
- `structlog` para logs estructurados correlados con `trace_id` y `span_id`.
- `pytest` y `FastAPI TestClient` para validar la telemetria en memoria.

## Archivos principales

- `payment_service/main.py`: endpoints HTTP y respuestas con `trace_id` y headers propagables.
- `payment_service/service.py`: spans de negocio por operacion.
- `payment_service/telemetry.py`: configuracion centralizada de OpenTelemetry, propagacion W3C, OTLP exporter, instrumentacion y logs.
- `payment_service/models.py`: contrato de entrada con `payment_id`, `amount`, `status` y `error_details`.
- `tests/test_payment_service.py`: pruebas de propagacion, spans, atributos y errores.

## Mapeo de requisitos

| Requisito | Implementacion |
| --- | --- |
| Extraer `traceparent` entrante | `FastAPIInstrumentor` + `TraceContextTextMapPropagator` en `telemetry.py` |
| Crear spans por endpoint | `payment.initiate`, `payment.status_check`, `payment.refund` en `service.py` |
| Atributos de pago | `record_payment_attributes()` en `telemetry.py` |
| Exportar a OTLP gRPC `localhost:4317` | `OTLPSpanExporter(endpoint=OTLP_ENDPOINT, insecure=True)` |
| Propagar a downstream | `injectable_trace_headers()` genera `traceparent`/`tracestate` para llamadas internas |
| PostgreSQL y Redis como child spans | `AsyncPGInstrumentor` y `RedisInstrumentor` se configuran antes de crear clientes |
| Errores con status OTEL | `Status(StatusCode.ERROR, error_details)` cuando existe `error_details` |
| Test basico de span | `test_initiate_payment_uses_inbound_trace_context_and_injects_downstream_headers` |

## Instalacion

Desde la raiz del proyecto:

```bash
python3 -m venv payment_service/venv
source payment_service/venv/bin/activate
pip install -r payment_service/requirements.txt
```

## Ejecutar con backend OTLP real

El exporter envia trazas a `http://localhost:4317` por defecto. Antes de iniciar la app, levanta un backend compatible con OTLP gRPC, por ejemplo Jaeger u OpenTelemetry Collector.

```bash
export OTEL_SERVICE_NAME=payment-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
uvicorn payment_service.main:app --reload
```

Si no hay backend escuchando en `localhost:4317`, veras un warning similar a:

```text
StatusCode.UNAVAILABLE encountered while exporting traces to localhost:4317
```

Eso significa que la app genero spans, pero no pudo exportarlos porque el backend OTLP no esta disponible.

## Ejecutar sin backend OTLP

Para desarrollo local o pruebas sin Jaeger/Collector, usa el exporter en memoria:

```bash
PAYMENT_SERVICE_IN_MEMORY_EXPORTER=true uvicorn payment_service.main:app --reload
```

## Probar endpoints manualmente

### 1. Iniciar pago con `traceparent`

```bash
curl -X POST http://localhost:8000/payments/initiate \
  -H 'content-type: application/json' \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  -d '{"payment_id":"pay_abc123","amount":149.99,"status":"pending","error_details":null}'
```

Validaciones esperadas:

- La respuesta contiene `trace_id` igual a `4bf92f3577b34da6a3ce929d0e0e4736`.
- La respuesta contiene `downstream_trace_headers.traceparent`.
- En el backend OTLP aparece un span de negocio `payment.initiate`.

### 2. Consultar estado

```bash
curl 'http://localhost:8000/payments/pay_abc123/status?amount=149.99&status=completed'
```

Validaciones esperadas:

- La respuesta contiene `status=completed`.
- Se crea el span `payment.status_check`.
- El span contiene `payment.id`, `payment.amount`, `payment.status` y `payment.operation`.

### 3. Procesar reembolso

```bash
curl -X POST http://localhost:8000/payments/pay_abc123/refund \
  -H 'content-type: application/json' \
  -d '{"payment_id":"pay_abc123","amount":149.99,"status":"refunded","error_details":null}'
```

Validaciones esperadas:

- Se crea el span `payment.refund`.
- El nombre del span no contiene IDs dinamicos como `pay_abc123`.

### 4. Validar errores en spans

```bash
curl -X POST http://localhost:8000/payments/initiate \
  -H 'content-type: application/json' \
  -d '{"payment_id":"pay_failed","amount":35.0,"status":"failed","error_details":"issuer_timeout"}'
```

Validaciones esperadas:

- El span `payment.initiate` queda con `StatusCode.ERROR`.
- El span contiene `payment.error_details=issuer_timeout`.

## Ejecutar tests

Los tests usan `InMemorySpanExporter` para no depender de Jaeger ni de un Collector local.

```bash
source payment_service/venv/bin/activate
PAYMENT_SERVICE_IN_MEMORY_EXPORTER=true pytest -q
```

Casos cubiertos:

- Propagacion del `traceparent` entrante.
- Inyeccion de headers W3C para llamadas downstream.
- Creacion del span `payment.initiate`.
- Creacion de spans `payment.status_check` y `payment.refund`.
- Atributos de pago en spans.
- Span de error cuando existe `error_details`.
- Campos sensibles ignorados en spans: `card_number`, `cvv`, `token`.

## Nota sobre PostgreSQL y Redis

Este ejercicio no crea conexiones reales a PostgreSQL ni Redis. La instrumentacion queda preparada en `telemetry.py` para que, cuando el servicio agregue clientes `asyncpg` o `redis`, sus operaciones aparezcan como spans hijos dentro de la misma traza.

La regla importante es mantener esta configuracion antes de crear pools o clientes:

```python
instrument_optional_dependencies(provider)
FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
```

Asi las queries y llamadas downstream heredan el contexto activo del request.
