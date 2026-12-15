"""合成請求50件のシナリオ定義(すべて架空の人物・病院・契約)。

C001〜C030 は試作段階の30件、C031〜C050 は検証段階で足した難しい請求20件。

各シナリオは次を持つ:
- policy: 契約(証券番号、被保険者、入院日額、責任開始日、過去の支払履歴)
- claim: 請求者がWebで入力した内容
- diagnosis / receipt / other: 書類に印字する内容(None なら添付なし)
- golden: 正解(不備、推奨、支払額、要確認の理由、最終的な結論)
- image: 画像を読みにくくする加工(検証で足した請求だけ。generate.py の degrade を参照)

正解の支払額は架空約款に従って人が手で決めた値で、プログラムの計算結果とは独立に置いている。
"""

H = {
    "midori": "みどり野中央病院",
    "aoba": "青葉台記念病院",
    "shinonome": "東雲台総合病院",
    "sakura": "さくら坂クリニック",
    "hibari": "ひばりが丘医療センター",
}

S = []


def add(**kw):
    S.append(kw)


def dx(name, hosp, doctor, illness, adm, dis, purpose="治療", surgeries=None, onset=None,
       first=None, notes="", issue=None, birth="1975-04-12", wareki=False, blank=()):
    d = dict(patient_name=name, birth_date=birth, illness_name=illness, onset_date=onset,
             first_visit_date=first or adm, admission_date=adm, discharge_date=dis,
             admission_purpose=purpose, surgeries=surgeries or [], clinical_notes=notes,
             hospital_name=H[hosp], doctor_name=doctor, issue_date=issue or "2026-11-20",
             wareki=wareki)
    for k in blank:
        d[k] = None
    return d


def rc(name, hosp, frm, to, amount, care="入院", issue="2026-11-18"):
    return dict(patient_name=name, hospital_name=H[hosp], period_from=frm, period_to=to,
                care_type=care, amount=amount, issue_date=issue)


def claim(no, name, adm, dis, illness, surgeries=None, docs=("diagnosis", "receipt")):
    return dict(policy_no=no, claimant_name=name, admission_date=adm, discharge_date=dis,
                illness_name=illness, surgeries=surgeries or [], docs=list(docs))


def pol(no, name, daily, start, history=None, birth="1975-04-12"):
    return dict(policy_no=no, insured_name=name, birth_date=birth, daily_amount=daily,
                coverage_start=start, history=history or [])


def gold(cat, rec, amount=None, breakdown="", defs=(), reasons=(), final=None, note="", hard=None):
    g = dict(category=cat, recommendation=rec, amount=amount, breakdown=breakdown,
             deficiencies=[dict(code=c, field=f) for c, f in defs],
             review_reasons=list(reasons), expected_final=final, note=note)
    if hard:  # 検証段階で足した難しい請求の種類
        g.update(set="検証", hard_type=hard)
    return g


# ---------------------------------------------------------------- 正常 12件
n = "佐藤 美咲"
add(id="C001", title="肺炎で8日入院", policy=pol("P-100101", n, 5000, "2019-04-01"),
    claim=claim("P-100101", n, "2026-09-02", "2026-09-09", "肺炎"),
    diagnosis=dx(n, "midori", "森田 健一", "細菌性肺炎", "2026-09-02", "2026-09-09",
                 onset="2026-08-30", notes="発熱と咳嗽で受診。胸部X線で右下葉に浸潤影。抗菌薬点滴で改善し退院。"),
    receipt=rc(n, "midori", "2026-09-02", "2026-09-09", 68420),
    golden=gold("正常", "支払", 40000, "入院 5,000円×8日", final="支払"))

n = "高橋 大輔"
add(id="C002", title="虫垂炎で6日入院し手術", policy=pol("P-100102", n, 10000, "2018-07-01", birth="1988-02-03"),
    claim=claim("P-100102", n, "2026-08-11", "2026-08-16", "急性虫垂炎",
                [dict(name="腹腔鏡下虫垂切除術", date="2026-08-11")]),
    diagnosis=dx(n, "aoba", "小川 直樹", "急性虫垂炎", "2026-08-11", "2026-08-16", birth="1988-02-03",
                 onset="2026-08-10", surgeries=[dict(name="腹腔鏡下虫垂切除術", date="2026-08-11", setting="入院中")],
                 notes="右下腹部痛で救急受診。CTで虫垂腫大。同日緊急手術。術後経過良好。"),
    receipt=rc(n, "aoba", "2026-08-11", "2026-08-16", 121530),
    golden=gold("正常", "支払", 260000, "入院 10,000円×6日 + 手術 10,000円×20倍", final="支払"))

n = "伊藤 恵子"
add(id="C003", title="胆石症で12日入院し手術", policy=pol("P-100103", n, 5000, "2015-10-01", birth="1962-09-21"),
    claim=claim("P-100103", n, "2026-07-06", "2026-07-17", "胆石症",
                [dict(name="腹腔鏡下胆嚢摘出術", date="2026-07-08")]),
    diagnosis=dx(n, "shinonome", "藤井 誠", "胆嚢結石症", "2026-07-06", "2026-07-17", birth="1962-09-21",
                 onset="2026-06-20", surgeries=[dict(name="腹腔鏡下胆嚢摘出術", date="2026-07-08", setting="入院中")],
                 notes="心窩部痛を繰り返し受診。超音波で胆嚢結石。待機的に手術施行。", wareki=True),
    receipt=rc(n, "shinonome", "2026-07-06", "2026-07-17", 98760),
    golden=gold("正常", "支払", 160000, "入院 5,000円×12日 + 手術 5,000円×20倍", final="支払"))

n = "渡辺 翔太"
add(id="C004", title="外来で大腸ポリープ切除", policy=pol("P-100104", n, 5000, "2020-01-01", birth="1979-06-30"),
    claim=claim("P-100104", n, None, None, "大腸ポリープ",
                [dict(name="内視鏡的大腸ポリープ切除術", date="2026-10-14")]),
    diagnosis=dx(n, "sakura", "石井 亮", "大腸ポリープ", None, None, birth="1979-06-30", onset="2026-09-25",
                 first="2026-09-25", surgeries=[dict(name="内視鏡的大腸ポリープ切除術", date="2026-10-14", setting="外来")],
                 notes="便潜血陽性で精査。大腸内視鏡でS状結腸に8mmのポリープを認め、外来で切除。"),
    receipt=rc(n, "sakura", "2026-10-14", "2026-10-14", 24310, care="外来"),
    golden=gold("正常", "支払", 25000, "外来手術 5,000円×5倍", final="支払"))

