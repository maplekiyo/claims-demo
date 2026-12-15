"""Webアプリ本体(FastAPI)。起動: uvicorn app.main:app --reload"""
from __future__ import annotations

import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, pipeline, policy
from .settings import load_env, make_ai

load_env()
AI = make_ai()
STATIC = Path(__file__).resolve().parent / "static"
# 画面は3案(素のHTML: /、React: /react/、Tailwind: /tailwind/)。APIはどれも同じ。
STATIC_REACT = Path(__file__).resolve().parent / "static_react"          # frontends/react のビルド結果
STATIC_TAILWIND = Path(__file__).resolve().parent / "static_tailwind"
GOLDEN_IDS = set(json.loads((db.SYN / "golden.json").read_text(encoding="utf-8")))
POOL = ThreadPoolExecutor(max_workers=int(os.environ.get("AI_WORKERS", "3")))
ROLES = ("受付担当", "査定担当", "査定責任者")

app = FastAPI(title="入院・手術給付金 請求デモ")
db.init()
if not db.all_claims():
    db.reset()


# ------------------------------------------------------------------ 処理
def _work(cid: str, force: bool):
    c = db.get(cid)
    contract = db.contracts()[c["policy_no"]]
    claim = dict(c["claim"], claim_id=cid)
    files = [db.files_dir(cid) / f for f in c["files"]]
    try:
        res = pipeline.process(claim, contract, files, AI, edits=c["edits"], force=force,
                               mock_case=cid if cid in GOLDEN_IDS else None)
    except Exception as e:  # noqa: BLE001
        db.save(cid, status="AIエラー")
        db.log(cid, "システム", "AIの処理に失敗", {"error": str(e)})
        return
    db.save(cid, result=res, status="査定待ち")
    db.log(cid, "システム", "AIの確認が完了",
           {"推奨": res["recommendation"], "不備": len(res["deficiencies"]), "金額": res["calc"]["total"],
            "モード": res["mode"]})


def start(cid: str, force=False, role="システム"):
    c = db.get(cid)
    if c["status"] == "AI処理中":
        return
    db.save(cid, status="AI処理中")
    db.log(cid, role, "AIの確認を開始", {"やり直し": force})
    POOL.submit(_work, cid, force)


def view(c):
    """一覧・詳細で返す形。"""
    contract = db.contracts().get(c["policy_no"], {})
    r = c["result"] or {}
    return dict(
        id=c["id"], policy_no=c["policy_no"], status=c["status"], source=c["source"], claim=c["claim"],
        files=c["files"], contract=contract, result=c["result"], edits=c["edits"] or {}, decision=c["decision"],
        approval=c["approval"], returned=c["returned"], created_at=c["created_at"], updated_at=c["updated_at"],
        recommendation=r.get("recommendation"), amount=(r.get("calc") or {}).get("total"),
        deficiency_count=len(r.get("deficiencies") or []),
        reason_categories=[x["category"] for x in r.get("reasons") or []],
    )


def need(cid):
    c = db.get(cid)
    if not c:
        raise HTTPException(404, "請求が見つかりません")
    return c


# ------------------------------------------------------------------ 読み取り系
@app.get("/api/config")
def config():
    return dict(mode=AI.mode, model=os.environ.get("CLAIMS_AI_MODEL", "claude-opus-5-5") if AI.mode == "claude" else "mock",
                roles=ROLES, high_amount=policy.HIGH_AMOUNT, clauses=policy.CLAUSES)


@app.get("/api/claims")
def list_claims():
    return [view(c) for c in db.all_claims()]


@app.get("/api/claims/{cid}")
def get_claim(cid: str):
    c = need(cid)
    return view(c) | {"events": db.events(cid)}


@app.get("/api/files/{cid}/{name}")
def get_file(cid: str, name: str):
    c = need(cid)
    if name not in c["files"]:
        raise HTTPException(404)
    return FileResponse(db.files_dir(cid) / name)


@app.get("/api/stats")
def stats():
    claims = db.all_claims()
    evs = db.events()
    by_status = {}
    for c in claims:
        by_status[c["status"]] = by_status.get(c["status"], 0) + 1
    decisions = [e for e in evs if e["action"] == "査定で確定"]
    durs = [e["detail"].get("判断時間_秒") for e in decisions if e["detail"].get("判断時間_秒")]
    candidates = [e for e in evs if e["action"] in ("読み取り値を修正", "査定で確定", "承認で差し戻し")
                  and e["detail"].get("評価セット候補")]
    return dict(
        by_status=by_status, decided=len(decisions),
        avg_decision_sec=round(sum(durs) / len(durs), 1) if durs else None,
        decision_secs=durs,
        agree=sum(1 for e in decisions if e["detail"].get("AIの推奨と一致")),
        eval_candidates=candidates,
    )


