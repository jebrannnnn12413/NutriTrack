"""Account registration, password verification and login throttling."""

import hashlib
import hmac
import os
from datetime import datetime, timedelta

from database import models

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
KEY_LENGTH = 32
MIN_PASSWORD_LENGTH = 8
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 5


def hash_password(password):
    """Return text like  scrypt$16384$8$1$<salt>$<hash>  (the settings are stored so they can be upgraded later)."""
    salt = os.urandom(16)
    key = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=KEY_LENGTH
    )
    return (
        "scrypt$"
        + str(SCRYPT_N)
        + "$"
        + str(SCRYPT_R)
        + "$"
        + str(SCRYPT_P)
        + "$"
        + salt.hex()
        + "$"
        + key.hex()
    )


def verify_password(password, stored_hash):
    """Check a typed password against a stored hash."""
    try:
        name, n, r, p, salt_hex, key_hex = stored_hash.split("$")
        if name != "scrypt":
            return False
        key = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(bytes.fromhex(key_hex)),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(key.hex(), key_hex)


def validate_username(username):
    errors = []
    if len(username) < 3 or len(username) > 30:
        errors.append("Username must be 3 to 30 characters long.")
    for character in username:
        if not (character.isascii() and (character.isalnum() or character == "_")):
            errors.append("Username can only contain letters, numbers and underscores.")
            break
    return errors


def validate_password(password, username=""):
    errors = []
    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append("Password must be at least " + str(MIN_PASSWORD_LENGTH) + " characters long.")
    has_letter = False
    has_digit = False
    for character in password:
        if character.isalpha():
            has_letter = True
        if character.isdigit():
            has_digit = True
    if not (has_letter and has_digit):
        errors.append("Password must contain at least one letter and one number.")
    if username != "" and password.lower() == username.lower():
        errors.append("Password must be different from the username.")
    return errors


def register_user(username, password, confirm_password, display_name=""):
    """
    Create a new account with its own food database.
    Returns a tuple: (user_id or None, list_of_error_messages).
    """
    username = username.strip()
    errors = validate_username(username) + validate_password(password, username)
    if password != confirm_password:
        errors.append("The two passwords do not match.")
    if len(errors) > 0:
        return None, errors

    user_id = models.create_user(username, hash_password(password))
    if user_id is None:
        return None, ["That username is already taken."]
    name = display_name.strip()
    if name != "":
        models.save_profile(user_id, {"display_name": name[:30]})
    models.seed_default_foods(user_id)
    return user_id, []


def login(username, password):
    """
    Check a username and password.
    Returns a tuple: (user dictionary or None, message). The message is empty on success.
    """
    user = models.get_user_by_username(username.strip())
    if user is None:
        hash_password(password)
        return None, "Invalid username or password."

    if user["locked_until"]:
        locked_until = datetime.fromisoformat(user["locked_until"])
        if datetime.now() < locked_until:
            minutes = int((locked_until - datetime.now()).total_seconds() // 60) + 1
            return None, "Too many failed attempts. Please try again in " + str(minutes) + " minute(s)."

    if verify_password(password, user["password_hash"]):
        models.set_login_state(user["id"], 0, None)
        return {"id": user["id"], "username": user["username"]}, ""

    failed = user["failed_attempts"] + 1
    locked_until_text = None
    if failed >= MAX_FAILED_ATTEMPTS:
        locked_until_text = (datetime.now() + timedelta(minutes=LOCK_MINUTES)).isoformat(
            timespec="seconds"
        )
        failed = 0
    models.set_login_state(user["id"], failed, locked_until_text)
    return None, "Invalid username or password."


def change_password(user_id, current_password, new_password, confirm_password):
    """Returns a tuple: (success, list_of_error_messages)."""
    record = None
    user = models.get_user(user_id)
    if user is not None:
        record = models.get_user_by_username(user["username"])
    if record is None or not verify_password(current_password, record["password_hash"]):
        return False, ["Your current password is not correct."]
    errors = validate_password(new_password, user["username"])
    if new_password != confirm_password:
        errors.append("The two new passwords do not match.")
    if len(errors) > 0:
        return False, errors
    models.update_password_hash(user_id, hash_password(new_password))
    return True, []
