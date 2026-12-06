"""Exporta JSON Schemas dos modelos Pydantic para contracts/schemas/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SCHEMAS_DIR = ROOT / "contracts" / "schemas"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.domain.models import EXPORT_MODELS  # noqa: E402


def export_schemas() -> list[Path]:
    SCHEMAS_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, model in EXPORT_MODELS.items():
        schema = model.model_json_schema(mode="validation")
        path = SCHEMAS_DIR / f"{name}.schema.json"
        path.write_text(
            json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        written.append(path)
    return written


def main() -> int:
    paths = export_schemas()
    print(f"Exported {len(paths)} schemas to {SCHEMAS_DIR}")
    for path in paths:
        print(f"  - {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
