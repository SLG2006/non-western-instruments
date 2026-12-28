#!/usr/bin/env python3
"""Test 2 repeated over many uploader splits.

  .venv/bin/python src/test2_repeat.py run [--splits 20] [--only released]     # both models, same splits
  .venv/bin/python src/test2_repeat.py report <panns.json> <beats.json>

Why: with few uploaders per instrument, one train/test split can change a score a lot. Here the split
itself is redrawn. Rules fixed on 2026-12-27, before any result:
  - Classes: every instrument with >= 20 usable clips. The set is the same in every split.
  - A split assigns whole uploaders to train or test. Uploaders come in random order and each goes to the
    side that keeps the instruments balanced (same cost as scripts/make_splits.py).
  - A split is kept only if every class has >= 10 train and >= 5 test clips, from >= 2 uploaders per side.
    Kept splits are all different. The number of rejected tries is recorded.
  - Probe, k and draws are those of src/test2_probe.py (k = 1, 5, 10; 10 draws).
Reported per instrument: mean over splits, sd over splits, lowest and highest split; and the gap to the
Western cousin computed inside each split. The splits share clips, so they are not independent samples:
the spread shows how much the split matters. It is not a confidence interval or a significance test.
"""
import argparse, csv, json, random, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_common as E  # noqa: E402
from eval_common import C  # noqa: E402
import features as F  # noqa: E402
import test2_probe as T  # noqa: E402

MIN_CLIPS, MIN_TRAIN, MIN_TEST, MIN_GROUPS = 20, 10, 5, 2
KS = (1, 5, 10)
MAX_TRIES = 200000


def class_set(rows):
    n = Counter(r["instrument"] for r in rows)
    return sorted(c for c, v in n.items() if v >= MIN_CLIPS)


def one_split(groups, rng):
    """groups: uploader -> Counter of classes and (class, searched-as) pairs. Returns uploader -> side."""
    order = sorted(groups)
    rng.shuffle(order)
    count, side_of = {"train": Counter(), "test": Counter()}, {}
    for g in order:
        cost = {s: sum(abs(count[s][i] + groups[g][i] - count[o][i]) for i in groups[g])
                for s, o in (("train", "test"), ("test", "train"))}
        side = min(cost, key=cost.get) if cost["train"] != cost["test"] else rng.choice(["train", "test"])
        side_of[g] = side
        count[side].update(groups[g])
    return side_of


def make_splits(rows, cut, n, seed):
    """n different splits that meet the rules, and how many tries were rejected."""
    classes = class_set(rows)
    rows = [r for r in rows if r["instrument"] in classes]
    groups = defaultdict(Counter)
    for r in rows:
        groups[r["source_group"]].update([r["instrument"], (r["instrument"], cut[r["clip_id"]])])
    rng, out, seen, rejected = random.Random(seed), [], set(), 0
    while len(out) < n:
        if rejected > MAX_TRIES:
            raise SystemExit(f"only {len(out)} splits meet the rules after {rejected} tries")
        side = one_split(groups, rng)
        clips, ups = Counter(), defaultdict(set)
        for r in rows:
            s = side[r["source_group"]]
            clips[r["instrument"], s] += 1
            ups[r["instrument"], s].add(r["source_group"])
        good = all(clips[c, "train"] >= MIN_TRAIN and clips[c, "test"] >= MIN_TEST
                   and min(len(ups[c, "train"]), len(ups[c, "test"])) >= MIN_GROUPS for c in classes)
        test = frozenset(g for g, s in side.items() if s == "test")
        if not good or test in seen:
            rejected += 1
            continue
        seen.add(test)
        out.append([{**r, "split": side[r["source_group"]]} for r in rows])
    return classes, out, rejected


def _job(a):
    split, emb, seed, impl, probes = a
    T.BOOT_REPS = 1  # the per-split bootstrap is not used here
    res = {}
    for name, classes in probes.items():
        for k in KS:
            r = T.run_probe(classes, k, split, emb, seed, T.DRAWS, impl)
            if r["missing"]:
                raise SystemExit(f"{name} k={k}: {r['missing']}")
            res[f"{name}|{k}"] = {"recall": {c: v["recall_mean"] for c, v in r["per_class"].items()},
                                  "confusion": r["confusion_summed_over_draws"], "impl": r["probe_impl"]}
    return res


