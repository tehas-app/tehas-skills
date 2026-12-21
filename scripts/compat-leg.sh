#!/usr/bin/env bash
# One leg of the `compat` job: the skills against one released core, by
# tag. CI runs it once for each tag of compat.toml's `tested` lists; it
# runs the same way on a person's machine.
#
# Usage: scripts/compat-leg.sh <repo> <tag> <work dir>
#
# - tehas-app/tehas-industry: the release's industry-millwright runs the
#   millwright's own tests (scripts/test-skills.sh).
# - tehas-app/tehas-factory: the release's own MCP server serves a fixture
#   store, and the adapter's read verbs ask it over MCP
#   (scripts/compat-factory.sh), with the industry-millwright and
#   industry-mcp of the industry release the skills were copied from
#   (compat.toml's [source] tag).
#
# Each release is downloaded and checked by scripts/fetch-core.sh first.
# Exit: the leg's own exit status; 2 a core this script does not know.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=${1:-}
tag=${2:-}
work=${3:-}
if [ -z "$repo" ] || [ -z "$tag" ] || [ -z "$work" ]; then
  echo "usage: compat-leg.sh <repo> <tag> <work dir>" >&2
  exit 2
fi
mkdir -p "$work" || exit 2
work=$(cd "$work" && pwd) || exit 2

fetch() { # repo tag dir; prints the unpacked folder
  local out rc
  out=$("$here/fetch-core.sh" "$1" "$2" "$3")
  rc=$?
  printf '%s\n' "$out" | sed '$d' >&2
  [ "$rc" -eq 0 ] || return "$rc"
  printf '%s\n' "$out" | tail -n 1
}

case "$repo" in
  tehas-app/tehas-industry)
    x=$(fetch "$repo" "$tag" "$work/industry-$tag") || exit
    exec "$here/test-skills.sh" "$x/industry-millwright"
    ;;
  tehas-app/tehas-factory)
    src=$(python3 -I -c 'import sys, tomllib; print(tomllib.load(open(sys.argv[1], "rb"))["source"]["tag"])' \
      "$here/../compat.toml")
    if [ -z "$src" ]; then
      echo "compat-leg: compat.toml names no [source] tag" >&2
      exit 2
    fi
    ind=$(fetch tehas-app/tehas-industry "$src" "$work/industry-$src") || exit
    fac=$(fetch "$repo" "$tag" "$work/factory-$tag") || exit
    mcp=$(find "$fac" -maxdepth 3 -path '*/libexec/tehas-mcp' -type f | head -n 1)
    if [ -z "$mcp" ]; then
      echo "compat-leg: no libexec/tehas-mcp in $repo $tag" >&2
      exit 1
    fi
    exec "$here/compat-factory.sh" "$(dirname "$(dirname "$mcp")")" "$ind"
    ;;
  *)
    echo "compat-leg: no leg for $repo" >&2
    exit 2
    ;;
esac
