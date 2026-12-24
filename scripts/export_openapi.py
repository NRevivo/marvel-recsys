"""Write the API's contract to frontend/openapi.json, the source of the TypeScript types.

    uv run python scripts/export_openapi.py && npm --prefix frontend run api:types

Run both after a change in src/recsys/api/schemas.py or a route; a test fails until then. Both
results are committed, so the frontend builds without Python, a running server or any data.
"""

import json
from pathlib import Path

from recsys.api.app import Settings, create_app

OPENAPI_PATH = Path(__file__).resolve().parent.parent / "frontend" / "openapi.json"


def openapi_text() -> str:
    # Only the routes and schemas are read here; the model and catalog are not loaded.
    return json.dumps(create_app(Settings()).openapi(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    OPENAPI_PATH.write_text(openapi_text())
    print(f"Wrote {OPENAPI_PATH.name}")