# ------------------------------------------------------------------ 受付
class Precheck(BaseModel):
    admission_date: str | None = None
    discharge_date: str | None = None
    has_surgery: bool = False
    has_diagnosis: bool = False
    has_receipt: bool = False


@app.post("/api/precheck")
def precheck(p: Precheck):
    """US-1: 送信前に、足りない書類をその場で知らせる(AIは使わない)。"""
    missing, notes = [], []
    if not p.has_receipt:
        missing.append("領収書")
    can_omit, text = policy.can_omit_diagnosis(p.admission_date or None, p.discharge_date or None, p.has_surgery, True)
    if not p.has_diagnosis and not can_omit:
        missing.append("診断書")
    notes.append(text)
    return dict(ok=not missing, missing=missing, notes=notes)


@app.post("/api/claims")
async def create_claim(policy_no: str = Form(...), admission_date: str = Form(""), discharge_date: str = Form(""),
                       illness_name: str = Form(""), surgeries: str = Form("[]"),
                       files: list[UploadFile] = File(default=[])):
    contracts = db.contracts()
    if policy_no not in contracts:
        raise HTTPException(400, f"証券番号 {policy_no} の契約が見つかりません")
    cid = db.next_id()
    dest = db.files_dir(cid)
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    for i, f in enumerate(files):
        ext = Path(f.filename or "").suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png", ".pdf", ".webp", ".gif"):
            raise HTTPException(400, f"{f.filename}: 画像かPDFを添付してください")
        name = f"doc{i + 1}{ext}"
        (dest / name).write_bytes(await f.read())
        names.append(name)
    body = dict(claimant_name=contracts[policy_no]["insured_name"], admission_date=admission_date or None,
                discharge_date=discharge_date or None, illness_name=illness_name,
                surgeries=json.loads(surgeries or "[]"), title="画面から受け付けた請求")
    db.insert(cid, policy_no, body, names, "画面から受付")
    db.log(cid, "受付担当", "請求を受付", {"添付": names})
    start(cid)
    return view(db.get(cid))


class RoleBody(BaseModel):
    role: str = "査定担当"


@app.post("/api/claims/{cid}/process")
def process(cid: str, body: RoleBody, force: bool = False):
    need(cid)
    start(cid, force=force, role=body.role)
    return view(db.get(cid))


@app.post("/api/process_all")
def process_all(body: RoleBody):
    n = 0
    for c in db.all_claims():
        if c["status"] in ("受付済", "AIエラー"):
            start(c["id"], role=body.role)
            n += 1
    return dict(started=n)


class ReturnBody(BaseModel):
    role: str = "受付担当"
    letter: str


@app.post("/api/claims/{cid}/return")
def return_claim(cid: str, b: ReturnBody):
    """US-2: 不備を契約者に差し戻す(デモなので実際には送らない)。"""
    c = need(cid)
    r = c["result"] or {}
    db.save(cid, status="差し戻し", returned=dict(letter=b.letter, by=b.role, at=db.now()))
    db.log(cid, b.role, "差し戻し", {"不備": [d["field"] for d in r.get("deficiencies") or []],
                                    "AIの不備指摘と一致": bool(r.get("deficiencies"))})
    return view(db.get(cid))


# ------------------------------------------------------------------ 査定
class EditBody(BaseModel):
    role: str = "査定担当"
    edits: dict
    reason: str = ""


@app.post("/api/claims/{cid}/edit")
def edit(cid: str, b: EditBody):
    """US-4: 読み取り値を人が直し、計算と推奨をやり直す。直した箇所は評価セット候補として残す。"""
    c = need(cid)
    if not b.reason.strip():
        raise HTTPException(400, "直した理由を書いてください")
    edits = dict(c["edits"] or {})
    before = {}
    r = c["result"] or {}
    for k, v in b.edits.items():
        doc, _, field = k.partition(".")
        src = (r.get(doc) or {})
        if field.startswith("surgeries."):
            _, i, sub = field.split(".")
            s = (src.get("surgeries") or [])
            before[k] = s[int(i)].get(sub) if int(i) < len(s) else None
        else:
            before[k] = src.get(field)
        edits[k] = v
    db.save(cid, edits=edits)
    db.log(cid, b.role, "読み取り値を修正", {"修正": b.edits, "修正前": before, "理由": b.reason, "評価セット候補": True})
    start(cid, role=b.role)
    return view(db.get(cid))


