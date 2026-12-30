#!/usr/bin/env bash
# Render the Bloodshot films' media for bloodshot.html into work/bloodshot/:
# each film's web video (small: CRF 28), the stills its page card uses (the
# poster frame) and a contact sheet of the video. build.sh copies them into
# out/files/bloodshot_*. Outputs already there are kept (FORCE=1 redoes them;
# holiday_night's full render takes about 5 minutes).
#
#   scripts/bloodshot-films.sh                 # every film
#   FORCE=1 scripts/bloodshot-films.sh wrapped # just this one, again
#
# Skips (exit 0) when the films cannot be built (bloodshot-build.sh's skip).
set -euo pipefail
cd "$(dirname "$0")/.."
W=work/bloodshot
B=$W/bin
S=$W/stills
mkdir -p "$S"

all=(holiday_night turntable data_chart title_card wrapped xscene)
films=("$@"); [[ ${#films[@]} -gt 0 ]] || films=("${all[@]}")
scripts/bloodshot-build.sh "${films[@]}" | grep -v '^ok:' || true
for f in "${films[@]}"; do [[ -x "$B/$f" ]] || { echo "bloodshot-films: no $f binary; skipping" >&2; exit 0; }; done

want() { [[ -n "${FORCE:-}" || ! -s "$1" ]]; }
sheet() { bloodshot sheet --in "$1" --count 8 --cols "$3" --tile-w "$4" --out "$2" > /dev/null; }
wide=(--size 960x540 --scale 1)

for f in "${films[@]}"; do
  start=$(date +%s)
  case "$f" in
    holiday_night)
      want "$W/holiday_night.mp4" && "$B/$f" "${wide[@]}" -o "$W/holiday_night.mp4" > /dev/null
      want "$W/holiday_night_web.mp4" && ffmpeg -loglevel error -y -i "$W/holiday_night.mp4" -c:v libx264 -crf 28 \
        -preset slow -pix_fmt yuv420p -movflags +faststart -an "$W/holiday_night_web.mp4"
      want "$S/night/f150.png" && "$B/$f" "${wide[@]}" --set spp=16 --stills "$S/night" --at f30,f150 > /dev/null
      want "$S/night_video.png" && sheet "$W/holiday_night.mp4" "$S/night_video.png" 4 320 ;;
    turntable)
      want "$W/snowman.mp4" && "$B/$f" "${wide[@]}" -o "$W/snowman.mp4" > /dev/null
      want "$W/snowman_web.mp4" && ffmpeg -loglevel error -y -i "$W/snowman.mp4" -vf fps=30 -c:v libx264 -crf 28 \
        -preset slow -pix_fmt yuv420p -movflags +faststart -an "$W/snowman_web.mp4"
      if want "$S/sheet2.png"; then
        "$B/$f" "${wide[@]}" --stills "$S/snowman" --at f0,f120 > /dev/null
        "$B/$f" --set glb=www/files/holiday_santas_village.glb "${wide[@]}" --stills "$S/village" --at f0,f120 > /dev/null
        "$B/$f" --set glb=www/files/gears.glb "${wide[@]}" --stills "$S/gears" --at f0,f120 > /dev/null
        bloodshot sheet --in "$S/snowman/f0.png,$S/snowman/f120.png,$S/village/f0.png,$S/village/f120.png,$S/gears/f0.png,$S/gears/f120.png" \
          --cols 2 --tile-w 480 --out "$S/sheet2.png" > /dev/null
      fi ;;
    data_chart)
      want "$W/data_chart.mp4" && "$B/$f" "${wide[@]}" --fps 30 --crf 28 -o "$W/data_chart.mp4" > /dev/null
      want "$S/chart/f330.png" && "$B/$f" "${wide[@]}" --stills "$S/chart" --at f20,f90,f150,f330 > /dev/null
      want "$S/data_chart_video.png" && sheet "$W/data_chart.mp4" "$S/data_chart_video.png" 8 240 ;;
    title_card)  # 60 fps: at 30 its letter rise hands over in one frame (verify: pop-out)
      want "$W/title_card.mp4" && "$B/$f" "${wide[@]}" --crf 28 -o "$W/title_card.mp4" > /dev/null
      want "$S/title/f250.png" && "$B/$f" "${wide[@]}" --stills "$S/title" --at f30,f100,f190,f250 > /dev/null
      want "$S/title_card_video.png" && sheet "$W/title_card.mp4" "$S/title_card_video.png" 8 240 ;;
    wrapped)
      want "$W/wrapped.mp4" && "$B/$f" --size 540x960 --scale 1 --crf 28 -o "$W/wrapped.mp4" > /dev/null
      want "$S/wrapped/f330.png" && "$B/$f" --size 540x960 --scale 1 --stills "$S/wrapped" --at f40,f120,f200,f330 > /dev/null
      want "$S/wrapped_video.png" && sheet "$W/wrapped.mp4" "$S/wrapped_video.png" 8 240 ;;
    xscene)  # every scene X_eTaL wrote (models/gen/bloodshot/*.json): video, poster, GLB, sheet
      mkdir -p "$W/xscene"
      for json in models/gen/bloodshot/*.json; do
        n=$(basename "$json" .json); o="$W/xscene/$n"
        last=$(( $(sed -n 's/.*"seconds": \([0-9.]*\).*/\1/p' "$json" | head -1 | awk '{printf "%d", $1 * 30}') - 1 ))
        want "$o.mp4" && "$B/$f" --set scene="$json" "${wide[@]}" --crf 28 -o "$o.mp4" > /dev/null
        want "$o.png" && { rm -rf "$o.stills"; "$B/$f" --set scene="$json" "${wide[@]}" --stills "$o.stills" --at "f$last" > /dev/null; cp "$o.stills/f$last.png" "$o.png"; }
        want "$o.glb" && "$B/$f" --set scene="$json" --set studio=0 --export-glb "$o.glb" --at "f$last" > /dev/null
        want "$o.sheet.png" && sheet "$o.mp4" "$o.sheet.png" 4 320
        want "$o.jpg" && sips -s format jpeg -s formatOptions 82 "$o.png" --out "$o.jpg" > /dev/null
        echo "   xscene $n: $(du -k "$o.mp4" | cut -f1) KB video, $(du -k "$o.glb" | cut -f1) KB GLB"
      done ;;
    *) echo "bloodshot-films: no recipe for $f" >&2; exit 1 ;;
  esac
  echo "bloodshot-films: $f ($(( $(date +%s) - start )) s)"
done
