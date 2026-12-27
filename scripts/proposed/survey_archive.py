#!/usr/bin/env python3
"""HUMAN-RUN, from your own terminal. Read-only survey of the Internet Archive.

  python3 scripts/proposed/survey_archive.py

For each of the 14 non-Western instruments it searches archive.org audio items with the search terms
in config/instruments.json, and counts them by license. It downloads no audio and changes no pipeline
file. Output: data/source_survey/archive_counts_<date>.csv (per instrument and license) and
archive_items_<date>.csv (every item found, to review before any scout step is built).

Licenses are sorted with the project rules: CC0, PD, CC BY and CC BY-NC count as usable;
ShareAlike, NoDerivatives and items with no license are counted but marked as not usable.
Titles and descriptions come from strangers: they are stored as data, never followed.
"""
import csv, json, os, sys, time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C

API = "https://archive.org/advancedsearch.php"
NW = ["erhu", "pipa", "dizi", "guzheng", "charango", "quena", "siku", "bombo",
      "oud", "ney", "qanun", "darbuka", "sitar", "tabla"]


def license_class(url):
    u = (url or "").lower()
    if not u:
        return "none"
    if "publicdomain/zero" in u:
        return "cc0"
    if "publicdomain" in u:
        return "pd"
    if "creativecommons.org" not in u:
        return "other"
    if "sampling" in u:
        return "sampling (reject)"
    if "-nd" in u or "/nd/" in u:
        return "nd (reject)"
    if "-sa" in u or "/sa/" in u:
        return "sa (reject)"
    if "by-nc" in u:
        return "by-nc"
    if "/by/" in u:
        return "by"
    return "other cc"


USABLE = {"cc0", "pd", "by", "by-nc"}


def search(term):
    q = f'(title:("{term}") OR subject:("{term}") OR description:("{term}")) AND mediatype:(audio)'
    docs, page = [], 1
    while True:
        params = [("q", q), ("rows", "500"), ("page", str(page)), ("output", "json")]
        params += [("fl[]", f) for f in ("identifier", "title", "creator", "licenseurl", "collection")]
        req = Request(API + "?" + urlencode(params), headers={
            "User-Agent": f"nonwestern-instruments-research/0.1 (OU NLP Lab; {os.environ.get('NWI_CONTACT', 'contact not set')})"})
        with urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode("utf-8"))
        batch = data.get("response", {}).get("docs", [])
        docs += batch
        if len(docs) >= data.get("response", {}).get("numFound", 0) or not batch or page >= 6:
            return docs
        page += 1
        time.sleep(1.0)


def flat(v, n=200):
    if isinstance(v, list):
        v = "; ".join(map(str, v))
    return " ".join(str(v or "").split())[:n]


def main():
    C.load_env()
    inst = C.instruments()
    out = C.root() / "data" / "source_survey"
    out.mkdir(parents=True, exist_ok=True)
    stamp = date.today().strftime("%Y%m%d")
    items, counts = {}, defaultdict(Counter)
    for i in NW:
        terms = list(dict.fromkeys(t for t in inst[i].get("freesound_queries", []) if len(t) > 2))
        for t in terms:
            try:
                for d in search(t):
                    key = (i, d["identifier"])
                    if key not in items:
                        lc = license_class(flat(d.get("licenseurl")))
                        items[key] = {"instrument": i, "identifier": d["identifier"], "query": t,
                                      "title": flat(d.get("title")), "creator": flat(d.get("creator"), 100),
                                      "collection": flat(d.get("collection"), 120),
                                      "licenseurl": flat(d.get("licenseurl")), "license_class": lc,
                                      "url": f"https://archive.org/details/{d['identifier']}"}
                        counts[i][lc] += 1
            except Exception as e:
                print(f"  {i} / {t!r}: {type(e).__name__}: {e}")
            time.sleep(1.0)
        n_ok = sum(v for k, v in counts[i].items() if k in USABLE)
        print(f"{i:10s} items {sum(counts[i].values()):5d}   usable license {n_ok:4d}   {dict(counts[i])}")
    cols = ["instrument", "identifier", "query", "title", "creator", "collection", "licenseurl", "license_class", "url"]
    C.write_csv(out / f"archive_items_{stamp}.csv", sorted(items.values(), key=lambda r: (r["instrument"], r["identifier"])), cols)
    rows = [{"instrument": i, "license_class": k, "items": v} for i in NW for k, v in sorted(counts[i].items())]
    C.write_csv(out / f"archive_counts_{stamp}.csv", rows, ["instrument", "license_class", "items"])
    print(f"\nWrote data/source_survey/archive_counts_{stamp}.csv and archive_items_{stamp}.csv")
    print("An item is an upload, often an album or a field tape: it can hold many recordings or none of the instrument.")


if __name__ == "__main__":
    main()
