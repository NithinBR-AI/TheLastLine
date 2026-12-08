"""What may and may not be committed: secrets, raw run output, env template drift."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from tests.conftest import BACKEND, ROOT


def _tracked() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [line for line in out.splitlines() if line]


def test_env_file_is_not_tracked():
    tracked = _tracked()
    assert not [f for f in tracked if Path(f).name == ".env"], "a real .env file is committed"


def test_raw_spike_output_and_caches_are_not_tracked():
    bad = [
        f for f in _tracked()
        if re.search(
            r"docs/spikes/p0/\d{8}-\d{6}/|__pycache__|\.pyc$|\.idea/|\.venv/"
            r"|(^|/)\.coverage|(^|/)htmlcov/|(^|/)\.hypothesis/|(^|/)\.pytest_cache/",
            f,
        )
    ]
    assert bad == []


def test_gitignore_covers_secrets_and_generated_output():
    text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    lines = {ln.strip() for ln in text.splitlines()}
    assert ".env" in lines
    assert "docs/spikes/p0/*/" in lines
    assert "__pycache__/" in lines
    assert {".coverage", ".hypothesis/", ".pytest_cache/"} <= lines


SECRET_PATTERNS = {
    "aws access key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "openai-style key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "github token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "twilio sid with token": re.compile(r"\bAC[0-9a-f]{32}\b"),
    "postgres url with password": re.compile(r"postgres(ql)?://[^:\s/]+:[^@\s]{4,}@"),
    "private key": re.compile(r"-----BEGIN (RSA |EC )?PRIVATE KEY-----"),
}


def test_no_secrets_in_tracked_text_files():
    hits = []
    for f in _tracked():
        p = ROOT / f
        if p.suffix.lower() in {".png", ".jpg", ".gif", ".mp3", ".wav", ".pdf"} or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for name, rx in SECRET_PATTERNS.items():
            if rx.search(text):
                hits.append((f, name))
    assert hits == []


@pytest.mark.parametrize(
    "name,sample",
    [
        # Built from pieces so this file does not itself look like it contains a secret.
        ("aws access key", "AK" + "IA" + "ABCDEFGHIJKLMNOP"),
        ("openai-style key", "s" + "k-" + "abcdefghijklmnopqrstuvwxyz123456"),
        ("github token", "gh" + "p_" + "a" * 36),
        ("twilio sid with token", "A" + "C" + "0123456789abcdef" * 2),
        ("postgres url with password", "postgresql:" + "//user:" + "hunter2pass" + "@host/db"),
        ("private key", "-----BEGIN RSA " + "PRIVATE KEY-----"),
    ],
)
def test_secret_scanner_detects_each_pattern(name, sample):
    assert SECRET_PATTERNS[name].search(f"x = '{sample}'")


def test_secret_scanner_ignores_template_placeholders():
    template = (BACKEND / ".env.example").read_text(encoding="utf-8")
    assert not any(rx.search(template) for rx in SECRET_PATTERNS.values())


def test_env_template_has_no_real_values_for_secrets():
    text = (BACKEND / ".env.example").read_text(encoding="utf-8")
    for key in ("MANTLE_API_KEY", "DATABASE_URL"):
        m = re.search(rf"^{key}=(.*)$", text, re.MULTILINE)
        assert m and m.group(1).strip() == "", f"{key} must be empty in the template"
    assert "xxxxxxxx" in text  # Twilio placeholders stay obviously fake


def _env_names_read_by_code() -> set[str]:
    names: set[str] = set()
    for folder in (BACKEND / "app", BACKEND / "scripts"):
        for f in folder.rglob("*.py"):
            src = f.read_text(encoding="utf-8")
            names |= set(re.findall(r'os\.environ(?:\.get|\.setdefault)?\(?\[?\s*["\'](\w+)["\']', src))
            names |= set(re.findall(r'os\.getenv\(\s*["\'](\w+)["\']', src))
    return names


def test_env_template_lists_every_variable_the_code_reads():
    template = (BACKEND / ".env.example").read_text(encoding="utf-8")
    declared = set(re.findall(r"^([A-Z][A-Z0-9_]+)=", template, re.MULTILINE))
    missing = _env_names_read_by_code() - declared
    assert not missing, f"read by code but missing from .env.example: {sorted(missing)}"


def test_env_template_variables_are_documented_or_used():
    """No stale names (the earlier LLM_BASE_URL / LLM_API_KEY mismatch)."""
    template = (BACKEND / ".env.example").read_text(encoding="utf-8")
    assert "LLM_BASE_URL" not in template and "LLM_API_KEY" not in template
    assert "MANTLE_BASE_URL" in template and "MANTLE_API_KEY" in template


def test_license_and_required_docs_exist():
    for rel in ("LICENSE", "README.md", "docs/product-spec.md", "story/premise.md", "story/passenger-prompt.md"):
        assert (ROOT / rel).is_file(), rel


def test_readme_links_only_to_files_that_exist():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for line in readme.splitlines():
        if "do not exist yet" in line:  # the README lists planned files on purpose
            continue
        for rel in re.findall(r"`((?:docs|story|backend)/[\w./-]+\.(?:md|py|txt))`", line):
            assert (ROOT / rel).exists(), f"README mentions missing file {rel}"
