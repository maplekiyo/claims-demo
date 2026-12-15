"""合成データ(架空約款の契約、請求50件、書類画像、正解)を作る。

使い方:  python data/generate.py
出力:    data/synthetic/ 以下
  contracts.json         契約(証券番号ごと)
  claims/Cxxx/claim.json 請求者のWeb入力
  claims/Cxxx/*.png      添付書類の画像(診断書、領収書、その他)
  golden.json            正解(書類の読み取り値、不備、推奨、支払額、要確認の理由)

人物・病院・契約はすべて架空。画像には「合成データ(架空)」の透かしを入れる。
検証段階で足した請求の一部は、シナリオの image の指定で画像を読みにくくする(ぼかし、薄さ、傾き、ノイズ、影、粗い画質)。
"""
from __future__ import annotations

import json
import random
import shutil
import sys
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenarios import S  # noqa: E402

OUT = Path(__file__).resolve().parent / "synthetic"
FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "C:/Windows/Fonts/msgothic.ttc",
    "C:/Windows/Fonts/meiryo.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]
W, HGT = 1240, 1754


def font(size):
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    raise SystemExit("日本語フォントが見つかりません。FONT_CANDIDATES にフォントのパスを足してください。")


def jdate(iso, wareki=False):
    if not iso:
        return ""
    d = date.fromisoformat(iso)
    if wareki and d.year >= 2019:
        return f"令和{d.year - 2018}年{d.month}月{d.day}日"
    return f"{d.year}年{d.month}月{d.day}日"


def wrap(text, f, width, draw):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=f) > width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def watermark(img):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(70)
    for y in range(200, HGT, 520):
        d.text((180, y), "合成データ(架空) SAMPLE", font=f, fill=(200, 60, 60, 45))
    layer = layer.rotate(25, resample=Image.BICUBIC)
    img.paste(layer, (0, 0), layer)


