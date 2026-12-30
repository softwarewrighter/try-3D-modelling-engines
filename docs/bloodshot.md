# Bloodshot films

Bloodshot (`../../anomalyco/bloodshot`, a film studio written in Blood) is tried
here beside Sculta and Bob, toward a render farm. A film is a compiled program:
each frame is a pure function of its time, so any frame renders on any machine,
in any order.

## Building

Bloodshot 0.1.x compiles a film only from inside its own checkout, and the
sibling repo is read-only from here, so `scripts/bloodshot-build.sh`:

- clones the sibling at `BLOODSHOT_COMMIT` into `work/bloodshot-src/`
  (gitignored),
- links the sibling's Blood toolchain (`.toolchain/`) and copies its `pkg/`,
- stages `films/*.blood` as `src/examples/tm3d/` in the clone,
- builds each film there and copies it to `work/bloodshot/bin/<name>`.

It skips (exit 0) when bloodshot, the sibling or its toolchain is missing.
A cold build of `turntable` took 34 s; a rebuild after editing it, 9 s.

## Films

- `films/turntable.blood`: loads one GLB (Sculta's or Bob's, from `www/files/`)
  and orbits it on a studio sweep under three softboxes. Ground slabs (wide and
  nearly flat, as in Bob's holiday scenes) are rendered but left out of the
  framing. Parameters: `glb`, `seconds` (4), `turns` (1), `elevation` (0.28 rad),
  `spp` (32).

```sh
scripts/bloodshot-build.sh turntable
work/bloodshot/bin/turntable --params
work/bloodshot/bin/turntable --set glb=www/files/gears.glb --size 960x540 --scale 1 \
  --stills work/bloodshot/stills/gears --at f0,f120
work/bloodshot/bin/turntable --size 960x540 --scale 1 -o work/bloodshot/snowman.mp4
```

- `films/holiday_night.blood`: native Blood, no imported files. A snowy village
  at night, 10 s at 30 fps: seven gabled houses (extruded walls, roof and roof
  snow) with lit windows that light the snow, firs, a plaza tree whose bulbs
  twinkle, low hills, the moon and moonlight, a sleigh and five reindeer (red
  nose, lantern) crossing the sky behind the village with in-shutter motion
  blur, and 2500 snowflakes (a sphere cloud; each flake's path is a hash of its
  index, so every frame is independent). The camera drifts in and up.
  `--lint`: CLEAN, 300 frames, 38 ms. Parameters: `exposure`, `moon`, `lamps`,
  `flakes` (2500), `spp` (32).

```sh
scripts/bloodshot-build.sh holiday_night
work/bloodshot/bin/holiday_night --lint
work/bloodshot/bin/holiday_night --size 960x540 --scale 1 --set spp=16 \
  --stills work/bloodshot/stills/night --at f0,f90,f150,f240
work/bloodshot/bin/holiday_night --size 960x540 --scale 1 -o work/bloodshot/holiday_night.mp4
```

## Remotion-style films (2D motion graphics)

Remotion makes videos from React code; Bloodshot does the same from Blood, with
the same frame-is-a-function-of-time model, plus a CPU verifier (`--lint`)
that catches pops, jitter, low-contrast text and strobing before a render.

- `films/data_chart.blood`: videos from data. Reads a chart JSON
  (`--set data=films/data/holiday_times.json`: Bob's times for the holiday set,
  from docs/holiday.md) and animates title, bars (staggered, ease-out) and
  counting values. Any other JSON of the same shape renders with the same binary.
- `films/title_card.blood`: kinetic type. LetterRise headline, InkSweep credit
  line, a lower third that slides in and out (a deliberate edge bleed), drifting
  2D snow.
- `films/wrapped.blood`: a vertical 1080x1920 social clip: stat cards that pop
  (scale with overshoot) with Odometer counters, then an end card.

All three are `--lint` CLEAN. What the verifier taught: fade with a layer's
opacity, not by mixing ink into the ground (that reads as low contrast); moving
text needs `loose: 1.0` under the shutter; a wrapping particle is a one-frame
jump (strobe), so keep particles inside the frame; an intentional slide from
off-screen goes between `bleed_begin`/`bleed_end`; title_card's LetterRise
must render at 60 fps (at 30 its hand-over is a pop). 2D renders at about
80-110 fps at 960x540; the videos are 0.1-0.3 MB at CRF 28.

`scripts/bloodshot-films.sh` renders every film's web video, stills, poster
and contact sheet into work/bloodshot/ (kept unless FORCE=1); build.sh copies
them to out/files/bloodshot_* for bloodshot.html.

## Timings (2026-12-29, Apple M1 Ultra, 20 cores, 64 GB, bloodshot c5612c0)

| job | size | frames | wall | per frame |
|---|---|---|---|---|
| `demo copper_relay` (2D, audio) | 1920x1080 | 150 | 2.4 s | 16 ms (64 fps) |
| `demo celadon` (path traced, 48 spp) | 960x540 | 120 | 86.5 s | 0.72 s |
| turntable snowman, 4 stills, one bake | 960x540 | 4 | 6.5 s | 5.3 s first, then 0.3 s |
| turntable snowman video, 32 spp | 960x540 | 240 | 135.5 s | 0.56 s |
| same video as 4 parallel `--chunk k/4` | 960x540 | 240 | 129.1 s | 0.54 s |
| holiday_night, 4 stills, 16 spp | 960x540 | 4 | 6.5 s | about 0.4 s after setup |
| holiday_night video, 32 spp | 960x540 | 300 | 287.7 s | 0.96 s |

The first frame of a process pays for scene setup and Metal compilation (about
5 s); later frames reuse it, so batch many frames per process. Four chunks at
once on one Mac were no faster than one process: the GPU is already saturated.
Speed-up from parallelism has to come from more GPUs (more Macs), which is what
Bloodshot's `scripts/farm/render_macs` distributes over SSH.

## Benchmark and farm

`scripts/bloodshot-bench.sh` times one fixed shot (holiday_night, 60 frames,
960x540, 16 spp) four ways on this Mac and writes docs/bloodshot-bench.md; it
also asks Bloodshot's `render_macs` for a `--dry-run` plan over placeholder
Macs (no SSH opened). On the M1 Ultra all four runs took 0.35-0.37 s a frame:
per-process startup is about 0.1 s a batch once the Metal cache is warm, and
the dispatcher adds almost nothing. render_macs refuses two `local` workers.
Frames are not quite byte-deterministic: two renders of one frame can differ
in a pixel or two by 1-2/255 (GPU rounding); everything else is byte-equal.
The results are on bloodshot.html (a tab per film and the benchmark).
