#!/bin/bash
set -euo pipefail

ROWS=$1
PIECE=10000

psql --quiet --set ON_ERROR_STOP=1 \
  --command "DROP TABLE IF EXISTS scan_results" \
  --command "DROP TABLE IF EXISTS scanned" \
  --command "CREATE TABLE scanned (id int PRIMARY KEY, n bigint NOT NULL, changes bigint NOT NULL)" \
  --command "CREATE TABLE scan_results (rows_seen bigint NOT NULL, total bigint NOT NULL)"

copy_piece() {
  awk -v first="$1" -v last="$2" 'BEGIN { for (k = first; k <= last; k++) printf "%d\t0\t0\n", k }' |
    psql --quiet --set ON_ERROR_STOP=1 --command "COPY scanned FROM STDIN"
}
export -f copy_piece

for ((first = 1; first <= ROWS; first += PIECE)); do
  last=$((first + PIECE - 1))
  echo "$first $((last < ROWS ? last : ROWS))"
done | xargs --max-procs 8 --max-args 2 bash -euo pipefail -c 'copy_piece "$1" "$2"' copy
