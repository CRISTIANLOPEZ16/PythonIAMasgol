# payment-service observability exercise

Repositorio de ejercicio para agregar trazabilidad distribuida a un microservicio de pagos usando OpenTelemetry, FastAPI y W3C Trace Context.

## Resumen

El objetivo es instrumentar `payment-service` para que pueda participar en una arquitectura de microservicios donde servicios upstream, como `order-service` o `fraud-detection-service`, propaguen contexto de trazas con el header `traceparent`.

La implementacion incluye:

- extraccion de contexto W3C `traceparent` / `tracestate`;
- spans de negocio para endpoints de pagos;
- atributos de pago en spans: `payment.id`, `payment.amount`, `payment.status`, `payment.operation` y `payment.error_details`;
- exportacion OTLP gRPC hacia `localhost:4317`;
- propagacion de headers para llamadas downstream;
- instrumentacion preparada para FastAPI, asyncpg y Redis;
- logs estructurados correlados con `trace_id` y `span_id`;
- tests con exporter en memoria.

## Estructura

```text
.
├── context.md
├── payment_service/
│   ├── README.md
│   ├── main.py
│   ├── models.py
│   ├── requirements.txt
│   ├── service.py
│   └── telemetry.py
├── skills/
│   └── SKILL.md
└── tests/
    └── test_payment_service.py
```

## Sistemas y herramientas usadas

- Codex como asistente de IA para implementar y revisar el ejercicio.
- Skill local `Microservices Telemetry, SOLID, and Good Practices`.
- FastAPI para la API HTTP.
- OpenTelemetry Python SDK para tracing.
- OTLP gRPC exporter para enviar spans a `localhost:4317`.
- W3C Trace Context para propagacion distribuida.
- `structlog` para logs estructurados.
- `pytest` y `FastAPI TestClient` para pruebas.

## Instalacion

```bash
python3 -m venv payment_service/venv
source payment_service/venv/bin/activate
pip install -r payment_service/requirements.txt
```

## Ejecutar la aplicacion

Con backend OTLP real en `localhost:4317`:

```bash
export OTEL_SERVICE_NAME=payment-service
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
uvicorn payment_service.main:app --reload
```

Sin backend OTLP, usando exporter en memoria:

```bash
PAYMENT_SERVICE_IN_MEMORY_EXPORTER=true uvicorn payment_service.main:app --reload
```

## Probar rapidamente

```bash
curl -X POST http://localhost:8000/payments/initiate \
  -H 'content-type: application/json' \
  -H 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' \
  -d '{"payment_id":"pay_abc123","amount":149.99,"status":"pending","error_details":null}'
```

La respuesta debe incluir:

- `trace_id` con el trace id recibido en `traceparent`;
- `downstream_trace_headers.traceparent` para propagar contexto a otros servicios.

## Tests

```bash
source payment_service/venv/bin/activate
PAYMENT_SERVICE_IN_MEMORY_EXPORTER=true pytest -q
```

Los tests validan propagacion W3C, creacion de spans, atributos de pago, spans de error y exclusion de campos sensibles.

## Documentacion detallada

La guia completa del servicio esta en:

```text
payment_service/README.md
```

Alli se encuentra el mapeo requisito por requisito, ejemplos de `curl`, notas sobre OTLP y detalles sobre PostgreSQL y Redis como spans hijos.
