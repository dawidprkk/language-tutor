"""Write the API's OpenAPI schema to packages/shared/openapi.json.

Run: uv run python -m tutor_api.export_openapi
"""

import json
from pathlib import Path
from typing import Any

from tutor_api.main import app

OPENAPI_PATH = Path(__file__).resolve().parents[3] / "packages" / "shared" / "openapi.json"


def render_schema() -> str:
    """The current schema as sorted, indented JSON with a trailing newline."""
    schema: dict[str, Any] = app.openapi()
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main() -> None:
    OPENAPI_PATH.write_text(render_schema(), encoding="utf-8")
    print(f"Wrote {OPENAPI_PATH}")


if __name__ == "__main__":
    main()