def summarize(values):
    v = np.array(values, dtype=float)
    return {"mean": float(v.mean()), "sd": float(v.std(ddof=1)), "min": float(v.min()), "max": float(v.max()),
            "per_split": [round(float(x), 4) for x in v]}


def evaluate(splits, classes, emb, seed, impl="sklearn", workers=4):
    probes = {"joint": classes, **T.family_probes(classes)}
    jobs = [(s, emb, seed, impl, probes) for s in splits]
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            got = list(ex.map(_job, jobs))
    else:
        got = [_job(j) for j in jobs]
    ins, out = C.instruments(), {}
    for name, cl in probes.items():
        out[name] = {}
        for k in KS:
            rec = [g[f"{name}|{k}"]["recall"] for g in got]
            per = {c: {"recall": summarize([r[c] for r in rec])} for c in cl}
            for c in cl:
                cz = ins[c]["cousin"]
                if cz in cl:
                    gap = [r[c] - r[cz] for r in rec]
                    per[c].update(cousin=cz, gap=summarize(gap), splits_at_or_above_cousin=sum(x >= 0 for x in gap))
            conf = sum(np.array(g[f"{name}|{k}"]["confusion"]["matrix"]) for g in got)
            out[name][str(k)] = {"chance": 1 / len(cl), "per_class": per,
                                 "confusion": {"order": got[0][f"{name}|{k}"]["confusion"]["order"], "matrix": conf.tolist()}}
    return out, got[0][f"joint|{KS[0]}"]["impl"]


def run(n, allow_dirty=False, workers=4, only=None):
    warnings, prov = E.require_gates(), E.dataset_commit()
    if prov["dataset_dirty"] and not allow_dirty:
        raise SystemExit("manifest/label/split files have uncommitted changes; commit them first (or --allow-dirty)")
    rows = C.read_csv(C.p("splits"))
    usable = E.usable_labels()
    if {r["clip_id"]: r["instrument"] for r in rows} != usable:
        raise SystemExit("data/splits.csv does not match the usable labels; rerun scripts/make_splits.py")
    if only:
        keep = E.in_subset(usable, only)
        rows = [r for r in rows if r["clip_id"] in keep]
    cut = {r["clip_id"]: r["instrument"] for r in C.read_csv(C.p("clips"))}
    seed = C.cfg("pipeline")["seed"]
    classes, splits, rejected = make_splits(rows, cut, n, seed)
    print(f"{len(classes)} classes, {n} splits kept, {rejected} tries rejected")
    ids = [r["clip_id"] for r in splits[0]]
    import sklearn
    files = []
    for model in E.MODELS:
        meta, _, X, _ = F.load_features(F.find_features_dir(model), ids)
        res, impl = evaluate(splits, classes, dict(zip(ids, X)), seed, workers=workers)
        files.append(E.write_result("test2_repeat" + (f"_{only}" if only else ""), model, {
            "experiment": "test2_repeated_splits" + (f"_{only}" if only else ""), "model": model, "checkpoint_sha256": meta["checkpoint_sha256"],
            "checkpoint_name": meta["checkpoint_name"], "seed": seed, **prov,
            "code_sha256": {f: E.sha256_file(Path(__file__).with_name(f)) for f in ("test2_repeat.py", "test2_probe.py")},
            "dataset_files_sha256": E.file_hashes(), "created_at": E.now(), "n_clips": len(ids), "features_meta": meta,
            "gate_warnings": warnings,
            "settings": {"only": only, "splits": n, "ks": list(KS), "draws": T.DRAWS, "C": T.PROBE_C, "probe_impl": impl,
                         "sklearn": sklearn.__version__, "min_clips": MIN_CLIPS, "min_train": MIN_TRAIN,
                         "min_test": MIN_TEST, "min_groups_per_side": MIN_GROUPS, "rejected_tries": rejected,
                         "spread": "over splits that share clips; not a confidence interval"},
            "metrics": {"classes": classes, "results": res,
                        "test_groups_per_split": [sorted({r["source_group"] for r in s if r["split"] == "test"}) for s in splits],
                        "split_counts": [T.split_counts(s) for s in splits],
                        "split_composition_by_cut_instrument": [T.split_composition(s, cut) for s in splits]}}))
    report(files, only=only)


