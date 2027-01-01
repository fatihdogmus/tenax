#!/bin/bash
set -euo pipefail

cat "$1".[0-9]* | awk '
  $3 !~ /^[0-9]+$/ { failed[$4 " " $3]++; lost[$4 " " $3] += $7; next }
  {
    unit = 1
    while ($3 / unit >= 1000) unit *= 10
    times[$4 " " int($3 / unit) * unit]++
    done[$4]++
    if ($7 > 0) retried[$4]++
    retries[$4] += $7
  }
  END {
    for (script in done) print "done", script, done[script], retried[script] + 0, retries[script] + 0
    for (kind in failed) print "failed", kind, failed[kind], lost[kind]
    for (key in times) {
      split(key, parts, " ")
      print "time", parts[1], parts[2], times[key]
    }
  }'
rm "$1".[0-9]*
