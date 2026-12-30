#!/usr/bin/env bash
# The gate: run before every commit.
#  1. build the site in out/: every model with sculta eval --strict
#     (scripts/build.sh fails on any error)
#  2. validate every out/files/*.glb with the Khronos glTF validator, and every
#     joint table (models/gen/*.joints.json) against itself and its GLB
#  3. test the preview pages in jsdom (tabs, links, viewers) and anim.html in
#     headless Chrome (rigs, tracks, FK agreement, live WebAssembly, controls):
#     out/ as built, and www/, the published site (its links resolve; it is
#     reported, not failed, when it lags the build: publishing is deliberate)
#  4. X_eTaL: the doc examples of every library in xtl/, its smoke test built --strict,
#     the kinematics tests (xtl/tests/kinematics.xtl), the solids tests
#     (tools/solids.mjs, then xtl/tests/solids.xtl, also on spoiled data), and
#     models/gen/ matching what models/xetal/ and models/anim/ generate (the
#     build regenerated it), and live/ (the goblin's live kinematics, natively)
#     answering live/tests/lines.txt exactly as xetal run live/goblin.xtl does
# Needs xetal on PATH (../X_eTaL), node and npm (Homebrew: brew install node); installs tools/ dependencies on first run.
set -euo pipefail
cd "$(dirname "$0")/.."

command -v node >/dev/null || { echo "check: node not found (brew install node)" >&2; exit 1; }
if [[ ! -d tools/node_modules ]]; then
  (cd tools && npm ci --silent --no-audit --no-fund)
fi

echo "== 1/5 build (strict)"
log=$(mktemp)
trap 'rm -f "$log"' EXIT
if ! scripts/build.sh > "$log" 2>&1; then
  cat "$log"; echo "check: build failed" >&2; exit 1
fi
# One line a model: its name and Sculta's OK summary.
awk '/^   models\/xetal\//{print} /^   gx/{print} /^== /{name=$2} /^OK /{printf "   %-16s %s\n", name, $0} /^wrote /{print "   " $0}' "$log"

echo "== 2/5 glTF validation and joint tables"
node tools/validate-glb.mjs out/files | sed 's/^/   /'
node tools/check-rigs.mjs models/gen out/files | sed 's/^/   /'

echo "== 3/5 preview pages"
node tools/test-pages.mjs out/index.html out/xetal.html out/anim.html out/bob.html out/holiday.html out/bloodshot.html | sed 's/^/   /'
if [[ -f www/index.html ]]; then
  www=(www/index.html www/xetal.html)
  [[ -f www/anim.html ]] && www+=(www/anim.html)
  [[ -f www/bob.html ]] && www+=(www/bob.html)
  [[ -f www/holiday.html ]] && www+=(www/holiday.html)
  [[ -f www/bloodshot.html ]] && www+=(www/bloodshot.html)
  node tools/test-pages.mjs "${www[@]}" > "$log" || { cat "$log"; echo "check: www/ pages are broken" >&2; exit 1; }
  echo "   www/ pages: $(tail -1 "$log")"
fi
python3 scripts/publish.py --check | tail -1 | sed 's/^/   /'

