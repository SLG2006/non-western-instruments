#!/usr/bin/env python3
"""Listening study, round 1: draw the sample, give clips random names and build the website folder.

  python3 annotation/build_site.py            # once; refuses to run again, because the names must not change
  python3 annotation/build_site.py --refresh  # after editing the page or its wording: updates only the page

  python3 annotation/build_site.py --add percussion   # once: adds one of the later sets (see EXTRA)

Reads labels, never writes them. Everything it makes goes to data/external/listening_round1/, which git ignores:
  site/            the website (index.html, clip audio, one set per listener, credits)
  key.csv          clip code -> clip id, first label, search term, role. NEVER publish or show to a listener.
  apps_script.txt  the Google Sheet script with this study's three link codes
  links.csv        link code of each set

Sample (rules in docs/listening_study.md, fixed before any answer):
  questioned    label differs from the instrument the clip was found under, or its recording got two labels
  unquestioned  10 random clips per instrument, spread over recordings first (all of them if there are fewer)
  rejected      8 random clips that the first labeler did not accept
  repeat        8 random clips heard twice, far apart
Names and link codes come from the system's random source, not the seed, so nobody can rebuild the key.
"""
import csv, html, json, random, secrets, shutil, string, subprocess, sys, wave
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE.parent / "scripts")]
import eval_common as E  # noqa: E402
from eval_common import C  # noqa: E402
from build_release import license_of  # noqa: E402

SEED, N_PER, N_REJ, N_REP, GAP, PEAKS = 20261228, 10, 8, 8, 30, 72
SETS = {"andean": ("es", ["charango", "quena", "siku", "bombo"]),
        "middle_east": ("en", ["oud", "ney", "qanun", "darbuka"]),
        "chinese": ("en", ["erhu", "pipa", "dizi", "guzheng"])}


def sample(name, own, man, usable, all_labels):
    """[(clip_id, role)] for one listener, before ordering."""
    rng = random.Random(f"{SEED}-{name}")
    named = defaultdict(set)
    for c, lab in usable.items():
        named[man[c]["candidate_id"]].add(lab)
    found = lambda c: man[c]["instrument"]
    questioned = sorted(c for c, lab in usable.items()
                        if (found(c) != lab and (lab in own or found(c) in own))
                        or (lab in own and len(named[man[c]["candidate_id"]]) > 1))
    out = [(c, "questioned") for c in questioned]
    for ins in own:
        by_rec = defaultdict(list)
        for c in sorted(set(usable) - set(questioned)):
            if usable[c] == ins:
                by_rec[man[c]["candidate_id"]].append(c)
        for v in by_rec.values():
            rng.shuffle(v)
        order = sorted(by_rec)
        rng.shuffle(order)
        ranked = [by_rec[r][i] for i in range(12) for r in order if i < len(by_rec[r])]
        out += [(c, "unquestioned") for c in ranked[:N_PER]]
    rejected = sorted(c for c in all_labels if c not in usable and found(c) in own)
    return out + [(c, "rejected") for c in rng.sample(rejected, N_REJ)]


def ordered(items, man, rng, n_rep=N_REP, gap=GAP):
    """Shuffle; no two clips of one recording next to each other; then add the repeats at least gap places later."""
    for _ in range(5000):
        rng.shuffle(items)
        if all(man[a[0]]["candidate_id"] != man[b[0]]["candidate_id"] for a, b in zip(items, items[1:])):
            break
    else:
        raise SystemExit("no order found that separates clips of one recording")
    early = [x for x in items[: len(items) - gap] if x[1] != "rejected"]
    seq = list(items)
    for c, _ in rng.sample(early, n_rep):
        first = next(i for i, x in enumerate(seq) if x[0] == c)
        seq.insert(rng.randint(first + gap, len(seq)), (c, "repeat"))
    return seq


def encode(src, seconds, dst):
    """Same audio, one volume for all, no metadata. Returns (peaks 0-100, length). The 10 s padding is cut off."""
    x, sr = E.load_wav(src)
    x = x[: max(1, int(seconds * sr))]
    peak, rms = float(np.abs(x).max()) or 1.0, float(np.sqrt((x ** 2).mean())) or 1.0
    x = x * min(0.89 / peak, 0.1 / rms)  # -20 dBFS RMS, never above -1 dBFS peak
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                    "-map_metadata", "-1", "-fflags", "+bitexact", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "128k", str(dst)],
                   input=x.astype("<f4").tobytes(), check=True)
    p = np.array([np.sqrt((b ** 2).mean()) for b in np.array_split(x, PEAKS)])
    return [int(v) for v in np.round(100 * p / (p.max() or 1))], round(len(x) / sr, 2)


