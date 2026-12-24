"""Shared helpers. No test here may reach OpenAI or use a real key."""

from pathlib import Path

import pytest

import suggester
from parser import extract_text

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "data" / "samples"


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    """Run from the repository root, with no OpenAI key from any source."""
    monkeypatch.chdir(ROOT)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(suggester, "get_api_key", lambda byok_key=None: (byok_key or "").strip())


@pytest.fixture
def resume():
    def read(name):
        with open(SAMPLES / name, "rb") as f:
            return extract_text(f, name)
    return read


@pytest.fixture
def job():
    return lambda name: (SAMPLES / name).read_text(encoding="utf-8")
