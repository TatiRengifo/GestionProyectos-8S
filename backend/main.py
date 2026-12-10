"""Convenience top-level entrypoint supporting `uvicorn main:app` and `python main.py`."""

from __future__ import annotations

import uvicorn

from app.config import Settings
from app.main import app, create_app

__all__ = ["app", "create_app"]


if __name__ == "__main__":
    cfg = Settings.from_env()
    uvicorn.run(
        "app.main:app",
        host=cfg.backend_host,
        port=cfg.backend_port,
        reload=False,
    )
