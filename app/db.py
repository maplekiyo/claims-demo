"""保存: SQLite(var/app.db)と添付ファイル(var/files/<請求ID>/)。"""
from __future__ import annotations

import json
import shutil
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAR = ROOT / "var"
DB = VAR / "app.db"
FILES = VAR / "files"
SYN = ROOT / "data" / "synthetic"
_lock = threading.Lock()

SCHEMA = """
create table if not exists claims(
  id text primary key, policy_no text, claim text, status text, source text,
  files text, result text, edits text, decision text, approval text, returned text,
  created_at text, updated_at text);
create table if not exists events(
  id integer primary key autoincrement, claim_id text, at text, role text, action text, detail text);
"""

JSON_COLS = ("claim", "files", "result", "edits", "decision", "approval", "returned")


def now():
    return datetime.now().isoformat(timespec="seconds")


def conn():
    VAR.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _lock, conn() as c:
        c.executescript(SCHEMA)


def row_to_dict(r):
    if r is None:
        return None
    d = dict(r)
    for k in JSON_COLS:
        d[k] = json.loads(d[k]) if d.get(k) else None
    return d


def get(cid):
    with conn() as c:
        return row_to_dict(c.execute("select * from claims where id=?", (cid,)).fetchone())


def all_claims():
    with conn() as c:
        return [row_to_dict(r) for r in c.execute("select * from claims order by id").fetchall()]


def save(cid, **fields):
    sets, vals = [], []
    for k, v in fields.items():
        sets.append(f"{k}=?")
        vals.append(json.dumps(v, ensure_ascii=False) if k in JSON_COLS and v is not None else v)
    sets.append("updated_at=?")
    vals.append(now())
    with _lock, conn() as c:
        c.execute(f"update claims set {', '.join(sets)} where id=?", (*vals, cid))


def insert(cid, policy_no, claim, files, source, status="受付済"):
    t = now()
    with _lock, conn() as c:
        c.execute("insert into claims(id, policy_no, claim, status, source, files, edits, created_at, updated_at) "
                  "values(?,?,?,?,?,?,?,?,?)",
                  (cid, policy_no, json.dumps(claim, ensure_ascii=False), status, source,
                   json.dumps(files, ensure_ascii=False), "{}", t, t))


def log(cid, role, action, detail=None):
    with _lock, conn() as c:
        c.execute("insert into events(claim_id, at, role, action, detail) values(?,?,?,?,?)",
                  (cid, now(), role, action, json.dumps(detail or {}, ensure_ascii=False)))


def events(cid=None):
    with conn() as c:
        q = "select * from events" + (" where claim_id=?" if cid else "") + " order by id"
        rows = c.execute(q, (cid,) if cid else ()).fetchall()
    return [dict(r) | {"detail": json.loads(r["detail"] or "{}")} for r in rows]


def next_id():
    with conn() as c:
        ids = [r[0] for r in c.execute("select id from claims where id like 'N%'").fetchall()]
    n = max([int(i[1:]) for i in ids] or [0]) + 1
    return f"N{n:03d}"


def contracts():
    return json.loads((SYN / "contracts.json").read_text(encoding="utf-8"))


def files_dir(cid) -> Path:
    return FILES / cid


def reset():
    """合成データ30件を受付済の状態で入れ直す(操作記録も消す)。AIのキャッシュは残す。"""
    with _lock:
        if DB.exists():
            DB.unlink()
        if FILES.exists():
            shutil.rmtree(FILES)
    init()
    for cdir in sorted((SYN / "claims").iterdir()):
        claim = json.loads((cdir / "claim.json").read_text(encoding="utf-8"))
        dest = files_dir(claim["claim_id"])
        dest.mkdir(parents=True, exist_ok=True)
        for f in claim["files"]:
            shutil.copy2(cdir / f, dest / f)
        body = {k: claim[k] for k in ("claimant_name", "admission_date", "discharge_date", "illness_name", "surgeries")}
        body["title"] = claim["title"]
        insert(claim["claim_id"], claim["policy_no"], body, claim["files"], "合成データ")
