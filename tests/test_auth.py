from datetime import datetime, timedelta

from database import auth, models


def test_hash_is_salted_and_never_contains_the_password():
    first = auth.hash_password("secret123")
    second = auth.hash_password("secret123")
    assert first != second and "secret123" not in first and first.startswith("scrypt$")
    assert auth.verify_password("secret123", first) and auth.verify_password("secret123", second)
    assert not auth.verify_password("Secret123", first)


def test_damaged_or_foreign_hashes_never_match():
    for bad in ("", "plain", "scrypt$x$y", "md5$1$2$3$aa$bb", "scrypt$16384$8$1$zz$zz"):
        assert auth.verify_password("secret123", bad) is False


def test_username_and_password_rules():
    assert auth.validate_username("alice_01") == []
    assert len(auth.validate_username("ab")) == 1 and len(auth.validate_username("bad name!")) == 1
    assert auth.validate_password("goodpass1") == []
    assert (
        len(auth.validate_password("short1")) == 1 and len(auth.validate_password("onlyletters")) == 1
    )
    assert (
        len(auth.validate_password("12345678")) == 1
        and len(auth.validate_password("alice1234", "ALICE1234")) == 1
    )


def test_registration_rules(database):
    assert auth.register_user("alice", "password1", "different1")[0] is None
    assert auth.register_user("al", "password1", "password1")[0] is None
    user_id, errors = auth.register_user("alice", "password1", "password1", "Alice A")
    assert user_id is not None and errors == []
    assert models.get_profile(user_id)["display_name"] == "Alice A"
    assert auth.register_user("ALICE", "password1", "password1")[1] == [
        "That username is already taken."
    ]


def test_login_success_and_failure(user_id):
    user, message = auth.login("alice", "password1")
    assert user == {"id": user_id, "username": "alice"} and message == ""
    assert auth.login("ALICE", "password1")[0] is not None
    assert auth.login("alice", "wrongpass1")[0] is None
    assert auth.login("nobody", "password1") == (None, "Invalid username or password.")


def test_stored_password_is_a_hash(user_id):
    stored = models.get_user_by_username("alice")["password_hash"]
    assert stored != "password1" and "password1" not in stored


def test_account_locks_after_five_wrong_passwords(user_id):
    for _ in range(auth.MAX_FAILED_ATTEMPTS):
        assert auth.login("alice", "wrongpass1")[0] is None
    user, message = auth.login("alice", "password1")
    assert user is None and "Too many failed attempts" in message
    models.set_login_state(user_id, 0, (datetime.now() - timedelta(minutes=1)).isoformat())
    assert auth.login("alice", "password1")[0] is not None


def test_successful_login_resets_failed_attempts(user_id):
    auth.login("alice", "wrongpass1")
    auth.login("alice", "wrongpass1")
    assert models.get_user_by_username("alice")["failed_attempts"] == 2
    auth.login("alice", "password1")
    assert models.get_user_by_username("alice")["failed_attempts"] == 0


def test_change_password(user_id):
    assert auth.change_password(user_id, "wrong", "newpass12", "newpass12")[0] is False
    assert auth.change_password(user_id, "password1", "newpass12", "other1234")[0] is False
    assert auth.change_password(user_id, "password1", "short", "short")[0] is False
    assert auth.change_password(user_id, "password1", "newpass12", "newpass12") == (True, [])
    assert (
        auth.login("alice", "password1")[0] is None and auth.login("alice", "newpass12")[0] is not None
    )
