#!/bin/sh
# Narration only (no render): runs narration_prep.py with the same retries as start.sh, so every cut can be checked BEFORE the render.
# usage (from an empty scratch folder, which then holds prep/ and prep_final.log):  sh <repo>/scripts/video-tools/long/prep.sh <script.json>
SCRIPT="$(cd "$(dirname "$1")" && pwd -W 2>/dev/null || pwd)/$(basename "$1")"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && (pwd -W 2>/dev/null || pwd))"
mkdir -p prep && cp "$REPO/.env.deploy" prep/ && cd prep || exit 1
TRY=0
while [ $TRY -lt 40 ]; do
  TRY=$((TRY+1))
  echo "prep attempt $TRY at $(date -u)"
  PYTHONIOENCODING=utf-8 python -u "$REPO/scripts/video-tools/ops/narration_prep.py" "$SCRIPT" --upload > ../prep_final.log 2>&1
  grep -E "^chunk|GEMINI|no transcript|SUMMARY" ../prep_final.log | tail -20
  if grep -q "GEMINI FAILED" ../prep_final.log; then echo "Gemini TTS quota not back yet, waiting 5 minutes"; sleep 300
  elif grep -q "no transcript" ../prep_final.log; then echo "transcription not available, waiting 10 minutes"; sleep 600
  elif grep -q "^Traceback" ../prep_final.log; then echo "preparation crashed (see prep_final.log), trying again in 3 minutes"; sleep 180
  else break; fi
done
echo "prep finished at $(date -u)"
