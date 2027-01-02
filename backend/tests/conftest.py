import pytest


@pytest.fixture(autouse=True)
def teacher_key(monkeypatch):
    """The server refuses class data without TEACHER_KEY; tests use 2027 unless they set their own."""
    monkeypatch.setenv("TEACHER_KEY", "2027")
