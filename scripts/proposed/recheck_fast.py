#!/usr/bin/env python3
"""HUMAN TOOL. Listen again to batch 2 or batch 3 clips whose first answer is doubtful. Agents must never run it.

  python3 scripts/proposed/recheck_fast.py --list    # counts only
  python3 scripts/proposed/recheck_fast.py           # listen; same keys as label_fast.py; q stops, re-run resumes
  python3 scripts/proposed/recheck_fast.py --apply   # put the new answers into labels/labels.csv

  Add --batch3 to every command for batch 3 (same rule, own files labels/recheck3_*.csv).

A clip of the batch is re-checked, whatever its label was, if
  1. it was answered 3 seconds or less after the previous answer, or
  2. its label conflicts with the labels given to the same recording before the batch.
Clips from recordings where every earlier clip was rejected, and that were rejected again, are skipped.
The tool stays blind: it does not show the first answer. The rule is fixed here, not chosen per clip.
--apply first copies labels.csv to labels/labels_before_recheck_<time>.csv. Pass-2 rows never change.
"""
import csv, random, shutil, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import label_fast
from label_desk import GROUPS

B3 = "--batch3" in sys.argv
START, MAX_S = ("2026-12-28" if B3 else "2026-12-26"), 3  # batch 3 was labeled from 01:49 UTC on 28 December
NAME = "recheck3" if B3 else "recheck"
T = lambda r: datetime.strptime(r["labeled_at"], "%Y-%m-%dT%H:%M:%SZ")


def select():
    f = C.root() / "labels" / f"{NAME}_list.csv"
    if f.exists():  # fixed at the first run, so applying answers cannot change the selection
        return C.read_csv(f)
    clips = {r["clip_id"]: r for r in C.read_csv(C.p("clips"))}
    rows = [r for r in C.read_csv(C.p("labels")) if r["pass"] == "1"]
    before = defaultdict(set)
    for r in rows:
        if r["labeled_at"] < START:
            before[clips[r["clip_id"]]["candidate_id"]].add(r["label"])
    new = sorted((r for r in rows if r["labeled_at"] >= START), key=T)
    out, last = [], None
    for r in new:
        gap = (T(r) - last).total_seconds() if last else 999
        last = T(r)
        old = before.get(clips[r["clip_id"]]["candidate_id"], set())
        if old == {"reject"} and r["label"] == "reject":
            continue
        why = "conflict" if old and r["label"] not in old else "fast" if gap <= MAX_S else ""
        if why:
            out.append({"clip_id": r["clip_id"], "path": clips[r["clip_id"]]["path"], "pass": "1", "reason": why,
                        "instrument": clips[r["clip_id"]]["instrument"]})
    random.Random(C.cfg("pipeline")["seed"]).shuffle(out)
    return out


def main():
    lab = C.root() / "labels"
    todo, answers = select(), lab / f"{NAME}_answers.csv"
    done = {r["clip_id"] for r in C.read_csv(answers)}
    print(f"{len(todo)} clips to re-check: {dict(Counter(r['reason'] for r in todo))}; {len(done)} done")
    if "--list" in sys.argv:
        return
    if "--apply" in sys.argv:
        if {r["clip_id"] for r in todo} - done or not todo:
            sys.exit("Finish the re-check first.")
        ans = {r["clip_id"]: r for r in C.read_csv(answers)}
        rows = C.read_csv(C.p("labels"))
        shutil.copy2(C.p("labels"), lab / f"labels_before_recheck_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.csv")
        changed = 0
        for i, r in enumerate(rows):
            a = ans.get(r["clip_id"])
            if r["pass"] == "1" and a:
                changed += (a["label"], a["solo"], a["confident"]) != (r["label"], r["solo"], r["confident"])
                rows[i] = a
        C.write_csv(C.p("labels"), rows, C.schema("labels"))
        print(f"Applied {len(ans)} answers; {changed} changed the first label")
        return
    C.write_csv(lab / f"{NAME}_list.csv", todo, ["clip_id", "path", "pass", "reason", "instrument"])
    q = lab / f"{NAME}_queue.csv"
    C.PATHS["queue"], C.PATHS["labels"] = f"labels/{NAME}_queue.csv", f"labels/{NAME}_answers.csv"
    for g in GROUPS:
        part = [r for r in todo if r["instrument"] in g]
        left = lambda: {r["clip_id"] for r in part} - {r["clip_id"] for r in C.read_csv(answers)}
        if not left():
            continue
        C.write_csv(q, part, C.schema("queue"))
        print(f"\n=== {' + '.join(g)}: {len(left())} clips")
        label_fast.main()
        if left():
            print("\nStopped. Run the same command to continue.")
            return
    print("\nRe-check finished. Now run it again with --apply")


if __name__ == "__main__":
    main()
