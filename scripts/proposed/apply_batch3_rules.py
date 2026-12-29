#!/usr/bin/env python3
"""HUMAN-RUN edit of the gate files for batch 3 (batch3.sh calls it). Read it first.

  python3 scripts/proposed/apply_batch3_rules.py

Author's decisions, 2026-12-27:
  config/pipeline.json     6 clips per recording (was 3). 12 per uploader stays, but clips that were heard
                           and are not usable no longer count toward it. Loop-tagged recordings are no
                           longer rejected unheard: they are listened to, at most 1 clip each (scripts/clip.py).
  config/licenses.json     new class "evaluation_only": by-nc-nd, and audio with no stated terms (ChMusic).
                           Usable for the tests, never in a public release. ShareAlike stays rejected.
  config/instruments.json  new Freesound search terms.
  scripts/common.py        license text starting with "evaluation-only" gets that code.
  scripts/validate.py      counts clips per uploader the same way; accepts evaluation_only licenses and one new source, "dataset" (ds:<number>, github.com).
Safe to repeat. If any text is not found exactly once, nothing is written.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TERMS = {
    "erhu": ["chinese violin", "chinese fiddle", "er hu", "huqin"],
    "pipa": ["chinese lute", "pi pa", {"query": "pipa", "filter": "tag:pipa"}],
    "dizi": ["chinese flute", "bamboo flute china", "di zi", "qudi", "bangdi", {"query": "dizi", "filter": "tag:dizi"}],
    "guzheng": ["chinese zither", "chinese harp", "guzeng", "古箏"],
    "charango": ["huayno", "charanguito", "musica andina", "altiplano", "andean strings"],
    "quena": ["quenacho", "kenacho", "bolivian flute", "peruvian flute", "qina"],
    "siku": ["sikuri", "sikus", "zampoñas", "andean pan flute", "peruvian pan flute", "bolivian panpipe"],
    "bombo": ["chacarera", "legüero", "leguero", "malambo", "zamba argentina"],
    "oud": ["arabic lute", "turkish lute", "taqsim", "taksim", "takht"],
    "ney": ["arabic flute", "turkish flute", "sufi flute", "persian ney", "nai flute",
            {"query": "ney", "filter": "tag:ney"}, {"query": "nay", "filter": "tag:nay"}],
    "qanun": ["arabic zither", "turkish zither", "kanoun", {"query": "kanun", "filter": "tag:kanun"}],
}
HOST = '                  "zenodo": {"zenodo.org"}, "musician": set()}\n'
CODE = {
    "scripts/common.py": [
        ('        return "unknown"\n    if "sampling" in s:\n',
         '        return "unknown"\n    if s.startswith("evaluation-only"):\n        return "evaluation-only"\n'
         '    if "sampling" in s:\n')],
    "scripts/validate.py": [
        ('                "zenodo": {"zenodo.org"}, "musician": set()}\nDOWNLOAD',
         '                "zenodo": {"zenodo.org"}, "musician": set(), "dataset": {"github.com"}}\nDOWNLOAD'),
        (HOST + "ID_PREFIX", HOST.replace("set()}", 'set(), "dataset": {"github.com"}}') + "ID_PREFIX"),
        ('"musician": "mu"}', '"musician": "mu", "dataset": "ds"}'),
        ('r"^(fs|wc|zn|mu):\\d+$"', 'r"^(fs|wc|zn|mu|ds):\\d+$"'),
        ("zn:123 or mu:123", "zn:123, mu:123 or ds:123"),
        ('        elif code in lic["accept"]:\n',
         '        elif code in lic["accept"] or code in lic.get("evaluation_only", []):\n'),
        ('    ids, shas, per_src, per_group = set(), {}, Counter(), Counter()\n',
         '    ids, shas, per_src, per_group = set(), {}, Counter(), Counter()\n'
         '    skip = set()  # heard and not usable: does not count toward the uploader cap\n'
         '    if pc.get("group_cap_skips_rejected"):\n'
         '        skip = {r["clip_id"] for r in C.read_csv(C.p("labels")) if r["pass"] == "1"} - set(usable_clips())\n'),
        ('        per_group[(r["instrument"], r["source_group"])] += 1\n',
         '        per_group[(r["instrument"], r["source_group"])] += r["clip_id"] not in skip\n')],
}


def main():
    out = {}
    lic = json.loads((ROOT / "config/licenses.json").read_text(encoding="utf-8"))
    if "evaluation_only" in lic:
        print("batch 3 rules are already in place")
        return
    lic["evaluation_only"] = ["by-nc-nd", "evaluation-only"]
    lic["reject"] = [c for c in lic["reject"] if c != "by-nc-nd"]
    lic["_note"] += (" On 2026-12-27 the author allowed by-nc-nd and ChMusic (no stated terms for the audio) for "
                     "evaluation only: this audio is never released.")
    out["config/licenses.json"] = json.dumps(lic, indent=2, ensure_ascii=False) + "\n"

    pc = json.loads((ROOT / "config/pipeline.json").read_text(encoding="utf-8"))
    pc["max_clips_per_source"] = 6
    pc["group_cap_skips_rejected"] = True
    pc["loop_tags"], pc["reject_tags"] = pc["reject_tags"], []
    out["config/pipeline.json"] = json.dumps(pc, indent=2) + "\n"

    text = (ROOT / "config/instruments.json").read_text(encoding="utf-8")
    ins = json.loads(text)
    for i in ins["instruments"]:
        i["freesound_queries"] += [q for q in TERMS.get(i["id"], []) if q not in i["freesound_queries"]]
    out["config/instruments.json"] = json.dumps(ins, indent=1, ensure_ascii=False) + "\n" * text.endswith("\n")

    for name, edits in CODE.items():
        t = (ROOT / name).read_text(encoding="utf-8")
        for old, new in edits:
            if t.count(old) != 1:
                raise SystemExit(f"nothing written: {name}: expected once, found {t.count(old)}: {old[:60]!r}")
            t = t.replace(old, new)
        out[name] = t
    for name, t in out.items():
        (ROOT / name).write_text(t, encoding="utf-8")
        print("updated", name)


if __name__ == "__main__":
    main()