def credits(clip_ids, man):
    """One line per recording, in alphabetical order of author, so it says nothing about the order of the clips."""
    cand = {}
    for f in C.p("candidates_dir").glob("*.csv"):
        for r in C.read_csv(f):
            cand.setdefault(r["candidate_id"], r)
    data = C.root() / "data"
    artist = {r["candidate_id"]: r["artist"] for r in C.read_csv(data / "commons_authors.csv")}
    ext = {r["record_url"]: r["author"] for r in C.read_csv(data / "external_sources.csv")}
    lines = set()
    for c in clip_ids:
        r = cand[man[c]["candidate_id"]]
        if r["source"] == "dataset":
            lines.add(("ChMusic dataset", "", r["source_url"], "Used with permission", ""))
            continue
        who = artist.get(r["candidate_id"]) or ext.get(r["source_url"]) or r["uploader"]
        lines.add((who, r["title"], r["source_url"], *license_of(r["license_raw"])))
    e = html.escape
    li = "\n".join(
        f'<li>{e(a)}{": " + e(t) if t else ""}. <a href="{e(u)}">Source</a>. '
        + (f'<a href="{e(lu)}">{e(l)}</a>' if lu else e(l)) + ".</li>"
        for a, t, u, l, lu in sorted(lines, key=lambda x: (x[0].lower(), x[1].lower())))
    return (HERE / "credits.html").read_text(encoding="utf-8").replace("{{ITEMS}}", li)


def static(site):
    """Copy the page itself. Safe to repeat: it does not touch the clips, the sets' order or the key."""
    text = json.loads((HERE / "text.json").read_text(encoding="utf-8"))
    for f in ("index.html", "app.js", "style.css"):
        shutil.copyfile(HERE / f, site / f)
    (site / "text.js").write_text("window.TEXT = " + json.dumps(
        {k: v["ui"] for k, v in text.items() if k in ("en", "es")}, ensure_ascii=False) + ";\n", encoding="utf-8")
    for f in (site / "sets").glob("*.json"):  # wording of the names and definitions
        d = json.loads(f.read_text(encoding="utf-8"))
        w = text[d["lang"]]
        for i in d["instruments"]:
            i["name"], i["desc"] = w["names"][i["id"]], w["desc"][i["id"]]
        for i in d["others"]:
            i["name"] = w["names"][i["id"]]
        if "groups" in d or "page" in d:
            d.update(page_of(text, d.get("page", "cross")))
        f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def page_of(text, name):
    """Extra wording and layout of a later set."""
    x = {**text[name], "page": name}
    if "groups" in x:
        x["groups"] = [{"id": g, "name": n, "items": i} for g, n, i in x["groups"]]
    return x


def cross_sample(key, rng):
    """90 places, all from clips the three listeners already hear, so every answer adds a further opinion:
    every dispute between two regions, 12 other disputes, 3 unquestioned clips per instrument, 4 rejected, 4 repeats."""
    region = {i: s for s, (_, own) in SETS.items() for i in own}
    rows = {}
    for r in key:
        if r["role"] != "repeat":
            rows.setdefault(r["clip_id"], r)
    of = lambda role: sorted(c for c, r in rows.items() if r["role"] == role)
    pair = lambda c: (rows[c]["first_label"], rows[c]["found_under"])
    between = [c for c in of("questioned") if {*pair(c)} <= set(region) and region[pair(c)[0]] != region[pair(c)[1]]]
    by = defaultdict(list)
    for c in of("questioned"):
        if c not in between and pair(c)[0] != pair(c)[1]:
            by[frozenset(pair(c))].append(c)
    kinds = sorted(by, key=sorted)
    rng.shuffle(kinds)
    for k in kinds:
        rng.shuffle(by[k])
    more = [by[k][i] for i in range(12) for k in kinds if i < len(by[k])][:12]
    out = [(c, "questioned") for c in between + more]
    for ins in region:
        out += [(c, "unquestioned") for c in rng.sample([c for c in of("unquestioned") if rows[c]["first_label"] == ins], 3)]
    return out + [(c, "rejected") for c in rng.sample(of("rejected"), 4)], rows


