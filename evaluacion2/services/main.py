"""Entrypoint compatible con Docker y provision_admin."""
from importlib import import_module
from .common import app, SERVICE, conn, hash_password

if SERVICE not in ("auth", "clients", "inventory", "orders", "payments"):
    raise RuntimeError(f"Servicio desconocido: {SERVICE}")

routes = import_module(f".{SERVICE}_routes", package=__package__)
app.include_router(routes.router)
