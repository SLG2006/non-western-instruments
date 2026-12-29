#!/usr/bin/env bash
# HUMAN-RUN. Put the batch 2 work on GitHub as a pull request. Re-run it to add later changes to the
# same pull request, until it is merged. It names every file it shares; nothing else is committed.
#   bash scripts/proposed/share_batch2.sh
set -euo pipefail
export GIT_PAGER=cat GH_PAGER=cat  # no paging: never wait at a ":" prompt
cd "$(dirname "$0")/../.."
B=batch2-tools
FILES=(.gitignore README.md config/pipeline.json docs/batch2.md docs/outreach data/clips_manifest.csv
  data/candidates data/approved.csv data/rejected.csv data/flags.csv data/external_sources.csv data/source_survey
  scripts/validate.py scripts/clip.py scripts/wav_header.py scripts/proposed
  src/build_release.py src/dataset_table.py src/eval_common.py tests/test_external_sources.py)
if git show-ref -q --verify "refs/heads/$B"; then git switch "$B"; else git switch -c "$B"; fi
git add -- "${FILES[@]}"
echo "Files in this commit:"; git diff --cached --stat -- "${FILES[@]}"
if git diff --cached --quiet -- "${FILES[@]}"; then echo "Nothing new to commit."; else
  git commit -q -F - -- "${FILES[@]}" <<'MSG'
Batch 2: new clips, Zenodo and musician sources, WAV header fix, release scripts

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_014pZqi1QDEfAQ8eh5ZMr64M
MSG
fi
git push -u origin "$B"
if ! gh pr view "$B" --json state -q .state 2>/dev/null | grep -qx OPEN; then
  gh pr create --base main --head "$B" --title "Batch 2: new clips, new sources, WAV header fix" --body-file - <<'MSG'
Start with `docs/batch2.md`: it lists the decisions, every new or changed file, and how to get the audio.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_014pZqi1QDEfAQ8eh5ZMr64M
MSG
fi
gh pr view "$B" --json url -q .url
