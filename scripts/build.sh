#!/usr/bin/env bash
# Build the site in out/ (local build output, not committed): first the
# X_eTaL programs models/xetal/*.xtl generate models/gen/*.sculta
# (scripts/xetal-to-sculta.sh), then Sculta builds models/*.sculta and
# models/gen/*.sculta into out/files/ (GLB + 4-view PNG + SVG blueprint), the
# sources the pages link to are copied to out/models/ and out/xtl/, and
# scripts/gen-preview.py writes out/index.html, out/xetal.html and
# out/anim.html. anim.html's script (web/anim.js), Three.js (vendor/three/) and
# the live kinematics (live/, X_eTaL compiled to WebAssembly by
# scripts/build-live.sh) go to out/ beside it. scripts/gx-bridge.sh draws
# castle_plains through X_eTaL-graphics (gx/), when its host is built.
# scripts/publish.py copies what changed to www/, the published site.
# SCULTA can point at a sculta binary; default: sibling checkout, then PATH, then npx.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -n "${SCULTA:-}" ]]; then cmd=("$SCULTA")
elif [[ -x ../../wrong-nebula/sculta/target/release/sculta ]]; then cmd=(../../wrong-nebula/sculta/target/release/sculta)
elif command -v sculta >/dev/null; then cmd=(sculta)
else cmd=(npx -y sculta-3d); fi
# Start clean, so a renamed or removed model leaves nothing behind.
rm -rf out
mkdir -p out/files out/models/xetal out/models/gen out/models/anim out/xtl out/live
echo "== X_eTaL -> Sculta"
scripts/xetal-to-sculta.sh
shopt -s nullglob
for f in models/*.sculta models/gen/*.sculta; do
  n=$(basename "$f" .sculta)
  echo "== $n"
  "${cmd[@]}" eval --strict --critique --scene \
    --out "out/files/$n.glb" --render "out/files/$n.png" --draw "out/files/$n.svg" "$f"
done
cp models/*.sculta out/models/
cp models/xetal/*.xtl out/models/xetal/
cp -R models/gen/. out/models/gen/
cp xtl/*.xtl out/xtl/
cp models/anim/*.xtl out/models/anim/
mkdir -p out/models/bloodshot
cp models/bloodshot/*.xtl out/models/bloodshot/
mkdir -p out/models/data && cp models/data/* out/models/data/
echo "== live (X_eTaL to WebAssembly)"
scripts/build-live.sh
cp live/pkg/try_sculta_live.js live/pkg/try_sculta_live_bg.wasm live/goblin.xtl out/live/
cp web/anim.js out/
cp web/bob.js out/
cp -R vendor out/
# bob's shaded renders and GLBs from the sweep (scripts/bob-sweep.sh), for
# bob.html: work/bob-sweep/<safe>.{png,glb} -> out/files/<name>_bob.*
# (safe is the model name with gen/ flattened to gen_). Absent sweep renders
# are fine: bob.html shows its fallback lines instead.
if [[ -d work/bob-sweep ]]; then
  for f in work/bob-sweep/*.png work/bob-sweep/*.glb; do
    b=$(basename "$f")
    n=${b%.*}; n=${n#gen_}
    [[ "$n" == index ]] && continue
    cp "$f" "out/files/${n}_bob.${b##*.}"
  done
fi
# The holiday set's bob renders and scene GLBs (scripts/holiday.sh), for
# holiday.html: work/holiday/<name>.{png,glb} -> out/files/holiday_<name>.*.
# Absent ones are fine: the page shows its fallback line instead.
mkdir -p out/models/holiday && cp models/holiday/*.pipe out/models/holiday/
if [[ -d work/holiday ]]; then
  for f in work/holiday/*.png work/holiday/*.glb; do
    cp "$f" "out/files/holiday_$(basename "$f")"
  done
fi
# Bloodshot films' videos and contact sheets (docs/bloodshot.md), for
# bloodshot.html; absent ones show the page's fallback line.
# (the *_web.mp4 copies are re-encoded small for git: CRF 28, 30 fps.)
for pair in holiday_night_web.mp4:holiday_night.mp4 snowman_web.mp4:turntable_snowman.mp4 \
            data_chart.mp4:data_chart.mp4 title_card.mp4:title_card.mp4 wrapped.mp4:wrapped.mp4 \
            stills/data_chart_video.png:data_chart_sheet.png stills/title_card_video.png:title_card_sheet.png \
            stills/wrapped_video.png:wrapped_sheet.png stills/chart/f330.png:data_chart_poster.png \
            stills/title/f250.png:title_card_poster.png stills/wrapped/f330.png:wrapped_poster.png \
            stills/night_video.png:holiday_night_sheet.png stills/sheet2.png:turntable_sheet.png \
            stills/night/f150.png:holiday_night_poster.png stills/snowman/f0.png:turntable_poster.png; do
  src="work/bloodshot/${pair%%:*}"
  if [[ -f "$src" ]]; then cp "$src" "out/files/bloodshot_${pair##*:}"; fi
done
# Posters as JPEG (a video's first look; a PNG is 0.8 MB).
for png in out/files/bloodshot_*_poster.png; do
  [[ -f "$png" ]] || continue
  sips -s format jpeg -s formatOptions 82 "$png" --out "${png%.png}.jpg" > /dev/null && rm "$png"
done
# Scenes X_eTaL wrote (models/bloodshot/*.xtl), rendered by films/xscene.blood.
for json in models/gen/bloodshot/*.json; do
  n=$(basename "$json" .json)
  for ext in mp4 jpg glb sheet.png; do
    src="work/bloodshot/xscene/$n.$ext"
    if [[ -f "$src" ]]; then cp "$src" "out/files/bloodshot_x_$n.$ext"; fi
  done
done
echo "== X_eTaL-graphics (gx/)"
scripts/gx-bridge.sh
python3 scripts/gen-preview.py out
