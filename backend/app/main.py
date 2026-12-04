"""Application entry point for the LastMile FastAPI service.

Exposes the FastAPI app defined in :mod:`app.predict` so the service can be
started with ``uvicorn app.main:app``.
"""
from app.predict import app

__all__ = ["app"]
