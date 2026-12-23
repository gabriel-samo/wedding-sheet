"""The guest table. Plain SQLite. There is no AI in this file."""

import os
import sqlite3
from pathlib import Path

# The table lives in one file. GUESTS_DB lets the server (or a test) put it somewhere else.
DB_PATH = Path(os.environ.get("GUESTS_DB", "guests.db"))

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS guests (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    name   TEXT    NOT NULL,
    people INTEGER NOT NULL DEFAULT 1,
    side   TEXT    NOT NULL DEFAULT '',
    status TEXT    NOT NULL DEFAULT 'invited',
    notes  TEXT    NOT NULL DEFAULT ''
)
"""

# Column names cannot be passed to SQL as "?" values, so they are checked against these lists.
EDITABLE = ["name", "people", "side", "status", "notes"]
SORTABLE = ["id", "name", "people", "side", "status"]


def run(sql: str, values: tuple = ()) -> list[dict]:
    """Run one SQL statement, save the change, and return the rows it gives back."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute(CREATE_TABLE)
        rows = connection.execute(sql, values).fetchall()
        connection.commit()
    finally:
        connection.close()
    return [dict(row) for row in rows]


def add_guest(
    name: str, people: int = 1, side: str = "", status: str = "invited", notes: str = ""
) -> dict:
    rows = run(
        "INSERT INTO guests (name, people, side, status, notes) VALUES (?, ?, ?, ?, ?) RETURNING *",
        (name, people, side, status, notes),
    )
    return rows[0]


def update_guest(guest_id: int, changes: dict) -> dict | None:
    """Change some columns of one guest. Returns the new row, or None when the id does not exist."""
    columns = [column for column in changes if column in EDITABLE]
    if not columns:
        rows = run("SELECT * FROM guests WHERE id = ?", (guest_id,))
    else:
        assignments = ", ".join(f"{column} = ?" for column in columns)
        new_values = [changes[column] for column in columns]
        rows = run(
            f"UPDATE guests SET {assignments} WHERE id = ? RETURNING *",
            (*new_values, guest_id),
        )
    return rows[0] if rows else None


def remove_guest(guest_id: int) -> dict | None:
    """Delete one guest. Returns the deleted row, or None when the id does not exist."""
    rows = run("DELETE FROM guests WHERE id = ? RETURNING *", (guest_id,))
    return rows[0] if rows else None


def list_guests(
    status: str | None = None,
    side: str | None = None,
    sort_by: str = "id",
    descending: bool = False,
) -> list[dict]:
    if sort_by not in SORTABLE:
        sort_by = "id"

    conditions = []
    values = []
    if status is not None:
        conditions.append("status = ?")
        values.append(status)
    if side is not None:
        conditions.append("side = ? COLLATE NOCASE")
        values.append(side)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    direction = "DESC" if descending else "ASC"
    return run(
        f"SELECT * FROM guests {where} ORDER BY {sort_by} COLLATE NOCASE {direction}",
        tuple(values),
    )