def second_middle_east(key, rng):
    """99 places, all from the first Middle Eastern set: every questioned clip except the hand drums (those go to the
    percussion set), 5 unquestioned clips of oud, ney and qanun and 3 of darbuka, 4 rejected, 4 repeats."""
    rows = {r["clip_id"]: r for r in key if r["set"] == "middle_east" and r["role"] != "repeat"}
    of = lambda role: sorted(c for c, r in rows.items() if r["role"] == role)
    out = [(c, "questioned") for c in of("questioned") if not {rows[c]["first_label"], rows[c]["found_under"]} & {"darbuka", "tabla"}]
    for ins, n in (("oud", 5), ("ney", 5), ("qanun", 5), ("darbuka", 3)):
        out += [(c, "unquestioned") for c in rng.sample([c for c in of("unquestioned") if rows[c]["first_label"] == ins], n)]
    return out + [(c, "rejected") for c in rng.sample(of("rejected"), 4)], rows


def percussion(key, rng):
    """41 places: every questioned hand drum or bombo clip (tabla included), 8 unquestioned tabla clips, 2 each of darbuka
    and bombo, 2 rejected, 3 repeats. Tabla was in no other set, so its clips are new to the study."""
    man, usable = E.manifest(), E.usable_labels()
    first = {r["clip_id"]: r for r in C.read_csv(C.p("labels")) if r["pass"] == "1"}
    rows = {c: {"clip_id": c, "first_label": first[c]["label"], "first_solo": first[c]["solo"], "first_confident": first[c]["confident"],
                "found_under": man[c]["instrument"], "candidate_id": man[c]["candidate_id"]} for c in first}
    drawn = sample("percussion", ["darbuka", "tabla", "bombo"], man, usable, first)
    left, out = {"darbuka": 2, "tabla": 8, "bombo": 2, "rejected": 2}, []
    for c, role in drawn:
        k = "rejected" if role == "rejected" else rows[c]["first_label"]
        if role == "questioned" or left[k] > 0:
            out.append((c, role))
            left[k] = left.get(k, 0) - (role != "questioned")
    return out, rows


# name -> (page in text.json or None, instruments, session tag, how the clips are drawn, repeats, places between repeats)
EXTRA = {"cross": ("cross", None, "all-", cross_sample, 4, GAP),
         "middle_east_2": (None, ["oud", "ney", "qanun", "darbuka"], "me2-", second_middle_east, 4, GAP),
         "percussion": ("percussion", ["darbuka", "tabla", "bombo"], "perc-", percussion, 3, 15)}


def add_set(name):
    """A later set. Finished audio is copied under new names. Its answers reach the sheet through an existing link code, so
    the sheet script needs no change: the sheet says middle_east, and the session starts with the tag of the set."""
    page, own, tag, draw, n_rep, gap = EXTRA[name]
    out = C.root() / "data" / "external" / "listening_round1"
    if (out / f"key_{name}.csv").exists():
        sys.exit(f"The set {name} exists already.")
    site, key, links, man = out / "site", C.read_csv(out / "key.csv"), C.read_csv(out / "links.csv"), E.manifest()
    text = json.loads((HERE / "text.json").read_text(encoding="utf-8"))
    rng, rnd = random.Random(f"{SEED}-{name}"), secrets.SystemRandom()
    items, rows = draw(key, rng)
    seq = ordered(items, man, rng, n_rep, gap)
    made = {c["c"]: c for f in (site / "sets").glob("*.json") for c in json.loads(f.read_text(encoding="utf-8"))["clips"]}
    done = {r["clip_id"]: r["code"] for r in key}
    chars, used, clips, new = string.ascii_lowercase + string.digits, set(made), [], []
    for pos, (c, role) in enumerate(seq, 1):
        k = next(k for k in iter(lambda: "c" + "".join(rnd.choice(chars) for _ in range(9)), None) if k not in used)
        used.add(k)
        if c in done:
            shutil.copyfile(site / "a" / f"{done[c]}.mp3", site / "a" / f"{k}.mp3")
            clips.append({**made[done[c]], "c": k})
        else:
            peaks, sec = encode(C.root() / man[c]["path"], float(man[c]["content_s"]), site / "a" / f"{k}.mp3")
            clips.append({"c": k, "p": peaks, "d": sec})
        new.append({**rows[c], "set": name, "position": pos, "code": k, "role": role})
    t, layout = text["en"], page_of(text, page) if page else {}
    own = own or [i for g in layout["groups"] for i in g["items"]]
    others = sorted((i for i in C.instruments() if i not in own), key=lambda i: t["names"][i].lower())
    token = "k" + "".join(rnd.choice(chars) for _ in range(11))
    (site / "sets" / f"{token}.json").write_text(json.dumps(
        {"lang": "en", "tag": tag, "send_key": next(r["code"] for r in links if r["set"] == "middle_east"),
         "instruments": [{"id": i, "name": t["names"][i], "desc": t["desc"][i]} for i in own],
         "others": [{"id": i, "name": t["names"][i]} for i in others], "clips": clips, **layout}, ensure_ascii=False), encoding="utf-8")
    C.write_csv(out / "links.csv", links + [{"set": name, "code": token}], ["set", "code"])
    C.write_csv(out / f"key_{name}.csv", new, list(key[0]))
    heard = {r["clip_id"] for f in out.glob("key*.csv") for r in C.read_csv(f)}
    (site / "credits.html").write_text(credits(heard, man), encoding="utf-8")
    static(site)
    print(f"{name}: {len(seq)} clips {dict(Counter(r for _, r in seq))}; "
          f"by first label {dict(Counter(r['first_label'] for r in new))}")


