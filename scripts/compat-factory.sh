#!/usr/bin/env bash
# The factory leg of the `compat` job: runs the read verbs of the tehas
# adapter (skills/millwright/adapters/tehas/factory.sh, through
# skills/millwright/scripts/factory) over MCP, MW_REACH=mcp, against a
# released tehas factory's own read-only MCP server.
#
# The server is the release's libexec/tehas-mcp, started here on the
# loopback with a fixture store (scripts/fixtures/factory-store: the
# live/, mcp/ and logs/ directories a factory host writes) and a key made
# for this run. It needs no GitHub App key, no Docker and no network, and
# it is stopped when this script ends. Everything it writes is under a
# scratch directory of its own.
#
# Usage: scripts/compat-factory.sh <tehas release dir> <industry bin dir>
#   <tehas release dir>  the unpacked factory release (it holds libexec/)
#   <industry bin dir>   holds industry-millwright and industry-mcp
# Exit: 0 every read verb answered from the server, 1 one did not, 2 a
# program or the store is missing, 3 the server did not start.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
top=$(cd "$here/.." && pwd)
rel=${1:-}
bin=${2:-}
if [ -z "$rel" ] || [ -z "$bin" ]; then
  echo "usage: compat-factory.sh <tehas release dir> <industry bin dir>" >&2
  exit 2
fi
rel=$(cd "$rel" && pwd) || exit 2
bin=$(cd "$bin" && pwd) || exit 2
store=$here/fixtures/factory-store
for f in "$rel/libexec/tehas-mcp" "$bin/industry-millwright" "$bin/industry-mcp"; do
  if [ ! -x "$f" ]; then
    echo "compat-factory: no program at $f" >&2
    exit 2
  fi
done
if [ ! -d "$store/live" ]; then
  echo "compat-factory: no fixture store at $store" >&2
  exit 2
fi
version=$(cat "$rel/VERSION" 2>/dev/null || echo unknown)

tmp=$(mktemp -d) || exit 2
pid=""
# The server is stopped, and the scratch directory removed, however this ends.
trap '[ -z "$pid" ] || { kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null; }; rm -rf "$tmp"' EXIT

# A copy, so the server and the verbs touch nothing in the tree.
cp -R "$store" "$tmp/store"
mkdir -p "$tmp/store/mcp" "$tmp/store/logs" "$tmp/home/.config/millwright"
# The store's files carry the time of the run, so no answer is stale.
now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
find "$tmp/store" -type f -exec sed -i "s/@NOW@/$now/g" {} +

key=$(head -c 48 /dev/urandom | base64 | tr -d '\n/+=' | cut -c1-48)
port=$(( 20000 + RANDOM % 20000 ))
TEHAS_MCP_KEYS=$key "$rel/libexec/tehas-mcp" \
  --live "$tmp/store/live" --sessions "$tmp/store/mcp" --logs "$tmp/store/logs" \
  --listen "127.0.0.1:$port" --server-version "$version" >"$tmp/server.log" 2>&1 &
pid=$!

# Up when it refuses a request with no key, as tehasbot health asks it.
up=""
for _ in $(seq 1 50); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$port/mcp" || true)
  if [ "$code" = 401 ]; then up=1; break; fi
  if ! kill -0 "$pid" 2>/dev/null; then break; fi
  sleep 0.2
done
if [ -z "$up" ]; then
  echo "compat-factory: the MCP server of $version did not start" >&2
  cat "$tmp/server.log" >&2
  exit 3
fi
echo "server  tehas $version tehas-mcp on 127.0.0.1:$port"

printf '%s\n' "$key" >"$tmp/home/.config/millwright/f1.mcp-key"
chmod 600 "$tmp/home/.config/millwright/f1.mcp-key"
cat >"$tmp/home/.config/millwright/f1.env" <<EOF
MW_INDUSTRY=i1
MW_FACTORY=f1
MW_ADAPTER=tehas
MW_REPO=o/r
MW_REACH=mcp
MW_MCP_URL=http://127.0.0.1:$port/mcp
MW_MCP_KEY_FILE=$tmp/home/.config/millwright/f1.mcp-key
EOF

fails=0
verb() { # name, then the verb and its arguments
  local name=$1 out rc
  shift
  out=$(env -i PATH="$bin:/usr/bin:/bin" HOME="$tmp/home" MW_FACTORY=f1 \
    "$top/skills/millwright/scripts/factory" "$@" 2>&1)
  rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "FAIL  $name: exit $rc"
    printf '%s\n' "$out" | sed 's/^/      /' | head -n 20
    fails=1
  elif printf '%s\n' "$out" | grep -q '^source health-page'; then
    echo "FAIL  $name: answered from the health page, not over MCP"
    fails=1
  else
    echo "ok    $name"
    printf '%s\n' "$out" | sed 's/^/      /' | head -n 12
  fi
}
verb "status" status
verb "status --json" status --json
verb "history" history
verb "history of one issue" history 7
verb "decisions" decisions 5
verb "park-evidence" park-evidence 7

if [ "$fails" -ne 0 ]; then
  echo "--- server log" >&2
  cat "$tmp/server.log" >&2
fi
exit "$fails"
