"""Write the API contract the web client is generated from. `--check` fails when the file is out of date."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))

from ascend_api.main import contract  # noqa: E402

TARGET = ROOT / "contracts" / "v1" / "openapi.json"


def render() -> str:
    return json.dumps(contract(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        raise SystemExit(
            0 if TARGET.read_text(encoding="utf-8") == text else "contracts/v1/openapi.json is out of date"
        )
    TARGET.write_text(text, encoding="utf-8")
    print(f"{TARGET.relative_to(ROOT)}: {text.count('operationId')} operations")
