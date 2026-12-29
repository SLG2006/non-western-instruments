#!/usr/bin/env bash
# HUMAN-RUN. Download ChMusic (about 530 MB), unpack it and import its erhu, pipa, dizi and guzheng solos.
#   bash scripts/proposed/get_chmusic.sh        (safe to re-run)
#
# EVALUATION ONLY. The MIT license in the ChMusic repository covers its code; no terms are stated for the audio.
# The clips are used in the tests and build_release.py leaves them out of every public release.
# If the authors grant a license in writing, the license can be changed later.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=python3; [ -x .venv/bin/python3 ] && PY=.venv/bin/python3
D=data/external/chmusic; F=$D/ChMusic.archive
mkdir -p "$D/files"
if [ ! -f "$F" ]; then
  # The link in the ChMusic README, in its direct-download form.
  curl -fL -o "$F.part" "https://drive.usercontent.google.com/download?id=1rfbXpkYEUGw5h_CZJtC7eayYemeFMzij&export=download&confirm=t" || true
  size=$(wc -c < "$F.part" 2>/dev/null || echo 0)
  if [ "$size" -lt 100000000 ]; then  # Google sent a web page instead of the file
    echo "Google Drive did not send the file. Download it in your browser from"
    echo "  https://drive.google.com/file/d/1rfbXpkYEUGw5h_CZJtC7eayYemeFMzij/view"
    echo "save it as  $PWD/$F  and run this script again."
    exit 1
  fi
  mv "$F.part" "$F"
fi
if [ -z "$(find "$D/files" -name '*.wav' | head -1)" ]; then
  echo "Unpacking..."
  case "$(file -b "$F")" in
    Zip*) unzip -q -o "$F" -d "$D/files" ;;
    *) if command -v unar >/dev/null; then unar -q -f -o "$D/files" "$F"
       else tar -xf "$F" -C "$D/files" || { echo "Run: brew install unar   then run this script again."; exit 1; }; fi ;;
  esac
fi
[ -f "$D/recordings.csv" ] || $PY scripts/proposed/chmusic_sheet.py
$PY scripts/proposed/import_external.py import chmusic
