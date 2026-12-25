#!/bin/sh
# Run inside the offline test container. The SDK producer and its build tree are absent.
set -eu
for profile in "$@"; do
  work="out/$profile"
  python3 tests/verify.py out/*-"$profile".tar.gz "$work" --bench
  sh tests/readback.sh "$work/bin" > "$work/bin/native.log"
  cat "$work/bin/native.log"
done
if [ "$#" -eq 3 ]; then
  python3 tools/report.py out > out/summary.json
  cat out/summary.json
fi

if [ "$#" -eq 1 ] && [ "$1" = Os ]; then
  python3 tools/release.py out
  python3 tests/packages.py out
fi
