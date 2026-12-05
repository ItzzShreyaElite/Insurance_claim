"""Small SQLite persistence layer, seeded from the bundled demo claim fixture."""
import json
import sqlite3
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "data" / "claimledger.db"
FIXTURE = BASE_DIR / "data" / "claims.json"


def connect() -> sqlite3.Connection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_FILE)
    db.row_factory = sqlite3.Row
    return db


def initialize() -> None:
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS claims (claim_id TEXT PRIMARY KEY, record_json TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        count = db.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        if count == 0 and FIXTURE.exists():
            records = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))
            db.executemany("INSERT OR REPLACE INTO claims(claim_id, record_json) VALUES (?, ?)", [(r["claim_id"], json.dumps(r, ensure_ascii=False)) for r in records])


def _public(record: dict[str, Any]) -> dict[str, Any]:
    # Demo UI only needs claim details. Avoid returning names, contact details, or policy numbers.
    return {k: v for k, v in record.items() if k not in {"policy_holder", "phone", "email", "policy_number"}}


def list_claims() -> list[dict[str, Any]]:
    initialize()
    with connect() as db:
        rows = db.execute("SELECT record_json FROM claims ORDER BY claim_id").fetchall()
    return [_public(json.loads(row[0])) for row in rows]


def get_claim(claim_id: str) -> dict[str, Any] | None:
    initialize()
    with connect() as db:
        row = db.execute("SELECT record_json FROM claims WHERE claim_id = ?", (claim_id.strip().upper(),)).fetchone()
    return _public(json.loads(row[0])) if row else None


def get_claim_for_assistant(claim_id: str) -> dict[str, Any] | None:
    initialize()
    with connect() as db:
        row = db.execute("SELECT record_json FROM claims WHERE claim_id = ?", (claim_id.strip().upper(),)).fetchone()
    return json.loads(row[0]) if row else None
