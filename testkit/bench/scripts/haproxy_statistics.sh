#!/bin/bash
set -euo pipefail

exec 3<>/dev/tcp/address/8404
printf 'GET /;csv HTTP/1.0\r\n\r\n' >&3
cat <&3