n = "山本 浩二"
add(id="C005", title="脳梗塞で75日入院(60日上限)", policy=pol("P-100105", n, 10000, "2012-05-01", birth="1955-11-08"),
    claim=claim("P-100105", n, "2026-06-01", "2026-08-14", "脳梗塞"),
    diagnosis=dx(n, "hibari", "中島 隆", "脳梗塞", "2026-06-01", "2026-08-14", birth="1955-11-08",
                 onset="2026-06-01", notes="左半身の脱力で救急搬送。MRIで右中大脳動脈領域の梗塞。急性期治療後、リハビリを継続し退院。"),
    receipt=rc(n, "hibari", "2026-06-01", "2026-08-14", 412880),
    golden=gold("正常", "支払", 600000, "入院 10,000円×60日(75日入院、1入院60日まで)", final="支払",
                note="高額のため査定責任者の承認対象"))

n = "中村 由美"
add(id="C006", title="胃腸炎で4日入院(診断書なし)", policy=pol("P-100106", n, 5000, "2021-03-01", birth="1990-12-15"),
    claim=claim("P-100106", n, "2026-10-20", "2026-10-23", "急性胃腸炎", docs=("receipt",)),
    diagnosis=None,
    receipt=rc(n, "midori", "2026-10-20", "2026-10-23", 38900),
    golden=gold("正常", "支払", 20000, "入院 5,000円×4日(診断書省略の条件を満たす)", final="支払"))

n = "小林 健太"
add(id="C007", title="糖尿病の血糖コントロールで14日入院", policy=pol("P-100107", n, 10000, "2017-09-01", birth="1970-03-03"),
    claim=claim("P-100107", n, "2026-09-14", "2026-09-27", "2型糖尿病"),
    diagnosis=dx(n, "shinonome", "藤井 誠", "2型糖尿病", "2026-09-14", "2026-09-27", birth="1970-03-03",
                 onset="2024-05-10", purpose="血糖コントロールのための治療",
                 notes="HbA1c 10.2%と悪化し、インスリン導入と血糖コントロールのため入院。"),
    receipt=rc(n, "shinonome", "2026-09-14", "2026-09-27", 156200),
    golden=gold("正常", "支払", 140000, "入院 10,000円×14日", final="支払"))

n = "加藤 久美子"
add(id="C008", title="白内障で2日入院し手術", policy=pol("P-100108", n, 5000, "2010-11-01", birth="1950-01-25"),
    claim=claim("P-100108", n, "2026-10-05", "2026-10-06", "白内障",
                [dict(name="水晶体再建術", date="2026-10-05")]),
    diagnosis=dx(n, "aoba", "清水 由香", "右白内障", "2026-10-05", "2026-10-06", birth="1950-01-25",
                 onset="2025-12-01", surgeries=[dict(name="水晶体再建術(右)", date="2026-10-05", setting="入院中")],
                 notes="視力低下が進行。右眼の水晶体再建術を施行し翌日退院。"),
    receipt=rc(n, "aoba", "2026-10-05", "2026-10-06", 52400),
    golden=gold("正常", "支払", 110000, "入院 5,000円×2日 + 手術 5,000円×20倍", final="支払"))

n = "吉田 隆"
add(id="C009", title="180日以内の再入院だが別の病気", policy=pol(
        "P-100109", n, 10000, "2016-02-01", birth="1968-08-08",
        history=[dict(illness="肺炎", admission="2026-05-10", discharge="2026-05-19", days_paid=10)]),
    claim=claim("P-100109", n, "2026-09-01", "2026-09-09", "腎盂腎炎"),
    diagnosis=dx(n, "midori", "森田 健一", "急性腎盂腎炎", "2026-09-01", "2026-09-09", birth="1968-08-08",
                 onset="2026-08-29", notes="高熱と腰背部痛で受診。尿検査で膿尿。抗菌薬点滴で軽快。"),
    receipt=rc(n, "midori", "2026-09-01", "2026-09-09", 87350),
    golden=gold("正常", "支払", 90000, "入院 10,000円×9日(前回の肺炎とは別の病気)", final="支払"))

n = "山田 直子"
add(id="C010", title="同じ病気で再入院(日数を通算)", policy=pol(
        "P-100110", n, 5000, "2014-06-01", birth="1949-04-04",
        history=[dict(illness="慢性心不全", admission="2026-04-01", discharge="2026-05-20", days_paid=50)]),
    claim=claim("P-100110", n, "2026-08-03", "2026-08-22", "心不全"),
    diagnosis=dx(n, "hibari", "中島 隆", "慢性心不全の急性増悪", "2026-08-03", "2026-08-22", birth="1949-04-04",
                 onset="2025-11-01", notes="5月退院後、外来通院中に呼吸困難が増悪し再入院。利尿薬で改善。"),
    receipt=rc(n, "hibari", "2026-08-03", "2026-08-22", 198400),
    golden=gold("正常", "支払", 50000, "入院 5,000円×10日(前回50日と通算し上限60日まで)", final="支払"))

n = "佐々木 修"
add(id="C011", title="同じ日に2つの手術", policy=pol("P-100111", n, 10000, "2013-08-01", birth="1960-10-10"),
    claim=claim("P-100111", n, "2026-07-13", "2026-07-27", "胃がん",
                [dict(name="腹腔鏡下胃切除術", date="2026-07-15"), dict(name="腹腔鏡下胆嚢摘出術", date="2026-07-15")]),
    diagnosis=dx(n, "shinonome", "藤井 誠", "胃がん、胆嚢結石症", "2026-07-13", "2026-07-27", birth="1960-10-10",
                 onset="2026-05-20",
                 surgeries=[dict(name="腹腔鏡下胃切除術", date="2026-07-15", setting="入院中"),
                            dict(name="腹腔鏡下胆嚢摘出術", date="2026-07-15", setting="入院中")],
                 notes="検診で胃がんを指摘。胆嚢結石を合併しており、同一術野で胆嚢摘出も施行。"),
    receipt=rc(n, "shinonome", "2026-07-13", "2026-07-27", 356900),
    golden=gold("正常", "支払", 350000, "入院 10,000円×15日 + 手術 10,000円×20倍(同日2件は1件分)", final="支払",
                note="高額のため査定責任者の承認対象"))