def report(paths, k="10", only=None):
    runs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    ins, d = C.instruments(), C.root() / "results" / "figures"
    d.mkdir(parents=True, exist_ok=True)
    stem = "test2_repeat" + (f"_{only}" if only else "")
    md, table = [], []
    for run_ in runs:
        J = run_["metrics"]["results"]["joint"][k]
        md += [f"### {run_['model']}: recall at k = {k}, {run_['settings']['splits']} uploader splits, "
               f"{len(run_['metrics']['classes'])} classes, chance {J['chance']:.2f}", "",
               "| instrument | mean | sd over splits | lowest to highest | cousin | mean gap | sd of gap | splits at or above cousin |",
               "|---|---|---|---|---|---|---|---|"]
        for trad in E.TRADITION_ORDER:
            for c in [c for c in run_["metrics"]["classes"] if ins[c]["group"] == trad]:
                v, r = J["per_class"][c], J["per_class"][c]["recall"]
                g = v.get("gap")
                md.append(f"| {c} | {r['mean']:.2f} | {r['sd']:.2f} | {r['min']:.2f} to {r['max']:.2f} | "
                          + (f"{v['cousin']} | {g['mean']:+.2f} | {g['sd']:.2f} | {v['splits_at_or_above_cousin']} of {run_['settings']['splits']} |"
                             if g else "- | - | - | - |"))
                table.append({"model": run_["model"], "instrument": c, "k": k, "recall_mean": round(r["mean"], 4),
                              "recall_sd_splits": round(r["sd"], 4), "recall_min": round(r["min"], 4), "recall_max": round(r["max"], 4),
                              "cousin": v.get("cousin", ""), "gap_mean": round(g["mean"], 4) if g else "",
                              "gap_sd_splits": round(g["sd"], 4) if g else "",
                              "splits_at_or_above_cousin": v.get("splits_at_or_above_cousin", "")})
        md.append("")
    md += ["Spread is over train/test splits that share clips. It is not a confidence interval.", "",
           "Sources: " + ", ".join(Path(p).name for p in paths)]
    (d / f"{stem}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with open(d / f"{stem}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(table[0]))
        w.writeheader()
        w.writerows(table)
    print("\n".join(md))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = [c for t in E.TRADITION_ORDER for c in runs[0]["metrics"]["classes"]
             if ins[c]["group"] == t and "gap" in runs[0]["metrics"]["results"]["joint"][k]["per_class"][c]]
    fig, axes = plt.subplots(1, len(runs), figsize=(5.2 * len(runs), 0.42 * len(names) + 1.7), sharey=True, sharex=True, squeeze=False)
    for ax, run_ in zip(axes[0], runs):
        P = run_["metrics"]["results"]["joint"][k]["per_class"]
        for y, c in enumerate(names):
            g = P[c]["gap"]
            ax.plot(g["per_split"], [y] * len(g["per_split"]), "o", ms=5, color="#2a78d6", alpha=0.28, mew=0)
            ax.plot([g["mean"]], [y], "D", ms=7, color="#0b0b0b", mec="white")
        ax.axvline(0, color="#52514e", lw=1.2, ls="--")
        ax.set_title({"panns_cnn14": "PANNs CNN14", "beats": "BEATs"}[run_["model"]], fontsize=11)
        ax.set_xlabel("recall minus Western cousin's recall")
        ax.grid(axis="x", color="#e4e3df", lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0][0].set_yticks(range(len(names)))
    axes[0][0].set_yticklabels([f"{c} vs {ins[c]['cousin'].replace('_', ' ')}" + (" †" if ins[c]["cousin"] == "flute" else "") for c in names])
    axes[0][0].invert_yaxis()
    fig.text(0.01, 0.01, f"Each dot is one uploader split ({runs[0]['settings']['splits']}), k = {k}; diamond = mean. Right of the line: "
             "the instrument beats its cousin. † flute includes many dizi uploads.", fontsize=8, color="#52514e")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    for ext in ("png", "pdf"):
        fig.savefig(d / f"{stem}.{ext}", dpi=180)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--splits", type=int, default=20)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--only", choices=E.SUBSETS)
    r.add_argument("--allow-dirty", action="store_true")
    q = sub.add_parser("report")
    q.add_argument("files", nargs="+")
    a = ap.parse_args()
    run(a.splits, a.allow_dirty, a.workers, a.only) if a.cmd == "run" else report(a.files)
