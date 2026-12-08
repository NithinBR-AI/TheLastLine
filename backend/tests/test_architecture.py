"""Import-direction rules between app packages (same idea as touchstone's test_skeleton).

Passes trivially while the packages are empty; fails the moment a layer reaches the wrong way.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"

# package -> app packages it must NOT import
FORBIDDEN = {
    "engine": {"api", "voice", "main"},
    "persistence": {"api", "voice", "engine", "characters", "main"},
    "security": {"api", "voice", "engine", "characters", "persistence", "main"},
    "characters": {"api", "voice", "main"},
    "voice": {"api", "main"},
}


def top_level_imports(path: Path) -> set[str]:
    """Names of every top-level module imported by a file (absolute imports only)."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def app_packages_imported(path: Path, root: Path = APP) -> set[str]:
    """App sub-packages a module imports, resolving absolute and relative imports."""
    pkg_parts = list(path.relative_to(root).parts[:-1])  # e.g. ['engine']
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split(".")
                if parts[0] == "app" and len(parts) > 1:
                    found.add(parts[1])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                parts = (node.module or "").split(".")
                if parts[0] == "app":
                    if len(parts) > 1:
                        found.add(parts[1])
                    else:
                        found.update(a.name for a in node.names)
            else:
                base = pkg_parts[: len(pkg_parts) - (node.level - 1)]
                target = base + (node.module.split(".") if node.module else [])
                if target:
                    found.add(target[0])
                else:
                    found.update(a.name for a in node.names)
    return found


def _modules(package: str) -> list[Path]:
    return sorted((APP / package).rglob("*.py")) if (APP / package).is_dir() else []


@pytest.mark.parametrize("package", sorted(FORBIDDEN))
def test_package_does_not_import_forbidden_layers(package):
    for module in _modules(package):
        bad = app_packages_imported(module) & FORBIDDEN[package]
        assert not bad, f"{module.relative_to(APP)} imports {sorted(bad)}"


def test_no_app_module_imports_tests_or_scripts():
    for module in APP.rglob("*.py"):
        assert not top_level_imports(module) & {"tests", "scripts"}, module


def test_every_app_package_has_init():
    for d in (p for p in APP.rglob("*") if p.is_dir() and p.name != "__pycache__"):
        assert (d / "__init__.py").exists(), f"{d.relative_to(APP)} lacks __init__.py"


def test_only_the_llm_adapter_imports_the_openai_sdk():
    users = {m.relative_to(APP).as_posix() for m in APP.rglob("*.py") if "openai" in top_level_imports(m)}
    assert users <= {"engine/llm.py"}, users


def test_import_scanner_resolves_relative_and_absolute_imports(tmp_path):
    (tmp_path / "engine").mkdir()
    f = tmp_path / "engine" / "x.py"
    f.write_text(
        "from app.voice import y\n"
        "from ..api import z\n"
        "import app.persistence.models\n"
        "from . import sibling\n",
        encoding="utf-8",
    )
    assert app_packages_imported(f, root=tmp_path) == {"voice", "api", "persistence", "engine"}
