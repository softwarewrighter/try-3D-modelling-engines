# Transcript: step 025-sculta-rename

- session: `c33b2aa5-0a4b-40d2-a813-d74b49969dd1`
- log lines: 12138–12592 (455 lines)
- log sha256: `f5d3ee8e7fc22bd097b5504c35c36ff3a3cb3170f5ee89a366a1fbca6de8d80f` (the log's first 12592 lines)
- commits: fd9efc54d4b85bd6ded8e3846a2143e6c3e441e5
- tokens: 102 input, 24240 output, 5535068 cache read, 198675 cache write

Prompts and replies only. Tool calls, tool results, thinking and metadata are
omitted; the full log is kept outside the repository (`agentrail sessions path`).

---

**Assistant** · 2026-12-13T02:59:53.358Z

The gate passes. Committing, pushing, and closing the step. `www/` didn't change, so the live site needs no redeploy.

I took "go" as item 4 and added `scripts/check-live.sh`, which checks the live site after a deploy. It passes against the live site now, and it correctly fails when the site is out of date.

**What it does**
1. Waits until https://softwarewrighter.github.io/try-forma/ serves exactly the files committed in `www/`. By default it compares the pages, scripts and data files; `--all` compares every file (about 55 MB). It retries every 10 seconds, up to 30 times by default (`CHECK_LIVE_TRIES` changes that).
2. Runs the animation page's browser checks against the live `anim.html`.

**Results**
- **Live site:** all 24 files match and every animation check passes, including the WebAssembly answers, the IK reach and the look-at. It took about 35 seconds.
- **Stale site:** after I added a line to a local copy of `xetal.html`, it named that file and exited with an error. I put the file back afterwards.

**Docs:**
- `publish-pages.sh` now ends by pointing to the new script.
- The README and CLAUDE.md describe it.
- CLAUDE.md also notes the build-stamp footer.

**Not changed:** I didn't compare the footer's build commit with the latest commit, as X_eTaL-manifolds does. Here the pages aren't republished when only the stamp changes, so the footer can name an older commit than the latest one. The script prints that commit instead.

The gate passed, and everything is committed and pushed as step 24 (`3d0c8b7`). The site files didn't change, so no redeploy was needed.

**Still open:**
- **E1/E2:** waiting on X_eTaL-extensions.
- **T4:** waiting on X_eTaL-graphics.
- **Forma upstream:** pulling the 143 newer commits would change the Forma checkout, which isn't ours. I'd only do that with your explicit go-ahead.

---

**User** · 2026-12-14T15:43:52.793Z

I want to run this on another mac.  do I need to install forma there?  I've cloned and run ./scripts/build.sh so far, what else do I need to run?

---

**Assistant** · 2026-12-14T15:44:13.301Z

**No, you don't have to install Forma.** `scripts/build.sh` looks for it in this order:
1. `$FORMA`
2. `../../wrong-nebula/forma/target/release/forma`
3. `forma` on your PATH
4. `npx -y forma-3d`, the WebAssembly build of Forma from npm

On a Mac without Forma it falls back to npx. One catch: npm has 0.4.6, but the committed site was built with 0.4.5. If you ever publish from that Mac, a few GLBs may come out slightly different and get republished. For a matching build, clone `wrong-nebula/forma` at `../../wrong-nebula/forma` and run `cargo build --release` there.

**If `build.sh` finished without an error, the build part is done.** It stops at the first failure, so finishing means these were already in place:
- **`xetal` on your PATH**, built from `../X_eTaL`.
- **The sibling repos** `X_eTaL-libraries`, `X_eTaL-extensions` and `X_eTaL-tensors` cloned next to try-forma. If one is at a different commit from the one recorded here, it prints a "note:" line but doesn't stop.
- **For the WebAssembly part:** Rust with the `wasm32-unknown-unknown` target, and `wasm-bindgen-cli` at the version in `live/Cargo.lock`. If that's missing, it says which `cargo install` command to run.
- **X_eTaL-graphics is optional.** The build skips that drawing if its host isn't built, so don't build it just for this.

**To view the demos:**
```bash
cargo install basic-http-server    # once
basic-http-server -a 0.0.0.0:8765 out    # your fresh build
# or: basic-http-server -a 0.0.0.0:8765 www   (the committed site, needs no build at all)
```
Then open http://localhost:8765/, or `http://<that-mac's-ip>:8765/` from another machine on your LAN. Use a server, not file://: the 3D views and WebAssembly don't load from a file:// page.

**Only if you want to run the gate (`scripts/check.sh`) there:**
- Node, via `brew install node`. The first run installs `jsdom` and `gltf-validator` into `tools/` by itself.
- Google Chrome or Chromium; set `CHROME` if it's somewhere unusual.

**Only if you want to deploy from that Mac:** `scripts/publish.py`, commit, `scripts/publish-pages.sh`, then `scripts/check-live.sh`. That needs push access to the GitHub repo. With 0.4.6 from npx, expect a few GLBs to show as changed.

If `build.sh` stopped partway, paste the last few lines and I'll tell you what's missing.

---

**User** · 2026-12-15T21:33:28.126Z

the forma project has changed its name.  We need to change this repo name and all documentation, links, etc., to reflect the new name.

be sure to mention that sculta was originally shipped as forma.

---

**Assistant** · 2026-12-15T21:35:28.910Z

The file list wasn't split into separate names (zsh doesn't word-split variables). Redoing it with null-separated names:

