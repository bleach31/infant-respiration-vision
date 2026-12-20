#!/bin/sh
set -eu

printf 'Content-Type: application/json\r\nCache-Control: no-store\r\n\r\n'

if busybox nc -z -w 2 go2rtc 8554 >/dev/null 2>&1; then
  printf '{"go2rtc":"listening"}\n'
else
  printf '{"go2rtc":"unreachable"}\n'
fi
