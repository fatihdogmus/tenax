#!/bin/bash
set -euo pipefail

SCALE=$1
PIECE=10000

pgbench --initialize --init-steps dtp --scale "$SCALE" --host "$PGHOST" --username "$PGUSER" "$PGDATABASE"

copy_piece() {
  local kind=$1
  local first=$2
  local last=$3
  awk -v kind="$kind" -v first="$first" -v last="$last" '
    BEGIN {
      if (kind == "branches") {
        for (bid = first; bid <= last; bid++) printf "%d\t0\t\\N\n", bid
      } else if (kind == "tellers") {
        for (tid = first; tid <= last; tid++) printf "%d\t%d\t0\t\\N\n", tid, int((tid - 1) / 10) + 1
      } else {
        for (aid = first; aid <= last; aid++) printf "%d\t%d\t0\t\n", aid, int((aid - 1) / 100000) + 1
      }
    }' |
    psql --quiet --set ON_ERROR_STOP=1 --command "COPY pgbench_$kind FROM STDIN"
}
export -f copy_piece

load_pieces() {
  local kind=$1
  local rows=$2
  for ((first = 1; first <= rows; first += PIECE)); do
    last=$((first + PIECE - 1))
    echo "$kind $first $((last < rows ? last : rows))"
  done | xargs --max-procs 8 --max-args 3 bash -euo pipefail -c 'copy_piece "$1" "$2" "$3"' copy
}

load_pieces branches "$SCALE"
load_pieces tellers "$((SCALE * 10))"
load_pieces accounts "$((SCALE * 100000))"
