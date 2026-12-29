#!/usr/bin/env bash
# HUMAN-RUN, after the batch 3 re-check is finished. One command:
#   caffeinate -i bash scripts/proposed/finish_batch3.sh
#
# 1 apply the re-check  2 checks, new split, counts, commit  3 model features for the new clips
# 4 Test 1, Test 2 and Test 2 over 20 splits, plus the sensitivity runs  5 chart, commit, push to the open PR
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

echo "== 1/5 Apply the re-check"
$PY scripts/proposed/recheck_fast.py --batch3 --apply

echo "== 2/5 Checks, split, counts, commit"
$PY scripts/validate.py --stage candidates --stage approved --stage clips --stage labels --labels-complete | tail -3
$PY scripts/make_splits.py
$PY scripts/validate.py --stage splits | tail -3
$PY scripts/label_desk.py agreement
$PY src/dataset_table.py
share "Batch 3 labels, re-check and new split" labels/labels.csv labels/queue.csv labels/recheck3_list.csv \
  labels/recheck3_answers.csv labels/agreement.json labels/summary.json data/splits.csv results/dataset \
  scripts/proposed src/eval_common.py src/test1.py src/test2_repeat.py tests docs/batch3.md

echo "== 3/5 Model features (the slow step; it prints the time left)"
$PY src/features.py --model panns_cnn14 --checkpoint "checkpoints/Cnn14_mAP=0.431.pth" --class-labels $CSV
$PY src/features.py --model beats --checkpoint checkpoints/BEATs_iter3_plus_AS2M_finetuned_on_AS2M_cpt2.pt \
  --class-labels $CSV --beats-src third_party/beats

echo "== 4/5 Tests"
for m in panns_cnn14 beats; do
  for x in "" "--exclude-padded" "--only released" "--only no-loops"; do
    $PY src/test1.py run --model $m --class-labels $CSV --ontology $ONT $x
  done
  for x in "" "--exclude-padded"; do $PY src/test2_probe.py --model $m $x; done
done
$PY src/test2_repeat.py run
for x in released no-loops; do  # a small subset may have no valid split; that must not stop the rest
  $PY src/test2_repeat.py run --only $x || echo ">> Test 2 over 20 splits, $x: not possible"
done

echo "== 5/5 Chart, commit, push"
newest() { ls -t results/$1_2*.json | head -1; }
$PY src/plot_test2.py "$(newest test2_panns_cnn14)" "$(newest test2_beats)"
$PY scripts/validate.py --stage results | tail -2
share "Batch 3 results" results
git push origin $B
echo; echo "ALL DONE. Tell Claude the run finished."
