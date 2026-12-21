#!/usr/bin/env bash
# Downloads one released tehas core from its public GitHub release, checks
# it, and unpacks it: the first step of each leg of the `compat` job.
#
# Usage: scripts/fetch-core.sh <repo> <tag> <dir>
#   <repo>  a core named in scripts/core-keys.txt, such as tehas-app/tehas-factory
#   <tag>   the release, such as v2.2.0-beta.3
#   <dir>   where the package goes; it is unpacked into <dir>/x
#
# The checks, each stopping the run:
# - the package's .sha256 holds for it;
# - the key the core publishes at the tag (raw file at <key path>) is the
#   key in core-keys.txt;
# - minisign verifies the package's .minisig with that key, and the
#   trusted comment is `<name> <tag> <file>`, whole.
# A package already in <dir> under one of the core's names is used as it
# is, and checked all the same. Nothing is run from the package here.
#
# Exit: 0 checked and unpacked (the last line of output is the unpacked
# folder), 1 a check failed, 2 a bad command line or a missing program.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
repo=${1:-}
tag=${2:-}
dir=${3:-}
if [ -z "$repo" ] || [ -z "$tag" ] || [ -z "$dir" ]; then
  echo "usage: fetch-core.sh <repo> <tag> <dir>" >&2
  exit 2
fi
if ! [[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]; then
  echo "fetch-core: $tag is not a release tag" >&2
  exit 2
fi
for p in curl minisign sha256sum tar; do
  if ! command -v "$p" >/dev/null; then
    echo "fetch-core: $p is not installed" >&2
    exit 2
  fi
done
line=$(awk -v r="$repo" '$1 == r { print; exit }' "$here/core-keys.txt")
if [ -z "$line" ]; then
  echo "fetch-core: $repo is not in scripts/core-keys.txt" >&2
  exit 2
fi
read -r _ keypath key names <<<"$line"
mkdir -p "$dir" || exit 2
dir=$(cd "$dir" && pwd) || exit 2
cd "$dir" || exit 2

base=https://github.com/$repo/releases/download/$tag
IFS=, read -r -a all <<<"$names"
name=""
for n in "${all[@]}"; do
  if [ -f "$n-$tag-linux-x86_64.tar.gz" ]; then name=$n; break; fi
done
if [ -z "$name" ]; then
  for n in "${all[@]}"; do
    file=$n-$tag-linux-x86_64.tar.gz
    if curl -fsSL --retry 3 -o "$file.part" "$base/$file"; then
      mv "$file.part" "$file"
      name=$n
      break
    fi
    rm -f "$file.part"
  done
fi
if [ -z "$name" ]; then
  echo "fetch-core: no linux x86_64 package of $repo $tag under ${names//,/ or }" >&2
  exit 1
fi
file=$name-$tag-linux-x86_64.tar.gz
for s in sha256 minisig; do
  if [ ! -f "$file.$s" ] && ! curl -fsSL --retry 3 -o "$file.$s" "$base/$file.$s"; then
    echo "fetch-core: no $file.$s in the release" >&2
    exit 1
  fi
done

if ! sha256sum -c "$file.sha256"; then
  echo "fetch-core: $file does not match its .sha256" >&2
  exit 1
fi

published=$(curl -fsSL --retry 3 "https://raw.githubusercontent.com/$repo/$tag/$keypath" | sed -n 2p)
if [ "$published" != "$key" ]; then
  echo "fetch-core: $repo publishes another key at $tag ($keypath): '$published', core-keys.txt has '$key'" >&2
  exit 1
fi
echo "key     $repo $keypath at $tag is the key in core-keys.txt"

if ! out=$(minisign -Vm "$file" -P "$key" 2>&1); then
  printf '%s\n' "$out" >&2
  echo "fetch-core: $file's signature does not hold with $repo's key" >&2
  exit 1
fi
comment=$(printf '%s\n' "$out" | sed -n 's/^Trusted comment: //p')
if [ "$comment" != "$name $tag $file" ]; then
  echo "fetch-core: trusted comment '$comment', expected '$name $tag $file'" >&2
  exit 1
fi
echo "minisig $file: $comment"

rm -rf x
mkdir x
tar -xzf "$file" -C x || exit 1
echo "$dir/x"
