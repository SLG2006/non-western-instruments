"""Batch 3: more clips only where the ear approved, loops once, evaluation-only audio never released."""
import csv, json, subprocess, sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
import common as C  # noqa: E402
import clip, curate, scout  # noqa: E402
from conftest import cand, make_raw, write_candidates  # noqa: E402
from test_external_sources import project  # noqa: E402,F401


def config(proj, name, **changes):
    f = proj / "config" / f"{name}.json"
    f.write_text(json.dumps({**json.loads(f.read_text()), **changes}))


def counts():
    n = {}
    for r in C.read_csv(C.p("clips")):
        n[r["candidate_id"]] = n.get(r["candidate_id"], 0) + 1
    return n


def label(answers):
    C.write_csv(C.p("labels"), [{"clip_id": r["clip_id"], "pass": "1", "label": answers[r["candidate_id"]],
                                 "solo": "y", "confident": "y", "note": "", "labeled_at": "t"}
                                for r in C.read_csv(C.p("clips"))], C.schema("labels"))


def test_by_ear(proj):
    config(proj, "pipeline", max_clips_per_source=6, reject_tags=[], loop_tags=["loop"])
    rows = [cand(1, uploader="a"), cand(2, uploader="b"), {**cand(3, uploader="c"), "tags": "erhu loop"}]
    write_candidates(proj, rows)
    curate.main()
    for r in rows:
        make_raw(proj, r, 300 + 50 * int(r["candidate_id"][3:]), 45)
    go = lambda *x: clip.main(["--instrument", "erhu", "--by-ear", *x])
    go("--max-new", "2")
    assert counts() == {"fs:1": 1, "fs:2": 1}  # one clip each, and the limit on new recordings holds
    label({"fs:1": "erhu", "fs:2": "reject"})
    go()
    assert counts() == {"fs:1": 4, "fs:2": 1, "fs:3": 1}  # 45 s has 4 windows; rejected stays; loop once
    label({"fs:1": "erhu", "fs:2": "reject", "fs:3": "erhu"})
    go()
    assert counts() == {"fs:1": 4, "fs:2": 1, "fs:3": 1}


def test_new_uploaders_first():
    rows = [{"candidate_id": f"fs:{i}", "source_group": g} for i, g in enumerate("abc")]
    assert [r["source_group"] for r in clip.round_robin(rows, known={"a"})] == ["b", "c", "a"]


def test_new_search_never_moves_a_cut_recording(proj):
    write_candidates(proj, [cand(1, "ney")])
    C.write_csv(C.p("clips"), [{"clip_id": "ney_fs1_0", "candidate_id": "fs:1", "instrument": "ney"}], C.schema("clips"))
    write_candidates(proj, [cand(1, "dizi")])  # dizi comes first in the alphabet
    curate.main()
    assert [r["instrument"] for r in C.read_csv(C.p("approved"))] == ["ney"]


def test_changed_ai_preference_is_reported_not_applied(proj, capsys):
    C.write_csv(C.p("clips"), [{"clip_id": "erhu_fs1_0", "candidate_id": "fs:1"}], C.schema("clips"))
    write_candidates(proj, [{**cand(1), "gen_ai_preference": "x"}, {**cand(2), "gen_ai_preference": "x"}])
    scout.merge_write("erhu", [{**cand(i), "gen_ai_preference": "no-gen-ai"} for i in (1, 2)])
    assert [r["gen_ai_preference"] for r in C.read_csv(C.p("candidates_dir") / "erhu.csv")] == ["x", "no-gen-ai"]
    assert "fs:1" in capsys.readouterr().out


def test_evaluation_only_is_never_released(project):  # noqa: F811
    import build_release, dataset_table
    config(project, "licenses", evaluation_only=["evaluation-only"])
    rows = C.read_csv(C.p("clips"))
    rows[0]["license_code"] = "evaluation-only"
    C.write_csv(C.p("clips"), rows, C.schema("clips"))
    build_release.build("9.9.9")
    out = project / "data" / "release" / "nwi-solo-v9.9.9"
    assert len(list(out.rglob("*.wav"))) == 2 and not list(out.rglob("erhu*.wav"))
    for name in ("labels_pass1.csv", "splits.csv"):
        got = {r["clip_id"]: r["audio_released"] for r in csv.DictReader(open(out / name))}
        assert got[rows[0]["clip_id"]] == "no" and list(got.values()).count("yes") == 2
    assert sum(r["evaluation_only"] for r in dataset_table.build()) == 1


@pytest.mark.skipif("evaluation_only" not in C.cfg("licenses"), reason="batch 3 rules not applied yet")
def test_chmusic_import_passes_the_gate(proj):
    import validate
    d = proj / "data" / "external" / "chmusic" / "files" / "ChMusic"
    d.mkdir(parents=True)
    for n in range(1, 12):
        for k in range(1, 6):
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
                            f"sine=frequency={100 * n + 10 * k}:duration=25", str(d / f"{n}.{k}.wav")], check=True)
    for cmd in (["chmusic_sheet.py"], ["import_external.py", "import", "chmusic"]):
        subprocess.run([sys.executable, str(REPO / "scripts" / "proposed" / cmd[0]), *cmd[1:]], check=True)
    curate.main()
    clip.main(["--instrument", "all", "--by-ear"])
    ok, rep = validate.run(["candidates", "approved", "clips"])
    assert ok, rep.errors
    got = C.read_csv(C.p("clips"))
    assert len(got) == 20 and {r["source_group"] for r in got} == {"dataset:chmusic"}
    assert {r["license_code"] for r in got} == {"evaluation-only"}


def test_rejected_clips_do_not_use_up_the_uploader_cap(proj):
    config(proj, "pipeline", max_clips_per_group=2, group_cap_skips_rejected=True, reject_tags=[])
    rows = [cand(i, uploader="a") for i in (1, 2, 3, 4)]
    write_candidates(proj, rows)
    curate.main()
    for r in rows:
        make_raw(proj, r, 300 + 50 * int(r["candidate_id"][3:]), 8)
    go = lambda: clip.main(["--instrument", "erhu", "--by-ear"])
    go()
    go()
    assert counts() == {"fs:1": 1, "fs:2": 1}  # unheard clips count
    label({"fs:1": "erhu", "fs:2": "reject"})
    go()
    assert counts() == {"fs:1": 1, "fs:2": 1, "fs:3": 1}  # one place came free, not two
    if C.cfg("licenses").get("evaluation_only"):  # the gate agrees once the rules are applied
        import validate
        assert validate.run(["clips"])[0], validate.run(["clips"])[1].errors


def test_subsets(project):  # noqa: F811
    import eval_common as E
    config(project, "pipeline", loop_tags=["loop"])
    rows = C.read_csv(C.p("clips"))
    rows[0]["license_code"] = "evaluation-only"
    C.write_csv(C.p("clips"), rows, C.schema("clips"))
    for name in ("erhu", "pipa", "quena"):
        g = C.p("candidates_dir") / f"{name}.csv"
        C.write_csv(g, [{**r, "tags": "flute loop" if name == "quena" else ""} for r in C.read_csv(g)], C.schema("candidates"))
    ids = {r["clip_id"] for r in rows}
    assert ids - E.in_subset(ids, "released") == {"erhu_fs1_0"}
    assert ids - E.in_subset(ids, "no-loops") == {"quena_mu3_0"}
