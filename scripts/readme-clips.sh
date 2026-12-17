#!/usr/bin/env bash
# The README's short moving pictures, cut from clips/*.mp4 as looping animated
# WebP (GitHub shows a committed MP4 as a link, not a player). Writes
# docs/images/clip-*.webp. Needs ffmpeg and img2webp (Homebrew: webp).
# Usage: scripts/readme-clips.sh
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

# cut NAME CLIP START SECONDS SPEED CROP: 480x360, 12 frames a second
cut() {
  local dir="$tmp/$1" out="docs/images/clip-$1.webp"
  mkdir "$dir"
  ffmpeg -hide_banner -loglevel error -ss "$3" -t "$4" -i "clips/$2.mp4" \
    -vf "crop=$6,setpts=PTS/$5,fps=12,scale=480:360:flags=lanczos" "$dir/%04d.png"
  img2webp -loop 0 -kmin 5 -kmax 10 -d 83 -lossy -q 68 -m 4 "$dir"/*.png -o "$out" >/dev/null 2>&1
  echo "$out: $(find "$dir" -name '*.png' | wc -l | tr -d ' ') frames, $(($(wc -c < "$out") / 1024)) KB"
}

cut goblin goblin_pointer 0.4 7.2 1 1440:1080:100:0   # looks, then reaches
cut castle castle_plains 0 16 2 1440:1080             # once around, so it loops
cut city neon_city 7 8 1.5 1440:1080                  # along the avenue
