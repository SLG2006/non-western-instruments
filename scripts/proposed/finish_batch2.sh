#!/usr/bin/env bash
# HUMAN-RUN, after batch 2 is fully labeled. One command, no typing needed:
#   caffeinate -i bash scripts/proposed/finish_batch2.sh
#
# 1 checks, new split, counts  2 commit  3 model features for the new clips
# 4 Test 1 and Test 2, both models, with and without padded clips  5 chart, commit, push to the open PR
# Re-run it if it stops: finished features are kept. Each run of step 4 writes new, dated result files.
set -euo pipefail
export GIT_PAGER=cat GH_PAGER=cat
cd "$(dirname "$0")/../.."
PY=.venv/bin/python3; [ -x "$PY" ] || { echo ".venv is missing"; exit 1; }
B=batch2-tools; CSV=data/audioset/class_labels_indices.csv; ONT=data/audioset/ontology.json
[ "$(git branch --show-current)" = "$B" ] || { echo "Switch to the $B branch first: git switch $B"; exit 1; }
share() {  # message, then the exact files
  local m=$1; shift
  git add -- "$@"
  git diff --cached --quiet -- "$@" && { echo "Nothing new to commit."; return 0; }
  git commit -q -m "$m" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_014pZqi1QDEfAQ8eh5ZMr64M" -- "$@"
  echo "Committed: $m"
}

if [ "${1:-}" != --chart-only ]; then  # --chart-only: use the newest results, do not run the tests again
echo "== 1/5 Checks, split and counts"
$PY scripts/validate.py --stage candidates --stage approved --stage clips --stage labels --labels-complete | tail -3
$PY scripts/make_splits.py
$PY scripts/validate.py --stage splits | tail -3
$PY scripts/label_desk.py agreement
$PY src/dataset_table.py

echo "== 2/5 Commit labels and split"
share "Batch 2 labels, re-check and new split" labels/labels.csv labels/queue.csv labels/recheck_list.csv \
  labels/recheck_answers.csv labels/agreement.json labels/summary.json data/splits.csv data/clips_manifest.csv \
  data/candidates data/approved.csv data/rejected.csv data/flags.csv results/dataset \
  scripts/make_splits.py scripts/validate.py scripts/proposed docs/batch2.md

echo "== 3/5 Model features (the slow step; it prints the time left)"
$PY src/features.py --model panns_cnn14 --checkpoint "checkpoints/Cnn14_mAP=0.431.pth" --class-labels $CSV
$PY src/features.py --model beats --checkpoint checkpoints/BEATs_iter3_plus_AS2M_finetuned_on_AS2M_cpt2.pt \
  --class-labels $CSV --beats-src third_party/beats

echo "== 4/5 Tests"
for m in panns_cnn14 beats; do
  for x in "" --exclude-padded; do
    $PY src/test1.py run --model $m --class-labels $CSV --ontology $ONT $x
    $PY src/test2_probe.py --model $m $x
  done
done

fi
echo "== 5/5 Chart, commit, push"
newest() { ls -t results/$1_2*.json | head -1; }
$PY src/plot_test2.py "$(newest test2_panns_cnn14)" "$(newest test2_beats)"
$PY scripts/validate.py --stage results | tail -2
share "Batch 2 results" results src/plot_test2.py src/test2_repeat.py tests/test_repeat.py docs/batch2.md scripts/proposed/finish_batch2.sh
git push -u origin $B
gh pr view $B --json url -q .url || true
echo; echo "ALL DONE. Tell Claude the run finished."
