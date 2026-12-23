#!/usr/bin/env bash
# Check the deployed site after scripts/publish-pages.sh, as X_eTaL-manifolds'
# scripts/check-live.sh does: wait until https://softwarewrighter.github.io/try-3D-modelling-engines/
# serves main's www/ (GitHub Pages takes a minute or two), then run the
# anim.html browser checks (tools/test-pages.mjs, ANIM_URL) on the live page.
# "Serves main's www/" means byte-equal: the pages, scripts and data files
# (--all: every file, about 55 MB). The footer's data-sha names the commit the
# pages were built from; it is printed, not compared with HEAD (publish.py
# keeps a page whose only change is its build stamp, so it can be older).
# CHECK_LIVE_TRIES (default 30, 10 s apart) bounds the wait.
#   scripts/check-live.sh [--all]
set -euo pipefail
cd "$(dirname "$0")/.."
base="https://softwarewrighter.github.io/try-3D-modelling-engines"
all=${1:-}

if [[ $all == --all ]]; then
  files=$(git ls-files www)
else
  files=$(git ls-files www | grep -E '\.(html|js|json|xtln)$')
fi
n=$(printf '%s\n' "$files" | wc -l | tr -d ' ')

# The files that differ from main's www/ on the live site (none when deployed).
differing() {
  local f t
  for f in $files; do
    t=$(curl -fsS "$base/${f#www/}?t=$(date +%s)" 2>/dev/null | shasum | cut -c1-40 || true)
    [[ $t == "$(shasum < "$f" | cut -c1-40)" ]] || echo "$f"
  done
}

stale=""
for _ in $(seq 1 "${CHECK_LIVE_TRIES:-30}"); do
  stale=$(differing)
  [[ -z $stale ]] && break
  sleep 10
done
if [[ -n $stale ]]; then
  echo "check-live: the live site differs from main's www/ in:" >&2
  printf '  %s\n' $stale >&2
  echo "check-live: run scripts/publish-pages.sh, or wait for GitHub Pages" >&2
  exit 1
fi
sha=$(grep -o 'data-sha="[0-9a-f]*"' www/index.html | head -1 | cut -d'"' -f2)
echo "ok   live site serves main's www/ ($n files equal; pages built at $sha)"

ANIM_URL="$base/anim.html" node tools/test-pages.mjs www/anim.html | sed 's/^/   /'
echo "check-live: ok"
