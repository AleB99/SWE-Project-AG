"""Presenter accounts and server-side login sessions."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from app.database import store
from pydantic import BaseModel, Field, field_validator


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Invalid email address")
        return value


def initialize():
    with store._connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE,
            salt TEXT NOT NULL, password_hash TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS login_attempts (
            email TEXT NOT NULL, attempted_at INTEGER NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS account_sessions (
            token_hash TEXT PRIMARY KEY, account_id INTEGER NOT NULL,
            expires_at INTEGER NOT NULL
        )""")


def password_hash(password, salt, parallelism=5):
    return hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=parallelism
    ).hex()


def register(email, password):
    salt = secrets.token_hex(16)
    digest = password_hash(password, salt)
    try:
        with store._connect() as db:
            cursor = db.execute(
                "INSERT INTO accounts (email, salt, password_hash) VALUES (?, ?, ?)",
                (email, salt, digest),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None


def authenticate(email, password):
    with store._connect() as db:
        row = db.execute("SELECT * FROM accounts WHERE email = ?", (email,)).fetchone()
    salt = row["salt"] if row else "00" * 16
    digest = password_hash(password, salt)
    if row and hmac.compare_digest(digest, row["password_hash"]):
        return row["id"]
    if row and hmac.compare_digest(password_hash(password, salt, parallelism=1), row["password_hash"]):
        with store._connect() as db:
            db.execute("UPDATE accounts SET password_hash = ? WHERE id = ? AND password_hash = ?",
                       (digest, row["id"], row["password_hash"]))
        return row["id"]
    return None


def create_session(account_id):
    token = secrets.token_hex(32)
    with store._connect() as db:
        db.execute("DELETE FROM account_sessions WHERE expires_at < ?", (int(time.time()),))
        db.execute("INSERT INTO account_sessions VALUES (?, ?, ?)",
                   (hashlib.sha256(token.encode()).hexdigest(), account_id, int(time.time()) + 86400 * 30))
    return token


def account_for_token(token):
    if not token or not re.fullmatch(r"[a-f0-9]{64}", token):
        return None
    with store._connect() as db:
        return db.execute(
            """SELECT accounts.id, accounts.email FROM accounts
               JOIN account_sessions ON accounts.id = account_sessions.account_id
               WHERE token_hash = ? AND expires_at > ?""",
            (hashlib.sha256(token.encode()).hexdigest(), int(time.time())),
        ).fetchone()


def logout(token):
    if token:
        with store._connect() as db:
            db.execute("DELETE FROM account_sessions WHERE token_hash = ?",
                       (hashlib.sha256(token.encode()).hexdigest(),))


def reserve_login_attempt(email):
    now = int(time.time())
    with store._connect() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM login_attempts WHERE attempted_at <= ?", (now - 900,))
        attempts = db.execute(
            "SELECT count(*) FROM login_attempts WHERE email = ?", (email,)
        ).fetchone()[0]
        if attempts >= 5:
            return False
        db.execute("INSERT INTO login_attempts VALUES (?, ?)", (email, now))
    return True


def clear_login_attempts(email):
    with store._connect() as db:
        db.execute("DELETE FROM login_attempts WHERE email = ?", (email,))
