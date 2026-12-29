#!/usr/bin/env python3
"""Import recordings that do not come from Freesound or Commons: Zenodo datasets and musicians.

  python3 scripts/proposed/import_external.py scan pipaset --source zenodo --instrument pipa \
      --record https://zenodo.org/records/6760047 --license https://creativecommons.org/licenses/by/4.0/
  python3 scripts/proposed/import_external.py scan field1 --source musician --instrument quena
  python3 scripts/proposed/import_external.py import pipaset

scan    lists every audio file in data/external/<batch>/files/ in data/external/<batch>/recordings.csv.
        Nothing is selected. The human sets use=y and fills in performer and title.
import  checks every use=y row, then copies the audio to data/raw/<source>/ and adds the rows to
        data/candidates/<instrument>.csv. If any row fails, nothing is written.
Then run curate.py, clip.py and label_desk.py as usual: same caps, same clip rule, same blind queue.

performer is the split group, so it must name the player. If a dataset does not say who plays, write
the dataset name: all its clips then count as ONE source (at most 12 clips) and stay on one side of
the split. Name unnamed musicians "Anonymous 01", "Anonymous 02".

Musicians also need a row in data/external/<batch>/consents.csv with columns
performer,license_url,consent_date,consent_text (their written reply, copied exactly).
data/external/ is git-ignored: consent replies never reach the public repo. The performer name does.
"""
import argparse, csv, hashlib, re, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C

AUDIO = {".wav", ".flac", ".mp3", ".ogg", ".opus", ".m4a", ".aac", ".aif", ".aiff"}
SHEET = ["use", "file", "instrument", "performer", "title", "source", "record_url", "license_url", "duration_s", "sha256"]
PREFIX = {"zenodo": "zn", "musician": "mu", "dataset": "ds"}


def folder(batch):
    if not re.fullmatch(r"[a-z0-9_-]+", batch):
        sys.exit("batch name: lowercase letters, digits, - and _ only")
    return C.root() / "data" / "external" / batch


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def scan(a):
    d = folder(a.batch)
    sheet = d / "recordings.csv"
    if sheet.exists():
        sys.exit(f"{sheet} exists; it may hold your choices, so it is not overwritten")
    files = sorted(p for p in (d / "files").rglob("*") if p.is_file() and p.suffix.lower() in AUDIO
                   and not p.name.startswith("._"))
    if not files:
        sys.exit(f"no audio files under {d / 'files'}")
    rows, seen, dup, short = [], set(), 0, 0
    for p in files:
        h, dur = sha(p), duration(p)
        if h in seen:
            dup += 1
            continue
        seen.add(h)
        if dur < C.cfg("pipeline")["min_source_seconds"]:
            short += 1
            continue
        rows.append({"use": "n", "file": p.relative_to(d / "files").as_posix(), "instrument": a.instrument,
                     "performer": "", "title": p.stem, "source": a.source, "record_url": a.record,
                     "license_url": a.license, "duration_s": f"{dur:.2f}", "sha256": h})
    C.write_csv(sheet, rows, SHEET)
    print(f"{len(rows)} recordings listed; skipped {short} too short and {dup} exact duplicates\n{sheet}")
    print("Next: listen, set use=y on the ones to keep, fill in performer and title, then run import.")