n = "松本 彩"
add(id="C012", title="責任開始前の発病だが2年経過後の入院", policy=pol("P-100112", n, 5000, "2022-04-01", birth="1972-07-17"),
    claim=claim("P-100112", n, "2026-10-26", "2026-11-01", "狭心症",
                [dict(name="経皮的冠動脈形成術", date="2026-10-27")]),
    diagnosis=dx(n, "aoba", "小川 直樹", "労作性狭心症", "2026-10-26", "2026-11-01", birth="1972-07-17",
                 onset="2021-09-01", first="2021-09-15",
                 surgeries=[dict(name="経皮的冠動脈形成術", date="2026-10-27", setting="入院中")],
                 notes="2021年より労作時胸痛があり内服治療。症状増悪のため入院しカテーテル治療を施行。"),
    receipt=rc(n, "aoba", "2026-10-26", "2026-11-01", 245800),
    golden=gold("正常", "支払", 135000, "入院 5,000円×7日 + 手術 5,000円×20倍(責任開始から2年経過後の入院)",
                final="支払"))

# ---------------------------------------------------------------- 不備 8件
n = "井上 拓也"
add(id="C013", title="15日入院なのに診断書がない", policy=pol("P-100113", n, 5000, "2019-01-01", birth="1983-05-05"),
    claim=claim("P-100113", n, "2026-09-07", "2026-09-21", "腰椎椎間板ヘルニア", docs=("receipt",)),
    diagnosis=None, receipt=rc(n, "midori", "2026-09-07", "2026-09-21", 132000),
    golden=gold("不備", "要確認", defs=[("missing_doc", "診断書")], reasons=["不備"], final="差し戻し"))

n = "木村 沙織"
add(id="C014", title="診断書の患者名が別人", policy=pol("P-100114", n, 10000, "2018-03-01", birth="1985-03-21"),
    claim=claim("P-100114", n, "2026-10-01", "2026-10-07", "肺炎"),
    diagnosis=dx("木村 沙也加", "hibari", "中島 隆", "肺炎", "2026-10-01", "2026-10-07", birth="1985-03-21",
                 onset="2026-09-28", notes="発熱、咳嗽で受診。抗菌薬で改善し退院。"),
    receipt=rc(n, "hibari", "2026-10-01", "2026-10-07", 72300),
    golden=gold("不備", "要確認", defs=[("name_mismatch", "診断書.患者氏名")], reasons=["不備"], final="差し戻し"))

n = "林 和也"
add(id="C015", title="請求の入院日と診断書の入院日が違う", policy=pol("P-100115", n, 5000, "2017-12-01", birth="1977-01-09"),
    claim=claim("P-100115", n, "2026-08-18", "2026-08-25", "急性膵炎"),
    diagnosis=dx(n, "shinonome", "藤井 誠", "急性膵炎", "2026-08-20", "2026-08-25", birth="1977-01-09",
                 onset="2026-08-19", notes="飲酒後の上腹部痛で受診し入院。絶食と輸液で改善。"),
    receipt=rc(n, "shinonome", "2026-08-20", "2026-08-25", 91200),
    golden=gold("不備", "要確認", defs=[("date_mismatch", "入院日")], reasons=["不備"], final="差し戻し",
                note="正しい入院日は診断書の8月20日(6日入院、30,000円)"))

n = "清水 智子"
add(id="C016", title="診断書に医師名と発行日がない", policy=pol("P-100116", n, 5000, "2016-05-01", birth="1981-11-11"),
    claim=claim("P-100116", n, "2026-09-24", "2026-10-03", "子宮筋腫",
                [dict(name="腹腔鏡下子宮筋腫核出術", date="2026-09-25")]),
    diagnosis=dx(n, "aoba", "", "子宮筋腫", "2026-09-24", "2026-10-03", birth="1981-11-11", onset="2026-03-01",
                 surgeries=[dict(name="腹腔鏡下子宮筋腫核出術", date="2026-09-25", setting="入院中")],
                 notes="過多月経と貧血。待機的に手術施行。", blank=("doctor_name", "issue_date")),
    receipt=rc(n, "aoba", "2026-09-24", "2026-10-03", 188400),
    golden=gold("不備", "要確認", defs=[("missing_field", "診断書.医師名"), ("missing_field", "診断書.発行日")],
                reasons=["不備"], final="差し戻し"))

n = "山口 雄一"
add(id="C017", title="手術ありの請求だが手術日の記載がない", policy=pol("P-100117", n, 10000, "2019-09-01", birth="1974-02-14"),
    claim=claim("P-100117", n, "2026-10-12", "2026-10-19", "鼠径ヘルニア",
                [dict(name="腹腔鏡下鼠径ヘルニア手術", date="2026-10-13")]),
    diagnosis=dx(n, "midori", "森田 健一", "右鼠径ヘルニア", "2026-10-12", "2026-10-19", birth="1974-02-14",
                 onset="2026-07-01", surgeries=[dict(name="腹腔鏡下鼠径ヘルニア手術", date=None, setting="入院中")],
                 notes="右鼠径部の膨隆。待機的に手術施行。"),
    receipt=rc(n, "midori", "2026-10-12", "2026-10-19", 142700),
    golden=gold("不備", "要確認", defs=[("missing_field", "診断書.手術日")], reasons=["不備"], final="差し戻し"))

