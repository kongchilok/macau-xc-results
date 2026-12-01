"""由 results.json 產生熱門人氣的學生編號名單 supabase/002_seed_pids.sql（只寫此檔，不連資料庫）。
用法：python -P -X utf8 scripts/seed_pids.py docs/data/results.json supabase/002_seed_pids.sql

SQL 只新增、不刪除：刪除 xc_pids 的編號會連帶刪去其瀏覽次數。
資料仍有暫錄成績時拒絕產生：首次出賽者的編號按名次產生，核對後可能改變。
"""
import json, pathlib, re, sys

PID = re.compile(r"p[0-9]{2}[MF][A-E][0-9]{3}")   # 與 001_xc_views.sql 的限制一致


def pids(data):
    return sorted({r["pid"] for e in data["editions"] for c in e["categories"].values() for r in c["individual"]})


def build(data):
    provisional = [e["edition"] for e in data["editions"] if e.get("provisional")]
    if provisional:
        raise SystemExit(f"第 {'、'.join(map(str, provisional))} 屆仍是暫錄成績，核對並換成官方資料後才產生名單。")
    ids = pids(data)
    if not ids:
        raise SystemExit("找不到任何學生編號。")
    bad = [p for p in ids if not PID.fullmatch(p)]
    if bad:
        raise SystemExit(f"編號格式不符資料庫限制：{'、'.join(bad[:5])}（共 {len(bad)} 個）")
    return (f"-- 學生編號名單（{len(ids)} 人，由 scripts/seed_pids.py 按 docs/data/results.json 產生；新增屆數後重跑）\n"
            "insert into public.xc_pids (pid) values\n"
            + ",\n".join(f"('{p}')" for p in ids)
            + "\non conflict (pid) do nothing;\n")


def main(results_p, out_p):
    data = json.loads(pathlib.Path(results_p).read_text(encoding="utf-8"))
    sql = build(data)
    out = pathlib.Path(out_p)
    old = set(PID.findall(out.read_text(encoding="utf-8"))) if out.exists() else set()
    out.write_bytes(sql.encode("utf-8"))
    new = set(pids(data))
    print(f"寫入 {out}：{len(new)} 個編號；比原檔新增 {len(new - old)} 個，不再列出 {len(old - new)} 個（資料庫內保留）")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