def main():
    if sys.argv[1:2] == ["--add"] and sys.argv[2] in EXTRA:
        return add_set(sys.argv[2])
    if sys.argv[1:] == ["--refresh"]:
        return static(C.root() / "data" / "external" / "listening_round1" / "site")
    out = C.root() / "data" / "external" / "listening_round1"
    if (out / "key.csv").exists():
        sys.exit(f"{out}/key.csv exists. The study is already drawn; a new draw would break the links.")
    man, usable = E.manifest(), E.usable_labels()
    first = {r["clip_id"]: r for r in C.read_csv(C.p("labels")) if r["pass"] == "1"}
    text = json.loads((HERE / "text.json").read_text(encoding="utf-8"))
    site = out / "site"
    (site / "a").mkdir(parents=True, exist_ok=True)
    (site / "sets").mkdir(exist_ok=True)
    rnd, used, key, links, heard = secrets.SystemRandom(), set(), [], [], set()
    chars = string.ascii_lowercase + string.digits

    def code():
        while True:
            c = "c" + "".join(rnd.choice(chars) for _ in range(9))  # starts with a letter, so a sheet keeps it as text
            if c not in used:
                used.add(c)
                return c

    for name, (lang, own) in SETS.items():
        seq = ordered(sample(name, own, man, usable, first), man, random.Random(f"{SEED}-{name}-order"))
        token, clips = "k" + "".join(rnd.choice(chars) for _ in range(11)), []
        for pos, (c, role) in enumerate(seq, 1):
            k = code()
            peaks, sec = encode(C.root() / man[c]["path"], float(man[c]["content_s"]), site / "a" / f"{k}.mp3")
            clips.append({"c": k, "p": peaks, "d": sec})
            heard.add(c)
            key.append({"set": name, "position": pos, "code": k, "clip_id": c, "role": role, "first_label": first[c]["label"],
                        "first_solo": first[c]["solo"], "first_confident": first[c]["confident"],
                        "found_under": man[c]["instrument"], "candidate_id": man[c]["candidate_id"]})
        t = text[lang]
        others = sorted((i for i in C.instruments() if i not in own), key=lambda i: t["names"][i].lower())
        (site / "sets" / f"{token}.json").write_text(json.dumps(
            {"lang": lang, "instruments": [{"id": i, "name": t["names"][i], "desc": t["desc"][i]} for i in own],
             "others": [{"id": i, "name": t["names"][i]} for i in others], "clips": clips}, ensure_ascii=False), encoding="utf-8")
        links.append({"set": name, "code": token})
        print(f"{name}: {len(seq)} clips {dict(Counter(r for _, r in seq))}")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=392:d=0.6", "-f", "lavfi", "-i",
                    "sine=f=523:d=1.2", "-filter_complex",
                    "[0]afade=t=out:st=0.2:d=0.4[a];[1]afade=t=out:st=0.4:d=0.8[b];[a][b]concat=n=2:v=0:a=1,volume=0.8",
                    "-b:a", "96k", str(site / "sound_check.mp3")], check=True)
    static(site)
    (site / "config.js").write_text('window.STUDY = {endpoint: ""};\n', encoding="utf-8")
    (site / "credits.html").write_text(credits(heard, man), encoding="utf-8")
    (site / ".nojekyll").write_text("")
    codes = json.dumps({r["code"]: r["set"] for r in links})
    (out / "apps_script.txt").write_text(
        (HERE / "apps_script.gs").read_text(encoding="utf-8").replace("{/*CODES*/}", codes), encoding="utf-8")
    C.write_csv(out / "links.csv", links, ["set", "code"])
    C.write_csv(out / "key.csv", key, list(key[0]))  # last: its presence marks a finished build
    print(f"{len(heard)} different clips, {sum(f.stat().st_size for f in site.rglob('*') if f.is_file()) / 1e6:.0f} MB -> {site}")


if __name__ == "__main__":
    main()
