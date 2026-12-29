#!/usr/bin/env python3
"""HUMAN-RUN. Give every clip a plain PCM header, so any Python version can read it.

  python3 scripts/proposed/fix_wav_headers.py --dry-run
  python3 scripts/proposed/fix_wav_headers.py

The audio samples do not change, so labels and results stay valid. File checksums do change, so the
script updates sha256 in data/clips_manifest.csv and in the cached model features. Safe to re-run, and
safe for a collaborator whose audio copy is older than the manifest: the result is the same file.
Do not run it while clip.py is running.
"""
import argparse, hashlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C
from wav_header import plain_pcm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    rows, todo, absent = C.read_csv(C.p("clips")), [], 0
    for r in rows:
        p = C.root() / r["path"]
        if not p.is_file():
            absent += 1
            continue
        old = p.read_bytes()
        new = plain_pcm(old)
        if new is None:
            continue
        if r["sha256"] not in (sha(old), sha(new)):
            sys.exit(f"{r['clip_id']}: the file does not match the manifest. Nothing changed.")
        todo.append((r, p, sha(old), sha(new)))
    print(f"{len(todo)} clips need a new header" + (f"; {absent} audio files are not on this machine" if absent else ""))
    if a.dry_run or not todo:
        return
    cached = 0
    for r, _, old, new in todo:
        for f in (C.root() / "data" / "features").glob(f"*/*/{r['clip_id']}.npz"):
            import numpy as np
            with np.load(f) as z:
                d = {k: z[k] for k in z.files}
            if str(d["clip_sha256"]) == old:
                d["clip_sha256"] = new
                tmp = f.with_name(f".{r['clip_id']}.tmp.npz")
                np.savez(tmp, **d)
                tmp.replace(f)
                cached += 1
        r["sha256"] = new
    C.write_csv(C.p("clips"), rows, C.schema("clips"))
    for _, p, _, _ in todo:
        tmp = p.with_name(p.name + ".part")
        tmp.write_bytes(plain_pcm(p.read_bytes()))
        tmp.replace(p)
    print(f"Fixed {len(todo)} clips; updated the manifest and {cached} cached feature files")


if __name__ == "__main__":
    main()
