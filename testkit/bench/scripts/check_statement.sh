#!/bin/bash
set -euo pipefail

FILE=$1
ORDER=$2
OUT=/tmp/check.out
ERR=/tmp/check.err
rm -f "$OUT" "$ERR"

START=$(date +%s%6N)
if ! psql --quiet --no-align --tuples-only --set ON_ERROR_STOP=1 --file "$FILE" >"$OUT" 2>"$ERR"; then
  cat "$ERR" >&2
  rm -f "$OUT" "$ERR"
  exit 1
fi
END=$(date +%s%6N)
if [ "$END" -ge "$START" ]; then
  ELAPSED=$((END - START))
else
  ELAPSED=0
fi

ROWS=$(wc -l < "$OUT")
if [ "$ORDER" = "ordered" ]; then
  HASH=$(md5sum "$OUT" | cut -d ' ' -f 1)
else
  HASH=$(LC_ALL=C sort "$OUT" | md5sum | cut -d ' ' -f 1)
fi
rm -f "$OUT" "$ERR"
printf 'ok %s %s %s\n' "$ELAPSED" "$ROWS" "$HASH"
