"""Shared test setup: every test gets its own temporary database file."""

import pytest

from database import auth, db, planning


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("NUTRITRACK_DB", str(tmp_path / "test.db"))
    db.initialize_database()
    planning.initialize()
    return tmp_path


@pytest.fixture
def user_id(database):
    new_id, errors = auth.register_user("alice", "password1", "password1", "Alice")
    assert errors == []
    return new_id


@pytest.fixture
def other_user_id(database):
    new_id, errors = auth.register_user("bob", "password2", "password2", "Bob")
    assert errors == []
    return new_id
