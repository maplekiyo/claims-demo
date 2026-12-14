"""架空約款(練習用。実在の商品の条件ではない)と、日数・金額のプログラム計算。

同じ入力なら必ず同じ結果になるよう、日数・金額・日付の比較はすべてここで行う。
AIはこの計算をしない。
"""
from __future__ import annotations

from datetime import date, timedelta

MAX_DAYS_PER_STAY = 60
READMISSION_WINDOW_DAYS = 180
SURGERY_MULTIPLIER = {"入院中": 20, "外来": 5}
PRE_EXISTING_GRACE_YEARS = 2
OMIT_DIAGNOSIS_MAX_DAYS = 10
HIGH_AMOUNT = 300_000  # 査定責任者の承認に回す金額

CLAUSES = {
    "第1条": "疾病入院給付金: 病気の治療を目的として入院したとき、入院日額×入院日数を支払う。1回の入院の支払は60日まで。",
    "第2条": "再入院: 退院の翌日から180日以内に同じ病気(医学上重要な関係がある病気を含む)で再入院したときは、1回の入院とみなし日数を通算する。",
    "第3条": "手術給付金: 病気の治療を目的として手術を受けたとき、入院中の手術は入院日額×20、外来の手術は入院日額×5を支払う。同じ日に複数の手術を受けたときは、最も高いもの1つだけを支払う。",
    "第4条": "支払わない場合: (1)美容整形など治療を目的としない手術、検査のみを目的とした入院や処置(生検、診断のための内視鏡など)。(2)責任開始日より前に発病した病気。ただし責任開始日から2年を経過した後に開始した入院・手術は支払う。",
    "第5条": "診断書の省略: 入院日数が10日以内、退院済み、手術なしで、入院日と退院日が記載された領収書を提出したときは、診断書を省略できる。",
    "第6条": "支払期限: 必要書類が揃った日の翌日から5営業日以内。事実の確認が必要なときは45日以内。",
}


def policy_text() -> str:
    return "\n".join(f"{k} {v}" for k, v in CLAUSES.items())


def d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def stay_days(adm: str | None, dis: str | None) -> int:
    a, b = d(adm), d(dis)
    if not a or not b or b < a:
        return 0
    return (b - a).days + 1


def can_omit_diagnosis(adm, dis, has_surgery: bool, receipt_has_dates: bool) -> tuple[bool, str]:
    days = stay_days(adm, dis)
    reasons = []
    if not adm:
        reasons.append("入院がない")
    elif not dis:
        reasons.append("退院していない")
    elif days > OMIT_DIAGNOSIS_MAX_DAYS:
        reasons.append(f"入院が{days}日で10日を超える")
    if has_surgery:
        reasons.append("手術がある")
    if not receipt_has_dates:
        reasons.append("入退院日の載った領収書がない")
    if reasons:
        return False, "診断書が必要(" + "、".join(reasons) + ")。第5条"
    return True, f"診断書を省略できる(入院{days}日、退院済み、手術なし、領収書に入退院日あり)。第5条"


def pre_existing(onset: str | None, coverage_start: str, admission_or_surgery: str | None) -> bool | None:
    """責任開始前の発病で、かつ2年経過前の入院・手術なら True。発病日が分からなければ None。"""
    if not onset:
        return None
    start = d(coverage_start)
    if d(onset) >= start:
        return False
    begin = d(admission_or_surgery)
    grace_end = start.replace(year=start.year + PRE_EXISTING_GRACE_YEARS)
    if begin and begin >= grace_end:
        return False
    return True


def readmission_candidates(history: list[dict], admission: str | None) -> list[dict]:
    """今回の入院日が、過去の退院の翌日から180日以内にあたる履歴。"""
    a = d(admission)
    if not a:
        return []
    out = []
    for h in history:
        dis = d(h["discharge"])
        if dis < a <= dis + timedelta(days=READMISSION_WINDOW_DAYS):
            out.append(h)
    return out


def calculate(daily: int, adm: str | None, dis: str | None, surgeries: list[dict],
              used_days_same_illness: int = 0) -> dict:
    """支払額と計算式。surgeries は対象と判断された手術だけを渡す。"""
    lines = []
    total = 0
    days = stay_days(adm, dis)
    payable_days = 0
    if days:
        remaining = max(MAX_DAYS_PER_STAY - used_days_same_illness, 0)
        payable_days = min(days, remaining)
        amt = daily * payable_days
        note = f"入院{days}日"
        if used_days_same_illness:
            note += f"、前回{used_days_same_illness}日と通算(第2条)"
        if payable_days < days:
            note += f"、1入院{MAX_DAYS_PER_STAY}日まで(第1条)"
        lines.append(dict(item="入院給付金", formula=f"{daily:,}円 × {payable_days}日", amount=amt, note=note))
        total += amt
    by_date: dict[str, dict] = {}
    for s in surgeries:
        m = SURGERY_MULTIPLIER.get(s.get("setting"), 0)
        key = s.get("date") or "日付不明"
        if key not in by_date or m > by_date[key]["mult"]:
            by_date[key] = dict(mult=m, name=s.get("name"), count=by_date.get(key, {}).get("count", 0) + 1)
        else:
            by_date[key]["count"] += 1
    for day, v in sorted(by_date.items()):
        amt = daily * v["mult"]
        note = f"{day} {v['name']}"
        if v["count"] > 1:
            note += f"(同日{v['count']}件のうち最も高い1件、第3条)"
        lines.append(dict(item="手術給付金", formula=f"{daily:,}円 × {v['mult']}倍", amount=amt, note=note))
        total += amt
    return dict(total=total, lines=lines, stay_days=days, payable_days=payable_days)
