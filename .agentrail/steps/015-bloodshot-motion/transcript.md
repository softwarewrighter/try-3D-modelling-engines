# Transcript: step 015-bloodshot-motion

- session: `e8eab912-8d6d-41ac-a344-ed6cbe94c7be`
- log lines: 2457–2931 (475 lines)
- log sha256: `2b27d68b7b3af2d698b6cb4e6485b345a68b894b561ca45c3795b88ea22038ab` (the log's first 2931 lines)
- commits: e77ef32a9a9afbf24db8f8d9874f2f5df9649227
- tokens: 74 input, 37214 output, 10822051 cache read, 64002 cache write

Prompts and replies only. Tool calls, tool results, thinking and metadata are
omitted; the full log is kept outside the repository (`agentrail sessions path`).

---

**Assistant** · 2026-12-30T01:01:49.711Z

The preview page is up at **http://super.local:9516/bloodshot.html**, or **http://192.168.1.21:9516/bloodshot.html** from a device that can't resolve `.local` names. It's served from `out/` by `basic-http-server` on 0.0.0.0, port 9516.

The page has three tabs:
- **Holiday night:** the 10-second film, with a poster frame, contact sheet and full Blood source.
- **Turntable:** the snowman orbit video, plus stills of the snowman, village and gears.
- **Benchmark:** the results table for this Mac and the farm dry-run plan.

## Local benchmark
The test shot was 60 frames of Holiday Night at 960×540 and 16 samples per pixel, on the M1 Ultra.

| run | seconds | s/frame | frames match? |
|---|---|---|---|
| one process | 21.1 | 0.35 | reference |
| 6 processes of 10 frames, one after another | 21.8 | 0.36 | yes |
| farm tool, local worker | 21.5 | 0.36 | yes |
| farm tool, queue mode, batches of 10 | 22.2 | 0.37 | 2 pixels off by 1/255 |

- **Overhead is negligible.** Once the GPU cache is warm, a new process costs about 0.1 s and the farm tool adds almost nothing. Small batches are fine, so the queue mode suits a farm of Macs with different speeds.
- **Frames are nearly, not exactly, byte-identical.** One or two pixels can differ by 1–2 out of 255, from GPU rounding. I got the same difference rendering one frame twice in a single-frame process, so it isn't caused by splitting the work. Everything else is byte-equal.
- **The farm tool refuses two `local` workers,** so I couldn't test two processes sharing this GPU through it. That matches the earlier finding that one render already saturates it.

## Farm dry run
I asked `render_macs` to plan the full 300-frame film over three placeholder Macs weighted 2:1:1. It gave them contiguous blocks of 150, 75 and 75 frames, and the page shows the exact plan. No SSH connections were opened.

The gate passes, including new checks for the page. Everything is committed and pushed. I didn't publish to the live site because `holiday_night.mp4` is 17 MB, which is a lot to commit to `www/`.

The next step, `bloodshot-remote-farm`, needs from you:
- The worker Macs as `user@host`, each optionally with a weight. You'll need to have set up SSH keys to them yourself.
- When it's time to publish, how small you want the videos re-encoded for the live site.

---

**User** · 2026-12-30T01:06:59.827Z

postpone farm work (future).  Show some Remotion-inspired use-cases in bloodshot.  Also can we call bloodshot from X_eTaL like we have for Blender (and forma, sculta, and bob)?  Redo some things we have done in the past, show the xtl code and the images, and interactive 3D model (via three.js?), and a short video.  Can we add these to the gh pages live-demo?  rebuild and force-push the gh-pages branch (if that is set up for this repo)

---

**Assistant** · 2026-12-30T01:07:22.888Z

Farm work is postponed. I'm adding two steps ahead of it: Remotion-style films first, then X_eTaL driving Bloodshot plus publishing.

Step 015 has started. Now learning Bloodshot's 2D motion-graphics API from the Copper Relay example and its graphics reference.

Writing the first Remotion-style film: a bar-chart video driven by a JSON data file. It uses real data, the Bob render times of the holiday set.

All three films now pass the checker. Rendering stills of the title card and the vertical clip to look at.

All three motion videos are tiny, from 0.1 to 0.33 MB, and the re-encoded 3D films are 1.5 MB and 0.15 MB, so they're all fine to publish. Adding the new films to `bloodshot.html`.

The page shows all five films. Recording the motion films in `docs/bloodshot.md`, then running the gate.