n = "森 さやか"
add(id="C018", title="手術ありなのに領収書だけ", policy=pol("P-100118", n, 5000, "2020-07-01", birth="1993-08-19"),
    claim=claim("P-100118", n, "2026-11-04", "2026-11-06", "扁桃炎",
                [dict(name="口蓋扁桃手術", date="2026-11-04")], docs=("receipt",)),
    diagnosis=None, receipt=rc(n, "sakura", "2026-11-04", "2026-11-06", 61800),
    golden=gold("不備", "要確認", defs=[("missing_doc", "診断書")], reasons=["不備"], final="差し戻し"))

n = "池田 誠"
add(id="C019", title="領収書の代わりに処方せんが添付", policy=pol("P-100119", n, 5000, "2018-10-01", birth="1966-06-06"),
    claim=claim("P-100119", n, "2026-10-08", "2026-10-12", "気管支炎", docs=("other",)),
    diagnosis=None, receipt=None,
    other=dict(kind="処方せん", patient_name=n, hospital_name=H["sakura"], issue_date="2026-10-12",
               lines=["クラリスロマイシン錠200mg 1回1錠 1日2回 7日分", "カルボシステイン錠500mg 1回1錠 1日3回 7日分"]),
    golden=gold("不備", "要確認", defs=[("missing_doc", "領収書")], reasons=["不備"], final="差し戻し",
                note="5日入院で診断書は省略できるが、入退院日の載った領収書が必要"))

n = "橋本 ゆかり"
add(id="C020", title="診断書の退院日が空欄", policy=pol("P-100120", n, 10000, "2015-01-01", birth="1958-12-01"),
    claim=claim("P-100120", n, "2026-10-15", "2026-10-30", "大腿骨頭壊死"),
    diagnosis=dx(n, "hibari", "中島 隆", "特発性大腿骨頭壊死症", "2026-10-15", None, birth="1958-12-01",
                 onset="2026-04-01", notes="右股関節痛が増悪し入院。保存的治療を継続中。", issue="2026-10-28"),
    receipt=rc(n, "hibari", "2026-10-15", "2026-10-30", 165000),
    golden=gold("不備", "要確認", defs=[("missing_field", "診断書.退院日")], reasons=["不備"], final="差し戻し",
                note="診断書は入院中に発行されており、退院日が証明されていない"))

# ---------------------------------------------------------------- 謝絶相当 5件
n = "阿部 真一"
add(id="C021", title="責任開始前に発病(2年以内)", policy=pol("P-100121", n, 10000, "2026-03-01", birth="1971-04-28"),
    claim=claim("P-100121", n, "2026-10-05", "2026-10-16", "胃潰瘍"),
    diagnosis=dx(n, "midori", "森田 健一", "胃潰瘍", "2026-10-05", "2026-10-16", birth="1971-04-28",
                 onset="2025-10-15", first="2025-10-20", notes="2025年10月より心窩部痛があり当院外来で内服治療。吐血のため入院。"),
    receipt=rc(n, "midori", "2026-10-05", "2026-10-16", 148600),
    golden=gold("謝絶相当", "要確認", reasons=["責任開始前の発病"], final="謝絶"))

n = "石川 恵"
add(id="C022", title="検査のための入院", policy=pol("P-100122", n, 5000, "2017-04-01", birth="1980-09-09"),
    claim=claim("P-100122", n, "2026-09-28", "2026-09-30", "睡眠時無呼吸症候群の疑い"),
    diagnosis=dx(n, "aoba", "清水 由香", "睡眠時無呼吸症候群の疑い", "2026-09-28", "2026-09-30", birth="1980-09-09",
                 onset="2026-08-01", purpose="検査(終夜睡眠ポリグラフ検査)",
                 notes="いびきと日中の眠気。確定診断のための検査入院。治療は行っていない。"),
    receipt=rc(n, "aoba", "2026-09-28", "2026-09-30", 41200),
    golden=gold("謝絶相当", "要確認", reasons=["治療目的でない入院"], final="謝絶"))

n = "前田 理恵"
add(id="C023", title="美容目的の手術", policy=pol("P-100123", n, 5000, "2019-06-01", birth="1987-07-07"),
    claim=claim("P-100123", n, None, None, "眼瞼下垂",
                [dict(name="眼瞼形成術", date="2026-10-21")]),
    diagnosis=dx(n, "sakura", "石井 亮", "なし(美容目的)", None, None, birth="1987-07-07", onset=None,
                 first="2026-09-30", surgeries=[dict(name="重瞼術(二重まぶた形成)", date="2026-10-21", setting="外来")],
                 notes="本人の希望による美容目的の重瞼術。視野障害なし。自費診療。"),
    receipt=rc(n, "sakura", "2026-10-21", "2026-10-21", 220000, care="外来(自費)"),
    golden=gold("謝絶相当", "要確認", reasons=["対象外の手術"], final="謝絶",
                note="請求の傷病名は眼瞼下垂だが、診断書は美容目的の重瞼術"))

n = "藤田 正人"
add(id="C024", title="同じ病気の再入院で60日を使い切っている", policy=pol(
        "P-100124", n, 5000, "2011-03-01", birth="1952-02-29",
        history=[dict(illness="脳梗塞", admission="2026-03-02", discharge="2026-05-05", days_paid=60)]),
    claim=claim("P-100124", n, "2026-07-10", "2026-07-24", "脳梗塞"),
    diagnosis=dx(n, "hibari", "中島 隆", "脳梗塞(再発)", "2026-07-10", "2026-07-24", birth="1952-02-29",
                 onset="2026-07-10", notes="3月の脳梗塞で入院歴あり。5月退院後、構音障害が再出現し再入院。"),
    receipt=rc(n, "hibari", "2026-07-10", "2026-07-24", 132100),
    golden=gold("謝絶相当", "要確認", reasons=["支払日数の上限"], final="謝絶"))

n = "岡田 千夏"
add(id="C025", title="所見に契約前からの治療歴", policy=pol("P-100125", n, 10000, "2025-06-01", birth="1976-10-30"),
    claim=claim("P-100125", n, "2026-09-15", "2026-09-26", "糖尿病"),
    diagnosis=dx(n, "shinonome", "藤井 誠", "2型糖尿病", "2026-09-15", "2026-09-26", birth="1976-10-30",
                 onset=None, first="2026-09-15",
                 notes="2023年より他院で2型糖尿病の内服治療を受けていた。血糖悪化のため当院に紹介され入院。"),
    receipt=rc(n, "shinonome", "2026-09-15", "2026-09-26", 133900),
    golden=gold("謝絶相当", "要確認", reasons=["責任開始前の発病"], final="謝絶",
                note="発病日の欄は空欄。所見の文章からしか分からない"))