class DecideBody(BaseModel):
    role: str = "査定担当"
    decision: str  # 支払 / 謝絶
    memo: str = ""
    duration_sec: float | None = None


@app.post("/api/claims/{cid}/decide")
def decide(cid: str, b: DecideBody):
    c = need(cid)
    r = c["result"]
    if not r:
        raise HTTPException(400, "AIの確認が済んでいません")
    if c["status"] not in ("査定待ち",):
        raise HTTPException(400, f"今の状態({c['status']})では確定できません")
    if b.decision not in ("支払", "謝絶"):
        raise HTTPException(400, "支払か謝絶を選んでください")
    agree = b.decision == r["recommendation"]
    # AIは謝絶を推奨しないので、「要確認→謝絶」は推奨どおりの流れ。人がAIを覆したのは次の2つ
    override = ("AIの支払推奨を謝絶に変更" if r["recommendation"] == "支払" and b.decision == "謝絶" else
                "AIの要確認を支払に変更" if r["recommendation"] == "要確認" and b.decision == "支払" else None)
    if b.decision == "謝絶" and not b.memo.strip():
        raise HTTPException(400, "謝絶の理由を書いてください")
    if not agree and not b.memo.strip():
        raise HTTPException(400, "AIの推奨と違う判断をするときは、理由を書いてください")
    if b.decision == "支払" and r["deficiencies"]:
        raise HTTPException(400, "書類に不備があるため支払で確定できません。差し戻してください")
    amount = r["calc"]["total"] if b.decision == "支払" else 0
    needs_approval = b.decision == "謝絶" or r["needs_approval"]
    decision = dict(decision=b.decision, amount=amount, memo=b.memo, by=b.role, at=db.now(),
                    ai_recommendation=r["recommendation"], duration_sec=b.duration_sec)
    status = "承認待ち" if needs_approval else "支払確定"
    db.save(cid, decision=decision, status=status)
    db.log(cid, b.role, "査定で確定", {"判断": b.decision, "金額": amount, "メモ": b.memo, "判断時間_秒": b.duration_sec,
                                    "AIの推奨": r["recommendation"], "AIの推奨と一致": override is None,
                                    "覆した内容": override, "評価セット候補": override is not None})
    return view(db.get(cid))


class ApproveBody(BaseModel):
    role: str = "査定責任者"
    approve: bool
    comment: str = ""


@app.post("/api/claims/{cid}/approve")
def approve(cid: str, b: ApproveBody):
    c = need(cid)
    if c["status"] != "承認待ち":
        raise HTTPException(400, "承認待ちの請求ではありません")
    if b.role != "査定責任者":
        raise HTTPException(403, "承認は査定責任者だけができます")
    if not b.approve and not b.comment.strip():
        raise HTTPException(400, "差し戻す理由を書いてください")
    d = c["decision"]
    if b.approve:
        status = "支払確定" if d["decision"] == "支払" else "謝絶確定"
        db.save(cid, status=status, approval=dict(approved=True, comment=b.comment, by=b.role, at=db.now()))
        db.log(cid, b.role, "承認", {"判断": d["decision"], "コメント": b.comment})
    else:
        db.save(cid, status="査定待ち", decision=None,
                approval=dict(approved=False, comment=b.comment, by=b.role, at=db.now()))
        db.log(cid, b.role, "承認で差し戻し", {"判断": d["decision"], "コメント": b.comment, "評価セット候補": True})
    return view(db.get(cid))


@app.post("/api/reset")
def reset():
    db.reset()
    return dict(ok=True, count=len(db.all_claims()))


@app.get("/react", include_in_schema=False)
@app.get("/tailwind", include_in_schema=False)
def ui_slash(request: Request):
    return RedirectResponse(request.url.path + "/")


if STATIC_REACT.exists():
    app.mount("/react", StaticFiles(directory=STATIC_REACT, html=True), name="react")
app.mount("/tailwind", StaticFiles(directory=STATIC_TAILWIND, html=True), name="tailwind")
app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
