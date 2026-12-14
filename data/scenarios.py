"""合成請求30件のシナリオ定義(すべて架空の人物・病院・契約)。

各シナリオは次を持つ:
- policy: 契約(証券番号、被保険者、入院日額、責任開始日、過去の支払履歴)
- claim: 請求者がWebで入力した内容
- diagnosis / receipt / other: 書類に印字する内容(None なら添付なし)
- golden: 正解(不備、推奨、支払額、要確認の理由、最終的な結論)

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


def gold(cat, rec, amount=None, breakdown="", defs=(), reasons=(), final=None, note=""):
    return dict(category=cat, recommendation=rec, amount=amount, breakdown=breakdown,
                deficiencies=[dict(code=c, field=f) for c, f in defs],
                review_reasons=list(reasons), expected_final=final, note=note)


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
