# Correlación de operaciones sin registrar datos personales ni credenciales.
import logging
from contextvars import ContextVar
from uuid import UUID, uuid4
from fastapi import Request

operation_id = ContextVar("operation_id", default="")

def install_trace(app, component, public=False):
    @app.middleware("http")
    async def trace(request: Request, call_next):
        incoming = request.headers.get("x-operation-id", "")
        try:
            current = str(UUID(incoming)) if not public else str(uuid4())
        except ValueError:
            current = str(uuid4())
        marker = operation_id.set(current)
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Operation-ID"] = current
            return response
        finally:
            logging.getLogger("uvicorn.error").info("operation_id=%s component=%s method=%s status=%s", current, component, request.method, status)
            operation_id.reset(marker)
