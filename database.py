import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from contracts import PaymentRequested, PaymentResult


@contextmanager
def connect(path: Path):
    with closing(sqlite3.connect(path, timeout=10)) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def initialize(filename: str, schema: str) -> Path:
    path = Path("data") / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as db:
        db.executescript(schema)
        db.execute("CREATE TABLE IF NOT EXISTS outbox (order_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    return path


def enqueue(db: sqlite3.Connection, event: PaymentRequested | PaymentResult):
    db.execute(
        "INSERT INTO outbox (order_id, payload) VALUES (?, ?)",
        (str(event.order_id), event.model_dump_json()),
    )
