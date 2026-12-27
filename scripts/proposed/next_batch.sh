#!/usr/bin/env bash
# HUMAN-RUN, from your own terminal (it downloads from Freesound and Commons).
#
# Batch 2 (decided 2026-12-26): lift ONLY the 60-clips-per-instrument cap. The other rules stay:
# at most 3 clips per recording and 12 per uploader. Cuts new clips for the 14 non-Western
# instruments, checks them, and builds the first blind listening queue.
#
#   bash scripts/proposed/next_batch.sh
#
# Safe to re-run: clip.py resumes and never re-cuts a clip it already has.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=python3; [ -x .venv/bin/python3 ] && PY=.venv/bin/python3
command -v ffmpeg >/dev/null || { echo "ffmpeg is missing: brew install ffmpeg"; exit 1; }

# 1. Lift the per-instrument cap (your config file; a backup is kept the first time).
[ -f config/pipeline.before_batch2.json ] || cp config/pipeline.json config/pipeline.before_batch2.json
$PY - <<'EOF'
import json
p = "config/pipeline.json"
c = json.load(open(p))
c["max_clips_per_instrument"] = 999
json.dump(c, open(p, "w"), indent=2)
open(p, "a").write("\n")
print("config/pipeline.json: max_clips_per_instrument 60 -> 999; per recording",
      c["max_clips_per_source"], "per uploader", c["max_clips_per_group"], "(unchanged)")
EOF

# 2. Cut the new clips. Already downloaded recordings are reused from data/raw/.
before=$(($(wc -l < data/clips_manifest.csv) - 1))
for i in erhu pipa dizi guzheng charango quena siku bombo oud ney qanun darbuka sitar tabla; do
  $PY scripts/clip.py --instrument "$i"
done
after=$(($(wc -l < data/clips_manifest.csv) - 1))
echo; echo "New clips cut: $((after - before))  (manifest: $before -> $after)"

# 3. Check the clips stage. The 24 known WAV-header errors from November still show; the batch does not stop for them.
$PY scripts/validate.py --stage clips | tail -3 || true

# 4. Build the first queue (one listening group at a time) and show progress.
$PY scripts/label_desk.py groups
$PY scripts/label_desk.py next
echo
echo "Ready. Start labeling with:  $PY scripts/proposed/label_fast.py"
echo "When a group is done, run:   $PY scripts/label_desk.py next   and label again."
