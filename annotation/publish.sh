#!/usr/bin/env bash
# HUMAN-RUN. Puts the listening website online (GitHub Pages) and prints the links.
#   bash annotation/publish.sh "https://script.google.com/macros/s/.../exec"
# The address comes from the Google Sheet script. Later runs can leave it out. Safe to re-run.
set -euo pipefail
export GIT_PAGER=cat GH_PAGER=cat
cd "$(dirname "$0")/.."
ROOT=$PWD; R=data/external/listening_round1; REPO=listening-study
PY=python3; [ -x .venv/bin/python3 ] && PY=.venv/bin/python3
[ -f "$R/key.csv" ] || { echo "The site is not built yet."; exit 1; }
URL=${1:-$(sed -n 's/.*endpoint: "\(.*\)".*/\1/p' "$R/site/config.js")}
case "$URL" in https://script.google.com/*/exec) ;; *) echo "Give the web app address. It starts with https://script.google.com/ and ends in /exec"; exit 1;; esac

echo "== 1/4 Testing the Google Sheet"
KEY=$(sed -n 2p "$R/links.csv" | cut -d, -f2 | tr -d '\r')
ANSWER=$(printf '{"key":"%s","test":true,"items":[{"kind":"setup_check","session":"setup","seq":1}]}' "$KEY" |
  curl -sSL --max-time 60 -H 'Content-Type: text/plain' --data-binary @- "$URL" || true)
case "$ANSWER" in
  '{"ok":true'*) echo "The sheet works. A row marked setup_check is now in its 'listeners' tab." ;;
  '{'*) echo "The sheet refused the test: $ANSWER"; echo "Paste apps_script.txt again and deploy a new version."; exit 1 ;;
  *) echo "Google did not run the script. In Deploy > Manage deployments, set 'Who has access' to 'Anyone' and try again."; exit 1 ;;
esac
printf 'window.STUDY = {endpoint: "%s"};\n' "$URL" > "$R/site/config.js"
$PY annotation/build_site.py --refresh

echo "== 2/4 Uploading (57 MB the first time)"
OWNER=$(gh api user -q .login)
cd "$R/site"
[ -d .git ] || git init -q -b main
git add -A
git diff --cached --quiet || git commit -q -m "Listening study"
if gh repo view "$OWNER/$REPO" >/dev/null 2>&1; then
  git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$OWNER/$REPO.git"
else
  gh repo create "$REPO" --public --description "Listening study" --source . --remote origin
fi
git push -q -u origin main
gh api "repos/$OWNER/$REPO/pages" >/dev/null 2>&1 || \
  gh api -X POST "repos/$OWNER/$REPO/pages" -f "source[branch]=main" -f "source[path]=/" >/dev/null
cd "$ROOT"

echo "== 3/4 Waiting for the website (usually 1 to 3 minutes)"
BASE="https://$(echo "$OWNER" | tr 'A-Z' 'a-z').github.io/$REPO"
for i in $(seq 1 60); do
  curl -fsS "$BASE/config.js?$RANDOM" 2>/dev/null | grep -qF "$URL" && break
  [ "$i" = 60 ] && { echo "Not online yet. Run this command again in a few minutes."; exit 1; }
  sleep 10
done
$PY - "$BASE" "$R" <<'EOF' | tee "$R/links.txt"
import csv, sys
base, r = sys.argv[1:]
names = {"andean": "Andean (Spanish)", "middle_east": "Middle Eastern (English)", "chinese": "Chinese (English)",
         "cross": "All three regions (English), not in use",
         "percussion": "Percussion (English)", "middle_east_2": "Middle Eastern, second expert (English)"}
rows = list(csv.DictReader(open(f"{r}/links.csv")))
print("\nLINKS TO SEND")
for x in rows: print(f"  {names[x['set']]}\n    {base}/?k={x['code']}")
print("\nLINKS FOR YOUR TEST (answers are marked as test)")
for x in rows: print(f"  {names[x['set']]}\n    {base}/?k={x['code']}&test=1")
EOF

echo; echo "== 4/4 Sharing the code with your collaborator (no links, no answer key)"
F="annotation docs/listening_study.md tests/test_listening.py"
git add -- $F
git diff --cached --quiet -- $F || git commit -q -m "Listening study: sample rules, labeling page, sheet script" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_014pZqi1QDEfAQ8eh5ZMr64M" -- $F
git push -q origin HEAD || echo ">> Push failed. The website is fine; run  git push  later."
echo "DONE. The links are saved in $R/links.txt"
