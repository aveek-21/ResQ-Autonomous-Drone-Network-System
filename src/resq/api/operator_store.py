"""SQLite persistence for GCS operator accounts."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any


class OperatorStore:
    def __init__(self, database_path: str | Path = ":memory:") -> None:
        path = str(database_path)
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)

        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._lock = RLock()
        with self._lock:
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS operators (
                    operator_id TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL,
                    disabled INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._connection.commit()

    def load_operators(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT operator_id, password_hash, role, disabled FROM operators"
            ).fetchall()
        return {
            row["operator_id"]: {
                "operator_id": row["operator_id"],
                "password_hash": row["password_hash"],
                "role": row["role"],
                "disabled": bool(row["disabled"]),
            }
            for row in rows
        }

    def save_operator(self, operator: dict[str, Any]) -> None:
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO operators (operator_id, password_hash, role, disabled)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(operator_id) DO UPDATE SET
                    password_hash = excluded.password_hash,
                    role = excluded.role,
                    disabled = excluded.disabled
                """,
                (
                    operator["operator_id"],
                    operator["password_hash"],
                    operator["role"],
                    int(operator["disabled"]),
                ),
            )
            self._connection.commit()

    def close(self) -> None:
        with self._lock:
            self._connection.close()
