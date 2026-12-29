"""Listening study: repeats are far apart and clips of one recording never follow each other."""
import random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "annotation"))
import build_site as B  # noqa: E402


def test_order():
    man = {f"c{i}": {"candidate_id": f"r{i // 3}"} for i in range(90)}
    seq = B.ordered([(c, "questioned") for c in man], man, random.Random(1))
    at = {}
    for i, (c, _) in enumerate(seq):
        at.setdefault(c, []).append(i)
    twice = [v for v in at.values() if len(v) == 2]
    assert len(seq) == 98 and len(at) == 90 and len(twice) == B.N_REP
    assert all(b - a >= B.GAP for a, b in twice)


def test_every_instrument_has_a_name_and_a_definition():
    import json
    text = json.loads((B.HERE / "text.json").read_text(encoding="utf-8"))
    assert text["en"]["ui"].keys() == text["es"]["ui"].keys()
    for lang, own in B.SETS.values():
        assert set(text[lang]["names"]) == set(B.C.instruments()) and set(own) <= set(text[lang]["desc"])
    assert {i for _, own, *_ in B.EXTRA.values() for i in own or []} <= set(text["en"]["desc"])
    x = text["cross"]
    assert sorted(i for _, _, items in x["groups"] for i in items) == sorted(i for _, own in B.SETS.values() for i in own)
    assert len(set(x["keys"])) == 14


def test_fourth_set():
    ins = [i for _, own in B.SETS.values() for i in own]
    key = [{"clip_id": f"u{i}{n}", "role": "unquestioned", "first_label": i, "found_under": i} for i in ins for n in range(7)]
    key += [{"clip_id": f"x{n}", "role": "questioned", "first_label": "guzheng", "found_under": "qanun"} for n in range(34)]
    key += [{"clip_id": f"y{n}", "role": "questioned", "first_label": "oud", "found_under": "sitar"} for n in range(20)]
    key += [{"clip_id": f"z{n}", "role": "rejected", "first_label": "reject", "found_under": "oud"} for n in range(9)]
    items, _ = B.cross_sample(key, random.Random(1))
    assert len(items) == len({c for c, _ in items}) == 86 and sum(c[0] == "x" for c, _ in items) == 34
