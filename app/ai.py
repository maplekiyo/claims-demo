"""Claude API を呼ぶ部分。AIの仕事はここにある2つだけ。

1. read_documents: 添付の診断書・領収書の画像(PDF)を読み取り、項目と「書類に印字されていた文字」を返す。
   請求者がWebに入力した値は渡さない(書類だけを見て読むため)。
2. judge: 約款の文章に照らして、日付計算では決められない点(治療目的か、手術が対象か、
   所見に責任開始前の発病をうかがわせる記載があるか、前回と同じ病気か)を判断し、理由と根拠を返す。

日数・金額・日付の比較、最終的な推奨(支払/要確認)はプログラム(pipeline.py)が決める。
AIは「支払」を決めることはできず、AIの判断は「要確認」に倒す方向にだけ効く。
"""
from __future__ import annotations

import base64
import hashlib
import threading
import json
import os
import time
from pathlib import Path

import anthropic

from . import policy

MODEL = os.environ.get("CLAIMS_AI_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("CLAIMS_AI_EFFORT", "medium")
# サーバー側のフォールバック(fallbacks="default")に対応するモデル
FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}

NS = {"anyOf": [{"type": "string"}, {"type": "null"}]}
# 読み取り用のスキーマは小さく保つ。構造化出力には、null を許す項目(anyOf / 型の配列)は16個まで、
# 文法全体の大きさにも上限がある。そのため
# - 「記載なし」は null ではなく空文字で表す
# - 項目ごとのオブジェクトをやめ、{field, value, source_text} の配列にまとめる
# 受け取った後で _normalize_read が、従来の {項目: {value, source_text}} の形と None に戻す。
S = {"type": "string"}

DIAG_FIELDS = ["patient_name", "birth_date", "illness_name", "onset_date", "first_visit_date", "admission_date",
               "discharge_date", "admission_purpose", "clinical_notes", "hospital_name", "doctor_name", "issue_date"]
RECEIPT_FIELDS = ["patient_name", "hospital_name", "period_from", "period_to", "care_type", "amount", "issue_date"]
ALL_FIELDS = list(dict.fromkeys(DIAG_FIELDS + RECEIPT_FIELDS))

FIELD_ITEM = {
    "type": "object",
    "properties": {"field": {"type": "string", "enum": ALL_FIELDS}, "value": S, "source_text": S},
    "required": ["field", "value", "source_text"],
    "additionalProperties": False,
}

SURGERY = {
    "type": "object",
    "properties": {
        "name": S, "name_source": S,
        "date": S, "date_source": S,
        "setting": {"type": "string", "enum": ["入院中", "外来", "不明", ""]}, "setting_source": S,
    },
    "required": ["name", "name_source", "date", "date_source", "setting", "setting_source"],
    "additionalProperties": False,
}

