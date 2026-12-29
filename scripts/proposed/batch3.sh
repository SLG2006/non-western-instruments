#!/usr/bin/env bash
# HUMAN-RUN, from your own terminal (it downloads from Freesound, Commons and Google Drive).
#
#   caffeinate -i bash scripts/proposed/batch3.sh            round 1
#   caffeinate -i bash scripts/proposed/batch3.sh round2     after round 1 is fully labeled
#
# Round 1: rules, new search, ChMusic, then clips. Recordings that already gave a usable clip can go up to 6 clips.
#          Every new recording gives ONE clip, so an unusable recording costs one listen and not three.
# Round 2: recordings that passed in round 1 are cut further, up to the same limits.
# Safe to re-run: searches are cached, audio is kept, and a clip is never cut twice.
set -euo pipefail
export GIT_PAGER=cat GH_PAGER=cat
cd "$(dirname "$0")/../.."
PY=python3; [ -x .venv/bin/python3 ] && PY=.venv/bin/python3
B=batch2-tools
TARGETS="erhu pipa dizi guzheng charango quena siku bombo oud ney qanun darbuka"
command -v ffmpeg >/dev/null || { echo "ffmpeg is missing: brew install ffmpeg"; exit 1; }
[ "$(git branch --show-current)" = "$B" ] || { echo "Switch to the $B branch first: git switch $B"; exit 1; }

if [ "${1:-}" != round2 ]; then
  echo "== 1/5 Rules";             $PY scripts/proposed/apply_batch3_rules.py
  echo "== 2/5 Search (a few minutes the first time)"
  for i in $TARGETS; do $PY scripts/scout.py --instrument "$i" --refresh batch3; done
  echo "== 3/5 ChMusic";           bash scripts/proposed/get_chmusic.sh || echo ">> ChMusic skipped for now; the rest continues."
else
  $PY scripts/validate.py --stage labels --labels-complete | tail -1 || { echo "Finish labeling round 1 first."; exit 1; }
fi

echo "== 4/5 License check and clips"
$PY scripts/curate.py | tail -1
before=$(($(wc -l < data/clips_manifest.csv) - 1))
for i in $TARGETS; do $PY scripts/clip.py --instrument "$i" --by-ear --max-new 40; done
for i in sitar tabla; do $PY scripts/clip.py --instrument "$i" --by-ear --max-new 0; done  # controls: known recordings only
after=$(($(wc -l < data/clips_manifest.csv) - 1))
$PY scripts/validate.py --stage candidates --stage approved --stage clips | tail -3
$PY scripts/label_desk.py groups
$PY scripts/label_desk.py next
echo; echo "New clips to label: $((after - before))"

echo "== 5/5 Share the code and tables with your collaborator (no audio)"
FILES="config/pipeline.json config/licenses.json config/instruments.json scripts/common.py scripts/validate.py
 scripts/curate.py scripts/scout.py scripts/clip.py scripts/proposed src/eval_common.py src/dataset_table.py
 src/build_release.py tests data/external_sources.csv data/candidates data/approved.csv data/rejected.csv data/flags.csv
 data/clips_manifest.csv labels/queue.csv docs/batch3.md README.md"
git add -- $FILES
if git diff --cached --quiet -- $FILES; then echo "Nothing new to commit."
else git commit -q -m "Batch 3 ${1:-round1}: rules, sources and clips to label" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_014pZqi1QDEfAQ8eh5ZMr64M" -- $FILES; fi
git push origin $B || echo ">> Push failed. Labeling can start; run  git push origin $B  later."
echo; echo "READY. Label with:   $PY scripts/proposed/label_fast.py"
echo "After each group:    $PY scripts/label_desk.py next     then label again"
