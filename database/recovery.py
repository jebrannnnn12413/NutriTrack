"""Single-use account recovery and server-side session revocation."""

import hashlib
import secrets

from database import auth, db

TABLES = """
CREATE TABLE IF NOT EXISTS account_security (
 uid INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 generation INTEGER NOT NULL DEFAULT 0, recovery TEXT);
"""


def generation(uid):
    with db.connection() as c:
        row = c.execute("SELECT generation FROM account_security WHERE uid=?", (uid,)).fetchone()
        return row[0] if row else 0


def revoke(c, uid):
    c.execute(
        """INSERT INTO account_security(uid,generation) VALUES(?,1)
    ON CONFLICT(uid) DO UPDATE SET generation=generation+1,recovery=NULL""",
        (uid,),
    )


def issue(uid, password):
    code = secrets.token_hex(18)
    with db.connection() as c:
        c.execute("BEGIN IMMEDIATE")
        user = c.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone()
        if not user:
            raise ValueError("Sign in again.")
        row = c.execute("SELECT password_hash FROM users WHERE id=?", (uid,)).fetchone()
        if not auth.verify_password(password, row[0]):
            raise ValueError("Check your current password.")
        c.execute(
            """INSERT INTO account_security(uid,recovery) VALUES(?,?)
        ON CONFLICT(uid) DO UPDATE SET recovery=excluded.recovery""",
            (uid, hashlib.sha256(code.encode()).hexdigest()),
        )
    return "-".join(code[i : i + 6] for i in range(0, len(code), 6))


def restore(data):
    username = data["username"].strip()
    code = data["code"].strip().replace("-", "").lower()
    if data["password"] != data["confirm"]:
        raise ValueError("Passwords must match.")
    errors = auth.validate_password(data["password"], username)
    if errors:
        raise ValueError(" ".join(errors))
    with db.connection() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            """SELECT uid,recovery FROM account_security JOIN users ON id=uid
        WHERE username=?""",
            (username,),
        ).fetchone()
        if (
            not row
            or not row[1]
            or not secrets.compare_digest(hashlib.sha256(code.encode()).hexdigest(), row[1])
        ):
            raise ValueError("Check your username and recovery code.")
        revoke(c, row[0])
        c.execute(
            "UPDATE users SET password_hash=?,failed_attempts=0,locked_until=NULL WHERE id=?",
            (auth.hash_password(data["password"]), row[0]),
        )