READ_SCHEMA = {
    "type": "object",
    "properties": {
        "documents": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "file": S,
                    "doc_type": {"type": "string", "enum": ["診断書", "領収書", "その他"]},
                    "doc_title": S,
                    "legibility_notes": {"type": "array", "items": S},
                    "fields": {"type": "array", "items": FIELD_ITEM},
                    "surgeries": {"type": "array", "items": SURGERY},
                },
                "required": ["file", "doc_type", "doc_title", "legibility_notes", "fields", "surgeries"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["documents"],
    "additionalProperties": False,
}

READ_PROMPT = """あなたは生命保険の給付金請求の受付で、添付書類を読み取る担当です。
添付された各ファイルについて、書類の種類を判定し、書かれている項目を読み取ってください。

ルール:
- 書類に書かれていることだけを読む。推測で補わない。空欄・記載なしの項目は value と source_text を空文字("")にする。
- source_text には、その値の根拠として書類に印字されている文字をそのまま書き写す(和暦なら和暦のまま)。
- 日付の value は YYYY-MM-DD に直す(令和1年=2019年)。金額の value は数字だけ(カンマや「円」を除く)。
- 氏名は姓と名の間に半角スペースを1つ入れ、「様」などの敬称は除く。
- doc_type は「診断書」(入院・手術証明書を含む)、「領収書」(診療費の領収書・明細)、「その他」のいずれか。
- fields には、読み取った項目を {field, value, source_text} で1項目1つずつ入れる。同じ field を2回入れない。
  診断書の項目: patient_name, birth_date, illness_name, onset_date, first_visit_date, admission_date,
    discharge_date, admission_purpose, clinical_notes, hospital_name, doctor_name, issue_date
  領収書の項目: patient_name, hospital_name, period_from, period_to, care_type, amount, issue_date
  その他の書類では fields は空の配列。
- 入院がない(外来のみ)診断書では admission_date、discharge_date、admission_purpose を空文字にする。
- surgeries は診断書の手術欄。手術ごとに name・date・setting と、それぞれの根拠の文字(*_source)を入れる。
  setting は、入院中の手術なら「入院中」、外来の手術なら「外来」、どちらとも読めない記載なら「不明」。
  外来と入院の両方が書かれている記載(外来で始めた手術の後、その日のうちに入院した、など)は、どちらか一方に決めずに「不明」にする。
  手術がない、または診断書でなければ surgeries は空の配列。
- clinical_notes は経過・所見欄の文章を省略せずに写す。
- 文字がかすれて読めない、欄が切れているなど、読み取りに不安がある点は legibility_notes に書く。
- file には、各画像の直前に示したファイル名をそのまま入れる。"""

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "treatment_purpose": {
            "type": "object",
            "properties": {"judgment": {"type": "string", "enum": ["治療目的", "治療目的でない", "不明確", "入院なし"]},
                           "reason": {"type": "string"}, "evidence": NS},
            "required": ["judgment", "reason", "evidence"], "additionalProperties": False,
        },
        "surgeries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"name": {"type": "string"},
                               "covered": {"type": "string", "enum": ["対象", "対象外", "不明確"]},
                               "reason": {"type": "string"}, "clause": {"type": "string"}},
                "required": ["name", "covered", "reason", "clause"], "additionalProperties": False,
            },
        },
        "earliest_illness_evidence": {
            "type": "object",
            "properties": {
                "date": NS,
                "certainty": {"type": "string", "enum": ["時期が明確", "時期不明の記載あり", "記載なし"]},
                "evidence": NS,
            },
            "required": ["date", "certainty", "evidence"], "additionalProperties": False,
        },
        "same_illness_as_previous": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"previous_illness": {"type": "string"},
                               "judgment": {"type": "string", "enum": ["同じ病気", "別の病気", "不明確"]},
                               "reason": {"type": "string"}},
                "required": ["previous_illness", "judgment", "reason"], "additionalProperties": False,
            },
        },
        "other_concerns": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"concern": {"type": "string"}, "evidence": NS,
                               "affects_payment": {"type": "boolean"}},
                "required": ["concern", "evidence", "affects_payment"], "additionalProperties": False,
            },
        },
        "summary": {"type": "string"},
    },
    "required": ["treatment_purpose", "surgeries", "earliest_illness_evidence", "same_illness_as_previous",
                 "other_concerns", "summary"],
    "additionalProperties": False,
}

JUDGE_PROMPT = """あなたは生命保険の給付金査定を手伝う担当です。下の架空約款に照らして、
日付や金額の計算では決められない点だけを判断してください。日数や金額の計算はしないでください(別のプログラムが行います)。
支払うかどうかの最終判断もしません。判断に迷う点は「不明確」として、理由を書いてください。
事実が不明確なまま、請求者に不利な方向へ決めつけないでください。

判断すること:
1. treatment_purpose: 入院が病気の治療を目的としているか(第1条、第4条)。入院がなければ「入院なし」。
   入院目的に検査と治療の両方が書かれていて、経過・所見を読んでも検査が中心で、治療の内容や程度がはっきりしない
   ときは「不明確」にする。どちらかに決めつけず、査定担当が医療機関に確かめられるよう reason に書く。
2. surgeries: 診断書の各手術が手術給付金の対象か(第3条、第4条)。clause には当てはめた条項を書く。
3. earliest_illness_evidence: 傷病名の病気について、症状・受診・治療が最初にあったと分かる時期。
   発病日欄だけでなく、経過・所見の文章も読む。date は YYYY-MM-DD、YYYY-MM、YYYY のいずれかの形で、分かる精度で書く。
   時期の書かれていない「以前から」などの記載しかなければ certainty を「時期不明の記載あり」、date は null。
   責任開始日との比較はしなくてよい(プログラムが行う)。
4. same_illness_as_previous: 「前回の入院」に挙げたものそれぞれについて、今回と同じ病気
   (医学上重要な関係がある病気を含む、第2条)か。前回の入院がなければ空の配列。
5. other_concerns: 上の4つにも、下の「プログラムが判定すること」にも当てはまらない、新しい事実の食い違いや
   疑問だけを書く(請求の傷病名と診断書の傷病名が違う、など)。支払の可否や金額に影響しうるなら affects_payment を true にする。
   なければ空の配列。判断の前提や念のための補足は other_concerns ではなく summary に書く。
   1〜4で判断したことを、ここで言い直さない。

プログラムが判定すること(other_concerns に書かない):
- 書類の不備: 診断書や領収書がない、診断書を省略できる条件(第5条)を満たすか、必要な欄の空欄、
  請求・診断書・領収書のあいだの氏名や日付の食い違い
- 入院日数、1回の入院60日の上限(第1条)、同じ病気の再入院の日数の通算と上限(第2条)
- 責任開始日と発病時期の比較、責任開始から2年経過後の例外(第4条(2))
- 手術が入院中か外来かによる倍率(第3条)と、金額の計算
6. summary: 査定担当向けに、判断の要点を2〜3文で。

架空約款:
{policy}"""


