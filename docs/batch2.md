# Batch 2: what changed and how to follow along (December 2026)

Goal: grow from 256 usable non-Western clips (dataset v1.0.1) toward 800, with more performers for the thin instruments.

## Decisions
- The cap of 60 clips per instrument is lifted. The caps of 3 clips per recording and 12 per uploader stay.
- 356 new clips were cut on 2026-12-26: sitar 136, tabla 109, darbuka 51, erhu 29, dizi 23, guzheng 8. Santiago is labeling them.
- No audio model proposes or checks labels, because audio models are what the project tests.
- Two new sources: Zenodo datasets and recordings from musicians with written consent.
- The Internet Archive was surveyed. It has almost nothing usable for the thin instruments (`data/source_survey/`).

## New and changed files
| File | What it does |
|---|---|
| `scripts/proposed/label_fast.py` | One-key labeling. Same queue and same output rows as `label_tool.py` |
| `scripts/proposed/next_batch.sh` | Lifts the cap, cuts the new clips and builds the queue (already run) |
| `scripts/proposed/survey_archive.py` | Counts Internet Archive items by license (already run) |
| `scripts/proposed/get_pipaset.sh` | Downloads and unpacks the PipaSet preview (CC BY 4.0) |
| `scripts/proposed/import_external.py` | Imports Zenodo and musician recordings into the pipeline |
| `scripts/proposed/allow_external_sources.py` | Edits `scripts/validate.py` to accept those two sources. Santiago applies it |
| `scripts/wav_header.py`, `scripts/proposed/fix_wav_headers.py` | Make every clip readable in Python 3.11 and older. Samples do not change |
| `scripts/clip.py` | Writes the plain header from now on |
| `src/build_release.py`, `src/dataset_table.py`, `src/eval_common.py` | Count and credit the two new sources |
| `data/external_sources.csv` | Authors to credit for each Zenodo dataset |
| `tests/test_external_sources.py` | Tests for all of the above |
| `docs/outreach/` | Drafts: permission request to an archive, request to musicians (English and Spanish) |

## Getting the audio
Audio is not in this repository. Ask Santiago for the current clips zip and unpack it at the repository root, then run:

    python3 scripts/proposed/fix_wav_headers.py
    python3 scripts/validate.py --stage clips

The first command is safe to repeat. The second should print PASS.

## Not in the repository
Audio, consent replies (`data/external/`) and model checkpoints stay on Santiago's machine.
If you will label clips as a second labeler, do not open `labels/labels.csv` first.
