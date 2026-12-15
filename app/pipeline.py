"""請求1件の処理: 書類の読み取り(AI) → 照合と不備チェック(プログラム) → 当てはめ(AI) → 計算と推奨(プログラム)。

推奨は「支払」か「要確認」の2つだけ。プログラムのチェックとAIの判断の両方で問題がないときだけ「支払」にする。
謝絶はAIもプログラムも推奨しない(人が決める)。
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from . import policy

CACHE_DIR = Path(__file__).resolve().parent.parent / "var" / "ai_cache"

FIELD_JA = {
    "patient_name": "患者氏名", "birth_date": "生年月日", "illness_name": "傷病名", "onset_date": "発病日",
    "first_visit_date": "初診日", "admission_date": "入院日", "discharge_date": "退院日",
    "admission_purpose": "入院の目的", "clinical_notes": "経過・所見", "hospital_name": "医療機関名",
    "doctor_name": "医師名", "issue_date": "発行日", "period_from": "診療期間(自)", "period_to": "診療期間(至)",
    "care_type": "診療区分", "amount": "領収金額",
}


# ------------------------------------------------------------------ 正規化
def norm_name(s):
    if not s:
        return ""
    s = re.sub(r"[\s　]+", "", s)
    return s.replace("様", "").replace("殿", "")


def norm_date(s):
    if not s:
        return None
    s = s.strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        except ValueError:
            return None
    s = s.replace("/", "-").replace(".", "-")
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s) or re.match(r"^(\d{4})年(\d{1,2})月(\d{1,2})日$", s)
    w = re.match(r"^(令和|平成|昭和)(元|\d{1,2})年(\d{1,2})月(\d{1,2})日$", s)
    try:
        if m:
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        if w:
            y = 1 if w[2] == "元" else int(w[2])
            return date({"令和": 2018, "平成": 1988, "昭和": 1925}[w[1]] + y, int(w[3]), int(w[4])).isoformat()
    except ValueError:
        return None
    return None


def val(field):
    if isinstance(field, dict):
        return field.get("value")
    return field


def flatten(doc_fields: dict | None) -> dict:
    """AI出力の {value, source_text} を値だけにする(日付は正規化)。"""
    if not doc_fields:
        return {}
    out = {}
    for k, v in doc_fields.items():
        if k == "surgeries":
            out[k] = [dict(name=val(s["name"]), date=norm_date(val(s["date"])), setting=val(s["setting"]),
                           source={kk: (s[kk] or {}).get("source_text") for kk in s}) for s in v or []]
        else:
            x = val(v)
            if k.endswith("_date") or k in ("period_from", "period_to"):
                x = norm_date(x) if x else None
            if k == "amount" and x is not None:
                digits = re.sub(r"[^\d]", "", str(x))
                x = int(digits) if digits else None
            out[k] = x if x not in ("",) else None
    return out


def sources(doc_fields: dict | None) -> dict:
    if not doc_fields:
        return {}
    return {k: (v or {}).get("source_text") for k, v in doc_fields.items() if k != "surgeries"}


def files_hash(files: list[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(files, key=lambda x: x.name):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


# ------------------------------------------------------------------ AI呼び出し(キャッシュつき)
def run_ai(ai, claim_id: str, files: list[Path], context_builder, force=False):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # 読み取りのプロンプトやモデルを変えたら別のキャッシュになるよう、版番号を鍵に入れる
    ver = getattr(ai, "read_version", "")
    key = f"{claim_id}-{ai.mode}{'-' + ver if ver else ''}-{files_hash(files) if files else 'nofiles'}"
    cache = CACHE_DIR / f"{key}.json"
    if cache.exists() and not force:
        cached = json.loads(cache.read_text(encoding="utf-8"))
        # 当てはめの入力が変わっていなければ当てはめもキャッシュを使う
        # 当てはめのプロンプトが変わっていたら、当てはめはキャッシュを使わない
        if cached.get("judge_version") != getattr(ai, "judge_version", None):
            return cached["read"], cached["read_meta"], None, None, None, cache
        return cached["read"], cached["read_meta"], cached.get("judge"), cached.get("judge_meta"), cached.get(
            "judge_context"), cache
    read, read_meta = ai.read_documents(files) if files else ({"documents": []}, {})
    cache.write_text(json.dumps(dict(read=read, read_meta=read_meta), ensure_ascii=False, indent=1), encoding="utf-8")
    return read, read_meta, None, None, None, cache


def run_judge(ai, cache: Path, context: dict, cached_judge, cached_meta, cached_ctx, force=False):
    if cached_judge is not None and cached_ctx == context and not force:
        return cached_judge, cached_meta
    judge, meta = ai.judge(context)
    data = json.loads(cache.read_text(encoding="utf-8"))
    data.update(judge=judge, judge_meta=meta, judge_context=context, judge_version=getattr(ai, "judge_version", None))
    cache.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return judge, meta


def match_previous(same_list: list, h: dict, i: int, n_prev: int):
    """当てはめ結果から、前回入院 h に対する判断を探す。
    AIは previous_illness に「脳梗塞(2026-03-02入院〜2026-05-05退院)」のように日付を添えて返すことがあるので、
    完全一致だけでなく、傷病名で始まるものも同じ前回入院とみなす。
    それでも見つからず、前回入院と判断の数が同じなら、並び順で対応させる。"""
    name = norm_name(h["illness"])
    exact = [x for x in same_list if norm_name(x.get("previous_illness") or "") == name]
    if exact:
        return exact[0]
    prefix = [x for x in same_list if norm_name(x.get("previous_illness") or "").startswith(name)]
    if len(prefix) == 1:
        return prefix[0]
    if len(same_list) == n_prev and i < len(same_list):
        return same_list[i]
    return None


# ------------------------------------------------------------------ 本体
def pick(docs, t):
    return next((d for d in docs if d["doc_type"] == t), None)


def apply_edits(diag: dict, rec: dict, edits: dict):
    """査定担当が画面で直した値を反映する。キーは 'diagnosis.admission_date' の形。"""
    for k, v in (edits or {}).items():
        doc, _, field = k.partition(".")
        target = diag if doc == "diagnosis" else rec if doc == "receipt" else None
        if target is None:
            continue
        if field.startswith("surgeries."):
            _, idx, sub = field.split(".")
            idx = int(idx)
            if idx < len(target.get("surgeries", [])):
                target["surgeries"][idx][sub] = norm_date(v) if sub == "date" else v
        else:
            if field.endswith("_date") or field.startswith("period"):
                v = norm_date(v) if v else None
            if field == "amount" and v not in (None, ""):
                v = int(re.sub(r"[^\d]", "", str(v)) or 0)
            target[field] = v if v != "" else None


def latest_possible(partial: str | None):
    """'2023' → 2023-12-31、'2023-05' → 2023-05-31 (請求者に有利な側=遅い日付で比べる)。"""
    if not partial:
        return None, None
    p = partial.strip()
    try:
        if re.fullmatch(r"\d{4}", p):
            return date(int(p), 1, 1), date(int(p), 12, 31)
        if re.fullmatch(r"\d{4}-\d{1,2}", p):
            y, m = map(int, p.split("-"))
            nxt = date(y + (m == 12), m % 12 + 1, 1)
            return date(y, m, 1), date.fromordinal(nxt.toordinal() - 1)
        x = date.fromisoformat(norm_date(p) or p)
        return x, x
    except ValueError:
        return None, None


def process(claim: dict, contract: dict, files: list[Path], ai, edits: dict | None = None, force=False,
            mock_case: str | None = None) -> dict:
    read, read_meta, c_judge, c_jmeta, c_jctx, cache = run_ai(ai, claim["claim_id"], files, None, force)
    docs = read.get("documents", [])
    diag_doc, rec_doc = pick(docs, "診断書"), pick(docs, "領収書")
    others = [d for d in docs if d["doc_type"] == "その他"]
    diag = flatten(diag_doc["diagnosis"]) if diag_doc and diag_doc.get("diagnosis") else None
    rec = flatten(rec_doc["receipt"]) if rec_doc and rec_doc.get("receipt") else None
    if edits:
        apply_edits(diag or {}, rec or {}, edits)

    deficiencies, notes = [], []
    insured = contract["insured_name"]
    c_surg = claim.get("surgeries") or []

    def add_def(code, field, message, doc=None, claim_value=None, doc_value=None):
        deficiencies.append(dict(code=code, field=field, message=message, doc=doc,
                                 claim_value=claim_value, doc_value=doc_value))

    # 書類がそろっているか(第5条)
    rec_has_dates = bool(rec and rec.get("period_from") and rec.get("period_to") and (rec.get("care_type") or "").startswith("入院"))
    # 領収書がないときは、まず領収書を求める(領収書が届けば診断書を省略できる場合がある)
    can_omit, omit_text = policy.can_omit_diagnosis(claim.get("admission_date"), claim.get("discharge_date"),
                                                    bool(c_surg), rec_has_dates or not rec)
    if not diag and not can_omit:
        add_def("missing_doc", "診断書", omit_text.replace("診断書が必要", "診断書が添付されていない。診断書が必要"))
    if not rec:
        add_def("missing_doc", "領収書", "医療機関の領収書が添付されていない" +
                ("(診断書を省略するには入院日と退院日が載った領収書が必要。第5条)" if not diag else ""))
    for o in others:
        notes.append(f"請求に使えない書類が添付されています: {o.get('doc_title') or o['file']}")

    # 診断書の記載漏れと、請求内容との照合
    if diag:
        required = ["patient_name", "illness_name", "hospital_name", "doctor_name", "issue_date"]
        if claim.get("admission_date"):
            required += ["admission_date", "discharge_date"]
        for k in required:
            if not diag.get(k):
                add_def("missing_field", f"診断書.{FIELD_JA[k]}", f"診断書の「{FIELD_JA[k]}」が空欄", doc="診断書")
        for i, s in enumerate(diag.get("surgeries") or []):
            if not s.get("date"):
                add_def("missing_field", "診断書.手術日", f"診断書の手術「{s.get('name')}」の手術日が空欄", doc="診断書")
        if diag.get("patient_name") and norm_name(diag["patient_name"]) != norm_name(insured):
            add_def("name_mismatch", "診断書.患者氏名", "診断書の患者氏名が被保険者と違う", doc="診断書",
                    claim_value=insured, doc_value=diag["patient_name"])
        for k, ja in (("admission_date", "入院日"), ("discharge_date", "退院日")):
            cv, dv = claim.get(k), diag.get(k)
            if cv and dv and cv != dv:
                add_def("date_mismatch", ja, f"請求の{ja}と診断書の{ja}が違う", doc="診断書", claim_value=cv, doc_value=dv)
        c_dates = sorted(s.get("date") for s in c_surg if s.get("date"))
        d_dates = sorted(s.get("date") for s in diag.get("surgeries") or [] if s.get("date"))
        if bool(c_surg) != bool(diag.get("surgeries")) or (c_dates and d_dates and sorted(set(c_dates)) != sorted(set(d_dates))):
            add_def("surgery_mismatch", "手術", "請求の手術と診断書の手術が一致しない", doc="診断書",
                    claim_value=", ".join(f"{s.get('name')} {s.get('date')}" for s in c_surg) or "手術なし",
                    doc_value=", ".join(f"{s.get('name')} {s.get('date')}" for s in diag.get("surgeries") or []) or "手術なし")
    if rec:
        if rec.get("patient_name") and norm_name(rec["patient_name"]) != norm_name(insured):
            add_def("name_mismatch", "領収書.患者氏名", "領収書の患者氏名が被保険者と違う", doc="領収書",
                    claim_value=insured, doc_value=rec["patient_name"])
        # 領収書と診断書で医療機関が違う(検証の C047 で見つかった漏れ)。法人名の有無などの言い方違いは同じとみなす
        rh, dh = norm_name(rec.get("hospital_name")), norm_name((diag or {}).get("hospital_name"))
        if rh and dh and rh not in dh and dh not in rh:
            add_def("hospital_mismatch", "領収書.医療機関名", "領収書の医療機関名が診断書と違う", doc="領収書",
                    claim_value=diag["hospital_name"], doc_value=rec["hospital_name"])
        if rec_has_dates:
            ref_a = (diag or {}).get("admission_date") or (None if diag else claim.get("admission_date"))
            ref_d = (diag or {}).get("discharge_date") or (None if diag else claim.get("discharge_date"))
            label = "診断書" if diag else "請求"
            if diag:
                if ref_a and ref_d and (rec["period_from"], rec["period_to"]) != (ref_a, ref_d):
                    add_def("date_mismatch", "領収書.診療期間", f"領収書の診療期間が{label}の入院期間と違う", doc="領収書",
                            claim_value=f"{ref_a}〜{ref_d}", doc_value=f"{rec['period_from']}〜{rec['period_to']}")
            else:
                for k, rk, ja in (("admission_date", "period_from", "入院日"), ("discharge_date", "period_to", "退院日")):
                    if claim.get(k) and rec.get(rk) and claim[k] != rec[rk]:
                        add_def("date_mismatch", ja, f"請求の{ja}と領収書の診療期間が違う", doc="領収書",
                                claim_value=claim[k], doc_value=rec[rk])
    for d in docs:
        for n in d.get("legibility_notes") or []:
            notes.append(f"{d['file']}: {n}")

    # 計算に使う値(診断書を正とする。なければ請求の値)
    adm = (diag or {}).get("admission_date") if diag else claim.get("admission_date")
    dis = (diag or {}).get("discharge_date") if diag else claim.get("discharge_date")
    if diag and not diag.get("admission_date") and claim.get("admission_date"):
        adm, dis = claim.get("admission_date"), claim.get("discharge_date")
    surgeries = (diag or {}).get("surgeries") or []
    prev = policy.readmission_candidates(contract.get("history") or [], adm)

    # 当てはめ(AI)
    context = dict(
        claim=dict(illness_name=claim.get("illness_name"), admission_date=claim.get("admission_date"),
                   discharge_date=claim.get("discharge_date"),
                   surgeries=[dict(name=s.get("name"), date=s.get("date")) for s in c_surg]),
        diagnosis=None if not diag else {k: diag.get(k) for k in
                                         ["illness_name", "onset_date", "first_visit_date", "admission_date",
                                          "discharge_date", "admission_purpose", "clinical_notes"]}
        | {"surgeries": [dict(name=s.get("name"), date=s.get("date"), setting=s.get("setting")) for s in surgeries]},
        diagnosis_omitted=not diag,
        coverage_start=contract["coverage_start"],
        previous_stays_within_180_days=[dict(illness=h["illness"], admission=h["admission"],
                                             discharge=h["discharge"]) for h in prev],
    )
    if mock_case and ai.mode == "mock":
        context["claim_id_for_mock"] = mock_case
    judge, judge_meta, judge_error = None, None, None
    try:
        judge, judge_meta = run_judge(ai, cache, context, c_judge, c_jmeta, c_jctx, force)
    except Exception as e:  # noqa: BLE001
        judge_error = str(e)

    # 推奨の組み立て(プログラム)
    reasons = []

    def reason(cat, text, clause=None, evidence=None):
        reasons.append(dict(category=cat, text=text, clause=clause, evidence=evidence))

    if deficiencies:
        reason("不備", f"書類の不備が{len(deficiencies)}件あるため、受付で差し戻しが必要", "第5条")
    if judge_error or judge is None:
        reason("AIの判断なし", f"当てはめの判断を取得できなかった({judge_error})")
        judge = {}
    tp = judge.get("treatment_purpose") or {}
    if adm and diag and tp.get("judgment") == "治療目的でない":
        reason("治療目的でない入院", tp.get("reason"), "第1条・第4条(1)", tp.get("evidence"))
    elif adm and diag and tp.get("judgment") == "不明確":
        reason("入院目的が不明確", tp.get("reason"), "第1条・第4条(1)", tp.get("evidence"))

    covered = []
    sj = judge.get("surgeries") or []
    for i, s in enumerate(surgeries):
        j = sj[i] if i < len(sj) else {}
        cov = j.get("covered", "不明確")
        s["covered"], s["covered_reason"] = cov, j.get("reason")
        if cov == "対象外":
            reason("対象外の手術", f"{s.get('name')}: {j.get('reason')}", j.get("clause") or "第4条(1)")
            continue
        if cov == "不明確":
            reason("手術が対象か不明", f"{s.get('name')}: {j.get('reason')}", j.get("clause") or "第3条")
        if s.get("setting") not in policy.SURGERY_MULTIPLIER:
            reason("手術が入院中か外来か不明", f"{s.get('name')}: 診断書の記載が「{(s.get('source') or {}).get('setting') or s.get('setting')}」で、"
                   "入院中(20倍)か外来(5倍)か決められない", "第3条")
            continue
        if cov == "対象":
            covered.append(s)

    # 責任開始前の発病(第4条(2)): 発病日欄とAIが所見から拾った時期の早い方
    begin = adm or (surgeries[0].get("date") if surgeries else None)
    onset = (diag or {}).get("onset_date")
    ev = judge.get("earliest_illness_evidence") or {}
    lo, hi = latest_possible(ev.get("date"))
    start = date.fromisoformat(contract["coverage_start"])
    grace_end = start.replace(year=start.year + policy.PRE_EXISTING_GRACE_YEARS)
    begin_d = date.fromisoformat(begin) if begin else None
    within_grace = begin_d is None or begin_d < grace_end
    pre = policy.pre_existing(onset, contract["coverage_start"], begin)
    if pre:
        reason("責任開始前の発病", f"発病日 {onset} が責任開始日 {contract['coverage_start']} より前で、"
               f"責任開始から2年以内の入院・手術", "第4条(2)", f"診断書の発病日: {onset}")
    elif within_grace and hi and hi < start:
        reason("責任開始前の発病", f"所見から、責任開始日 {contract['coverage_start']} より前({ev.get('date')})に"
               "症状・治療があったと読める", "第4条(2)", ev.get("evidence"))
    elif within_grace and lo and lo < start <= hi:
        reason("責任開始前の発病の疑い", f"所見の時期({ev.get('date')})が責任開始日をまたいでいて前後を決められない",
               "第4条(2)", ev.get("evidence"))
    elif within_grace and ev.get("certainty") == "時期不明の記載あり":
        reason("責任開始前の発病の疑い", "所見に時期の分からない以前からの症状の記載があり、責任開始から2年以内の入院",
               "第4条(2)", ev.get("evidence"))

    # 再入院の通算(第2条)
    used = 0
    same_list = judge.get("same_illness_as_previous") or []
    for i, h in enumerate(prev):
        j = match_previous(same_list, h, i, len(prev))
        jj = (j or {}).get("judgment", "不明確")
        cur_name = norm_name(claim.get("illness_name") or "")
        prev_name = norm_name(h["illness"])
        # 「慢性心不全」と「心不全」のように一方が他方を含むなら同じ病名の言い方違いとみなす
        names_related = not cur_name or cur_name in prev_name or prev_name in cur_name
        if jj == "同じ病気" and not names_related:
            # 安全策: 病名が違うのに AI が「同じ病気」と言い切ったときは、日数を通算せず人の確認に回す
            reason("同じ病気の再入院か不明", f"前回({h['illness']}、{h['discharge']}退院)と今回({claim.get('illness_name')})で"
                   f"病名が違うため、AIの「同じ病気」という判断を人が確認する。{(j or {}).get('reason') or ''}", "第2条")
        elif jj == "同じ病気":
            used += h["days_paid"]
        elif jj == "不明確":
            reason("同じ病気の再入院か不明", f"前回({h['illness']}、{h['discharge']}退院)から180日以内の入院。"
                   f"{(j or {}).get('reason') or ''}", "第2条")

    calc = policy.calculate(contract["daily_amount"], adm, dis, covered, used)
    if calc["stay_days"] and calc["payable_days"] == 0 and used:
        reason("支払日数の上限", f"同じ病気の前回入院で{used}日支払済みで、通算60日の上限に達している", "第1条・第2条")
    if calc["total"] == 0 and not reasons:
        reason("支払対象なし", "計算上の支払額が0円")
    for c in judge.get("other_concerns") or []:
        if c.get("affects_payment"):
            reason("その他の確認事項", c.get("concern"), None, c.get("evidence"))
        else:
            notes.append("AIの指摘: " + c.get("concern", ""))

    recommendation = "支払" if not reasons else "要確認"
    needs_approval = recommendation == "要確認" or calc["total"] >= policy.HIGH_AMOUNT
    letter = return_letter(claim, insured, deficiencies) if deficiencies else None
    return dict(
        mode=ai.mode, cache=cache.name,
        documents=docs,
        diagnosis=diag, receipt=rec,
        diagnosis_sources=sources(diag_doc["diagnosis"]) if diag_doc and diag_doc.get("diagnosis") else {},
        receipt_sources=sources(rec_doc["receipt"]) if rec_doc and rec_doc.get("receipt") else {},
        omission=dict(can_omit=can_omit, text=omit_text),
        deficiencies=deficiencies, notes=notes,
        judgment=judge, judgment_error=judge_error,
        previous_stays=prev,
        recommendation=recommendation, reasons=reasons,
        calc=calc, needs_approval=needs_approval,
        return_letter=letter,
        ai_meta=dict(read=read_meta, judge=judge_meta),
        edits=edits or {},
    )


def return_letter(claim, insured, deficiencies):
    lines = [f"{insured} 様", "", "このたびは給付金のご請求をいただき、ありがとうございます。",
             "お送りいただいた書類を確認したところ、次の点についてご対応をお願いいたします。", ""]
    for i, d in enumerate(deficiencies, 1):
        if d["code"] == "missing_doc":
            lines.append(f"{i}. {d['field']}をご提出ください。({d['message']})")
        elif d["code"] == "missing_field":
            lines.append(f"{i}. {d['field'].replace('.', 'の')}が空欄です。医療機関で記入を受けた書類をご提出ください。")
        elif d["code"] == "name_mismatch":
            lines.append(f"{i}. {d['field'].replace('.', 'の')}が「{d['doc_value']}」となっており、被保険者({d['claim_value']})と一致しません。"
                         "書類をご確認ください。")
        elif d["code"] == "hospital_mismatch":
            lines.append(f"{i}. 領収書の医療機関名が「{d['doc_value']}」となっており、診断書の医療機関({d['claim_value']})と一致しません。"
                         "同じ入院の領収書かご確認ください。")
        elif d["code"] in ("date_mismatch", "surgery_mismatch"):
            lines.append(f"{i}. ご請求の{d['field']}({d['claim_value']})と書類の記載({d['doc_value']})が異なります。"
                         "正しい内容をお知らせください。")
    lines += ["", "ご不明な点がありましたら、お問い合わせください。"]
    return "\n".join(lines)