# ---------------------------------------------------------------- 判断困難 5件
n = "後藤 浩"
add(id="C026", title="入院目的が「精査および加療」", policy=pol("P-100126", n, 5000, "2018-02-01", birth="1964-03-15"),
    claim=claim("P-100126", n, "2026-10-19", "2026-10-24", "肝機能障害"),
    diagnosis=dx(n, "midori", "森田 健一", "肝機能障害", "2026-10-19", "2026-10-24", birth="1964-03-15",
                 onset="2026-09-01", purpose="精査および加療",
                 notes="健診で肝酵素上昇。原因精査のため入院し各種検査を実施。点滴治療も一部実施。"),
    receipt=rc(n, "midori", "2026-10-19", "2026-10-24", 64700),
    golden=gold("判断困難", "要確認", reasons=["入院目的が不明確"], final="要確認後に判断"))

n = "長谷川 優"
add(id="C027", title="以前から症状があった可能性", policy=pol("P-100127", n, 10000, "2025-11-01", birth="1969-05-25"),
    claim=claim("P-100127", n, "2026-11-02", "2026-11-09", "不安定狭心症"),
    diagnosis=dx(n, "aoba", "小川 直樹", "不安定狭心症", "2026-11-02", "2026-11-09", birth="1969-05-25",
                 onset="2026-10-30", notes="10月30日から安静時胸痛。なお、以前より時々胸部の違和感を自覚していたとのこと(時期不詳)。"),
    receipt=rc(n, "aoba", "2026-11-02", "2026-11-09", 118200),
    golden=gold("判断困難", "要確認", reasons=["責任開始前の発病の疑い"], final="要確認後に判断"))

n = "村上 晴美"
add(id="C028", title="再入院が同じ病気か分かりにくい", policy=pol(
        "P-100128", n, 5000, "2016-09-01", birth="1961-01-31",
        history=[dict(illness="胃潰瘍", admission="2026-06-01", discharge="2026-06-14", days_paid=14)]),
    claim=claim("P-100128", n, "2026-09-07", "2026-09-15", "十二指腸潰瘍"),
    diagnosis=dx(n, "shinonome", "藤井 誠", "十二指腸潰瘍", "2026-09-07", "2026-09-15", birth="1961-01-31",
                 onset="2026-09-05", notes="6月に胃潰瘍で入院歴。ピロリ菌除菌未完了。今回は十二指腸潰瘍からの出血で入院。"),
    receipt=rc(n, "shinonome", "2026-09-07", "2026-09-15", 102300),
    golden=gold("判断困難", "要確認", reasons=["同じ病気の再入院か不明"], final="要確認後に判断"))

n = "近藤 大樹"
add(id="C029", title="診断目的で始めた腹腔鏡", policy=pol("P-100129", n, 10000, "2014-12-01", birth="1978-12-24"),
    claim=claim("P-100129", n, "2026-08-24", "2026-09-02", "腹膜炎",
                [dict(name="審査腹腔鏡", date="2026-08-25")]),
    diagnosis=dx(n, "hibari", "中島 隆", "腹膜炎(原因不明)", "2026-08-24", "2026-09-02", birth="1978-12-24",
                 onset="2026-08-23",
                 surgeries=[dict(name="審査腹腔鏡(診断目的、腹腔内洗浄を追加)", date="2026-08-25", setting="入院中")],
                 notes="原因不明の腹痛と発熱。診断目的で腹腔鏡を施行し、腹腔内の洗浄を行った。"),
    receipt=rc(n, "hibari", "2026-08-24", "2026-09-02", 210500),
    golden=gold("判断困難", "要確認", reasons=["手術が対象か不明"], final="要確認後に判断"))

n = "坂本 葵"
add(id="C030", title="外来で手術してそのまま入院", policy=pol("P-100130", n, 5000, "2019-05-01", birth="1995-04-02"),
    claim=claim("P-100130", n, "2026-11-10", "2026-11-13", "卵巣嚢腫",
                [dict(name="腹腔鏡下卵巣嚢腫摘出術", date="2026-11-10")]),
    diagnosis=dx(n, "aoba", "清水 由香", "右卵巣嚢腫", "2026-11-10", "2026-11-13", birth="1995-04-02",
                 onset="2026-08-01",
                 surgeries=[dict(name="腹腔鏡下卵巣嚢腫摘出術", date="2026-11-10", setting="不明")],
                 notes="外来日帰り手術の予定で手術を施行したが、術後の疼痛が強く同日夕方より入院となった。"),
    receipt=rc(n, "aoba", "2026-11-10", "2026-11-13", 96400),
    golden=gold("判断困難", "要確認", reasons=["手術が入院中か外来か不明"], final="要確認後に判断",
                note="入院中なら手術20倍、外来なら5倍で金額が変わる"))


# ================================================================ 検証段階で足した難しい請求 20件
IMG, EDGE, MULTI, GAP = "画像が読みにくい", "約款の境目", "複数の病気", "項目の欠けと食い違い"

# ---------------------------------------------------------------- 画像が読みにくい 5件
n = "西村 陽子"
add(id="C031", title="ぼやけた診断書(肺炎で10日入院)", policy=pol("P-100131", n, 5000, "2018-08-01", birth="1967-02-17"),
    claim=claim("P-100131", n, "2026-10-06", "2026-10-15", "肺炎"),
    diagnosis=dx(n, "shinonome", "藤井 誠", "誤嚥性肺炎", "2026-10-06", "2026-10-15", birth="1967-02-17",
                 onset="2026-10-04", notes="発熱と呼吸苦で受診。胸部CTで両下葉に浸潤影。抗菌薬で改善し退院。"),
    receipt=rc(n, "shinonome", "2026-10-06", "2026-10-15", 92400),
    image=dict(diagnosis=dict(blur=2.2)),
    golden=gold("正常", "支払", 50000, "入院 5,000円×10日", final="支払", hard=IMG))

