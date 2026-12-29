#!/usr/bin/env bash
# HUMAN-RUN. Download the PipaSet preview (692.9 MB, CC BY 4.0), check it, unpack it and list it.
#   bash scripts/proposed/get_pipaset.sh        (re-run it to resume a broken download)
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=python3; [ -x .venv/bin/python3 ] && PY=.venv/bin/python3
D=data/external/pipaset; F=$D/Preview_pipaset_v1.rar; WANT=6778fba1863800edd2ee5e9c9d33e765
sum() { $PY -c "import hashlib,sys;h=hashlib.md5();f=open(sys.argv[1],'rb');[h.update(b) for b in iter(lambda:f.read(1<<20),b'')];print(h.hexdigest())" "$1"; }
mkdir -p "$D/files"
if [ ! -f "$F" ]; then
  curl -fL -C - -o "$F.part" "https://zenodo.org/records/6760047/files/Preview_pipaset_v1.rar?download=1"
  [ "$(sum "$F.part")" = "$WANT" ] || { echo "Checksum does not match Zenodo's. Do not use $F.part."; exit 1; }
  mv "$F.part" "$F"
fi
echo "Checksum OK. Unpacking..."
if command -v unar >/dev/null; then unar -q -f -o "$D/files" "$F"
else tar -xf "$F" -C "$D/files" || { echo "macOS could not unpack it. Run: brew install unar   then run this script again."; exit 1; }
fi
$PY scripts/proposed/import_external.py scan pipaset --source zenodo --instrument pipa \
  --record https://zenodo.org/records/6760047 --license https://creativecommons.org/licenses/by/4.0/
