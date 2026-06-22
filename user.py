"""
models/user.py
==============
User dataclass + authentication queries.
Password hashing lives in database.db_manager (hash_password / verify_password).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from database.db_manager import get_db, hash_password, verify_password


@dataclass
class User:
    id: int
    username: str
    role: str
    created_at: str


def authenticate_user(username: str, password: str) -> Optional[User]:
    """Return User if credentials valid, else None."""
    db = get_db()
    row = db.query_one(
        "SELECT id, username, password_hash, role, created_at "
        "FROM users WHERE username=?;",
        (username.strip(),),
    )
    if not row:
        return None
    if not verify_password(password, row["password_hash"]):
        return None
    return User(id=row["id"], username=row["username"],
                role=row["role"], created_at=row["created_at"])


def change_password(user_id: int, new_password: str) -> None:
    """Update a user's password hash."""
    if len(new_password) < 4:
        raise ValueError("Password must be at least 4 characters.")
    db = get_db()
    db.execute(
        "UPDATE users SET password_hash=? WHERE id=?;",
        (hash_password(new_password), user_id),
    )


def get_user_by_username(username: str) -> Optional[User]:
    db = get_db()
    row = db.query_one(
        "SELECT id, username, role, created_at FROM users WHERE username=?;",
        (username.strip(),),
    )
    if not row:
        return None
    return User(id=row["id"], username=row["username"],
                role=row["role"], created_at=row["created_at"])
