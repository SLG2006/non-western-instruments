#!/usr/bin/env python3
"""HUMAN TOOL. Run it yourself in a terminal; agents must never run it.

One-keystroke labeling. Same input (labels/queue.csv) and same output rows (labels/labels.csv) as
scripts/label_tool.py, so label_desk.py, validate.py and every result script read it unchanged.

  python3 scripts/proposed/label_fast.py

The clip starts playing at once. Press ONE key and the next clip starts:
  1..9   the instrument on that key (keys come from the listening group in the queue): solo + confident
  0      type any instrument from the full list (number or name, then Enter)
  n      toggle "NOT solo" for this clip, then press the instrument key
  c      toggle "NOT confident" for this clip, then press the instrument key
  x      reject            u   unsure            m   add a note to this clip
  r      replay            b   undo the previous answer (one step)
  q      quit (everything answered so far is saved)

Each answer is written one step late, so b can take it back without editing the file. Quitting
writes the last one. The queue stays blind: the tool shows no title, uploader or searched name.
"""
import csv, os, shlex, shutil, subprocess, sys, termios, tty
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common as C
from label_desk import GROUPS


def player():
    env = os.environ.get("NWI_PLAYER")
    if env:
        return shlex.split(env)
    if shutil.which("afplay"):
        return ["afplay"]
    if shutil.which("ffplay"):
        return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]
    sys.exit("No audio player found (need afplay on macOS, or ffplay).")


def getkey():
    fd = sys.stdin.fileno()
    if not os.isatty(fd):
        ch = sys.stdin.read(1)
        return ch or "q"
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        return sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def line(prompt):
    sys.stdout.write(prompt)
    sys.stdout.flush()
    return sys.stdin.readline().strip()


def main():
    all_ids = [i["id"] for i in C.cfg("instruments")["instruments"]]
    done = {(r["clip_id"], r["pass"]) for r in C.read_csv(C.p("labels"))}
    todo = [r for r in C.read_csv(C.p("queue")) if (r["clip_id"], r["pass"]) not in done]
    if not todo:
        print("Nothing to label. Build a queue first: python3 scripts/label_desk.py next")
        return
    cut_as = {r["clip_id"]: r["instrument"] for r in C.read_csv(C.p("clips"))}
    in_queue = {cut_as.get(r["clip_id"]) for r in todo}
    keys = [i for g in GROUPS if in_queue & set(g) for i in g]
    keys = list(dict.fromkeys(keys))[:9] or all_ids[:9]
    menu = "  ".join(f"{n + 1}={k}" for n, k in enumerate(keys))
    full = "  ".join(f"{n + 1}={k}" for n, k in enumerate(all_ids))

    out = C.p("labels")
    new = not out.exists()
    f = open(out, "a", newline="", encoding="utf-8")
    w = csv.DictWriter(f, fieldnames=C.schema("labels"))
    if new:
        w.writeheader()
    pending = None  # the previous answer, held one step so b can undo it

    def flush():
        nonlocal pending
        if pending:
            w.writerow(pending)
            f.flush()
            pending = None

    play = player()
    i = 0
    proc = None
    print(f"{len(todo)} clips in the queue.  Keys: {menu}   0=other  n=not solo  c=not confident  "
          f"x=reject  u=unsure  m=note  r=replay  b=undo  q=quit")
    try:
        while i < len(todo):
            r = todo[i]
            solo, conf, note = "y", "y", ""
            if proc:
                proc.terminate()
            proc = subprocess.Popen(play + [str(C.root() / r["path"])],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            label = None
            while label is None:
                flags = ("  [NOT SOLO]" if solo == "n" else "") + ("  [NOT CONFIDENT]" if conf == "n" else "")
                sys.stdout.write(f"\r[{i + 1}/{len(todo)}] pass {r['pass']}{flags}" + " " * 20)
                sys.stdout.flush()
                k = getkey().lower()
                if k == "q":
                    return
                if k == "r":
                    proc.terminate()
                    proc = subprocess.Popen(play + [str(C.root() / r["path"])],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                elif k == "n":
                    solo = "y" if solo == "n" else "n"
                elif k == "c":
                    conf = "y" if conf == "n" else "n"
                elif k == "m":
                    note = line("\n  note: ")
                elif k == "b":
                    if pending:
                        pending = None
                        i -= 1
                        print(f"\n  undone: back to clip {i + 1}")
                        label = "__back__"
                    else:
                        print("\n  nothing to undo (only the previous answer can be taken back)")
                elif k == "x":
                    label = "reject"
                elif k == "u":
                    label = "unsure"
                elif k.isdigit() and k != "0" and int(k) <= len(keys):
                    label = keys[int(k) - 1]
                elif k == "0":
                    ans = line(f"\n  {full}\n  instrument (number or name): ").lower()
                    if ans.isdigit() and 1 <= int(ans) <= len(all_ids):
                        label = all_ids[int(ans) - 1]
                    elif ans in all_ids:
                        label = ans
                    else:
                        print("  not an instrument; press a key again")
            if label == "__back__":
                continue
            if label in ("reject", "unsure"):
                solo, conf = "n", "n"
            flush()
            pending = {"clip_id": r["clip_id"], "pass": r["pass"], "label": label, "solo": solo,
                       "confident": conf, "note": note,
                       "labeled_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
            sys.stdout.write(f"  -> {label}{'' if solo == 'y' else ', not solo'}"
                             f"{'' if conf == 'y' else ', not confident'}\n")
            i += 1
        print("\nQueue finished.")
    finally:
        if proc:
            proc.terminate()
        flush()
        f.close()


if __name__ == "__main__":
    main()
