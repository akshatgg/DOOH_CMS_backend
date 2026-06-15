"""Minimal stdlib logging configuration.

Kept dependency-free (stdlib only). Mirrors vm-api's pattern of a single
configure_logging() entry point called once at app startup.
"""

import logging
import sys

from app.core.config import settings


def configure_logging() -> None:
    """Configure root logging with a simple console handler."""
    level = logging.DEBUG if settings.is_local else logging.INFO

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)-5.5s [%(name)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Quiet down noisy third-party loggers.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
