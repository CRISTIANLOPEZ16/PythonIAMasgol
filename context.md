Background
You are joining the Reliability Platform team at a US fintech. Engineering teams run a microservices architecture and are building centralized observability tooling. The highest-priority gap is distributed tracing: services log individually, but there is no end-to-end trace correlation across service boundaries.

Existing Codebase Context
Below is a simplified snapshot of payment-service, one of the core production services. It has structured logging (structlog) but no tracing. It is called by two upstream services: order-service and fraud-detection-service.

README.md  (excerpt)
# payment-service
 
Stack:     FastAPI 0.110, Python 3.11, asyncpg (PostgreSQL), redis-py (async)
Callers:   order-service, fraud-detection-service (both propagate HTTP headers)
Logging:   structlog (JSON, shipped to Datadog)
Tracing:   NOT YET IMPLEMENTED  <-- this is your task
OTLP:      Jaeger backend  (local: http://localhost:4317, gRPC)
 
Environment variables (already set in .env):
  DATABASE_URL=postgresql+asyncpg://user:pass@db:5432/payments
  REDIS_URL=redis://cache:6379/0
  OTEL_SERVICE_NAME=payment-service
  OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317


payment_service/main.py  (current state)
import structlog
from fastapi import FastAPI, Request
import redis.asyncio as aioredis
import asyncpg
 
logger = structlog.get_logger()
app    = FastAPI()
 
@app.post("/payments/initiate")
async def initiate_payment(request: Request, payload: dict):
    logger.info("payment.initiated", amount=payload.get("amount"))
    # Calls fraud-detection-service internally (HTTP)
    # Writes result to PostgreSQL
    return {"status": "pending", "payment_id": "pay_abc123"}
 
@app.get("/payments/{payment_id}/status")
async def get_payment_status(payment_id: str):
    logger.info("payment.status_check", payment_id=payment_id)
    # Reads from Redis cache, falls back to PostgreSQL
    return {"status": "completed", "payment_id": payment_id}
 
@app.post("/payments/{payment_id}/refund")
async def process_refund(payment_id: str, payload: dict):
    logger.info("payment.refund", payment_id=payment_id, reason=payload.get("reason"))
    # Writes to PostgreSQL, publishes to Redis pub/sub
    return {"status": "refunded", "payment_id": payment_id}

