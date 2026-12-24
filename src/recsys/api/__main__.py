"""Start the server: `python -m recsys.api`. This is what the container runs.

HOST (127.0.0.1), PORT (8000) and LOG_LEVEL (info) come from the environment; hosting services
such as Cloud Run choose the port and pass it as PORT. One process: to serve more, run more
containers.
"""

import logging
import os

import uvicorn


def main() -> None:
    level = os.environ.get("LOG_LEVEL", "info").lower()
    logging.basicConfig(level=level.upper(), format="%(levelname)s %(name)s: %(message)s")
    uvicorn.run(
        "recsys.api.app:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        log_level=level,
        timeout_graceful_shutdown=5,  # Docker and Cloud Run kill the process after 10 seconds
    )


if __name__ == "__main__":
    main()
