"""WAV headers, and Zenodo and musician recordings in the dataset table and the release."""
import csv, hashlib, json, shutil, struct, subprocess, sys, wave
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
for d in ("scripts", "src"):
    sys.path.insert(0, str(REPO / d))
import build_release, dataset_table, wav_header  # noqa: E402

BY = "https://creativecommons.org/licenses/by/4.0/"
REC = "https://zenodo.org/records/6760047"


def extensible(audio, sr=96000):
    fmt = struct.pack("<HHIIHHHHI", 0xFFFE, 1, sr, sr * 2, 2, 16, 22, 16, 4) + wav_header.PCM_GUID
    body = b"WAVEfmt " + struct.pack("<I", 40) + fmt + b"data" + struct.pack("<I", len(audio)) + audio
    return b"RIFF" + struct.pack("<I", len(body)) + body


def test_header_changes_and_samples_do_not(tmp_path):
    audio = bytes(range(256)) * 8
    f = tmp_path / "a.wav"
    f.write_bytes(extensible(audio))
    assert wav_header.fix_file(f)
    with wave.open(str(f)) as w:
        assert (w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())) == (96000, 1, audio)
    assert not wav_header.fix_file(f)


def put(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("NWI_ROOT", str(tmp_path))
    for d in ("config", "schemas"):
        shutil.copytree(REPO / d, tmp_path / d)
    recs = [("fs:1", "freesound", "https://freesound.org/s/1/", "uploader1", "erhu"),
            ("zn:2", "zenodo", REC, "PipaSet", "pipa"),
            ("mu:3", "musician", "consent:mu:3", "Test Player", "quena")]
    clips, labels, splits = [], [], []
    for cid, src, url, who, ins in recs:
        c = f"{ins}_{cid.replace(':', '')}_0"
        p = tmp_path / "data" / "clips" / ins / f"{c}.wav"
        p.parent.mkdir(parents=True)
        p.write_bytes(extensible(cid.encode() * 1000))
        put(tmp_path / "data" / "candidates" / f"{ins}.csv", [
            {"candidate_id": cid, "source": src, "source_url": url, "title": f"Title {ins}", "uploader": who,
             "license_raw": BY, "license_code": "by", "gen_ai_preference": ""}])
        clips.append({"clip_id": c, "candidate_id": cid, "instrument": ins, "source_group": f"{src}:{who.lower()}",
                      "license_code": "by", "path": str(p.relative_to(tmp_path)), "start_s": "0.000",
                      "duration_s": "10.0", "content_s": "10.00", "sample_rate": "96000",
                      "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
        labels.append({"clip_id": c, "pass": "1", "label": ins, "solo": "y", "confident": "y", "note": "",
                       "labeled_at": "2026-12-26T00:00:00Z"})
        splits.append({"clip_id": c, "instrument": ins, "source_group": clips[-1]["source_group"], "split": "train"})
    put(tmp_path / "data" / "clips_manifest.csv", clips)
    put(tmp_path / "labels" / "labels.csv", labels)
    put(tmp_path / "data" / "splits.csv", splits)
    shutil.copy(REPO / "data" / "external_sources.csv", tmp_path / "data")
    for f in ("docs/datasheet.md", "docs/label_guide.md", "docs/audioset_extension_draft.json", "labels/agreement.json",
              "results/dataset/duplicates.md", "results/dataset/dataset_table.md", "docs/release/README.md",
              "docs/release/LICENSE.md", "docs/release/zenodo_metadata.json"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("x")
    return tmp_path


def test_table_counts_each_source(project):
    rows = {r["instrument"]: r for r in dataset_table.build()}
    assert rows["pipa"]["src_zenodo"] == rows["quena"]["src_musician"] == rows["erhu"]["src_freesound"] == 1
    assert sum(r["src_commons"] for r in rows.values()) == 0
    assert "| 1 / 0 / 1 / 1 / 0 |" in dataset_table.render(list(rows.values()))


def test_release_credits(project):
    build_release.build("9.9.9")
    out = project / "data" / "release" / "nwi-solo-v9.9.9"
    meta = {r["instrument"]: r for r in csv.DictReader(open(out / "metadata.csv", encoding="utf-8"))}
    assert "Yuancheng Wang" in meta["pipa"]["attribution"] and REC in meta["pipa"]["attribution"]
    assert meta["quena"]["author"] == "Test Player" and meta["quena"]["source_url"] == ""
    assert "consent:" not in (out / "metadata.csv").read_text() + (out / "CREDITS.md").read_text()


def test_release_stops_without_dataset_authors(project):
    (project / "data" / "external_sources.csv").write_text("record_url,author,title,doi\n")
    with pytest.raises(SystemExit, match="authors missing"):
        build_release.build("9.9.9", dry_run=True)


def test_fix_script_updates_manifest_and_old_copies(project):
    cmd = [sys.executable, str(REPO / "scripts" / "proposed" / "fix_wav_headers.py")]
    clip = project / "data" / "clips" / "pipa" / "pipa_zn2_0.wav"
    before = clip.read_bytes()
    shas = lambda: {r["clip_id"]: r["sha256"] for r in csv.DictReader(open(project / "data" / "clips_manifest.csv"))}
    assert "Fixed 3" in subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    fixed = shas()
    assert hashlib.sha256(clip.read_bytes()).hexdigest() == fixed["pipa_zn2_0"]
    clip.write_bytes(before)  # a collaborator with the old audio and the new manifest
    subprocess.run(cmd, check=True)
    assert shas() == fixed and hashlib.sha256(clip.read_bytes()).hexdigest() == fixed["pipa_zn2_0"]
