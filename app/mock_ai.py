"""モック: Claude を呼ばず、合成データの正解値を「AIの出力」として返す。

画面とプログラム側のロジック(照合・計算・推奨)を、APIキーなしで確かめるためのもの。
新しくアップロードされた書類は読めない(正解がないため)。評価の数字はAIの実力を表さない。
"""
from __future__ import annotations

import json
from pathlib import Path

GOLDEN = Path(__file__).resolve().parent.parent / "data" / "synthetic" / "golden.json"

# 正解の推奨から逆算できない「当てはめ」の答え(合成データを作った人の判断)
HINTS = {
    "C009": dict(same={"肺炎": "別の病気"}),
    "C010": dict(same={"慢性心不全": "同じ病気"}),
    "C012": dict(earliest=("2021-09", "時期が明確", "2021年より労作時胸痛があり内服治療。")),
    "C021": dict(earliest=("2025-10-15", "時期が明確", "2025年10月より心窩部痛があり当院外来で内服治療。")),
    "C022": dict(purpose=("治療目的でない", "確定診断のための検査入院で、治療は行っていない。")),
    "C023": dict(surgery=("対象外", "本人の希望による美容目的の手術で、第4条(1)により対象外。"),
                 concern="請求の傷病名(眼瞼下垂)と診断書(美容目的、傷病名なし)が食い違う。"),
    "C024": dict(same={"脳梗塞": "同じ病気"}),
    "C025": dict(earliest=("2023", "時期が明確", "2023年より他院で2型糖尿病の内服治療を受けていた。")),
    "C026": dict(purpose=("不明確", "入院目的が「精査および加療」で、検査が中心だが点滴治療も一部ある。")),
    "C027": dict(earliest=(None, "時期不明の記載あり", "以前より時々胸部の違和感を自覚していたとのこと(時期不詳)。")),
    "C028": dict(same={"胃潰瘍": "不明確"}),
    "C029": dict(surgery=("不明確", "診断目的で始めた審査腹腔鏡に腹腔内洗浄を追加しており、治療目的の手術か判断が分かれる。")),
    # 検証で足した難しい請求
    "C035": dict(purpose=("治療目的でない", "大腸ポリープの精査のための内視鏡検査入院で、治療は行っていない。")),
    "C038": dict(same={"慢性閉塞性肺疾患": "同じ病気"}),
    "C039": dict(same={"慢性閉塞性肺疾患": "同じ病気"}),
    "C044": dict(same={"胆石症": "不明確"}),
}


def _f(v):
    return {"value": None if v is None else str(v), "source_text": None if v is None else str(v)}


class MockAI:
    mode = "mock"

    def __init__(self):
        self.golden = json.loads(GOLDEN.read_text(encoding="utf-8")) if GOLDEN.exists() else {}

    def _case(self, files):
        cid = files[0].parent.name if files else None
        if cid in self.golden:
            return cid
        # アップロード先のフォルダ名が請求IDと違う場合は、seed 元のIDを見る
        for p in files:
            marker = p.parent / ".source_case"
            if marker.exists():
                return marker.read_text().strip()
        return None

    def read_documents(self, files: list[Path]):
        cid = self._case(files)
        meta = dict(model="mock", seconds=0, input_tokens=0, output_tokens=0, stop_reason="end_turn")
        if not cid:
            return {"documents": [dict(file=p.name, doc_type="その他", doc_title=None,
                                       legibility_notes=["モックでは新しい書類を読めません"],
                                       diagnosis=None, receipt=None) for p in files]}, meta
        docs = []
        for t in self.golden[cid]["documents"]:
            f = t["fields"]
            doc = dict(file=t["file"], doc_type=t["doc_type"], doc_title=None, legibility_notes=[],
                       diagnosis=None, receipt=None)
            if t["doc_type"] == "診断書":
                dg = {k: _f(f.get(k)) for k in f if k != "surgeries"}
                dg["surgeries"] = [dict(name=_f(s["name"]), date=_f(s.get("date")), setting=_f(s["setting"]))
                                   for s in f.get("surgeries", [])]
                doc["diagnosis"] = dg
            elif t["doc_type"] == "領収書":
                doc["receipt"] = {k: _f(f.get(k)) for k in
                                  ["patient_name", "hospital_name", "period_from", "period_to", "care_type",
                                   "amount", "issue_date"]}
            docs.append(doc)
        return {"documents": docs}, meta

    def judge(self, context: dict):
        cid = context.get("claim_id_for_mock")
        h = HINTS.get(cid, {})
        diag = context.get("diagnosis") or {}
        has_adm = bool(diag.get("admission_date") or context["claim"].get("admission_date"))
        purpose = h.get("purpose", ("治療目的", "病気の治療のための入院。"))
        out = dict(
            treatment_purpose=dict(judgment=purpose[0] if has_adm else "入院なし", reason=purpose[1], evidence=None),
            surgeries=[], earliest_illness_evidence=dict(date=None, certainty="記載なし", evidence=None),
            same_illness_as_previous=[], other_concerns=[], summary="(モック)合成データの正解から作った判断です。")
        for s in diag.get("surgeries") or []:
            cov = h.get("surgery", ("対象", "治療を目的とした手術。"))
            out["surgeries"].append(dict(name=s.get("name") or "", covered=cov[0], reason=cov[1], clause="第3条"))
        if "earliest" in h:
            e = h["earliest"]
            out["earliest_illness_evidence"] = dict(date=e[0], certainty=e[1], evidence=e[2])
        for prev in context.get("previous_stays_within_180_days") or []:
            j = h.get("same", {}).get(prev["illness"], "別の病気")
            out["same_illness_as_previous"].append(dict(previous_illness=prev["illness"], judgment=j, reason="(モック)"))
        if "concern" in h:
            out["other_concerns"].append(dict(concern=h["concern"], evidence=None, affects_payment=True))
        return out, dict(model="mock", seconds=0, input_tokens=0, output_tokens=0, stop_reason="end_turn")
