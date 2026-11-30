"""SQLite storage for engagements and evidence (files are stored in the DB)."""
from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).parent
DB_PATH = Path(os.environ.get("YCC_DB_PATH", ROOT / "data" / "app.db"))
SEED_DIR = ROOT / "data" / "seed"

SCHEMA = """
CREATE TABLE IF NOT EXISTS engagements (
  id TEXT PRIMARY KEY, title TEXT, problem TEXT, frameworks TEXT,
  done TEXT, ai TEXT, created INTEGER
);
CREATE TABLE IF NOT EXISTS evidence (
  id TEXT PRIMARY KEY, eng TEXT, req TEXT, fw TEXT, label TEXT,
  name TEXT, size INTEGER, type TEXT, data BLOB, by TEXT,
  at INTEGER, status TEXT, note TEXT, rby TEXT, rat INTEGER
);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""

EV_COLS = "id, eng, req, fw, label, name, size, type, by, at, status, note, rby, rat"


def now_ms() -> int:
    return int(time.time() * 1000)


@contextmanager
def conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init() -> None:
    with conn() as c:
        c.executescript(SCHEMA)
        seeded = c.execute("SELECT v FROM meta WHERE k='seeded'").fetchone()
    if not seeded:
        seed_demo()


def seed_demo() -> None:
    """Load the fictional Saffron Lane Retail DPDPA engagement and its evidence."""
    eng_file = SEED_DIR / "engagement.json"
    if not eng_file.exists():
        return
    e = json.loads(eng_file.read_text(encoding="utf-8"))
    evs = json.loads((SEED_DIR / "evidence.json").read_text(encoding="utf-8"))
    with conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO engagements VALUES (?,?,?,?,?,?,?)",
            ("saffron-dpdpa", e["title"], e["problem"], json.dumps(e["frameworks"]),
             json.dumps(e.get("done") or {}), json.dumps(e.get("ai")), e.get("created") or now_ms()),
        )
        c.execute("DELETE FROM evidence WHERE eng='saffron-dpdpa'")
        for v in evs:
            f = SEED_DIR / "evidence" / v["name"]
            data = f.read_bytes() if f.exists() else None
            c.execute(
                "INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (v["id"], v["eng"], v["req"], v.get("fw"), v["label"], v["name"],
                 v.get("size"), v.get("type"), data, "Client", v["at"], v["status"],
                 v.get("note"), "Consultant", v.get("rat")),
            )
        c.execute("INSERT OR REPLACE INTO meta VALUES ('seeded','1')")


def _eng(row) -> dict:
    return {
        "id": row["id"], "title": row["title"], "problem": row["problem"],
        "frameworks": json.loads(row["frameworks"] or "[]"),
        "done": json.loads(row["done"] or "{}"),
        "ai": json.loads(row["ai"]) if row["ai"] else None,
        "created": row["created"],
    }


def list_engagements() -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT * FROM engagements ORDER BY created").fetchall()
    return [_eng(r) for r in rows]


def get_engagement(eid: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM engagements WHERE id=?", (eid,)).fetchone()
    return _eng(r) if r else None


def create_engagement(title: str, problem: str, frameworks: list[str]) -> str:
    eid = "e-" + uuid.uuid4().hex[:10]
    with conn() as c:
        c.execute(
            "INSERT INTO engagements VALUES (?,?,?,?,?,?,?)",
            (eid, title, problem, json.dumps(frameworks), "{}", None, now_ms()),
        )
    return eid


def update_engagement(eid: str, **fields) -> None:
    allowed = {"title", "problem", "frameworks", "done", "ai"}
    sets, vals = [], []
    for k, v in fields.items():
        if k not in allowed:
            raise ValueError(k)
        sets.append(f"{k}=?")
        vals.append(json.dumps(v) if k in {"frameworks", "done", "ai"} else v)
    if not sets:
        return
    with conn() as c:
        c.execute(f"UPDATE engagements SET {', '.join(sets)} WHERE id=?", (*vals, eid))


def delete_engagement(eid: str) -> None:
    with conn() as c:
        c.execute("DELETE FROM evidence WHERE eng=?", (eid,))
        c.execute("DELETE FROM engagements WHERE id=?", (eid,))


def list_evidence() -> list[dict]:
    with conn() as c:
        rows = c.execute(f"SELECT {EV_COLS} FROM evidence ORDER BY at").fetchall()
    return [dict(r) for r in rows]


def evidence_file(vid: str) -> bytes | None:
    with conn() as c:
        r = c.execute("SELECT data FROM evidence WHERE id=?", (vid,)).fetchone()
    return r["data"] if r else None


def add_evidence(eng: str, req: str, fw: str | None, label: str, name: str,
                 data: bytes, mime: str, by: str) -> str:
    vid = "v-" + uuid.uuid4().hex[:10]
    with conn() as c:
        c.execute(
            "INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (vid, eng, req, fw, label, name[:200], len(data), mime, data, by,
             now_ms(), "pending", None, None, None),
        )
    return vid


def review_evidence(vid: str, status: str, note: str | None, by: str) -> None:
    assert status in {"approved", "changes"}
    with conn() as c:
        c.execute(
            "UPDATE evidence SET status=?, note=?, rby=?, rat=? WHERE id=?",
            (status, (note or "")[:300] or None, by, now_ms(), vid),
        )


def export_db() -> bytes:
    """A consistent copy of the database file, for backup."""
    tmp = DB_PATH.with_suffix(".bak")
    with conn() as c:
        b = sqlite3.connect(tmp)
        c.backup(b)
        b.close()
    data = tmp.read_bytes()
    tmp.unlink(missing_ok=True)
    return data


def import_db(data: bytes) -> None:
    """Replace the database with an uploaded backup after checking it."""
    tmp = DB_PATH.with_suffix(".incoming")
    tmp.write_bytes(data)
    try:
        t = sqlite3.connect(tmp)
        names = {r[0] for r in t.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        t.close()
    except sqlite3.DatabaseError as e:
        tmp.unlink(missing_ok=True)
        raise ValueError("That file is not a backup from this app.") from e
    if not {"engagements", "evidence"} <= names:
        tmp.unlink(missing_ok=True)
        raise ValueError("That file is not a backup from this app.")
    tmp.replace(DB_PATH)