The scripts now say Sculta. Next, the "originally shipped as Forma" note in the README, CLAUDE.md and the docs:

Sculta 0.4.8-dev is built in the scratchpad. Now the full build with it:

My replacement turned `f_orma` into `s_culta`, and that also changed X_eTaL's built-in `f_ormat` to `s_cultat`. Fixing that and checking for other collateral damage:

The build passes, but it writes side files with a double dot, like `castle_coast..walls.xtln`. Some code must trim the output file name by the length of the old extension. Finding it:

Only 16 of the 240 files come out unchanged. I'm checking whether the GLBs and PNGs changed because the engine changed or for some other reason:

Every GLB differs from the published copy. Before trusting the new ones, I'm comparing the old and new bounding boxes, in case Sculta now scales models differently:

The scale and bounding boxes match exactly. Only the tessellation differs, by a few vertices per model. Next I'll run the gate with Sculta and compare old and new renders side by side.

The renders match Forma's: same shapes, same colors, same framing. While the gate runs, I'm checking one gotcha CLAUDE.md records. It says the language has no `%`, but the Sculta changelog adds it.

Sculta gives the same numbers for the asks' example box, so I'm noting that in the asks file. I'm still waiting for the gate.

Both matches are correct; the second was already there. I'll report back when the gate finishes.

---

**User** · 2026-12-15T21:40:58.664Z

<task-notification>
<task-id>bvx9g5pxg</task-id>
<tool-use-id>toolu_013MR6mygZBGAGrXM4cvadvH</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-mike-github-softwarewrighter-try-forma/c33b2aa5-0a4b-40d2-a813-d74b49969dd1/tasks/bvx9g5pxg.output</output-file>
<status>completed</status>
<summary>Background command "Run the gate with Sculta" completed (exit code 0)</summary>
</task-notification>

---

**Assistant** · 2026-12-15T21:41:02.561Z

As expected, the gate failed only on `www/`: it hasn't been republished yet, so its pages link to the old `.forma` files. Everything before that passed. Publishing now, then running the gate again:

`www/` is republished and the gate is running again. When it passes, I'll commit and push, and then the repo is ready for you to rename.

---

**User** · 2026-12-15T21:44:11.780Z

<task-notification>
<task-id>b5cu1ewor</task-id>
<tool-use-id>toolu_01Pc7WsRbXghSmoCMVXx2CkS</tool-use-id>
<output-file>/private/tmp/claude-501/-Users-mike-github-softwarewrighter-try-forma/c33b2aa5-0a4b-40d2-a813-d74b49969dd1/tasks/b5cu1ewor.output</output-file>
<status>completed</status>
<summary>Background command "Publish to www/ and rerun the gate" completed (exit code 0)</summary>
</task-notification>

---

**Assistant** · 2026-12-15T21:44:16.074Z

The gate passes. Checking for stray untracked files before committing:

Pushed. Next I'll deploy the site now, so the renamed repo starts out serving Sculta pages, then close the step.
