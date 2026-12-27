#!/usr/bin/env python3
"""HUMAN-RUN edit of scripts/validate.py. Read it first; it changes a gate file.

  python3 scripts/proposed/allow_external_sources.py

Adds two sources to the candidates gate: zenodo (zn:<number>, zenodo.org URLs only) and musician
(mu:<number>, URLs must be consent:<id>). Every other check stays, and one is added: the id prefix must
match the source. If any piece of text is not found exactly once, nothing is written.
"""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "validate.py"
t = p.read_text(encoding="utf-8")
edits = [
    ('                "commons": {"commons.wikimedia.org"}}\n',
     '                "commons": {"commons.wikimedia.org"},\n'
     '                "zenodo": {"zenodo.org"}, "musician": set()}\n'),
    ('                  "commons": {"upload.wikimedia.org"}}\n',
     '                  "commons": {"upload.wikimedia.org"},\n'
     '                  "zenodo": {"zenodo.org"}, "musician": set()}\n'
     'ID_PREFIX = {"freesound": "fs", "commons": "wc", "zenodo": "zn", "musician": "mu"}\n'),
    ('r"^(fs|wc):\\d+$"', 'r"^(fs|wc|zn|mu):\\d+$"'),
    ('must look like fs:123 or wc:123', 'must look like fs:123, wc:123, zn:123 or mu:123'),
    ('source must be freesound or commons, got', 'source must be one of {sorted(SOURCE_HOSTS)}, got'),
    ('            if _host(r["source_url"]) not in SOURCE_HOSTS[r["source"]]:\n'
     '                rep.err(w, f"source_url is not an https {r[\'source\']} URL")\n'
     '            if _host(r["download_url"]) not in DOWNLOAD_HOSTS[r["source"]]:\n'
     '                rep.err(w, f"download_url host not allowed for {r[\'source\']}")\n',
     '            if r["candidate_id"].split(":")[0] != ID_PREFIX[r["source"]]:\n'
     '                rep.err(w, f"candidate_id prefix does not match source {r[\'source\']}")\n'
     '            if r["source"] == "musician":\n'
     '                if r["source_url"] != f"consent:{r[\'candidate_id\']}":\n'
     '                    rep.err(w, "source_url must be consent:<candidate_id>")\n'
     '                if not r["download_url"].startswith(f"consent:{r[\'candidate_id\']}/"):\n'
     '                    rep.err(w, "download_url must start with consent:<candidate_id>/")\n'
     '            else:\n'
     '                if _host(r["source_url"]) not in SOURCE_HOSTS[r["source"]]:\n'
     '                    rep.err(w, f"source_url is not an https {r[\'source\']} URL")\n'
     '                if _host(r["download_url"]) not in DOWNLOAD_HOSTS[r["source"]]:\n'
     '                    rep.err(w, f"download_url host not allowed for {r[\'source\']}")\n'),
]
if "ID_PREFIX" in t:
    raise SystemExit("already applied")
for old, new in edits:
    if t.count(old) != 1:
        raise SystemExit(f"nothing written: expected this text once, found {t.count(old)}: {old[:70]!r}")
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8")
print("scripts/validate.py updated: zenodo and musician sources allowed")
