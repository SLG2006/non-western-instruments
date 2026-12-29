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
