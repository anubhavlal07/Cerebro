"""Dump the FastAPI OpenAPI document to backend/docs/openapi.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from cerebro.api.main import create_app


def main() -> None:
    default = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    out_path.parent.mkdir(parents=True, exist_ok=True)

    app = create_app()
    schema = app.openapi()
    out_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