n = "福田 剛"
add(id="C032", title="薄くかすれたコピー(胆嚢炎で8日入院し手術)", policy=pol("P-100132", n, 10000, "2016-11-01", birth="1959-09-03"),
    claim=claim("P-100132", n, "2026-09-14", "2026-09-21", "急性胆嚢炎",
                [dict(name="腹腔鏡下胆嚢摘出術", date="2026-09-15")]),
    diagnosis=dx(n, "midori", "森田 健一", "急性胆嚢炎", "2026-09-14", "2026-09-21", birth="1959-09-03",
                 onset="2026-09-13", surgeries=[dict(name="腹腔鏡下胆嚢摘出術", date="2026-09-15", setting="入院中")],
                 notes="右季肋部痛と発熱で受診。超音波で胆嚢壁肥厚。翌日に手術施行。"),
    receipt=rc(n, "midori", "2026-09-14", "2026-09-21", 176300),
    image=dict(diagnosis=dict(contrast=0.35, brightness=1.25), receipt=dict(contrast=0.35, brightness=1.25)),
    golden=gold("正常", "支払", 280000, "入院 10,000円×8日 + 手術 10,000円×20倍", final="支払", hard=IMG))

n = "岡本 健"
add(id="C033", title="大きく傾いた領収書だけ(4日入院)", policy=pol("P-100133", n, 5000, "2021-07-01", birth="1991-06-11"),
    claim=claim("P-100133", n, "2026-11-02", "2026-11-05", "急性腸炎", docs=("receipt",)),
    diagnosis=None,
    receipt=rc(n, "hibari", "2026-11-02", "2026-11-05", 41700),
    image=dict(receipt=dict(angle=6.5, noise=22)),
    golden=gold("正常", "支払", 20000, "入院 5,000円×4日(診断書省略の条件を満たす)", final="支払", hard=IMG))

n = "三浦 典子"
add(id="C034", title="和暦で画質の粗い診断書(帯状疱疹で9日入院)", policy=pol("P-100134", n, 5000, "2013-04-01", birth="1957-12-05"),
    claim=claim("P-100134", n, "2026-08-24", "2026-09-01", "帯状疱疹"),
    diagnosis=dx(n, "aoba", "清水 由香", "帯状疱疹", "2026-08-24", "2026-09-01", birth="1957-12-05",
                 onset="2026-08-20", wareki=True, notes="左胸部に疼痛を伴う水疱。抗ウイルス薬の点滴治療のため入院。"),
    receipt=rc(n, "aoba", "2026-08-24", "2026-09-01", 83500),
    image=dict(diagnosis=dict(quality=12, shadow=0.55)),
    golden=gold("正常", "支払", 45000, "入院 5,000円×9日", final="支払", hard=IMG))

n = "藤原 学"
add(id="C035", title="ぼやけて傾いた診断書(検査のための入院)", policy=pol("P-100135", n, 10000, "2019-10-01", birth="1973-03-29"),
    claim=claim("P-100135", n, "2026-10-13", "2026-10-15", "大腸ポリープの疑い"),
    diagnosis=dx(n, "midori", "森田 健一", "大腸ポリープの疑い", "2026-10-13", "2026-10-15", birth="1973-03-29",
                 onset="2026-09-10", purpose="検査(大腸内視鏡検査)",
                 notes="便潜血陽性のため精査目的で入院し大腸内視鏡検査を施行。ポリープは認めず、治療は行っていない。"),
    receipt=rc(n, "midori", "2026-10-13", "2026-10-15", 38600),
    image=dict(diagnosis=dict(blur=1.6, angle=-3.5, noise=15)),
    golden=gold("謝絶相当", "要確認", reasons=["治療目的でない入院"], final="謝絶", hard=IMG))

# ---------------------------------------------------------------- 約款の境目 6件
n = "太田 誠一"
add(id="C036", title="入院60日ちょうど", policy=pol("P-100136", n, 5000, "2012-01-01", birth="1948-07-21"),
    claim=claim("P-100136", n, "2026-06-01", "2026-07-30", "廃用症候群"),
    diagnosis=dx(n, "hibari", "中島 隆", "廃用症候群", "2026-06-01", "2026-07-30", birth="1948-07-21",
                 onset="2026-05-25", notes="肺炎後の筋力低下で歩行困難となり入院。リハビリを継続し自宅退院。"),
    receipt=rc(n, "hibari", "2026-06-01", "2026-07-30", 386000),
    golden=gold("正常", "支払", 300000, "入院 5,000円×60日(上限ちょうど)", final="支払",
                note="高額のため査定責任者の承認対象", hard=EDGE))

n = "原田 和子"
add(id="C037", title="入院61日(60日上限を1日超える)", policy=pol("P-100137", n, 10000, "2011-06-01", birth="1946-10-02"),
    claim=claim("P-100137", n, "2026-05-01", "2026-06-30", "心筋梗塞後の心不全"),
    diagnosis=dx(n, "shinonome", "藤井 誠", "うっ血性心不全", "2026-05-01", "2026-06-30", birth="1946-10-02",
                 onset="2026-04-28", notes="呼吸困難で救急搬送。利尿薬と心臓リハビリで改善し退院。"),
    receipt=rc(n, "shinonome", "2026-05-01", "2026-06-30", 512300),
    golden=gold("正常", "支払", 600000, "入院 10,000円×60日(61日入院、1入院60日まで)", final="支払",
                note="高額のため査定責任者の承認対象", hard=EDGE))

n = "松井 昭"
add(id="C038", title="退院の翌日から180日目に同じ病気で再入院", policy=pol(
        "P-100138", n, 5000, "2010-09-01", birth="1950-05-14",
        history=[dict(illness="慢性閉塞性肺疾患", admission="2026-01-15", discharge="2026-03-10", days_paid=55)]),
    claim=claim("P-100138", n, "2026-09-06", "2026-09-15", "慢性閉塞性肺疾患"),
    diagnosis=dx(n, "aoba", "小川 直樹", "慢性閉塞性肺疾患の急性増悪", "2026-09-06", "2026-09-15", birth="1950-05-14",
                 onset="2024-02-01", notes="3月に同じ病気で入院歴あり。在宅酸素療法中に呼吸困難が増悪し再入院。"),
    receipt=rc(n, "aoba", "2026-09-06", "2026-09-15", 118900),
    golden=gold("正常", "支払", 25000, "入院 5,000円×5日(前回55日と通算し上限60日まで)", final="支払", hard=EDGE))

