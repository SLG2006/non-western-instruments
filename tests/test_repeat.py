"""Repeated uploader splits: the rules hold, splits differ, and a clean signal is recovered."""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import test2_repeat as R  # noqa: E402

CL = ["erhu", "violin", "oud"]


def data():
    rows = [{"clip_id": f"{c}{u}_{j}", "instrument": c, "source_group": f"g{c}{u}"} for c in CL for u in range(8) for j in range(4)]
    rows += [{"clip_id": f"pipa{j}", "instrument": "pipa", "source_group": "gp"} for j in range(9)]
    return rows, {r["clip_id"]: r["instrument"] for r in rows}


def test_splits_follow_the_rules():
    rows, cut = data()
    classes, splits, _ = R.make_splits(rows, cut, 12, 13)
    assert classes == sorted(CL)  # pipa has fewer than 20 clips
    assert len({frozenset(r["source_group"] for r in s if r["split"] == "test") for s in splits}) == 12
    for s in splits:
        side, n, ups = defaultdict(set), defaultdict(int), defaultdict(set)
        for r in s:
            side[r["source_group"]].add(r["split"])
            n[r["instrument"], r["split"]] += 1
            ups[r["instrument"], r["split"]].add(r["source_group"])
        assert all(len(v) == 1 for v in side.values())
        assert all(n[c, "train"] >= 10 and n[c, "test"] >= 5 for c in CL)
        assert all(len(v) >= 2 for v in ups.values())
    assert R.make_splits(rows, cut, 12, 13)[1] == splits  # same seed, same splits


def test_separable_classes_score_one_and_gap_is_zero():
    rows, cut = data()
    classes, splits, _ = R.make_splits(rows, cut, 3, 13)
    rng = np.random.default_rng(0)
    emb = {r["clip_id"]: np.eye(len(classes))[classes.index(r["instrument"])] * 10 + rng.normal(0, .1, 3)
           for r in splits[0]}
    res, _ = R.evaluate(splits, classes, emb, 13, impl="numpy", workers=1)
    p = res["joint"]["10"]["per_class"]
    assert p["erhu"]["recall"]["mean"] == 1 and p["erhu"]["cousin"] == "violin" and p["erhu"]["gap"]["mean"] == 0
