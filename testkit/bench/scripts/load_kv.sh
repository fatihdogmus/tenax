#!/bin/bash
set -euo pipefail

ROWS=$1
export PIECE=10000

copy_piece() {
  awk -v first="$1" -v last="$2" 'BEGIN { for (k = first; k <= last; k++) printf "%d\t0\t%0100d\n", k, k }' |
    psql --quiet --set ON_ERROR_STOP=1 --command "COPY kv FROM STDIN"
}
export -f copy_piece

psql --quiet --set ON_ERROR_STOP=1 --command "CREATE TABLE kv (k bigint PRIMARY KEY, n bigint NOT NULL, v text NOT NULL)"
for ((first = 1; first <= ROWS; first += PIECE)); do
  last=$((first + PIECE - 1))
  echo "$first $((last < ROWS ? last : ROWS))"
done | xargs --max-procs 8 --max-args 2 bash -euo pipefail -c 'copy_piece "$1" "$2"' copy
