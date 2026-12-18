"""Private single-process job store. Never accept paths from HTTP clients."""

import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1] / "data" / "local"
RETENTION = int(os.getenv("ANDAAZ_RETENTION_HOURS", "24")) * 3600
if RETENTION <= 0:
    raise ValueError("Retention must be positive")


def database():
    db = sqlite3.connect(ROOT / "jobs.sqlite3", timeout=3)
    db.row_factory = sqlite3.Row
    return closing(db)


def initialize():
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    with database() as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, language TEXT NOT NULL,
            format TEXT NOT NULL, size INTEGER NOT NULL, duration REAL NOT NULL,
            created INTEGER NOT NULL, status TEXT NOT NULL)""")
        # Reconcile only UUID files managed by this store after a process interruption.
        known = {row[0] for row in db.execute("SELECT id FROM jobs")}
        for path in ROOT.glob("*.audio"):
            try:
                identifier = str(UUID(path.stem))
            except ValueError:
                continue
            if path.stem == identifier and identifier not in known:
                path.unlink(missing_ok=True)
        for identifier in known:
            if not recording(identifier).is_file():
                db.execute("DELETE FROM jobs WHERE id=?", (identifier,))
    expire()


def recording(identifier):
    return ROOT / f"{UUID(identifier)}.audio"


def expire():
    with database() as db, db:
        for row in db.execute(
            "SELECT id FROM jobs WHERE created <= ?", (time.time() - RETENTION,)
        ).fetchall():
            recording(row["id"]).unlink(missing_ok=True)
            db.execute("DELETE FROM jobs WHERE id=?", (row["id"],))


def save(owner, language, kind, duration, content):
    identifier = str(uuid4())
    path = recording(identifier)
    with database() as db:
        file = path.open("xb")
        try:
            with file:
                file.write(content)
            with db:
                db.execute(
                    "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?)",
                    (
                        identifier,
                        owner,
                        language,
                        kind,
                        len(content),
                        duration,
                        int(time.time()),
                        "stored",
                    ),
                )
        except BaseException:
            path.unlink(missing_ok=True)
            raise
    return identifier


def find(owner, identifier=None):
    with database() as db:
        rows = db.execute(
            """SELECT id,language,format,size,duration,created,status FROM jobs
            WHERE owner=? AND (id=? OR ? IS NULL) AND created > ? ORDER BY created DESC""",
            (owner, identifier, identifier, time.time() - RETENTION),
        )
        return [dict(row) for row in rows]


def delete(owner, identifier):
    with database() as db, db:
        result = db.execute(
            "DELETE FROM jobs WHERE id=? AND owner=?", (identifier, owner)
        )
        if not result.rowcount:
            return False
        recording(identifier).unlink(missing_ok=True)
        return True
