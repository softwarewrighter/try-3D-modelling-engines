# Transcript: step 016-bloodshot-xetal

- session: `e8eab912-8d6d-41ac-a344-ed6cbe94c7be`
- log lines: 2932–3840 (909 lines)
- log sha256: `2caccb708261e516b30e059cd113541c40f27380f81a2db3b12f04a8f5b5d863` (the log's first 3840 lines)
- commits: 2f515e2ec590360b92bdc45dd60230eec6aa0e53
- tokens: 130 input, 51552 output, 11798115 cache read, 170115 cache write

Prompts and replies only. Tool calls, tool results, thinking and metadata are
omitted; the full log is kept outside the repository (`agentrail sessions path`).

---

**Assistant** · 2026-12-30T01:18:36.392Z

Step 015 is committed. On to step 016, X_eTaL driving Bloodshot. First, how `xtl/Bob.xtl` and `xtl/Sculta.xtl` are built and used.

The film compiles. Now the X_eTaL side. Checking how `Sculta.xtl` writes a matrix of points, so `Bloodshot.xtl` can do the same.

Writing `xtl/Bloodshot.xtl`, a JSON scene writer with doc tests in the same style as `Bob.xtl`.

X_eTaL function names need an underlined letter, so my one-letter field helpers parse as plain values. Renaming them to `bs:f_n`, `bs:f_v`, `bs:f_t` and `bs:f_j`.

Writing the three programs.

The vase program ran on the first try. Rendering it through Bloodshot.

---

**User** · 2026-12-30T01:15:14.059Z

This session is being continued from a previous conversation that ran out of context. The summary below covers the earlier portion of the conversation.


Summary:
1. Primary Request and Intent:

**Project and rules (CLAUDE.md, binding)**
- Repo: /Users/mike/github/softwarewrighter/try-3D-modelling-engines, branch main, pushed to origin.
- Follow the agentrail protocol: next, begin, work, commit (with `.agentrail/`), complete, then commit the saga again.
- Never hand-edit append-only saga files.
- Run the `scripts/check.sh` gate before commits.
- Change `www/` only through `scripts/publish.py`.
- Read the sibling repos but never change them from this one. This includes ../../anomalyco/bloodshot: never add films there.
- Never use Python's http.server; preview with basic-http-server.
- Never commit session logs.
- Never force-push or rewrite history on your own initiative. The user explicitly asked for the gh-pages force-push via publish-pages.sh (see the last message).
- Docs are ASCII-only.
- Look at every new render or still before calling it done.
- Privacy (system rule): the user's email and personal details are private and must never go to outside services.
- Farm rule written into the saga: ask the user for worker hosts; never set up SSH keys or remote machines yourself.

**Earlier work (before this context)**
- Holiday Bob models and holiday.html were done and published live.
- The saga step was renumbered to 011-holiday-bob.

**This session's requests, in order**
1. "status?": answered.
2. Read the Bloodshot repo at ../../anomalyco/bloodshot. Plan how to use it like Sculta and Bob, toward a render farm. Done.
3. "note: bloodshot is installed. what can you show me quickly? proceed with step 1 unless there is something quicker"
   - Done: demo videos, then step 012-bloodshot-build.
   - The user chose "Reserve 006-010 (Recommended)" for the bob lane.
4. "go": step 013, the Holiday Night film. Done.
5. "go, do the local benchmark and dry run; create a preview web page to show results, bind to 0.0.0.0 use port 9516, serve it using basic-http-server"
   - Step 014 is done.
   - The server is running: background task bx71isdlx, `basic-http-server -a 0.0.0.0:9516 out`.
6. Mid-turn: "URL with 192.168.x.y or super or super.local for the host?"
   - Answered: http://super.local:9516/bloodshot.html or http://192.168.1.21:9516/bloodshot.html.
7. Latest request: "postpone farm work (future). Show some Remotion-inspired use-cases in bloodshot. Also can we call bloodshot from X_eTaL like we have for Blender (and forma, sculta, and bob)? Redo some things we have done in the past, show the xtl code and the images, and interactive 3D model (via three.js?), and a short video. Can we add these to the gh pages live-demo? rebuild and force-push the gh-pages branch (if that is set up for this repo)"

2. Key Technical Concepts:

**Bloodshot basics**
- Bloodshot 0.1.x: a film is a compiled Blood program, one native binary per film.
- Every frame is a pure function of t_ns.
- CLI is `~/.local/bin/bloodshot` (version 0.0.0-local). Subcommands: view, demo, sheet, image diff, qa, project.
- Film binary flags: `--stills DIR --at f0,f1`, `--still`, `-o x.mp4`, `--size WxH --scale 1`, `--fps`, `--crf`, `--lint [--json]`, `--set name=value`, `--params`, `--chunk k/N`, `--no-audio`, `--export-glb path --at fN`, `--preset`.
- The pre-render verify runs on `-o`; renders fail if lint fails at that fps.
- Films must live in a Bloodshot checkout under src/examples/<group>/. We build in a private clone.

**Blood syntax notes**
- `let` is reassignable; `mut` goes only on parameters and arguments; use `stage.scene3d.x(...)` directly.
- Closures `{ x => }`; `priv fn`.
- `try {..} catch { e => }`; `fails { bloodshot.Error }`; `needs { std.sys.Fs, bloodshot.TextHost }`.
- `@derive(Copy)` is not allowed on structs with str fields.
- A read param can't move fields out: use `.clone()`.
- `@derive(std.Json)` with `std.json.decode_bytes<T>(data.view_of())`, catching `std.json.Bad { at, .. }`.
- `std.sys.Fs.read(path)`, catching `std.sys.IoError { .. }`.

**3D API**
- Mesh builders: Mesh3D.lathe([profile3d(r,h)], segs), extrude_polygon([Point2], [], ExtrudeOptions{depth,bevel}) (XY polygon extruded along Z, centered), icosphere, octahedron, slab, panel, cylinder, cyclorama_arclen; push_box, push_strut, push_mesh(src, xf).
- Geometry3D: g.add(mesh) returns a MeshId. Vertex stride 8; spans[m*4] = first vertex, spans[m*4+1] & 0x1fff_ffff = count.
- Scene3D: begin / begin_shutter(cam, cam, Trace3D{spp, bounces, denoise_passes, environment, zenith, dome_power, exposure, sample_key}), instance, moving_instance_trs, area_light, directional(panel, dir, radius_deg, irradiance), point_light(panel, PointLight3D{position, intensity, softening2, radius}), sphere_cloud(SphereCloud3D (push center,r), xf, mat).
- Material3D{albedo, roughness, metallic, clearcoat, emission, base_ior}.
- Camera3D{eye, target, fov_y_deg, focus_distance}.
- Transform3D.at(p).yaw(a).pitch(a).scaled(x,y,z), .point(p).
- load_gltf_file(mut g, path) returns Vec<GlbInstance3D{part{mesh,material}, world}>.

**2D API**
- draw_panel(v, key, ui.Rect.new(x,y,w,h), PanelSpec{radius, fill, border, border_w, shadow_alpha}).
- draw_text(v, stage, key, text, TextSpec{x, y, size_pt, face, ink, loose}). Use loose: 1.0 on moving text to avoid blur_snap_ghost.
- stage.text(v, key, TextRevealSpec{text, align_x: .Left/.Center(x), align_y: .Top/.CapCenter/.Baseline(y), type_box: TypeBox.measure(pt, face) (needs TextHost, so measure in the constructor), ink, reveal, t_ns}).
- TextReveal variants: InkSweep{at_ns, dur_ns, hot}, LetterRise{at_ns, lag_ms, sp: bloodshot.spring_smooth(), bg}, Odometer{at_ns, dur_ns, stagger_ms}, RollUp, KerningSnap, SpringPop.
- stage.layer_begin(v, bloodshot.gpu.LayerTransform{tx, ty, sx, sy, anchor_x, anchor_y, opacity}) / layer_end(v).
- stage.bleed_begin(v) / bleed_end(v) for deliberate edge exits.
- TypeStyle.new(pt, face, ink).width(text) with stage.type_line(v, key, text, StyledTextSpec{x, y, style}).
- bloodshot.ramp(t, start, dur), mix_color, ms(), secs().
- Faces: ui.FACE_REGULAR, MEDIUM, SEMIBOLD, BOLD, TABULAR_MONO.
- CanvasSpec{fps: bloodshot.Fps(30u32), width_px: bloodshot.EvenPx(1080u32), height_px: EvenPx(1920u32), shutter_samples: bloodshot.SubSamples(1u8), ..CanvasSpec.hd1080p60()}. HD is 960x540 points.
- Seq.new(), beat, seek, compile_timeline()?.
- Scene<Rig>{title, duration_ns, rig, geometry, spec, tl, audio: []}; a 2D Scene omits geometry.
- Patterns: `run_parametric_cli(args, bind_controls, build_film)` (celadon style, no Fs or TextHost in build), or direct `FilmParams.parse(args)`, `apply_cli_overrides()?`, `params.text/float/integer(...)`, `finish()?`, `run_scene_cli(scene, opts)` (copper_relay style, allows needs).

**Lint rules met**
- contrast_low: fading text by colour toward the background fails; fade with layer opacity instead.
- text_pixel_snap; blur_snap_ghost (needs loose ≥ 0.99 on moving text); blur_strobe_risk (one-frame jumps such as a wrapping flake).
- clip_violation / pad: off-screen slides need bleed.
- motion pop-out: title_card and wrapped fail at --fps 30 but pass at 60.

**render_macs (farm)**
- Lives in the clone: work/bloodshot-src/scripts/farm/render_macs.
- Flags: `--binary --frames 0..N --worker local|user@host:weight --out --extra-args --set --schedule queue --batch-size --dry-run`.
- It refuses duplicate `local` workers. Output files are frame_000000.png.
- The dry-run JSON has workers[].{name, weight, assigned_frames, batches[].range}, plus schedule, requested_frames, mode and extra_args. It also contains an absolute out_dir path, which the page does not display.

**Machine and network**
- Apple M1 Ultra, 20 cores, 64 GB. Hostname super, LAN IP 192.168.1.21.
- python3 is the system 3.9.6. Homebrew ffmpeg is at /opt/homebrew/bin/ffmpeg.

3. Files and Code Sections:

**Saga (.agentrail)**
- 006 to 010 are reserved for bob-lane.
- Completed: 012-bloodshot-build, 013-bloodshot-holiday-film, 014-bloodshot-farm.
- Inserted this turn: 015-bloodshot-motion (in progress), 016-bloodshot-xetal (pending), 017-bloodshot-remote-farm (pending, postponed).

**films/turntable.blood** (committed)
- GLB turntable. Params: glb (default www/files/holiday_snowman.glb), seconds 4, turns 1, elevation 0.28, spp 32.
- box_of/is_ground/bounds leave flat slabs (height < 4% of width) out of the framing.
- Viewer-style three softboxes on a cyclorama sweep.

**films/holiday_night.blood** (committed)
- Native village at night, 10 s at 30 fps.
- Geometry: HouseKind (walls, roof and snow chevrons, windows, door, chimney); 7 Placed houses; firs; plaza fir with bulbs (3 colour meshes) and an octahedron star; 11 hill icospheres.
- Moon at (-26, 30, -70) plus a directional light.
- Team: sleigh_body, sleigh_gold, deer, nose, sack, lantern meshes, animated by team_pose(t) with moving_instance_trs, scaled 1.5, z = -11, y = 9.0 + 1.5 sin, plus a lantern point light.
- 2500 flakes via hash01 in a SphereCloud3D, z range -18 to 14, emission (0.35, 0.38, 0.45).
- Params: exposure, moon, lamps, flakes, spp.

**scripts/bloodshot-build.sh** (committed)
- BLOODSHOT_COMMIT=c5612c0df46951f28f5bdbe543177db1345400e1.
- Clones ../../anomalyco/bloodshot into work/bloodshot-src, symlinks .toolchain, rsyncs pkg/.
- Stages films/*.blood as src/examples/tm3d/ (rsync -c --delete).
- Runs `./scripts/bloodshot build <n>` and copies the result to work/bloodshot/bin/<n>.
- Skips with exit 0 if anything is missing. Usage: `scripts/bloodshot-build.sh [names]`.

**scripts/bloodshot-bench.sh** (committed)
- FRAMES=60, SPP=16, SIZE 960x540.
- Runs: one, batch10, farm1 (render_macs local), farmq (queue, batch 10).
- same() compares frames by cmp, then `bloodshot image diff --json` for changed_pixels and max_diff.
- Writes work/bloodshot/bench/results.tsv and dryrun.json (placeholder hosts render@mac-01.example:2, mac-02:1, mac-03:1; 300 frames) and docs/bloodshot-bench.md.

**docs/bloodshot.md** (committed): build notes, film notes, timings table, benchmark section.

**docs/bloodshot-bench.md** (generated, committed)

| run | processes | frames | seconds | s/frame | identical |
|---|---|---|---|---|---|
| one | 1 | 60 | 21.1 | 0.35 | reference |
| batch10 | 6 | 60 | 21.8 | 0.36 | yes |
| farm1 | 1 | 60 | 21.5 | 0.36 | yes |
| farmq | 6 | 60 | 22.2 | 0.37 | no: 1 frames, 2 px, max 1/255 |

**scripts/gen-preview.py** (modified)
- Added `from __future__ import annotations` (python 3.9) and `import json`.
- New bloodshot.html section:
  - BLOODSHOT_FILMS is a list of (film, video, sheet, desc). Now: holiday_night, turntable, data_chart, title_card, wrapped (the last three just added).
  - BLOODSHOT_CMD dict, with entries for all five films.
  - md_table(), farm_plan() (reads work/bloodshot/bench/dryrun.json workers into a table), bloodshot_card() (Video pane with a poster if `files/bloodshot_{film}_poster.png` exists, Stills pane, Blood source, command), bench_card().
  - BLOODSHOT_CSS (video max-height 80vh, object-fit contain).
  - write_bloodshot(site) uses the PAGE template with head_js=BLOODSHOT_CSS.
- switcher() gained ("bloodshot.html", "Bloodshot", len(BLOODSHOT_FILMS)); main() calls write_bloodshot.

**scripts/build.sh** (modified, uncommitted latest)
- Copy loop into out/files/bloodshot_*:
  ```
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
  ```

**tools/test-pages.mjs** (committed in 014)
- checkSwitcher's expected count now includes bloodshot.html if present.
- testBloodshot checks:
  - cards include holiday_night, turntable and benchmark;
  - each tab shows only its own card;
  - each film card has a "namespace bloodshot." source;
  - video src and poster files exist;
  - the bench table has rows or a fallback;
  - switcher, links and footer.

**scripts/check.sh** (committed): tests out/bloodshot.html, and www/bloodshot.html when it exists.

**CLAUDE.md** (committed): "Bloodshot films" project note (build in a private clone; never add films to the sibling; GPU saturation; bloodshot.html and the bench).

**BOB_VERSION and docs/bob-compat.md**: regenerated for bob 1.3 by scripts/bob-sweep.sh (committed in 012).

**New this step, uncommitted**
- films/data/holiday_times.json: from docs/holiday.md, sorted descending, with rgb palette, title "Bob: seconds to model and render each holiday piece", unit "s".
- films/data_chart.blood:
  - Structs Bar{label, value: f64, rgb: Vec<u64>} and Chart{title, subtitle, unit, bars} with @derive(std.Json).
  - Rows fade in with layers; snap() puts text on the 2x pixel grid; the value text moves with loose: 1.0.
  - shutter_samples SubSamples(1); text param `data`; 6 s. Lint CLEAN.
- films/title_card.blood:
  - "HAPPY HOLIDAYS" LetterRise at 64pt semibold, credit InkSweep, 110 non-wrapping flakes.
  - Lower third ("Holiday Night" / "a Bloodshot film, path traced in Blood") slides in at 2.6 s and out at 4.6 s, inside bleed_begin/bleed_end; 5.5 s. Lint CLEAN at 60 fps.
- films/wrapped.blood:
  - Vertical 1080x1920 (540x960 pt). "2026 in 3D" LetterRise.
  - Three stat cards ("44" models, "3" engines, "5" Bloodshot films) pop in with back_out scaling layers and Odometer numbers; the dot sits at the top-right corner.
  - End card "try-3D-modelling-engines / softwarewrighter.github.io"; 6 s. Lint CLEAN.

**Rendered media in work/bloodshot/ (gitignored)**

| file | size |
|---|---|
| data_chart.mp4 (960x540, 30 fps, crf 28) | 107 KB |
| title_card.mp4 (60 fps) | 333 KB |
| wrapped.mp4 (540x960, 60 fps) | 135 KB |
| holiday_night_web.mp4 (ffmpeg crf 28 re-encode) | 1.5 MB |
| snowman_web.mp4 | 154 KB |
| holiday_night.mp4 (original) | 17 MB |

- Contact sheets: stills/{data_chart,title_card,wrapped}_video.png, stills/chart_sheet.png, title_sheet.png, wrapped_sheet.png.
- Poster stills: stills/chart/f330.png, title/f250.png, wrapped/f330.png.

4. Errors and fixes:
- Clone with --no-checkout left an empty tree: clone normally.
- Turntable framed the Bob ground slab: added is_ground filtering.
- `let s = mut stage.scene3d` is a syntax error: use stage.scene3d directly.
- A python patch placeholder assert aborted: reran without it.
- Holiday visuals: removed dark drift dents, kept flakes out of camera range, enlarged the sleigh and added a lantern, framed the moon, added hills against the water-like horizon.
- Gate failures:
  - gen-preview `dict | None` on python 3.9: fixed with the future import.
  - Stale bob sweep: reran bob-sweep.sh.
  - X_eTaL was fixed externally; the gate is all green now.
- render_macs duplicate local worker: replaced with a queue-mode run.
- Determinism: a 1-pixel 2/255 difference appears even between two plain renders of f54. Reported as GPU rounding.
- data_chart: a moved read param fixed with .clone(); lint contrast, jitter and blur_snap fixed with layer opacity, snap, loose: 1.0 and SubSamples(1).
- wrapped: Copy derive on a str struct; dropped it and indexed `all[i].field`, cloning the value.
- title_card: blur_strobe from wrapping flakes fixed with non-wrapping fall; clip/pad from the slide fixed with bleed.
- title_card and wrapped fail verify at --fps 30 (pop-out): render at 60 fps.

5. Problem Solving:
- One render saturates the GPU: parallel chunks on one Mac gave no speedup (135 s vs 129 s).
- Timings:
  - snowman turntable: 0.56 s/frame;
  - holiday_night full video: 288 s for 300 frames;
  - bench: 0.35 s/frame at 16 spp;
  - 2D films: about 110 fps.
- Earlier publishing caveat: publish.py would overwrite every model's published files because the local Sculta builds differ. The earlier fix was `rsync -a www/ out/`, then regenerate the pages and publish. Bob sweep renders now exist at 1.3, so check `publish.py --check` output before publishing.

6. All user messages:
- "status?"
- "read ../../anomolyco/bloodshot repo another agent is building/installing it. It is similar to sculta (Rust), bob (Rattle), but it is bloodshot (Blood). It promises to be more capable, a replacement for remotion, able to make videos with continuity, much faster than Blender, smaller memory footprint, and highly parallelizeable. If we can use it like we have been using sculta and bob, I might set up a render farm to run many bloodshot tasks in parallel to see how face we can produce a video/animation. Plan for what we need to do in this repo while waiting for the tool to be installed"
- "note: bloodshot is installed. what can you show me quickly? proceed with step 1 unless there is something quicker"
- AskUserQuestion answer: "Reserve 006-010 (Recommended)"
- "go"
- "go, do the local benchmark and dry run; create a preview web page to show results, bind to 0.0.0.0 use port 9516, serve it using basic-http-server"
- "URL with 192.168.x.y or super or super.local for the host?"
- "postpone farm work (future). Show some Remotion-inspired use-cases in bloodshot. Also can we call bloodshot from X_eTaL like we have for Blender (and forma, sculta, and bob)? Redo some things we have done in the past, show the xtl code and the images, and interactive 3D model (via three.js?), and a short video. Can we add these to the gh pages live-demo? rebuild and force-push the gh-pages branch (if that is set up for this repo)"

7. Pending Tasks:

**Step 015-bloodshot-motion (in progress)**
- Rebuild out/ (scripts/build.sh, or the copy loop plus gen-preview).
- Look at bloodshot.html with the five films.
- Possibly update testBloodshot for the new cards; it already handles generic film cards.
- Update docs/bloodshot.md with the motion films and timings.
- Run check.sh, commit (films, data, scripts, docs, .agentrail), agentrail complete, commit the saga, push.

**Step 016-bloodshot-xetal**
- New films/xscene.blood: a generic film reading a JSON scene (primitives, materials, keyframed transforms, camera) via std.json.
- New xtl/Bloodshot.xtl X_eTaL library (prefix like `bs:`) that writes the JSON, modelled on xtl/Sculta.xtl and xtl/Bob.xtl. Study those and how bob.html shows xtl, then pipe.
- Redo some past models and animations (e.g. vase, staircase, robot arm / goblin anim) from X_eTaL programs.
- On the site show: the xtl code, images, an interactive three.js 3D model (via `--export-glb` and the existing bob.js / data-glb viewer), and a short small video.
- Then rebuild the site, `publish.py` to www/ (preview with --check; keep the www→out rsync approach to avoid churn), commit www/, run `scripts/publish-pages.sh` (force-pushes gh-pages; the user asked for this), then `scripts/check-live.sh`.

**Later**
- 017-bloodshot-remote-farm is postponed by the user.
- The server on port 9516 serving out/ keeps running (task bx71isdlx).

8. Current Work:
- In step 015-bloodshot-motion, the three Remotion-style films (data_chart, title_card, wrapped) were written, built, linted CLEAN and checked visually.
- Small web videos and contact sheets were rendered, and the holiday_night and snowman videos were re-encoded small with ffmpeg.
- The last actions were:
  - adding the three films to BLOODSHOT_FILMS and BLOODSHOT_CMD in scripts/gen-preview.py, and adding video CSS max-height;
  - extending the scripts/build.sh copy loop (shown above) to use the *_web.mp4 files and the new posters and sheets.
- Not yet done: regenerating out/, viewing the page, gate, commit.

9. Optional Next Step:
- Regenerate out/: run the build.sh copy loop plus `python3 scripts/gen-preview.py out`, or the full `scripts/check.sh`, which rebuilds out/.
- Screenshot bloodshot.html with headless Chrome at http://192.168.1.21:9516/bloodshot.html#g-data_chart and the other tabs to verify.
- Update docs/bloodshot.md, run the gate, commit, complete step 015, and push.
- Then begin step 016 (X_eTaL calling Bloodshot, then publish and force-push gh-pages), per the user's request: "Also can we call bloodshot from X_eTaL like we have for Blender (and forma, sculta, and bob)? Redo some things we have done in the past, show the xtl code and the images, and interactive 3D model (via three.js?), and a short video. Can we add these to the gh pages live-demo? rebuild and force-push the gh-pages branch (if that is set up for this repo)". publish-pages.sh exists and gh-pages is set up.

If you need specific details from before compaction (like exact code snippets, error messages, or content you generated), read the full transcript at: /Users/mike/.claude/projects/-Users-mike-github-softwarewrighter-try-3D-modelling-engines/e8eab912-8d6d-41ac-a344-ed6cbe94c7be.jsonl
Continue the conversation from where it left off without asking the user any further questions. Resume directly — do not acknowledge the summary, do not recap what was happening, do not preface with "I'll continue" or similar. Pick up the last task as if the break never happened.

The messages after this summary are the most recent messages from before compaction, kept verbatim. The summary was written without seeing them, so something it says has not happened yet may already have happened in them.

---

**Assistant** · 2026-12-30T01:22:32.189Z

Bloodshot drew the vases cleanly. The camera orbits past the fixed studio sweep, though, so its edge shows. The sweep will turn with the camera so the back wall stays behind the target.

Now the card and the tab in gen-preview.py.

The page tests pass. Next, a check that the 3D tab really draws in a browser: a headless Chrome script built on `tools/chrome.mjs`.

Still checking the new 3D tab in headless Chrome: the test page loads, but my script can't find the tab button yet. Looking at what the browser actually got.

A relative path fails the server's path check, so every request 404'd. Switching to an absolute path.

The 3D pane is blank: no canvas was created. Checking whether `bob.js` had loaded when the tab was clicked, and whether it logged an error.

The 3D tab works; my first click had simply come before `bob.js` loaded. The bar chart's GLB is only 8 KB (one unit box, scaled per node), so I'll look at that one too.

The 3D GLBs show correctly. Next: document the X_eTaL route, then gate, publish and deploy.

The gate passes. Removing the copy that `cp -R` now makes redundant, then previewing what `publish.py` would change in `www/`.

Only intended changes: the new Bloodshot page and media, plus the new switcher link on the other pages. Checking the total size, then publishing.

Ten MB in all. The five film posters are 0.8 MB PNGs each, so I'll make them JPEGs as I did for the X_eTaL scenes.

Posters are JPEG now (6.9 MB total). The gate rebuilds `out/` from scratch, so the order is: gate, overlay `www/`, regenerate, publish.

Every published page passes. Committing the step, then deploying to gh-pages.
