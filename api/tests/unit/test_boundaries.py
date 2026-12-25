"""The modular monolith stays modular: a module may use only the services of modules below it."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MODULES = ROOT / "api" / "ascend_api" / "modules"
ORDER = [
    "identity", "materials", "academic", "assessment", "learning", "memory", "planner", "simulation", "cortex",
    "studio", "home", "command",
]  # fmt: skip
PUBLIC = {"service", "schemas"}
# Pure rules and typed values that carry no data access of their own.
PURE = {
    ("learning", "diagnosis"), ("learning", "machine"), ("learning", "mastery"), ("academic", "figures"),
    ("command", "intents"), ("materials", "pdf"), ("assessment", "grading"), ("assessment", "sandbox"),
}  # fmt: skip


def imports(path: Path) -> list[tuple[str, ...]]:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("ascend_api.modules"):
            parts = tuple(node.module.split(".")[2:])
            found += [(*parts, alias.name) for alias in node.names] if len(parts) == 1 else [parts]
        elif isinstance(node, ast.Import):
            assert not any(alias.name.startswith("ascend_api.modules") for alias in node.names), path
    return found


def test_every_module_is_in_the_layer_order() -> None:
    assert sorted(ORDER) == sorted(item.name for item in MODULES.iterdir() if (item / "__init__.py").exists())


@pytest.mark.parametrize("name", ORDER)
def test_modules_use_only_lower_public_services(name: str) -> None:
    for path in (MODULES / name).rglob("*.py"):
        for target in imports(path):
            other, part = target[0], target[1]
            if other == name:
                continue
            assert ORDER.index(other) < ORDER.index(name), f"{path.name}: {name} may not use {other}"
            assert part in PUBLIC or (other, part) in PURE, f"{path.name}: {other}.{part} is private"


def test_no_module_reads_another_modules_tables() -> None:
    for name in ORDER:
        for path in (MODULES / name).rglob("*.py"):
            used = [target for target in imports(path) if target[1] == "models" and target[0] != name]
            assert not used, f"{path}: {used}"


def test_core_knows_no_module() -> None:
    for path in (ROOT / "api" / "ascend_api" / "core").glob("*.py"):
        if path.name == "registry.py":  # lists every table for migrations and nothing else
            continue
        assert imports(path) == [], path


def test_the_published_contract_matches_the_code() -> None:
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "export_openapi.py"), "--check"], capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
