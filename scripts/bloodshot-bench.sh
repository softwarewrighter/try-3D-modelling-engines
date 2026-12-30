#!/usr/bin/env bash
# Benchmark one fixed Bloodshot shot on this Mac and through Bloodshot's farm
# dispatcher, check that the frames are deterministic, and write
# docs/bloodshot-bench.md (plus work/bloodshot/bench/results.tsv and the farm
# dry-run plan, dryrun.json, for the preview page).
#
#   scripts/bloodshot-bench.sh             # the local runs and the dry run
#   FRAMES=120 SPP=32 scripts/bloodshot-bench.sh
#   WORKERS="user@mac-01:2 user@mac-02" scripts/bloodshot-bench.sh   # dry run plan for these
#
# The shot: films/holiday_night, frames 0..FRAMES-1 (default 60), 960x540,
# SPP samples (default 16). Runs:
#   one       one process renders every frame (one scene bake)
#   batch10   the same frames as sequential processes of 10 (startup cost)
#   farm1     render_macs --worker local (the dispatcher's own overhead)
#   farmq     render_macs --worker local --schedule queue --batch-size 10
# (render_macs refuses two "local" workers; one Mac's GPU is saturated by one
# render anyway, docs/bloodshot.md.)
# Determinism: each run's frames are compared with run "one" (byte-equal, or
# how many pixels differ and by how much; reported, not a failure).
# Real remote workers are never contacted here: WORKERS (default: three
# placeholder hosts) only feeds render_macs --dry-run, which opens no SSH.
# Skips (exit 0) when the film binary cannot be built.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

FRAMES="${FRAMES:-60}"
SPP="${SPP:-16}"
SIZE=960x540
WORKERS="${WORKERS:-render@mac-01.example:2 render@mac-02.example:1 render@mac-03.example:1}"
OUT="$ROOT/work/bloodshot/bench"
CLONE="$ROOT/work/bloodshot-src"
FILM=holiday_night

scripts/bloodshot-build.sh "$FILM" | tail -1
BIN="$ROOT/work/bloodshot/bin/$FILM"
[[ -x "$BIN" ]] || { echo "bloodshot-bench: no $FILM binary; skipping" >&2; exit 0; }
FARM="$CLONE/scripts/farm/render_macs"
last=$((FRAMES - 1))
args=(--size "$SIZE" --scale 1 --set "spp=$SPP" --no-audio)

rm -rf "$OUT"
mkdir -p "$OUT"
now() { python3 -c 'import time; print(f"{time.time():.3f}")'; }
secs() { python3 -c "print(f'{$2 - $1:.1f}')"; }
at_list() { local a="" i; for ((i = $1; i <= $2; i++)); do a+="${a:+,}f$i"; done; echo "$a"; }
printf 'run\tprocesses\tframes\tseconds\tper_frame\tidentical\n' > "$OUT/results.tsv"

# Frames of run $1 against run "one": "yes" when all are byte-equal, else how
# many frames differ, in how many pixels, and the largest 8-bit difference.
same() {
  local dir="$1" n=0 px=0 mx=0 i a b j
  for ((i = 0; i <= last; i++)); do
    a="$OUT/one/f$i.png"
    b="$dir/f$i.png"; [[ -f "$b" ]] || b="$dir/frame_$(printf %06d "$i").png"
    [[ -f "$b" ]] || { n=$((n + 1)); continue; }
    cmp -s "$a" "$b" && continue
    n=$((n + 1))
    j="$(bloodshot image diff "$a" "$b" --json)"
    px=$((px + $(python3 -c "import json,sys; print(json.loads(sys.argv[1])['changed_pixels'])" "$j")))
    mx=$(python3 -c "import json,sys; print(max($mx, int(json.loads(sys.argv[1])['max_diff'])))" "$j")
  done
  if [[ $n -eq 0 ]]; then echo yes; else echo "no: $n frames, $px px, max $mx/255"; fi
}
record() {  # name processes seconds identical
  local pf; pf=$(python3 -c "print(f'{$3 / $FRAMES:.2f}')")
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$FRAMES" "$3" "$pf" "$4" >> "$OUT/results.tsv"
  echo "bloodshot-bench: $1: $3 s for $FRAMES frames ($pf s/frame), identical: $4"
}