def do_import(a):
    d, inst, lic, pc = folder(a.batch), C.instruments(), C.cfg("licenses"), C.cfg("pipeline")
    rows = [r for r in C.read_csv(d / "recordings.csv") if r["use"].strip().lower() == "y"]
    if not rows:
        sys.exit("no rows with use=y in recordings.csv")
    consents = {r["performer"].strip().lower(): r for r in C.read_csv(d / "consents.csv")}
    now, errors, plan, ids = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), [], [], {}
    known = {r["candidate_id"]: f.stem for f in C.p("candidates_dir").glob("*.csv") for r in C.read_csv(f)}
    base = (d / "files").resolve()
    for r in rows:
        bad = lambda m: errors.append(f"{r['file']}: {m}")
        src, who, code = r["source"], C.clean(r["performer"], 100), C.normalize_license(r["license_url"])
        p = (base / r["file"]).resolve()
        if base not in p.parents or not p.is_file():
            bad("file not found in this batch"); continue
        if src not in PREFIX:
            bad(f"source must be one of {sorted(PREFIX)}"); continue
        if r["instrument"] not in inst:
            bad(f"unknown instrument {r['instrument']!r}"); continue
        if not who:
            bad("performer is empty (needed for the split)")
        if code not in lic["accept"] + lic.get("evaluation_only", []):
            bad(f"license {code!r} is not accepted")
        h, dur = sha(p), duration(p)
        if h != r["sha256"]:
            bad("file changed since the scan")
        if not pc["min_source_seconds"] <= dur <= pc["max_source_seconds"]:
            bad(f"length {dur:.1f}s is outside {pc['min_source_seconds']} to {pc['max_source_seconds']}s")
        cid = f"{PREFIX[src]}:{int(h[:12], 16)}"  # from the audio itself, so a re-import cannot duplicate it
        if cid in ids:
            bad(f"same audio as {ids[cid]}")
        ids[cid] = r["file"]
        if known.get(cid, r["instrument"]) != r["instrument"]:
            bad(f"already imported under {known[cid]}")
        if src == "zenodo":
            u = urlparse(r["record_url"])
            if u.scheme != "https" or u.hostname != "zenodo.org" or not re.match(r"^/records?/\d+", u.path):
                bad("record_url must be the https://zenodo.org/records/<number> page")
            page = r["record_url"]
            # Names the file inside the record. clip.py reads the local copy and never fetches it.
            dl = f"{page.rstrip('/')}/files/{quote(r['file'])}"
        elif src == "dataset":
            u = urlparse(r["record_url"])
            if u.scheme != "https" or u.hostname != "github.com" or not re.match(r"^/[\w.-]+/[\w.-]+$", u.path):
                bad("record_url must be the https://github.com/<owner>/<repo> page")
            page = r["record_url"]
            dl = f"{page}/{quote(r['file'])}"  # a name, not a real link: clip.py reads the local copy
        else:
            k = consents.get(r["performer"].strip().lower())
            if not k:
                bad("no row for this performer in consents.csv")
            elif not k["consent_date"].strip() or len(k["consent_text"].strip()) < 20:
                bad("consent_date or consent_text is missing in consents.csv")
            elif C.normalize_license(k["license_url"]) != code:
                bad("license differs from the one in consents.csv")
            page, dl = f"consent:{cid}", f"consent:{cid}/audio{p.suffix.lower()}"
        plan.append((p, h, C.root() / "data" / "raw" / src / (cid.replace(":", "") + p.suffix.lower()), {
            "candidate_id": cid, "source": src, "source_url": page, "title": C.clean(r["title"], 200) or p.stem,
            "uploader": who, "license_raw": r["license_url"], "license_code": code, "duration_s": f"{dur:.2f}",
            "instrument": r["instrument"], "query": f"import:{a.batch}", "tags": "", "description": "",
            "download_url": dl, "retrieved_at": now, "gen_ai_preference": ""}))
    if errors:
        print("Nothing imported. Fix these rows:")
        sys.exit("\n".join("  " + e for e in errors))
    added = 0
    for p, h, dst, row in plan:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():  # data/raw/ is immutable: never overwrite
            tmp = dst.with_name(dst.name + ".part")
            shutil.copyfile(p, tmp)
            tmp.replace(dst)
        elif sha(dst) != h:
            sys.exit(f"{dst} already exists with different audio")
        f = C.p("candidates_dir") / f"{row['instrument']}.csv"
        have = {r["candidate_id"]: r for r in C.read_csv(f)}
        if row["candidate_id"] not in have:
            have[row["candidate_id"]] = row
            C.write_csv(f, [have[k] for k in sorted(have)], C.schema("candidates"))
            added += 1
    print(f"{added} new recordings added, {len(plan) - added} already there; "
          f"{len({x[3]['uploader'].lower() for x in plan})} performers")
    print("Next: scripts/curate.py, scripts/clip.py --instrument <name>, scripts/label_desk.py next")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("batch")
    s.add_argument("--source", choices=sorted(PREFIX), required=True)
    s.add_argument("--instrument", default="")
    s.add_argument("--record", default="")
    s.add_argument("--license", default="")
    i = sub.add_parser("import")
    i.add_argument("batch")
    a = ap.parse_args()
    scan(a) if a.cmd == "scan" else do_import(a)
