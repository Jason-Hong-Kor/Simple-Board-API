import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

FORBIDDEN_MODULES = {"fastapi", "sqlalchemy", "redis", "pydantic"}
ROOT = Path(__file__).resolve().parents[2]


def test_domain_and_application_do_not_import_frameworks() -> None:
    offenders: list[str] = []
    for layer in ("domain", "application"):
        for path in (ROOT / "app" / layer).rglob("*.py"):
            imported = _imported_modules(path)
            used = sorted(imported & FORBIDDEN_MODULES)
            if used:
                offenders.append(f"{path.relative_to(ROOT)}: {', '.join(used)}")
    assert offenders == []


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module.split(".")[0])
    return modules