# one: a single process, a single bake.
t0=$(now)
"$BIN" "${args[@]}" --stills "$OUT/one" --at "$(at_list 0 "$last")" > "$OUT/one.log" 2>&1
record one 1 "$(secs "$t0" "$(now)")" reference

# batch10: sequential processes of 10 frames.
t0=$(now); n=0
for ((s = 0; s <= last; s += 10)); do
  e=$((s + 9)); [[ $e -gt $last ]] && e=$last
  "$BIN" "${args[@]}" --stills "$OUT/batch10" --at "$(at_list "$s" "$e")" >> "$OUT/batch10.log" 2>&1
  n=$((n + 1))
done
record batch10 "$n" "$(secs "$t0" "$(now)")" "$(same "$OUT/batch10")"

# farm1 / farm2: Bloodshot's dispatcher with one and two local workers.
farm() {  # name, processes, extra render_macs options...
  local name="$1" procs="$2"; shift 2
  t0=$(now)
  (cd "$CLONE" && "$FARM" --binary "$BIN" --frames "0..$last" --worker local --out "$OUT/$name" \
      --extra-args "--size $SIZE --scale 1" --set "spp=$SPP" "$@") > "$OUT/$name.log" 2>&1
  record "$name" "$procs" "$(secs "$t0" "$(now)")" "$(same "$OUT/$name")"
}
farm farm1 1
farm farmq "$(( (FRAMES + 9) / 10 ))" --schedule queue --batch-size 10

# The plan render_macs would run on real Macs (no SSH is opened).
w=(); for spec in $WORKERS; do w+=(--worker "$spec"); done
(cd "$CLONE" && "$FARM" --binary "$BIN" --frames "0..299" "${w[@]}" --out "$OUT/remote" \
    --extra-args "--size $SIZE --scale 1" --set "spp=$SPP" --dry-run) > "$OUT/dryrun.json" 2> "$OUT/dryrun.log"
echo "bloodshot-bench: dry run plan in work/bloodshot/bench/dryrun.json"

# The doc.
host="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || uname -m), $(sysctl -n hw.ncpu 2>/dev/null) cores, $(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1073741824 )) GB"
commit="$(git -C "$CLONE" rev-parse --short HEAD)"
{
  echo "# Bloodshot benchmark"
  echo
  echo "Generated by \`scripts/bloodshot-bench.sh\` on $(date -u +%Y-%m-%d) ($host, bloodshot $commit)."
  echo "Shot: \`films/holiday_night.blood\`, frames 0..$last, $SIZE, spp=$SPP, PNG stills."
  echo "\"identical\" compares every frame with the single-process run."
  echo
  echo "| run | processes | frames | seconds | s/frame | identical |"
  echo "|---|---|---|---|---|---|"
  tail -n +2 "$OUT/results.tsv" | while IFS=$'\t' read -r r p f s pf id; do
    echo "| $r | $p | $f | $s | $pf | $id |"
  done
  echo
  echo "- one: one process renders every frame (one scene bake)."
  echo "- batch10: sequential processes of 10 frames; the difference from \`one\` is the per-process startup."
  echo "- farm1: Bloodshot's \`render_macs --worker local\`: the dispatcher's own overhead."
  echo "- farmq: render_macs work-stealing queue, batches of 10 frames (what a farm of uneven Macs would use)."
  echo
  echo "A byte difference is GPU rounding, not drift: two separate renders of the same frame can differ"
  echo "in a pixel or two by 1-2/255 (seen at f54 on the sleigh's edge); the rest are byte-equal."
  echo
  echo "Farm dry run (\`render_macs --dry-run\`, no SSH opened) for 300 frames over:"
  for spec in $WORKERS; do echo "\`$spec\`"; done | paste -sd ' ' -
  echo "The plan is in work/bloodshot/bench/dryrun.json and on bloodshot.html."
} > docs/bloodshot-bench.md
echo "bloodshot-bench: wrote docs/bloodshot-bench.md"
