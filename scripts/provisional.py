"""第 48 屆暫錄成績：教青局正式公布前，按大會公佈名單（docs/data/official48.json）寫入歷屆成績。
用法：python scripts/provisional.py docs/data/results.json docs/data/official48.json docs/data/race48.json private/startlist48_bib.csv
之後照常執行 enrich.py → check.py → preview.py → predict.py。

- 名次、成績、學校、跨年編號沿用 official48.json（已剔除取消資格者、名次已上移）
- 葡文拼音取自參賽名單（私人檔）；校名取自 race48.json
- 該屆標記 provisional: true，網站顯示「尚待核對」；日後由官方原檔解析即自動取代（見 verify48.py）
- 同時輸出 scripts/links.json（組別|姓名|學校代碼 → 跨年編號；空字串＝新人），供 enrich.py 沿用人手核實的配對
"""
import csv, json, math, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # 以 python -P 執行時仍可讀 parse.py
from parse import LEVEL, fmt_time

CATS = [g + l for g in "MF" for l in "ABCDE"]


def build(official, race, start):
    """回傳 (該屆資料, 配對表)。"""
    school_zh = {s["abbr"]: s["zh"] for s in race["schools"]}
    pinyin = {}
    for s in start:
        key = (s["cat"], s["abbr"], s["name_zh"].strip() or s["name_pt"].strip())
        if key in pinyin:
            raise SystemExit(f"參賽名單同組同校同名，無法分辨：{key}")
        pinyin[key] = (s["name_zh"].strip(), s["name_pt"].strip())
    champs = {t["cat"]: t for t in official["teams"]}
    categories, links = {}, {}
    for c in CATS:
        individual = []
        for x in official["categories"][c]:
            name_zh, name_pt = pinyin[(c, x["a"], x["n"])]
            sec = x["t"] / 1000
            shown = float(math.floor(sec + 1e-6))  # 照大會成績紙印出的整秒（小數另存）；官方正式公布的取整方式由 verify48.py 核對
            rec = {"rank": x["p"], "name_zh": name_zh, "name_pt": name_pt,
                   "school_zh": school_zh[x["a"]], "school_pt": x["a"],
                   "seconds": shown, "time": fmt_time(shown)}
            if abs(sec - shown) > 1e-6:
                rec["precise"] = sec
            individual.append(rec)
            links[f"{c}|{x['n']}|{x['a']}"] = x["id"] or ""
        t = champs.get(c)
        categories[c] = {"level": LEVEL[c[1]], "individual": individual,
                         "team_champion": {"school_zh": school_zh[t["abbr"]], "school_pt": t["abbr"]} if t else None}
    edition = {"year": race["year"], "edition": official["edition"], "scope": "full", "provisional": True,
               "source_ids": {}, "categories": categories}
    return edition, links


def main(results_p, official_p, race_p, start_p):
    load = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    data, official, race = load(results_p), load(official_p), load(race_p)
    start = list(csv.DictReader(open(start_p, encoding="utf-8-sig")))
    old = next((e for e in data["editions"] if e["edition"] == official["edition"]), None)
    if old and not old.get("provisional"):
        raise SystemExit("該屆已是正式成績，不以暫錄資料覆蓋。")
    edition, links = build(official, race, start)
    data["editions"] = [e for e in data["editions"] if e["edition"] != edition["edition"]] + [edition]
    pathlib.Path(results_p).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    link_p = pathlib.Path(__file__).with_name("links.json")
    out = {"_note": "跨年配對的人手核實結果（enrich.py 讀取）。鍵為「組別|姓名|學校代碼」，值為歷屆編號；空字串＝核實為沒有往績的新人。"
                    "第 48 屆沿用賽前預覽的配對（包括 overrides.json 的人手判定）。",
           str(edition["edition"]): links}
    link_p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = sum(len(c["individual"]) for c in edition["categories"].values())
    print(f"第 {edition['edition']} 屆暫錄 {n} 人；已配對往績 {sum(1 for v in links.values() if v)} 人")


if __name__ == "__main__":
    main(*sys.argv[1:5])
