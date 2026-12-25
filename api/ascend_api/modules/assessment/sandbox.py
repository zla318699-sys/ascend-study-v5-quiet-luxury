"""Learner SQL runs in a throw-away in-memory SQLite database, never in the application database.

Only reading is allowed, one statement at a time, with limits on work, rows and text. The dataset is created
fresh for every call, so nothing a learner writes can persist or be seen by anyone else.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

DATASETS: dict[str, str] = {
    "academy": """
        CREATE TABLE departments (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT NOT NULL, grade INTEGER NOT NULL,
                               department_id INTEGER REFERENCES departments(id));
        CREATE TABLE courses (id INTEGER PRIMARY KEY, title TEXT NOT NULL, hours INTEGER NOT NULL);
        CREATE TABLE enrollments (student_id INTEGER NOT NULL REFERENCES students(id),
                                  course_id INTEGER NOT NULL REFERENCES courses(id), score INTEGER,
                                  PRIMARY KEY (student_id, course_id));
        INSERT INTO departments VALUES (1,'Networks'),(2,'Programming'),(3,'Maintenance');
        INSERT INTO students VALUES (1,'Mona',2,1),(2,'Omar',1,2),(3,'Salma',2,1),(4,'Youssef',3,3),(5,'Nour',1,NULL);
        INSERT INTO courses VALUES (1,'Switching',4),(2,'Databases',3),(3,'Processors',3);
        INSERT INTO enrollments VALUES (1,1,91),(1,2,78),(2,2,85),(3,1,67),(3,3,88),(4,3,54),(4,2,NULL);
    """
}
MAX_ROWS = 200
_READ_ONLY = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}
_BLOCKED_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer", "randomblob", "zeroblob"}


@dataclass(frozen=True, slots=True)
class Table:
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    truncated: bool


class QueryRejected(Exception):
    """The statement is not allowed or failed. The message comes from SQLite and holds no server detail."""


def _authorize(action: int, first: str | None, second: str | None, *_: str | None) -> int:
    if action == sqlite3.SQLITE_FUNCTION and (second or "").lower() in _BLOCKED_FUNCTIONS:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK if action in _READ_ONLY else sqlite3.SQLITE_DENY


@contextmanager
def _database(dataset: str) -> Iterator[sqlite3.Connection]:
    if dataset not in DATASETS:
        raise QueryRejected("unknown dataset")
    connection = sqlite3.connect(":memory:", isolation_level=None)
    try:
        connection.executescript(DATASETS[dataset])
        connection.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 4000)
        connection.setlimit(sqlite3.SQLITE_LIMIT_COMPOUND_SELECT, 10)
        connection.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 60)
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
        connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        connection.set_authorizer(_authorize)
        ticks = 0

        def stop_long_queries() -> int:
            nonlocal ticks
            ticks += 1
            return int(ticks > 200)  # 200 x 5000 virtual machine steps

        connection.set_progress_handler(stop_long_queries, 5000)
        yield connection
    finally:
        connection.close()


def run(dataset: str, sql: str) -> Table:
    with _database(dataset) as connection:
        try:
            cursor = connection.execute(sql.rstrip().rstrip(";"))
            if cursor.description is None:
                raise QueryRejected("only SELECT is available here")
            rows = cursor.fetchmany(MAX_ROWS + 1)
        except (sqlite3.Error, sqlite3.Warning, OverflowError) as error:
            raise QueryRejected(str(error)[:200]) from error
        columns = tuple(item[0] for item in cursor.description)
    return Table(columns, tuple(rows[:MAX_ROWS]), len(rows) > MAX_ROWS)
