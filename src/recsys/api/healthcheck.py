"""Exit code 0 when the server in this container answers /health. Used by the Dockerfile.

Python's own HTTP client, so the image needs no curl.
"""

import os
import sys
from http.client import HTTPConnection, HTTPException


def is_healthy(port: int) -> bool:
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", "/health")
        return connection.getresponse().status == 200
    except (OSError, HTTPException):
        return False
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(0 if is_healthy(int(os.environ.get("PORT", "8000"))) else 1)
