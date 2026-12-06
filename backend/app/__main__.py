"""python -m app — workers=1, sem reload."""

from __future__ import annotations

import uvicorn

from app.config import get_settings
from app.logging_setup import setup_logging


def main() -> None:
    settings = get_settings()
    setup_logging(
        settings.log_level,
        log_dir=settings.log_dir,
        jsonl_enabled=settings.log_jsonl_enabled,
    )
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        workers=1,
        reload=False,
        factory=False,
    )


if __name__ == "__main__":
    main()
