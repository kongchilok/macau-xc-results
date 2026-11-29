"""核對第 48 屆暫錄成績與教青局正式公布的成績（只讀，不改任何檔案）。
用法：python scripts/verify48.py <官方個人賽.pdf> <官方團體賽.pdf> [docs/data/results.json]
輸出逐組差異：人數、只在一方出現的人、名次、姓名、拼音、學校、顯示成績、精確時間、團體冠軍。
沒有差異時結束碼為 0，有差異為 1。

學校以代碼比對（官方原檔的校名寫法可能不同）；姓名對不上時，以同校同成績配對，列為「姓名寫法不同」。
"""
import json, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # 以 python -P 執行時仍可讀 parse.py

ED = 48
CATS = [g + l for g in "MF" for l in "ABCDE"]


def norm(s):
    return re.sub(r"[^0-9A-Z㐀-鿿]", "", (s or "").upper())


def school_code(rec, schools):
    pt = rec.get("school_pt") or ""
    if re.fullmatch(r"[A-Z0-9]{1,6}", pt):
        return pt
    return (schools.get(rec.get("school_zh")) or {}).get("abbr") or rec.get("school_zh")


def pair_up(official, ours, schools):
    """依次以「姓名＋學校」「拼音＋學校」「學校＋成績」配對；回傳 (配對, 官方獨有, 暫錄獨有)。"""
    left, right, pairs = list(official), list(ours), []
    keys = (
        lambda r: norm(r["name_zh"]) and (norm(r["name_zh"]), school_code(r, schools)),
        lambda r: norm(r["name_pt"]) and (norm(r["name_pt"]), school_code(r, schools)),
        lambda r: r["seconds"] is not None and (school_code(r, schools), r["seconds"]),
    )
    for key in keys:
        for a in list(left):
            k = key(a)
            hits = [b for b in right if k and key(b) == k]
            if len(hits) == 1 and sum(1 for x in left if key(x) == k) == 1:
                pairs.append((a, hits[0])); left.remove(a); right.remove(hits[0])
    return pairs, left, right


def compare(official, ours, schools):
    """official、ours：{組別: {individual, team_champion}}；回傳差異文字清單。"""
    out = []
    who = lambda r: f"第{r['rank']}名 {r['name_zh'] or r['name_pt']}（{school_code(r, schools)}，{r.get('time') or r.get('status') or '-'}）"
    for c in CATS:
        a, b = official.get(c) or {}, ours.get(c) or {}
        ai, bi = a.get("individual") or [], b.get("individual") or []
        if len(ai) != len(bi):
            out.append(f"{c} 人數：官方 {len(ai)}，暫錄 {len(bi)}")
        pairs, only_a, only_b = pair_up(ai, bi, schools)
        for x, y in sorted(pairs, key=lambda p: p[0]["rank"]):
            d = []
            if x["rank"] != y["rank"]:
                d.append(f"名次 官方 {x['rank']}／暫錄 {y['rank']}")
            for f, label in (("name_zh", "中文名"), ("name_pt", "拼音")):
                if norm(x[f]) != norm(y[f]):
                    d.append(f"{label} 官方「{x[f]}」／暫錄「{y[f]}」")
            if school_code(x, schools) != school_code(y, schools):
                d.append(f"學校 官方 {school_code(x, schools)}／暫錄 {school_code(y, schools)}")
            if x["seconds"] != y["seconds"]:
                d.append(f"成績 官方 {x.get('time')}／暫錄 {y.get('time')}")
            elif x.get("precise") != y.get("precise"):
                d.append(f"精確時間 官方 {x.get('precise')}／暫錄 {y.get('precise')}")
            if d:
                out.append(f"{c} {who(y)}：" + "；".join(d))
        out += [f"{c} 只在官方名單：{who(r)}" for r in only_a]
        out += [f"{c} 只在暫錄名單：{who(r)}" for r in only_b]
        ta, tb = a.get("team_champion"), b.get("team_champion")
        ca, cb = ta and school_code(ta, schools), tb and school_code(tb, schools)
        if ca != cb:
            out.append(f"{c} 團體冠軍：官方 {ca or '未設'}，暫錄 {cb or '未設'}")
    return out


def main(individual_pdf, team_pdf, results_p="docs/data/results.json"):
    from parse import parse_pdf_individual, parse_pdf_team
    data = json.loads(pathlib.Path(results_p).read_text(encoding="utf-8"))
    ours = next((e for e in data["editions"] if e["edition"] == ED), None)
    if not ours or not ours.get("provisional"):
        raise SystemExit("results.json 內沒有第 48 屆暫錄成績。")
    cats = {}
    parse_pdf_individual(pathlib.Path(individual_pdf), cats)
    parse_pdf_team(pathlib.Path(team_pdf), cats)
    for c in cats.values():
        c.setdefault("individual", []).sort(key=lambda r: r["rank"])
    diffs = compare(cats, ours["categories"], data["schools"])
    print("\n".join(diffs) if diffs else "第 48 屆暫錄成績與官方原檔完全一致。")
    print(f"\n差異 {len(diffs)} 項")
    sys.exit(1 if diffs else 0)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:4])