echo "== 4/5 X_eTaL library"
command -v xetal >/dev/null || { echo "check: xetal not found (build ../X_eTaL)" >&2; exit 1; }
sculta_bin=${SCULTA:-../../wrong-nebula/sculta/target/release/sculta}
if [[ -x "$sculta_bin" ]]; then sculta_cmd=("$sculta_bin")
elif command -v sculta >/dev/null; then sculta_cmd=(sculta)
else sculta_cmd=(npx -y sculta-3d); fi
source scripts/xetal-path.sh
for lib in xtl/*.xtl; do
  xetal doc --test "$lib" > "$log" 2>&1 || { cat "$log"; echo "check: $lib doc tests failed" >&2; exit 1; }
  echo "   $(basename "$lib"): $(tail -1 "$log")"
done
smoke=$(mktemp -d)
trap 'rm -f "$log"; rm -rf "$smoke"' EXIT
# solids.mjs wants one executable; wrap a multi-word command (npx) for it.
if (( ${#sculta_cmd[@]} == 1 )); then sculta_one=${sculta_cmd[0]}
else
  sculta_one="$smoke/sculta-cmd"
  { printf '#!/bin/sh\nexec'; printf ' %q' "${sculta_cmd[@]}"; printf ' "$@"\n'; } > "$sculta_one"
  chmod +x "$sculta_one"
fi
xetal run xtl/tests/smoke.xtl "$smoke/smoke.sculta" > "$log" 2>&1 || { cat "$log"; echo "check: smoke.xtl failed" >&2; exit 1; }
"${sculta_cmd[@]}" eval --strict --scene "$smoke/smoke.sculta" > "$log" 2>&1 || { cat "$log"; echo "check: smoke.sculta failed to build" >&2; exit 1; }
echo "   smoke.xtl -> smoke.sculta: $(head -1 "$log")"
xetal run xtl/tests/kinematics.xtl > "$log" 2>&1 || { cat "$log"; echo "check: kinematics tests failed" >&2; exit 1; }
echo "   kinematics.xtl: $(grep -c '^ok' "$log") checks ok (FK against robot_arm.sculta, IK round trips)"
# The solids, checked from X_eTaL in two passes (the sculta extension is
# only asked for: docs/xetal-extensions-asks.md E1): Sculta's observations
# as .xtln, then xtl/tests/solids.xtl on them; and on a spoiled copy,
# which must fail every check its faults touch (6 of 15).
node tools/solids.mjs "$sculta_one" "$smoke/solids" "$smoke/spoiled" > /dev/null
xetal run xtl/tests/solids.xtl "$smoke/solids" > "$log" 2>&1 || { cat "$log"; echo "check: solids tests failed" >&2; exit 1; }
echo "   solids.xtl: $(tail -1 "$log") (watertight, castles grounded, bench contacts, tensor blocks, rig pivots)"
if xetal run xtl/tests/solids.xtl "$smoke/spoiled" > "$log" 2>&1 || ! grep -q '6 of 15 solid checks failed' "$log"; then
  cat "$log"; echo "check: solids.xtl did not fail as it should on spoiled data" >&2; exit 1
fi
echo "   solids.xtl on spoiled data: $(grep -c '^FAIL' "$log") checks fail, as they should"
scripts/xetal-to-sculta.sh --check > "$log" 2>&1 || { cat "$log"; echo "check: models/gen/ is stale" >&2; exit 1; }
echo "   models/gen/ up to date ($(ls models/gen/*.sculta 2>/dev/null | wc -l | tr -d ' ') generated)"
(cd live && cargo fmt --check) || { echo "check: live/ is not formatted (cd live && cargo fmt)" >&2; exit 1; }
(cd live && cargo build --quiet --locked --release) || { echo "check: live/ does not build" >&2; exit 1; }
xetal run live/goblin.xtl < live/tests/lines.txt > "$log.cli" 2>&1 || { cat "$log.cli"; echo "check: live/goblin.xtl failed" >&2; exit 1; }
live/target/release/goblin-live < live/tests/lines.txt > "$log.live" 2>&1 || { cat "$log.live"; echo "check: live/ failed" >&2; exit 1; }
diff "$log.cli" "$log.live" > "$log" || { cat "$log"; echo "check: live/ answers differently from xetal run" >&2; exit 1; }
echo "   live/: $(grep -c '^\(look\|reach\)' "$log.live") answers, the same as xetal run live/goblin.xtl"
rm -f "$log.cli" "$log.live"

echo "== 5/5 bob (shaded renders, docs/bob-plan.md; skips when bob is absent)"
# The Bob.xtl import path (docs/bob-plan.md step 3): the lit-table demo
# writes a Bob-Pipe scene; bob builds it when present.
xetal run models/bob/lit_table.xtl "$smoke/lit_table.pipe" > "$log" 2>&1 || { cat "$log"; echo "check: lit_table.xtl failed" >&2; exit 1; }
bob_bin=${BOB:-}
[[ -z "$bob_bin" ]] && command -v bob >/dev/null && bob_bin=bob
[[ -z "$bob_bin" && -x "$HOME/.local/bin/bob" ]] && bob_bin="$HOME/.local/bin/bob"
if [[ -n "$bob_bin" ]]; then
  "$bob_bin" eval "$smoke/lit_table.pipe" > "$log" 2>&1 || { cat "$log"; echo "check: lit_table.pipe failed under bob" >&2; exit 1; }
  echo "   lit_table.xtl -> lit_table.pipe: $(head -1 "$log")"
else
  echo "   lit_table.xtl -> lit_table.pipe: written (bob absent, build skipped)"
fi
scripts/bob-sweep.sh --check | sed 's/^/   /'

echo "check: all passed"
