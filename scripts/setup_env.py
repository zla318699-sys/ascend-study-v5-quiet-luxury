"""Write a local .env with random secrets. Refuses to overwrite an existing file and prints no secret."""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def render() -> str:
    boot, app, migrator, test_boot, test_app, test_migrator = (secrets.token_urlsafe(24) for _ in range(6))
    dev = "127.0.0.1:19552/ascend_v5_dev"
    test = "127.0.0.1:19553/ascend_v5_test"
    values = {
        "ASCEND_V5_ENV": "development",
        "ASCEND_V5_DEV_BOOTSTRAP_PASSWORD": boot,
        "ASCEND_V5_APP_DSN": f"postgresql+psycopg://ascend_v5_dev_app:{app}@{dev}",
        "ASCEND_V5_MIGRATOR_DSN": f"postgresql+psycopg://ascend_v5_dev_migrator:{migrator}@{dev}",
        "ASCEND_V5_SECRET_KEY": secrets.token_hex(32),
        "ASCEND_V5_ALLOWED_ORIGINS": "http://localhost:19550,http://localhost:19551",
        "ASCEND_V5_STORAGE_DIR": "storage",
        "ASCEND_V5_ENABLE_TEST_DB": "0",
        "ASCEND_V5_TEST_BOOTSTRAP_PASSWORD": test_boot,
        "ASCEND_V5_TEST_DSN": f"postgresql+psycopg://ascend_v5_test_app:{test_app}@{test}",
        "ASCEND_V5_TEST_MIGRATOR_DSN": f"postgresql+psycopg://ascend_v5_test_migrator:{test_migrator}@{test}",
    }
    return "".join(f"{key}={value}\n" for key, value in values.items())


def main() -> int:
    target = ROOT / ".env"
    if target.exists():
        print(".env already exists; left unchanged.")
        return 0
    target.write_text(render(), encoding="utf-8", newline="\n")
    target.chmod(0o600)
    print("Wrote .env with random local secrets. It is ignored by Git.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
