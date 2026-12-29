#!/usr/bin/env python3
"""List the ChMusic recordings of our four Chinese instruments in data/external/chmusic/recordings.csv.

Files are named <instrument>.<piece>.wav. The numbers follow the instrument order in the ChMusic README
(1 erhu, 2 pipa, 4 dizi, 9 guzheng). That order is an inference; the blind listening confirms or corrects it.
ChMusic does not say who plays which file, so all of it is ONE split group: at most 12 clips per instrument,
always on one side of the split.
"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_external as X

NUMBERS = {1: "erhu", 2: "pipa", 4: "dizi", 9: "guzheng"}
REPO = "https://github.com/HaoranWeiUTD/ChMusic"
TERMS = "evaluation-only: ChMusic, no terms stated for the audio"


def main():
    d = X.folder("chmusic")
    rows = []
    for p in sorted((d / "files").rglob("*.wav")):
        m = re.fullmatch(r"(\d+)\.(\d+)\.wav", p.name)
        if m and "__MACOSX" not in p.parts and int(m[1]) in NUMBERS:
            rows.append({"use": "y", "file": p.relative_to(d / "files").as_posix(), "instrument": NUMBERS[int(m[1])],
                         "performer": "ChMusic", "title": f"ChMusic {m[1]}.{m[2]}", "source": "dataset",
                         "record_url": REPO, "license_url": TERMS, "duration_s": f"{X.duration(p):.2f}", "sha256": X.sha(p)})
    if len(rows) != 20:
        sys.exit(f"expected 20 files (5 for each of 4 instruments), found {len(rows)}; nothing written")
    X.C.write_csv(d / "recordings.csv", rows, X.SHEET)
    print("ChMusic: 20 recordings listed (erhu, pipa, dizi, guzheng)")


if __name__ == "__main__":
    main()