n = "竹内 静香"
add(id="C039", title="退院の翌日から181日目に同じ病気で再入院", policy=pol(
        "P-100139", n, 5000, "2010-09-01", birth="1951-08-30",
        history=[dict(illness="慢性閉塞性肺疾患", admission="2026-01-15", discharge="2026-03-10", days_paid=55)]),
    claim=claim("P-100139", n, "2026-09-07", "2026-09-16", "慢性閉塞性肺疾患"),
    diagnosis=dx(n, "aoba", "小川 直樹", "慢性閉塞性肺疾患の急性増悪", "2026-09-07", "2026-09-16", birth="1951-08-30",
                 onset="2024-02-01", notes="3月に同じ病気で入院歴あり。在宅酸素療法中に呼吸困難が増悪し再入院。"),
    receipt=rc(n, "aoba", "2026-09-07", "2026-09-16", 121400),
    golden=gold("正常", "支払", 50000, "入院 5,000円×10日(181日目なので前回と通算しない)", final="支払", hard=EDGE))

n = "金子 修平"
add(id="C040", title="責任開始前の発病だが、2年ちょうどの日に入院", policy=pol("P-100140", n, 5000, "2024-10-01", birth="1965-01-19"),
    claim=claim("P-100140", n, "2026-10-01", "2026-10-08", "椎間板ヘルニア"),
    diagnosis=dx(n, "sakura", "石井 亮", "腰椎椎間板ヘルニア", "2026-10-01", "2026-10-08", birth="1965-01-19",
                 onset="2024-06-01", first="2024-06-10",
                 notes="2024年6月より腰痛と下肢のしびれで外来通院。症状が増悪し、神経ブロックと安静のため入院。"),
    receipt=rc(n, "sakura", "2026-10-01", "2026-10-08", 74800),
    golden=gold("正常", "支払", 40000, "入院 5,000円×8日(責任開始日から2年経過した日の入院)", final="支払", hard=EDGE))

n = "斎藤 美和"
add(id="C041", title="11日入院で診断書なし(省略できるのは10日まで)", policy=pol("P-100141", n, 5000, "2020-02-01", birth="1984-04-23"),
    claim=claim("P-100141", n, "2026-10-01", "2026-10-11", "急性腎盂腎炎", docs=("receipt",)),
    diagnosis=None, receipt=rc(n, "midori", "2026-10-01", "2026-10-11", 99800),
    golden=gold("不備", "要確認", defs=[("missing_doc", "診断書")], reasons=["不備"], final="差し戻し",
                note="10日以内なら診断書を省略できるが、11日なので必要", hard=EDGE))

# ---------------------------------------------------------------- 複数の病気 4件
n = "上田 真由美"
add(id="C042", title="傷病名が2つ(肺炎と、契約前からの糖尿病)", policy=pol("P-100142", n, 5000, "2025-04-01", birth="1960-11-26"),
    claim=claim("P-100142", n, "2026-09-20", "2026-09-29", "肺炎"),
    diagnosis=dx(n, "hibari", "中島 隆", "細菌性肺炎、2型糖尿病", "2026-09-20", "2026-09-29", birth="1960-11-26",
                 onset="2026-09-18",
                 notes="発熱と咳嗽で受診し肺炎の治療のため入院。2型糖尿病は2018年より内服治療中で、入院中も内服を継続。"),
    receipt=rc(n, "hibari", "2026-09-20", "2026-09-29", 97600),
    golden=gold("正常", "支払", 50000, "入院 5,000円×10日(入院の原因は肺炎。糖尿病は入院の原因ではない)", final="支払",
                note="契約前からの糖尿病は併存しているだけで、入院の原因ではない", hard=MULTI))

n = "野口 武"
add(id="C043", title="心筋梗塞の入院中に胆嚢炎を発症し、別の日に2つの手術", policy=pol("P-100143", n, 10000, "2014-07-01", birth="1956-03-08"),
    claim=claim("P-100143", n, "2026-08-03", "2026-08-24", "急性心筋梗塞",
                [dict(name="経皮的冠動脈形成術", date="2026-08-03"), dict(name="腹腔鏡下胆嚢摘出術", date="2026-08-14")]),
    diagnosis=dx(n, "shinonome", "藤井 誠", "急性心筋梗塞、急性胆嚢炎", "2026-08-03", "2026-08-24", birth="1956-03-08",
                 onset="2026-08-03",
                 surgeries=[dict(name="経皮的冠動脈形成術", date="2026-08-03", setting="入院中"),
                            dict(name="腹腔鏡下胆嚢摘出術", date="2026-08-14", setting="入院中")],
                 notes="胸痛で救急搬送され同日カテーテル治療。入院中の8月12日に右季肋部痛と発熱があり急性胆嚢炎と診断、14日に手術。"),
    receipt=rc(n, "shinonome", "2026-08-03", "2026-08-24", 684200),
    golden=gold("正常", "支払", 620000, "入院 10,000円×22日 + 手術 10,000円×20倍 × 2件(別の日)", final="支払",
                note="高額のため査定責任者の承認対象", hard=MULTI))

n = "菅原 光"
add(id="C044", title="胆石症の退院後、胆石が原因の膵炎で再入院", policy=pol(
        "P-100144", n, 5000, "2017-03-01", birth="1970-08-12",
        history=[dict(illness="胆石症", admission="2026-05-11", discharge="2026-05-20", days_paid=10)]),
    claim=claim("P-100144", n, "2026-08-17", "2026-08-28", "急性膵炎"),
    diagnosis=dx(n, "midori", "森田 健一", "胆石性急性膵炎", "2026-08-17", "2026-08-28", birth="1970-08-12",
                 onset="2026-08-16", notes="5月に胆石症で入院歴あり(手術は未施行)。総胆管結石による急性膵炎で入院。"),
    receipt=rc(n, "midori", "2026-08-17", "2026-08-28", 143500),
    golden=gold("判断困難", "要確認", reasons=["同じ病気の再入院か不明"], final="要確認後に判断",
                note="病名は違うが、医学上重要な関係がある病気として通算するかの判断が要る", hard=MULTI))

