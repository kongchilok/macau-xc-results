"""第 48 屆暫錄成績及核對工具。官方正式成績取代暫錄後，本檔的暫錄比對會自動略過。"""
import copy, json, math, pathlib, shutil, subprocess, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify48 import compare  # noqa: E402

load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
DATA = load("docs/data/results.json")
OFF = load("docs/data/official48.json")
E48 = next(e for e in DATA["editions"] if e["edition"] == 48)
CATS = [g + l for g in "MF" for l in "ABCDE"]
TEAM_N = {"A": 5, "B": 5, "C": 4, "D": 4, "E": 4}
provisional = pytest.mark.skipif(not E48.get("provisional"), reason="第 48 屆已換成官方成績")


@provisional
@pytest.mark.parametrize("c", CATS)
def test_matches_published_list(c):
    ours, pub = E48["categories"][c]["individual"], OFF["categories"][c]
    assert len(ours) == len(pub)
    for r, p in zip(ours, pub):
        assert (r["rank"], r["name_zh"] or r["name_pt"], r["school_pt"]) == (p["p"], p["n"], p["a"])
        assert r["seconds"] == math.floor(p["t"] / 1000 + 1e-6)   # 大會成績紙印出的整秒
        assert r.get("precise", r["seconds"]) == pytest.approx(p["t"] / 1000)
        assert r["name_pt"]
        if p["id"]:
            assert r["pid"] == p["id"]
        else:
            assert r["pid"] == f"p48{c}{p['p']:03d}"


@provisional
def test_team_champions_and_scores():
    for t in OFF["teams"]:
        cat = E48["categories"][t["cat"]]
        assert cat["team_champion"]["school_pt"] == t["abbr"]
        ranks = sorted(r["rank"] for r in cat["individual"] if r["school_pt"] == t["abbr"])[:TEAM_N[t["cat"][1]]]
        assert sum(ranks) == t["score"], t


@provisional
def test_disqualified_runner_removed():
    """男B 第 5 名（IV）取消資格：完賽 49 人、名次連續、濠江團體 30 分（上面已核對）。"""
    mb = E48["categories"]["MB"]["individual"]
    assert [r["rank"] for r in mb] == list(range(1, 50))


@provisional
def test_enrich_is_stable_with_links(tmp_path):
    (tmp_path / "scripts").mkdir(); (tmp_path / "docs/data").mkdir(parents=True)
    for f in ("scripts/enrich.py", "scripts/links.json", "scripts/redactions.json", "scripts/overrides.json", "docs/data/results.json", "docs/data/race48.json"):
        shutil.copy(ROOT / f, tmp_path / f)
    subprocess.run([sys.executable, "-P", "-X", "utf8", "scripts/enrich.py", "docs/data/results.json", "review.csv"], cwd=tmp_path, check=True, capture_output=True)
    out = json.loads((tmp_path / "docs/data/results.json").read_text(encoding="utf-8"))
    assert out["data_version"] == DATA["data_version"] and out["person_count"] == DATA["person_count"]
    assert out["editions"] == DATA["editions"]


# ---------- verify48.compare ----------
def test_compare_identical():
    assert compare(E48["categories"], E48["categories"], DATA["schools"]) == []


def test_compare_reports_each_kind_of_difference():
    off = copy.deepcopy(E48["categories"])
    for c in off.values():   # 官方原檔沒有 pid；校名葡文欄是代碼
        for r in c["individual"]:
            r.pop("pid", None)
    ma, fb = off["MA"]["individual"], off["FB"]["individual"]
    ma[0]["name_zh"] = "改名測試"                       # 同校同成績 → 姓名寫法不同
    ma[0]["name_pt"] = "GOI MENG"
    ma[1]["rank"], ma[2]["rank"] = 3, 2                 # 名次對調
    removed = fb.pop()                                  # 官方少一人
    off["MC"]["individual"][4]["seconds"] += 1          # 成績不同
    off["FA"]["team_champion"] = None                   # 團體冠軍不同
    text = "\n".join(compare(off, E48["categories"], DATA["schools"]))
    assert "中文名 官方「改名測試」" in text
    assert text.count("名次 官方") == 2
    assert "FB 人數" in text and f"FB 只在暫錄名單：第{removed['rank']}名" in text
    assert "MC" in text and "成績 官方" in text
    assert "FA 團體冠軍：官方 未設" in text
    assert "MD" not in text
