#!/usr/bin/env bash
# Runs the millwright's own tests, skills/millwright/scripts/test.sh, with
# a released industry-millwright. test.sh is a byte-for-byte copy from
# tehas-industry (SOURCE.md) and builds the binary with cargo in
# tehas-industry's tree when INDUSTRY_MILLWRIGHT is not set, which cannot
# work here. So this wrapper always sets it, and test.sh stays unchanged.
#
# Usage: scripts/test-skills.sh <industry-millwright>
#        INDUSTRY_MILLWRIGHT=<industry-millwright> scripts/test-skills.sh
# Exit: test.sh's exit status; 2 when no runnable binary is given.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bin=${1:-${INDUSTRY_MILLWRIGHT:-}}
if [ -z "$bin" ]; then
  echo "test-skills: name a released industry-millwright, as an argument or in INDUSTRY_MILLWRIGHT" >&2
  exit 2
fi
if [ ! -f "$bin" ] || [ ! -x "$bin" ]; then
  echo "test-skills: $bin is not a runnable file" >&2
  exit 2
fi
INDUSTRY_MILLWRIGHT=$(cd "$(dirname "$bin")" && pwd)/$(basename "$bin")
export INDUSTRY_MILLWRIGHT
exec "$here/../skills/millwright/scripts/test.sh"
