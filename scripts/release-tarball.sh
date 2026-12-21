#!/usr/bin/env bash
# Builds the release files of one tag of tehas-skills, for the release
# workflow: the tarball of the skills, its .sha256, and compat.toml.
#
# Usage: scripts/release-tarball.sh <tag> <out dir>
#
# The tarball is tehas-skills-<tag>.tar.gz, everything in it under one top
# folder tehas-skills-<tag>/: VERSION (the tag), COMMIT (the commit it was
# built from), LICENSE, NOTICE, SOURCE.md, compat.toml and skills/. It is
# made from the commit's files, not the working tree, with one time (the
# commit's), owner 0 and names sorted, so the same commit always gives the
# same bytes. compat.toml is put beside it, as its own release asset.
#
# Exit: 0 built, 1 the tree is not ready (a check fails), 2 a bad
# command line.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
top=$(cd "$here/.." && pwd)
tag=${1:-}
out=${2:-}
if [ -z "$tag" ] || [ -z "$out" ]; then
  echo "usage: release-tarball.sh <tag> <out dir>" >&2
  exit 2
fi
if ! [[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-(alpha|beta|rc)\.[1-9][0-9]*)?$ ]]; then
  echo "release-tarball: $tag is not vX.Y.Z, vX.Y.Z-alpha.N, -beta.N or -rc.N" >&2
  exit 2
fi
mkdir -p "$out"
out=$(cd "$out" && pwd)
cd "$top"
python3 scripts/check_source.py >/dev/null || { echo "release-tarball: skills/ is not the copy SOURCE.md names" >&2; exit 1; }
python3 scripts/check_compat.py >/dev/null || { echo "release-tarball: compat.toml breaks its rules" >&2; exit 1; }

commit=$(git rev-parse HEAD)
when=$(git log -1 --format=%ct HEAD)
name=tehas-skills-$tag
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/$name"
git archive --format=tar HEAD LICENSE NOTICE SOURCE.md compat.toml skills | tar -xf - -C "$stage/$name"
printf '%s\n' "$tag" >"$stage/$name/VERSION"
printf '%s\n' "$commit" >"$stage/$name/COMMIT"
tar --sort=name --mtime="@$when" --owner=0 --group=0 --numeric-owner --format=gnu \
  -C "$stage" -cf - "$name" | gzip -n -9 >"$out/$name.tar.gz"
(cd "$out" && sha256sum "$name.tar.gz" >"$name.tar.gz.sha256")
cp compat.toml "$out/compat.toml"
echo "$out/$name.tar.gz"