_CLIENT = None
_CLIENT_LOCK = threading.Lock()


def _client():
    """クライアントは1つを使い回す。一時トークン方式では、GitHub のトークン1つで交換できるのは1回だけなので、
    呼び出しごとに作ると2回目以降の交換が 401 になる。"""
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is None:
            _CLIENT = anthropic.Anthropic()
        return _CLIENT


def _call(content, schema, max_tokens=16000):
    """構造化出力で1回呼ぶ。対応モデルでは、拒否されたときサーバー側のフォールバックに任せる。"""
    t0 = time.time()
    extra = {}
    if MODEL in FALLBACK_MODELS:
        # 拒否されたときにサーバー側で別モデルに切り替える(対応するモデルだけ。Haiku は非対応)
        extra = dict(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    resp = _client().beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": content}],
        **extra,
    )
    meta = dict(model=resp.model, stop_reason=resp.stop_reason, seconds=round(time.time() - t0, 1),
                input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens)
    if resp.stop_reason == "refusal":
        raise AIError("Claude がこの依頼を断りました", meta)
    if resp.stop_reason == "max_tokens":
        raise AIError("出力が上限で切れました", meta)
    text = next((b.text for b in resp.content if b.type == "text"), None)
    if text is None:
        raise AIError("応答にテキストがありません", meta)
    return json.loads(text), meta


class AIError(Exception):
    def __init__(self, msg, meta=None):
        super().__init__(msg)
        self.meta = meta or {}


def _media_block(path: Path):
    data = base64.standard_b64encode(path.read_bytes()).decode()
    ext = path.suffix.lower()
    if ext == ".pdf":
        return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}}
    mt = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
          ".gif": "image/gif"}.get(ext, "image/jpeg")
    return {"type": "image", "source": {"type": "base64", "media_type": mt, "data": data}}


def _blank(x):
    return None if not isinstance(x, str) or not x.strip() else x


def _vs(value, source):
    return {"value": _blank(value), "source_text": _blank(source)}


def _normalize_read(data: dict) -> dict:
    """読み取り結果を、パイプラインが受け取る従来の形に戻す:
    diagnosis / receipt は {項目: {value, source_text}}(該当しない書類なら None)、記載なしは None。"""
    docs = []
    for d in data.get("documents", []):
        got = {}
        for f in d.get("fields", []):
            if f.get("field") in ALL_FIELDS and f["field"] not in got:
                got[f["field"]] = _vs(f.get("value"), f.get("source_text"))
        empty = {"value": None, "source_text": None}
        diagnosis = receipt = None
        if d.get("doc_type") == "診断書":
            diagnosis = {k: got.get(k, dict(empty)) for k in DIAG_FIELDS}
            diagnosis["surgeries"] = [
                dict(name=_vs(s.get("name"), s.get("name_source")),
                     date=_vs(s.get("date"), s.get("date_source")),
                     setting=_vs(s.get("setting"), s.get("setting_source")))
                for s in d.get("surgeries", [])]
        elif d.get("doc_type") == "領収書":
            receipt = {k: got.get(k, dict(empty)) for k in RECEIPT_FIELDS}
        docs.append(dict(file=d.get("file"), doc_type=d.get("doc_type"), doc_title=_blank(d.get("doc_title")),
                         legibility_notes=[n for n in d.get("legibility_notes", []) if _blank(n)],
                         diagnosis=diagnosis, receipt=receipt))
    return {**data, "documents": docs}


def _version(*parts) -> str:
    """プロンプト・スキーマ・モデル・effort から作る短い版番号。どれかが変わればキャッシュを使わない。"""
    h = hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"))
    return h.hexdigest()[:10]


class ClaudeAI:
    mode = "claude"

    @property
    def read_version(self):
        return _version(READ_PROMPT, READ_SCHEMA, MODEL, EFFORT)

    @property
    def judge_version(self):
        return _version(JUDGE_PROMPT, JUDGE_SCHEMA, policy.policy_text(), MODEL, EFFORT)

    def read_documents(self, files: list[Path]):
        content = []
        for p in files:
            content.append({"type": "text", "text": f"ファイル名: {p.name}"})
            content.append(_media_block(p))
        content.append({"type": "text", "text": READ_PROMPT})
        data, meta = _call(content, READ_SCHEMA)
        return _normalize_read(data), meta

    def judge(self, context: dict):
        content = [{"type": "text", "text": JUDGE_PROMPT.format(policy=policy.policy_text())},
                   {"type": "text", "text": "判断材料(JSON):\n" + json.dumps(context, ensure_ascii=False, indent=2)}]
        return _call(content, JUDGE_SCHEMA, max_tokens=8000)
