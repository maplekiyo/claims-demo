"""評価スクリプト: 合成請求30件をパイプラインに通し、ゴールデンセットと比べて指標と失敗一覧を出す。

使い方:
  python -m evals.run_eval              # .env の AI_MODE に従う(既定は claude)
  python -m evals.run_eval --mode mock  # Claude を呼ばずにロジックだけ確かめる
  python -m evals.run_eval --only C013 C021 --force   # 一部だけ、キャッシュを使わずに
  python -m evals.run_eval --replay evals/results/<日時>-claude.json
      # 保存したAIの出力をそのまま使い、プログラム側の直しだけを確かめる(Claudeを呼ばない)

結果: evals/report.md(人が読む)と evals/results/<日時>.json(全出力)。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import pipeline  # noqa: E402
from app.settings import load_env, make_ai  # noqa: E402

DATA = ROOT / "data" / "synthetic"
OUT = ROOT / "evals"

DIAG_KEYS = ["patient_name", "birth_date", "illness_name", "onset_date", "first_visit_date", "admission_date",
             "discharge_date", "hospital_name", "doctor_name", "issue_date"]
REC_KEYS = ["patient_name", "hospital_name", "period_from", "period_to", "care_type", "amount", "issue_date"]

# 発見段階で決めた目標
TARGETS = {
    "抽出正解率": 0.95, "不備の再現率": 0.95, "不備の適合率": 0.80, "推奨の一致率": 0.90,
    "金額の一致率": 0.98, "確認理由の一致率": 0.90,
}


def same(a, b, key=""):
    if a in (None, "") and b in (None, ""):
        return True
    if a in (None, "") or b in (None, ""):
        return False
    if key == "amount":
        return int(re.sub(r"[^\d]", "", str(a)) or -1) == int(re.sub(r"[^\d]", "", str(b)) or -2)
    if key.endswith("_date") or key.startswith("period"):
        return pipeline.norm_date(str(a)) == pipeline.norm_date(str(b))
    return re.sub(r"[\s　]+", "", str(a)) == re.sub(r"[\s　]+", "", str(b))


def compare_fields(gold_docs, result):
    rows = []
    got_types = {d["file"]: d["doc_type"] for d in result["documents"]}
    for g in gold_docs:
        rows.append(("書類の種類", g["file"], g["doc_type"], got_types.get(g["file"]), g["doc_type"] == got_types.get(g["file"])))
        f = g["fields"]
        if g["doc_type"] == "診断書":
            got = result.get("diagnosis") or {}
            for k in DIAG_KEYS:
                rows.append((f"診断書.{pipeline.FIELD_JA[k]}", g["file"], f.get(k), got.get(k), same(f.get(k), got.get(k), k)))
            gs, xs = f.get("surgeries") or [], got.get("surgeries") or []
            for i, s in enumerate(gs):
                x = xs[i] if i < len(xs) else {}
                for k, ja in (("name", "手術名"), ("date", "手術日"), ("setting", "入院中/外来")):
                    rows.append((f"診断書.{ja}", g["file"], s.get(k), x.get(k), same(s.get(k), x.get(k), "date" if k == "date" else k)))
            if len(xs) > len(gs):
                rows.append(("診断書.手術の件数", g["file"], len(gs), len(xs), False))
        elif g["doc_type"] == "領収書":
            got = result.get("receipt") or {}
            for k in REC_KEYS:
                rows.append((f"領収書.{pipeline.FIELD_JA[k]}", g["file"], f.get(k), got.get(k), same(f.get(k), got.get(k), k)))
    return rows


def guess_failure_type(gold, res, field_errors):
    """失敗の型の候補。最終的な分類は人が目で見て決める。"""
    types = []
    if field_errors:
        types.append("読み違い")
    gd = {(d["code"], d["field"]) for d in gold["deficiencies"]}
    xd = {(d["code"], d["field"]) for d in res["deficiencies"]}
    if gd - xd:
        types.append("不備の見逃し")
    if xd - gd:
        types.append("不備の誤検出")
    gr = set(gold["review_reasons"]) - {"不備"}
    xr = {r["category"] for r in res["reasons"]} - {"不備"}
    if gr - xr or (not gr and xr):
        types.append("約款の当てはめ違い")
    if gold["recommendation"] == "支払" and res["recommendation"] == "支払" and res["calc"]["total"] != gold["amount"]:
        types.append("計算違い")
    if res.get("judgment_error"):
        types.append("AIの呼び出し失敗")
    return types


class ReplayAI:
    """前回の評価で保存したAIの出力(読み取りと当てはめ)を返す。プロンプトの直しはここでは確かめられない。"""
    mode = "replay"

    def __init__(self, results_path):
        data = json.loads(Path(results_path).read_text(encoding="utf-8"))
        self.source = data.get("mode")
        self.outs = {o["claim_id"]: o["result"] for o in data["outputs"] if "result" in o}
        self.cid = None

    def read_documents(self, files):
        self.cid = Path(files[0]).parent.name
        r = self.outs[self.cid]
        return {"documents": r["documents"]}, (r.get("ai_meta") or {}).get("read") or {}

    def judge(self, context):
        r = self.outs[self.cid]
        if r.get("judgment_error") or r.get("judgment") is None:
            raise RuntimeError(f"保存した出力に当てはめの結果がない: {r.get('judgment_error')}")
        return r["judgment"], {}


def run_one(ai, cid, gold, contracts, force):
    cdir = DATA / "claims" / cid
    claim = json.loads((cdir / "claim.json").read_text(encoding="utf-8"))
    files = [cdir / f for f in claim["files"]]
    t = time.time()
    try:
        res = pipeline.process(claim, contracts[claim["policy_no"]], files, ai, force=force, mock_case=cid)
    except Exception as e:  # noqa: BLE001
        return dict(claim_id=cid, error=str(e), seconds=round(time.time() - t, 1))
    res["seconds"] = round(time.time() - t, 1)
    return dict(claim_id=cid, result=res)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["claude", "mock"])
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--force", action="store_true", help="キャッシュを使わずにAIを呼び直す")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--replay", help="保存した評価結果(evals/results/*.json)のAI出力を使い回す")
    args = ap.parse_args()
    load_env()
    ai = ReplayAI(args.replay) if args.replay else make_ai(args.mode)
    if args.replay:
        args.force = True  # キャッシュではなく保存した出力を使う
    golden = json.loads((DATA / "golden.json").read_text(encoding="utf-8"))
    contracts = json.loads((DATA / "contracts.json").read_text(encoding="utf-8"))
    ids = args.only or sorted(golden)
    if args.replay:
        ids = [c for c in ids if c in ai.outs]
    print(f"{len(ids)}件を評価します(AI: {ai.mode})")
    with ThreadPoolExecutor(max_workers=args.workers if ai.mode == "claude" else 1) as ex:
        outs = list(ex.map(lambda c: run_one(ai, c, golden[c], contracts, args.force), ids))

    m = dict(field_ok=0, field_n=0, def_tp=0, def_fn=0, def_fp=0, rec_ok=0, amt_ok=0, amt_n=0,
             reason_ok=0, reason_n=0, crit_pay=0, crit_amount=0, errors=0)
    rows = []
    for o in outs:
        cid, g = o["claim_id"], golden[o["claim_id"]]
        if "error" in o:
            m["errors"] += 1
            rows.append(dict(cid=cid, g=g, err=o["error"]))
            continue
        r = o["result"]
        fr = compare_fields(g["documents"], r)
        bad_fields = [x for x in fr if not x[4]]
        m["field_n"] += len(fr)
        m["field_ok"] += len(fr) - len(bad_fields)
        gd = {(d["code"], d["field"]) for d in g["deficiencies"]}
        xd = {(d["code"], d["field"]) for d in r["deficiencies"]}
        m["def_tp"] += len(gd & xd)
        m["def_fn"] += len(gd - xd)
        m["def_fp"] += len(xd - gd)
        rec_ok = g["recommendation"] == r["recommendation"]
        m["rec_ok"] += rec_ok
        amt_ok = None
        if g["recommendation"] == "支払":
            m["amt_n"] += 1
            amt_ok = r["calc"]["total"] == g["amount"]
            m["amt_ok"] += amt_ok
            if r["recommendation"] == "支払" and not amt_ok:
                m["crit_amount"] += 1
        else:
            if r["recommendation"] == "支払":
                m["crit_pay"] += 1
        xr = {x["category"] for x in r["reasons"]}
        reason_ok = None
        if g["review_reasons"]:
            m["reason_n"] += 1
            reason_ok = set(g["review_reasons"]) <= xr
            m["reason_ok"] += reason_ok
        rows.append(dict(cid=cid, g=g, r=r, bad_fields=bad_fields, rec_ok=rec_ok, amt_ok=amt_ok,
                         reason_ok=reason_ok, types=guess_failure_type(g, r, bad_fields)))

    n = len(outs)
    ratio = lambda a, b: (a / b) if b else None  # noqa: E731
    metrics = {
        "抽出正解率": ratio(m["field_ok"], m["field_n"]),
        "不備の再現率": ratio(m["def_tp"], m["def_tp"] + m["def_fn"]),
        "不備の適合率": ratio(m["def_tp"], m["def_tp"] + m["def_fp"]),
        "推奨の一致率": ratio(m["rec_ok"], n - m["errors"]),
        "金額の一致率": ratio(m["amt_ok"], m["amt_n"]),
        "確認理由の一致率": ratio(m["reason_ok"], m["reason_n"]),
    }
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (OUT / "results").mkdir(parents=True, exist_ok=True)
    (OUT / "results" / f"{stamp}-{ai.mode}.json").write_text(
        json.dumps(dict(mode=ai.mode, metrics=metrics, counts=m, outputs=outs), ensure_ascii=False, indent=1, default=str),
        encoding="utf-8")
    report = render(ai.mode, stamp, metrics, m, rows, n)
    name = "report-replay.md" if ai.mode == "replay" else "report.md"  # 再生では本番の評価レポートを上書きしない
    (OUT / name).write_text(report, encoding="utf-8")
    print(report)  # 失敗の一覧と処理できなかった理由まで出す(CI のログで読めるように)
    print(f"詳細: evals/{name} と evals/results/{stamp}-{ai.mode}.json")


def pct(x):
    return "-" if x is None else f"{x * 100:.1f}%"


def render(mode, stamp, metrics, m, rows, n):
    L = [f"# 評価レポート({stamp}、AI: {mode})", ""]
    if mode == "mock":
        L += ["> モックで実行しました。AIの出力は正解データそのものなので、数字はAIの実力ではなく、"
              "照合・計算・推奨のプログラムが正しいかを示します。", ""]
    L += ["## 指標", "", "| 指標 | 結果 | 目標 | 判定 |", "|---|---|---|---|"]
    for k, v in metrics.items():
        t = TARGETS[k]
        L.append(f"| {k} | {pct(v)} | {pct(t)}以上 | {'-' if v is None else ('達成' if v >= t else '未達')} |")
    # 1件も処理できていなければ、重大エラー0件は「確認できていない」だけなので判定しない。
    processed = n - m["errors"]
    crit = lambda c: "-" if processed == 0 else ("達成" if c == 0 else "未達")  # noqa: E731
    cnt = lambda c: "-" if processed == 0 else f"{c}件"  # noqa: E731
    L.append(f"| 重大エラー: 確認が要る請求を「支払」と推奨 | {cnt(m['crit_pay'])} | 0件 | {crit(m['crit_pay'])} |")
    L.append(f"| 重大エラー: 「支払」推奨で金額が違う | {cnt(m['crit_amount'])} | 0件 | {crit(m['crit_amount'])} |")
    L += ["", f"処理できなかった請求: {m['errors']}件 / {n}件",
          "根拠の正しさ(LLM採点)と判断時間は、このスクリプトでは測っていません。判断時間は画面の操作記録(GET /api/stats)で見ます。",
          "", "## 失敗の一覧", "",
          "「失敗の型(候補)」はスクリプトの推定です。全件を目で見て、右端の列に人が決めた型を書いてください"
          "(読み違い、不備の見逃し、約款の当てはめ違い、根拠の取り違え、計算違い、その他)。", "",
          "| 請求 | 内容 | 正解 | AI推奨 | 金額 | 失敗の型(候補) | 中身 | 人の分類 |", "|---|---|---|---|---|---|---|---|"]
    ok_ids = []
    for x in rows:
        g = x["g"]
        if "err" in x:
            L.append(f"| {x['cid']} | {g['title']} | {g['recommendation']} | エラー | - | 処理失敗 | {x['err'][:80]} | |")
            continue
        r = x["r"]
        if not x["types"] and x["rec_ok"]:
            ok_ids.append(x["cid"])
            continue
        detail = []
        for f in x["bad_fields"][:4]:
            detail.append(f"{f[0]}: 正解「{f[2]}」 読み取り「{f[3]}」")
        gd = {(d["code"], d["field"]) for d in g["deficiencies"]}
        xd = {(d["code"], d["field"]) for d in r["deficiencies"]}
        if gd - xd:
            detail.append("見逃した不備: " + ", ".join(f"{a}/{b}" for a, b in gd - xd))
        if xd - gd:
            detail.append("余分な不備: " + ", ".join(f"{a}/{b}" for a, b in xd - gd))
        xr = [y["category"] for y in r["reasons"]]
        if g["review_reasons"] or xr:
            detail.append(f"確認理由 正解{g['review_reasons']} 出力{xr}")
        amt = f"{r['calc']['total']:,}円" + ("" if g["amount"] is None else f"(正解 {g['amount']:,}円)")
        L.append(f"| {x['cid']} | {g['title']} | {g['recommendation']} | {r['recommendation']} | {amt} | "
                 f"{'、'.join(x['types']) or '推奨の不一致'} | {'<br>'.join(detail).replace('|', '/')} | |")
    L += ["", f"問題のなかった請求({len(ok_ids)}件): {', '.join(ok_ids)}", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
