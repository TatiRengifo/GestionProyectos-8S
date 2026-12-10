"""Convenience root entrypoint so both `uvicorn app.main:app` and `uvicorn main:app` work."""

from app.main import app  # noqa: F401

if __name__ == "__main__":
    import os
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("AI_HOST", "0.0.0.0"),
        port=int(os.getenv("AI_PORT", "8001")),
        reload=False,
    )
