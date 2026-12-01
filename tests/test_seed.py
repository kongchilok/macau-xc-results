"""熱門人氣學生編號名單：產生工具，以及名單是否涵蓋歷屆成績內所有運動員。"""
import copy, json, pathlib, re, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from seed_pids import PID, build, main, pids  # noqa: E402

DATA = json.loads((ROOT / "docs/data/results.json").read_text(encoding="utf-8"))
SEED = (ROOT / "supabase/002_seed_pids.sql").read_text(encoding="utf-8")
PROVISIONAL = any(e.get("provisional") for e in DATA["editions"])


def official():
    data = copy.deepcopy(DATA)
    for e in data["editions"]:
        e.pop("provisional", None)
    return data


def test_build_lists_every_pid_once():
    sql = build(official())
    listed = re.findall(r"\('([^']+)'\)", sql)
    assert listed == pids(DATA)
    assert f"（{len(listed)} 人" in sql
    assert sql.endswith("')\non conflict (pid) do nothing;\n")


def test_build_only_inserts():
    sql = "\n".join(l for l in build(official()).splitlines() if not l.startswith("--"))
    assert sql.count(";") == 1
    assert not re.search(r"\b(delete|truncate|drop|update|alter)\b", sql, re.I)


def test_pattern_matches_database_constraint():
    schema = (ROOT / "supabase/001_xc_views.sql").read_text(encoding="utf-8")
    assert f"'^{PID.pattern}$'" in schema


def test_build_refuses_provisional():
    data = official()
    data["editions"][-1]["provisional"] = True
    with pytest.raises(SystemExit, match="暫錄"):
        build(data)


def test_build_refuses_bad_pid():
    data = official()
    data["editions"][0]["categories"]["MA"]["individual"][0]["pid"] = "p00001"
    with pytest.raises(SystemExit, match="格式"):
        build(data)


def test_main_writes_file_and_leaves_it_alone_when_refused(tmp_path):
    src, out = tmp_path / "results.json", tmp_path / "seed.sql"
    src.write_text(json.dumps(official(), ensure_ascii=False), encoding="utf-8")
    main(src, out)
    assert out.read_bytes() == build(official()).encode("utf-8")
    bad = official()
    bad["editions"][-1]["provisional"] = True
    src.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit):
        main(src, out)
    assert out.read_bytes() == build(official()).encode("utf-8")


@pytest.mark.skipif(PROVISIONAL, reason="仍有暫錄成績，名單待核對後產生")
def test_seed_covers_all_results():
    missing = set(pids(DATA)) - set(PID.findall(SEED))
    assert not missing, f"{len(missing)} 個編號未在 002_seed_pids.sql，請執行 scripts/seed_pids.py"
