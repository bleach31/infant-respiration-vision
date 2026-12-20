#!/bin/sh
set -eu

printf 'Content-Type: application/json\r\nCache-Control: no-store\r\n\r\n'

if busybox nc -z -w 2 camera-viewer 8080 >/dev/null 2>&1; then
  printf '{"viewer":"listening"}\n'
else
  printf '{"viewer":"unreachable"}\n'
fi