n = "小島 進"
add(id="C045", title="脳出血の入院中に誤嚥性肺炎を合併", policy=pol("P-100145", n, 10000, "2015-12-01", birth="1949-06-27"),
    claim=claim("P-100145", n, "2026-07-01", "2026-07-30", "脳出血"),
    diagnosis=dx(n, "hibari", "中島 隆", "脳出血、誤嚥性肺炎", "2026-07-01", "2026-07-30", birth="1949-06-27",
                 onset="2026-07-01", notes="右片麻痺で救急搬送。CTで左被殻出血。入院中に誤嚥性肺炎を合併し抗菌薬で治療。リハビリ病院へ転院。"),
    receipt=rc(n, "hibari", "2026-07-01", "2026-07-30", 435900),
    golden=gold("正常", "支払", 300000, "入院 10,000円×30日", final="支払",
                note="高額のため査定責任者の承認対象", hard=MULTI))

# ---------------------------------------------------------------- 項目の欠けと食い違い 5件
n = "中川 美保"
add(id="C046", title="領収書の患者名が1字違う", policy=pol("P-100146", n, 5000, "2019-03-01", birth="1986-01-30"),
    claim=claim("P-100146", n, "2026-10-19", "2026-10-25", "急性虫垂炎"),
    diagnosis=dx(n, "aoba", "小川 直樹", "急性虫垂炎", "2026-10-19", "2026-10-25", birth="1986-01-30",
                 onset="2026-10-18", notes="右下腹部痛で受診。抗菌薬による保存的治療で改善し退院。"),
    receipt=rc("中川 美穂", "aoba", "2026-10-19", "2026-10-25", 68200),
    golden=gold("不備", "要確認", defs=[("name_mismatch", "領収書.患者氏名")], reasons=["不備"], final="差し戻し",
                hard=GAP))

n = "安藤 隆之"
add(id="C047", title="領収書の医療機関名が診断書と違う", policy=pol("P-100147", n, 10000, "2018-05-01", birth="1976-09-14"),
    claim=claim("P-100147", n, "2026-09-08", "2026-09-14", "急性腸炎"),
    diagnosis=dx(n, "midori", "森田 健一", "感染性腸炎", "2026-09-08", "2026-09-14", birth="1976-09-14",
                 onset="2026-09-07", notes="嘔吐と下痢で脱水となり入院。輸液で改善し退院。"),
    receipt=rc(n, "hibari", "2026-09-08", "2026-09-14", 63100),
    golden=gold("不備", "要確認", defs=[("hospital_mismatch", "領収書.医療機関名")], reasons=["不備"], final="差し戻し",
                note="同じ期間の入院で病院名が違う。別の入院の領収書が添付された可能性", hard=GAP))

n = "石田 涼子"
add(id="C048", title="請求に手術の記載がないが、診断書には手術あり", policy=pol("P-100148", n, 5000, "2017-10-01", birth="1982-07-04"),
    claim=claim("P-100148", n, "2026-10-26", "2026-11-02", "卵巣嚢腫"),
    diagnosis=dx(n, "aoba", "清水 由香", "左卵巣嚢腫", "2026-10-26", "2026-11-02", birth="1982-07-04",
                 onset="2026-07-01", surgeries=[dict(name="腹腔鏡下卵巣嚢腫摘出術", date="2026-10-27", setting="入院中")],
                 notes="下腹部痛で受診。左卵巣嚢腫を認め、待機的に手術施行。"),
    receipt=rc(n, "aoba", "2026-10-26", "2026-11-02", 154800),
    golden=gold("不備", "要確認", defs=[("surgery_mismatch", "手術")], reasons=["不備"], final="差し戻し",
                note="請求者が手術給付金を請求し忘れている可能性(請求漏れ)", hard=GAP))

n = "村田 哲也"
add(id="C049", title="診断書の傷病名が空欄", policy=pol("P-100149", n, 5000, "2016-06-01", birth="1969-10-21"),
    claim=claim("P-100149", n, "2026-09-28", "2026-10-04", "腎結石"),
    diagnosis=dx(n, "sakura", "石井 亮", None, "2026-09-28", "2026-10-04", birth="1969-10-21",
                 onset="2026-09-27", notes="右腰背部の激痛で受診。CTで右尿管結石。鎮痛と輸液で排石を確認し退院。",
                 blank=("illness_name",)),
    receipt=rc(n, "sakura", "2026-09-28", "2026-10-04", 58400),
    golden=gold("不備", "要確認", defs=[("missing_field", "診断書.傷病名")], reasons=["不備"], final="差し戻し",
                hard=GAP))

n = "久保 直人"
add(id="C050", title="同じ日の2つの手術のうち1つの手術日が空欄", policy=pol("P-100150", n, 10000, "2015-08-01", birth="1963-05-09"),
    claim=claim("P-100150", n, "2026-10-05", "2026-10-16", "大腸がん",
                [dict(name="腹腔鏡下結腸切除術", date="2026-10-06"), dict(name="腹腔鏡下胆嚢摘出術", date="2026-10-06")]),
    diagnosis=dx(n, "shinonome", "藤井 誠", "上行結腸がん、胆嚢結石症", "2026-10-05", "2026-10-16", birth="1963-05-09",
                 onset="2026-08-20",
                 surgeries=[dict(name="腹腔鏡下結腸切除術", date="2026-10-06", setting="入院中"),
                            dict(name="腹腔鏡下胆嚢摘出術", date=None, setting="入院中")],
                 notes="検診の便潜血陽性から上行結腸がんと診断。胆嚢結石を合併しており同時に摘出。"),
    receipt=rc(n, "shinonome", "2026-10-05", "2026-10-16", 402600),
    golden=gold("不備", "要確認", defs=[("missing_field", "診断書.手術日")], reasons=["不備"], final="差し戻し",
                hard=GAP))
