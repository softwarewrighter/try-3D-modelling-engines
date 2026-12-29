#!/usr/bin/env bash
# Build this repo's Bloodshot films (films/*.blood) into work/bloodshot/bin/.
#
# Bloodshot 0.1.x compiles a film only from inside its own checkout
# (src/examples/<group>/<name>.blood), and the sibling repo is read-only from
# here. So this clones the sibling at BLOODSHOT_COMMIT into work/bloodshot-src/
# (gitignored), reuses the sibling's Blood toolchain (.toolchain, by symlink)
# and copies its pkg/ snapshot, stages films/ as src/examples/tm3d/, and builds
# each film with the clone's own launcher. The sibling is only read.
#
#   scripts/bloodshot-build.sh            # every film
#   scripts/bloodshot-build.sh turntable  # just these
#
# BLOODSHOT_SRC overrides the sibling path. Skips (exit 0) when bloodshot is not
# installed or the sibling has no toolchain yet.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

# The Bloodshot revision the films are written against (Blood 0.0.23).
BLOODSHOT_COMMIT=c5612c0df46951f28f5bdbe543177db1345400e1

SRC="${BLOODSHOT_SRC:-$ROOT/../../anomalyco/bloodshot}"
CLONE="$ROOT/work/bloodshot-src"
BIN="$ROOT/work/bloodshot/bin"

skip() { echo "bloodshot-build: $1; skipping" >&2; exit 0; }
command -v bloodshot >/dev/null 2>&1 || [[ -x "$HOME/.local/bin/bloodshot" ]] || skip "bloodshot is not installed"
[[ -d "$SRC/.git" ]] || skip "no Bloodshot checkout at $SRC"
toolchain="$(ls -d "$SRC"/.toolchain/blood-* 2>/dev/null | head -1 || true)"
[[ -n "$toolchain" && -x "$toolchain/bin/blood" ]] || skip "no Blood toolchain in $SRC/.toolchain (run its setup there)"
[[ -f "$SRC/pkg/abi/package.blood" || -d "$SRC/pkg/abi" ]] || skip "no pkg/ snapshot in $SRC"

if [[ ! -d "$CLONE/.git" ]]; then
  mkdir -p "$(dirname "$CLONE")"
  git clone --quiet "$SRC" "$CLONE"
fi
if [[ "$(git -C "$CLONE" rev-parse HEAD 2>/dev/null || true)" != "$BLOODSHOT_COMMIT" ]]; then
  git -C "$CLONE" fetch --quiet origin 2>/dev/null || true
  git -C "$CLONE" -c advice.detachedHead=false checkout --quiet --force "$BLOODSHOT_COMMIT"
fi
# Toolchain by symlink (234 MB, never written by a build); pkg/ copied, since
# setup rejects symlinked package directories.
mkdir -p "$CLONE/.toolchain"
ln -sfn "$toolchain" "$CLONE/.toolchain/$(basename "$toolchain")"
if [[ ! -d "$CLONE/pkg/abi" ]]; then
  rsync -a "$SRC/pkg/" "$CLONE/pkg/"
fi

# Stage the films. rsync -c keeps an unchanged film's ctime, so its binary stays fresh.
mkdir -p "$CLONE/src/examples/tm3d" "$BIN"
rsync -a -c --delete --include='*.blood' --exclude='*' "$ROOT/films/" "$CLONE/src/examples/tm3d/"

names=("$@")
if [[ ${#names[@]} -eq 0 ]]; then
  for f in "$ROOT"/films/*.blood; do n="${f##*/}"; names+=("${n%.blood}"); done
fi
for n in "${names[@]}"; do
  [[ -f "$ROOT/films/$n.blood" ]] || { echo "bloodshot-build: no films/$n.blood" >&2; exit 1; }
  start=$(date +%s)
  (cd "$CLONE" && ./scripts/bloodshot build "$n")
  cp -p "$CLONE/target/$n" "$BIN/$n"
  echo "bloodshot-build: $n -> work/bloodshot/bin/$n ($(( $(date +%s) - start )) s)"
done