def degrade(img, fx, seed):
    """読みにくい画像にする。乱数は請求ごとに別にして、ほかの請求の画像を変えない。"""
    r = random.Random(seed)
    if "contrast" in fx:
        img = ImageEnhance.Contrast(img).enhance(fx["contrast"])
    if "brightness" in fx:
        img = ImageEnhance.Brightness(img).enhance(fx["brightness"])
    if "shadow" in fx:  # 左上から右下へ暗くなる影(撮影時の手の影のような)
        w, h = img.size
        mask = Image.linear_gradient("L").rotate(-45, expand=False).resize((w, h))
        dark = Image.new("RGB", (w, h), (60, 55, 50))
        img = Image.composite(dark, img, mask.point(lambda v: int(v * fx["shadow"])))
    if "blur" in fx:
        img = img.filter(ImageFilter.GaussianBlur(fx["blur"]))
    if "noise" in fx:
        px = img.load()
        w, h = img.size
        for _ in range(w * h // 12):
            x, y = r.randrange(w), r.randrange(h)
            v = r.randint(-fx["noise"], fx["noise"])
            p = px[x, y]
            px[x, y] = tuple(max(0, min(255, c + v)) for c in p)
    if "angle" in fx:
        img = img.rotate(fx["angle"], fillcolor=(235, 235, 230), resample=Image.BICUBIC, expand=True)
    return img


def finish(img, path, rng, fx=None, seed=None):
    watermark(img)
    angle = rng.uniform(-0.8, 0.8)  # 撮影したような少しの傾き
    img = img.convert("RGB").rotate(angle, fillcolor="white", resample=Image.BICUBIC)
    if fx:
        img = degrade(img, fx, seed)
    img.save(path, "JPEG", quality=(fx or {}).get("quality", 85))


def table(d, x, y, rows, label_w=300, w=1040, row_h=70, f=None):
    f = f or font(30)
    for label, value in rows:
        d.rectangle([x, y, x + w, y + row_h], outline="black", width=2)
        d.rectangle([x, y, x + label_w, y + row_h], outline="black", width=2, fill=(238, 238, 238))
        d.text((x + 14, y + 18), label, font=f, fill="black")
        d.text((x + label_w + 16, y + 18), value or "", font=f, fill=(20, 20, 90))
        y += row_h
    return y


def render_diagnosis(dg, path, rng, fx=None, seed=None):
    img = Image.new("RGBA", (W, HGT), "white")
    d = ImageDraw.Draw(img)
    wk = dg.get("wareki")
    d.text((W // 2, 90), "入院・手術証明書(診断書)", font=font(52), fill="black", anchor="mm")
    d.text((W // 2, 150), "給付金請求用", font=font(28), fill="black", anchor="mm")
    y = table(d, 100, 210, [
        ("患者氏名", dg["patient_name"]),
        ("生年月日", jdate(dg["birth_date"], wk)),
        ("傷病名", dg["illness_name"]),
        ("発病日(推定)", jdate(dg["onset_date"], wk) if dg.get("onset_date") else ""),
        ("初診日", jdate(dg["first_visit_date"], wk)),
        ("入院日", jdate(dg["admission_date"], wk) if dg.get("admission_date") else "入院なし"),
        ("退院日", jdate(dg["discharge_date"], wk) if dg.get("discharge_date") else ("入院なし" if not dg.get("admission_date") else "")),
        ("入院の目的", dg["admission_purpose"] if dg.get("admission_date") else ""),
    ])
    y += 30
    d.text((100, y), "手術", font=font(34), fill="black")
    y += 50
    sx = [100, 620, 900, 1140]
    d.rectangle([100, y, 1140, y + 60], outline="black", width=2, fill=(238, 238, 238))
    for i, h in enumerate(["手術名", "手術日", "入院・外来の別"]):
        d.text((sx[i] + 12, y + 14), h, font=font(28), fill="black")
    y += 60
    surgeries = dg.get("surgeries") or []
    for s in (surgeries or [None]):
        d.rectangle([100, y, 1140, y + 64], outline="black", width=2)
        if s:
            setting = {"不明": "外来で手術後、同日入院"}.get(s["setting"], s["setting"])
            d.text((sx[0] + 12, y + 16), s["name"], font=font(26), fill=(20, 20, 90))
            d.text((sx[1] + 12, y + 16), jdate(s["date"], wk) if s.get("date") else "", font=font(26), fill=(20, 20, 90))
            d.text((sx[2] + 12, y + 16), setting, font=font(19 if len(setting) > 6 else 26), fill=(20, 20, 90))
        else:
            d.text((sx[0] + 12, y + 16), "手術なし", font=font(26), fill=(20, 20, 90))
        y += 64
    y += 30
    d.text((100, y), "経過・所見", font=font(34), fill="black")
    y += 50
    d.rectangle([100, y, 1140, y + 260], outline="black", width=2)
    f = font(28)
    for i, line in enumerate(wrap(dg.get("clinical_notes") or "", f, 1000, d)):
        d.text((120, y + 16 + i * 42), line, font=f, fill=(20, 20, 90))
    y += 300
    d.text((100, y), "上記のとおり証明します。", font=font(30), fill="black")
    y += 60
    table(d, 100, y, [
        ("発行日", jdate(dg.get("issue_date"), wk)),
        ("医療機関名", dg["hospital_name"]),
        ("所在地", "みどり野市中央1-2-3(架空)"),
        ("医師氏名", dg.get("doctor_name") or ""),
    ])
    finish(img, path, rng, fx, seed)


def render_receipt(r, path, rng, fx=None, seed=None):
    img = Image.new("RGBA", (W, 1100), "white")
    d = ImageDraw.Draw(img)
    d.text((W // 2, 90), "診療費 領収書", font=font(52), fill="black", anchor="mm")
    y = table(d, 100, 180, [
        ("患者氏名", f"{r['patient_name']} 様"),
        ("診療区分", r["care_type"]),
        ("診療期間", f"{jdate(r['period_from'])} 〜 {jdate(r['period_to'])}"),
        ("保険診療点数", f"{int(r['amount'] / 3):,} 点"),
        ("食事療養費", "あり" if r["care_type"] == "入院" else "なし"),
        ("領収金額", f"{r['amount']:,} 円"),
    ])
    y += 60
    d.text((100, y), f"上記の金額を領収しました。  {jdate(r['issue_date'])}", font=font(30), fill="black")
    y += 70
    d.text((100, y), r["hospital_name"], font=font(36), fill="black")
    d.ellipse([900, y - 30, 1060, y + 130], outline=(200, 40, 40), width=5)
    d.text((980, y + 50), "領収印", font=font(30), fill=(200, 40, 40), anchor="mm")
    finish(img, path, rng, fx, seed)


def render_other(o, path, rng, fx=None, seed=None):
    img = Image.new("RGBA", (W, 1100), "white")
    d = ImageDraw.Draw(img)
    d.text((W // 2, 90), o["kind"], font=font(52), fill="black", anchor="mm")
    y = table(d, 100, 180, [
        ("患者氏名", o["patient_name"]),
        ("交付年月日", jdate(o["issue_date"])),
        ("保険医療機関", o["hospital_name"]),
    ])
    y += 40
    d.text((100, y), "処方", font=font(34), fill="black")
    for i, line in enumerate(o["lines"]):
        d.text((120, y + 60 + i * 50), f"{i + 1}. {line}", font=font(28), fill=(20, 20, 90))
    finish(img, path, rng, fx, seed)


def truth_diagnosis(dg):
    keys = ["patient_name", "birth_date", "illness_name", "onset_date", "first_visit_date", "admission_date",
            "discharge_date", "admission_purpose", "clinical_notes", "hospital_name", "doctor_name", "issue_date"]
    t = {k: (dg.get(k) or None) for k in keys}
    if not dg.get("admission_date"):
        t["admission_purpose"] = None
    t["surgeries"] = [dict(name=s["name"], date=s.get("date"), setting=s["setting"]) for s in dg.get("surgeries") or []]
    return t


def main():
    rng = random.Random(20261214)
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "claims").mkdir(parents=True)
    contracts, golden = {}, {}
    for sc in S:
        cid = sc["id"]
        cdir = OUT / "claims" / cid
        cdir.mkdir()
        p = sc["policy"]
        fx = sc.get("image") or {}
        contracts[p["policy_no"]] = p
        files, truth_docs = [], []
        if sc.get("diagnosis"):
            render_diagnosis(sc["diagnosis"], cdir / "diagnosis.jpg", rng, fx.get("diagnosis"), f"{cid}-diagnosis")
            files.append("diagnosis.jpg")
            truth_docs.append(dict(file="diagnosis.jpg", doc_type="診断書", fields=truth_diagnosis(sc["diagnosis"])))
        if sc.get("receipt"):
            render_receipt(sc["receipt"], cdir / "receipt.jpg", rng, fx.get("receipt"), f"{cid}-receipt")
            files.append("receipt.jpg")
            r = dict(sc["receipt"])
            truth_docs.append(dict(file="receipt.jpg", doc_type="領収書", fields=r))
        if sc.get("other"):
            render_other(sc["other"], cdir / "other.jpg", rng)
            files.append("other.jpg")
            truth_docs.append(dict(file="other.jpg", doc_type="その他", fields={}))
        c = dict(sc["claim"])
        c.pop("docs", None)
        c.update(claim_id=cid, title=sc["title"], files=files)
        (cdir / "claim.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
        g = dict(sc["golden"])
        g.update(claim_id=cid, title=sc["title"], documents=truth_docs)
        golden[cid] = g
    (OUT / "contracts.json").write_text(json.dumps(contracts, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "golden.json").write_text(json.dumps(golden, ensure_ascii=False, indent=2), encoding="utf-8")
    cats = {}
    for g in golden.values():
        cats[g["category"]] = cats.get(g["category"], 0) + 1
    hard = {}
    for g in golden.values():
        if g.get("hard_type"):
            hard[g["hard_type"]] = hard.get(g["hard_type"], 0) + 1
    print(f"{len(golden)}件を作成: {cats} -> {OUT}")
    if hard:
        print(f"うち検証で足した難しい請求 {sum(hard.values())}件: {hard}")


if __name__ == "__main__":
    main()
