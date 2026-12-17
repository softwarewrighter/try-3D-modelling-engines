// Film the demos as MP4 clips, frame by frame, from a built site folder.
// Usage: node tools/clips.mjs SITE OUT [NAME ...]
//   SIZE=1920x1080  FPS=30  SCALE=2 (drawn this many times larger, then
//   scaled down)  STILLS=n (no film: n PNG frames of each clip, to look at)
// SIZE=1080x1920 films upright, with each clip's own camera for it (tall).
// goblin_pointer and robot_arm film the site's own anim.html, with the live
// X_eTaL (WebAssembly) answering; the fly-arounds load the site's GLBs in
// tools/clip-fly.html. Time is ours, not the clock's: the page's
// performance.now and requestAnimationFrame are replaced, so every frame is
// exactly 1/FPS after the last however long it takes to draw.
// Needs Chrome (CHROME names another) and ffmpeg.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { openChrome, serve, until } from "./chrome.mjs";

const here = path.dirname(new URL(import.meta.url).pathname);
const [site, out, ...only] = process.argv.slice(2);
if (!site || !out) { console.error("usage: node tools/clips.mjs SITE OUT [NAME ...]"); process.exit(2); }
const [width, height] = (process.env.SIZE ?? "1920x1080").split("x").map(Number);
const fps = Number(process.env.FPS ?? 30), scale = Number(process.env.SCALE ?? 2), stills = Number(process.env.STILLS ?? 0);

const smooth = (t) => t * t * (3 - 2 * t);
// Rows [time, ...values]: the values at time t, eased between rows.
function keys(rows, t) {
  let i = 0;
  while (i < rows.length - 2 && t >= rows[i + 1][0]) i++;
  const [a, b] = [rows[i], rows[i + 1]];
  const u = smooth(Math.max(0, Math.min(1, (t - a[0]) / (b[0] - a[0]))));
  return a.slice(1).map((v, k) => v + (b[k + 1] - v) * u);
}
// Points [x, y, z] as a Catmull-Rom path, u from 0 to 1.
function spline(ps, u) {
  const f = Math.max(0, Math.min(1, u)) * (ps.length - 1), i = Math.min(ps.length - 2, Math.floor(f)), t = f - i;
  const p = (k) => ps[Math.max(0, Math.min(ps.length - 1, k))];
  return [0, 1, 2].map((c) => {
    const [a, b, d, e] = [p(i - 1)[c], p(i)[c], p(i + 1)[c], p(i + 2)[c]];
    return 0.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t * t * t);
  });
}
// Once around [x, y, z]: the first frame follows the last, so it loops.
const around = (target, dist, rise, from) => (u) => {
  const a = from + 2 * Math.PI * u, d = dist[0] + dist[1] * Math.cos(2 * Math.PI * u), h = rise[0] + rise[1] * Math.cos(2 * Math.PI * u);
  return [[target[0] + d * Math.sin(a), h, target[2] + d * Math.cos(a)], target];
};

// Out and back over an arc (radians, from .. to): the model's back is not shown.
const swing = (target, dist, rise, from, to) => (u) => {
  const k = (1 - Math.cos(2 * Math.PI * u)) / 2, a = from + (to - from) * k, d = dist[0] + dist[1] * k;
  return [[target[0] + d * Math.sin(a), rise[0] + rise[1] * k, target[2] + d * Math.cos(a)], target];
};

const day = { sky: ["#5f93c9", "#dbe8f2"], ambient: [0xdcebff, 0x8a7f6a, 2.1], sun: [0xfff1d8, 3.2], sunAt: [140, 170, 90], shadow: 190 };
// In from the skyline, down to the avenue and along it, from the part s0 of the way.
const avenue = (s0) => (u) => {
  const s = s0 + (1 - s0) * (u * 0.35 + smooth(u) * 0.65);
  const eye = [[70, 110, 400], [40, 80, 320], [0, 34, 235], [0, 13, 140], [0, 8, 40], [0, 8, -60], [0, 22, -165]];
  return [spline(eye, s), spline([[0, 60, 0], [0, 55, 0], [0, 30, 60], [0, 14, 0], [0, 14, -100], [0, 24, -200], [0, 44, -280]], s)];
};
// tall: what differs when the frame is taller than wide.
const CLIPS = {
  // The goblin on the wall walk: its head follows the pointer; it stops to reach
  // for two clicks.
  goblin_pointer: {
    seconds: 16, page: "anim.html", view: "goblin-view", start: "window.anim.goblin.time = 6",
    cursor: [[0, 0.72, 0.25], [0.8, 0.72, 0.25], [2.4, 0.24, 0.28], [3.6, 0.15, 0.42], [6.4, 0.15, 0.42],
      [8.0, 0.82, 0.32], [9.6, 0.08, 0.48], [12.6, 0.08, 0.48], [14.2, 0.60, 0.16], [16, 0.60, 0.16]],
    clicks: [3.8, 9.8], drops: [6.2, 12.2], // he stands still while he reaches
    turn: -62, orbit: [[0, 0, 0], [16, -16, 2]], zoom: 0.72,
    tall: {
      cursor: [[0, 0.72, 0.25], [0.8, 0.72, 0.25], [2.4, 0.24, 0.28], [3.6, 0.15, 0.42], [6.4, 0.15, 0.42],
        [8.0, 0.82, 0.32], [9.6, 0.20, 0.46], [12.6, 0.20, 0.46], [14.2, 0.72, 0.16], [16, 0.72, 0.16]],
    },
  },
  // Every pose of the arm's loop; the camera swings out and back, so it loops.
  robot_arm: {
    seconds: 10, page: "anim.html", view: "arm-view", start: "window.anim.arm.time = 0",
    orbit: [[0, 0, 0], [5, 50, -6], [10, 0, 0]], zoom: 1,
    tall: { zoom: 1.58 },
  },
  castle_coast: { seconds: 16, scene: { ...day, glb: "files/castle_coast.glb", fov: 36 }, path: swing([0, 10, -8], [185, -20], [58, 34], -0.95, 1.0),
    tall: { path: swing([0, 23, -8], [212, -20], [62, 34], -0.95, 1.0) } },
  castle_plains: { seconds: 16, scene: { ...day, glb: "files/castle_plains.glb", fov: 36 }, path: around([0, 12, 0], [185, -35], [66, 14], 0.4),
    tall: { path: around([0, 14, 0], [250, -30], [88, 16], 0.4) } },
  neon_city: {
    seconds: 18,
    scene: { glb: "files/neon_city.glb", sky: ["#05060d", "#1a1430"], ambient: [0x8090c8, 0x403050, 2.6], sun: [0x8fa8ff, 0.7], sunAt: [-100, 200, 150],
      fog: [0x100d20, 0.0035], fov: 50, glow: [[3, 0.6], [14, 0.6], [40, 0.45]] },
    path: avenue(0),
    tall: { seconds: 14, path: avenue(0.2) }, // the skyline is dark in a narrow frame
  },
};

// Replaces the page's clock; __step(ms) runs one animation frame.
const CLOCK = `(() => { let t = 0, q = []; performance.now = () => t;
  window.requestAnimationFrame = (f) => q.push(f); Element.prototype.setPointerCapture = () => {};
  window.__step = (ms) => { t += ms; const now = q; q = []; now.forEach((f) => f(t)); }; })()`;
// One canvas of anim.html over the whole window, and a drawn pointer.
const STAGE = (view) => `(() => {
  document.head.insertAdjacentHTML("beforeend", "<style>html{overflow:hidden}#${view}{position:fixed!important;inset:0;width:100vw!important;height:100vh!important;max-width:none!important;max-height:none!important;border-radius:0!important;border:0!important;z-index:99}"
    + "#cur{position:fixed;z-index:100;left:0;top:0;display:none}#ring{position:fixed;z-index:100;border:4px solid #ffc928;border-radius:50%;display:none;box-sizing:border-box}</style>");
  document.body.insertAdjacentHTML("beforeend", '<svg id="cur" width="44" height="44" viewBox="0 0 24 24"><path d="M4 2l15 11.5-6.6.8 3.8 7-2.9 1.5-3.7-7.1L4 20z" fill="#fff" stroke="#111" stroke-width="1.4" stroke-linejoin="round"/></svg><div id="ring"></div>');
  const c = document.getElementById("${view}");
  const ev = (type, x, y) => c.dispatchEvent(new PointerEvent(type, { clientX: x, clientY: y, pointerId: 1, bubbles: true }));
  window.__orbit = (da, de) => { ev("pointerdown", 0, 0); ev("pointermove", 50, 50); ev("pointermove", -da / 0.3, de / 0.3); ev("pointerup", 0, 0); };
  window.__zoom = (k) => c.dispatchEvent(new WheelEvent("wheel", { deltaY: Math.log(k) * 1000, cancelable: true }));
  window.__point = (x, y, click, since) => {
    const cur = document.getElementById("cur"), ring = document.getElementById("ring");
    cur.style.display = "block"; cur.style.transform = "translate(" + (x - 7) + "px," + (y - 4) + "px)";
    ev("pointermove", x, y);
    if (click) { ev("pointerdown", x, y); ev("pointerup", x, y); }
    const r = 20 + since * 120;
    ring.style.cssText = since >= 0 && since < 0.5 ? "display:block;opacity:" + (1 - since * 2) + ";width:" + 2 * r + "px;height:" + 2 * r + "px;left:" + (x - r) + "px;top:" + (y - r) + "px" : "";
  };
})()`;

async function film(name, clip, port) {
  const chrome = await openChrome({ gpu: process.platform === "darwin" ? ["--use-angle=metal"] : undefined, width, height, scale });
  const { page, evaluate, problems, close } = chrome;
  const must = async (expr, what) => { if (!await until(evaluate, expr)) throw new Error(`${name}: ${what} (${problems.join("; ")})`); };
  try {
    if (clip.page) await page("Page.addScriptToEvaluateOnNewDocument", { source: CLOCK });
    await page("Page.navigate", { url: `http://127.0.0.1:${port}/${clip.page ?? "clip-fly.html"}` });
    if (clip.page) {
      await must("!!(window.anim && window.anim.ready)", "page did not start");
      if (!await evaluate("window.anim.ready")) throw new Error(`${name}: ${await evaluate("window.anim.errors.join()")}`);
      await must("window.anim.goblin.live === 'ready'", "no live X_eTaL");
      await evaluate(STAGE(clip.view));
      await evaluate(`__zoom(${clip.zoom}); __orbit(${clip.turn ?? 0}, 0); ${clip.start}`);
      // Settle: the head is already on the pointer in the first frame.
      if (clip.cursor) await evaluate(`__point(${clip.cursor[0][1] * width}, ${clip.cursor[0][2] * height}, false, -1)`);
      await evaluate(`for (let i = 0; i < 30; i++) __step(33); ${clip.start}`);
    } else {
      await must("window.loaded === true", "page did not start");
      await evaluate(`setup(${JSON.stringify(clip.scene)})`);
    }
    const n = Math.round(clip.seconds * fps);
    if (clip.path) {
      // The camera must not pass through, or within 1 of, the model.
      const eyes = Array.from({ length: n }, (_, f) => clip.path(f / n)[0]);
      const near = await evaluate(`touches(${JSON.stringify(eyes)}, 1)`);
      if (near.length) throw new Error(`${name}: the camera meets ${near.map(([f, what, d]) => `${what} at frame ${f} (${d.toFixed(1)}, eye ${eyes[f].map((c) => c.toFixed(1))})`).join("; ")}`);
    }
    const file = path.join(out, `${name}.mp4`);
    const ff = stills ? null : spawn("ffmpeg", ["-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", String(fps), "-i", "-",
      "-vf", `scale=${width}:${height}:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p`, "-c:v", "libx264", "-preset", "slow", "-crf", "18",
      "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", file], { stdio: ["pipe", "inherit", "inherit"] });
    const done = ff && new Promise((ok, no) => ff.on("close", (c) => (c ? no(new Error(`ffmpeg ${c}`)) : ok())));
    const keep = new Set(Array.from({ length: stills }, (_, i) => Math.round((i + 0.5) * n / stills)));
    let az = 0, el = 0;
    for (let f = 0; f < n; f++) {
      const t = f / fps;
      if (clip.page) {
        const [a, e] = keys(clip.orbit, t);
        let js = `__orbit(${a - az}, ${e - el});`;
        [az, el] = [a, e];
        if (clip.cursor) {
          const [x, y] = keys(clip.cursor, t);
          const last = clip.clicks.filter((c) => c <= t + 1e-6).pop();
          const click = clip.clicks.some((c) => Math.round(c * fps) === f);
          if (click) js += `document.getElementById("goblin-play").click();`;
          js += `__point(${x * width}, ${y * height}, ${click}, ${last === undefined ? -1 : t - last});`;
        }
        if (clip.drops?.some((c) => Math.round(c * fps) === f)) js += `document.getElementById("goblin-drop").click(); document.getElementById("goblin-play").click();`;
        await evaluate(`${js} __step(${f ? 1000 / fps : 0})`);
      } else if (!stills || keep.has(f)) {
        const [eye, at] = clip.path(f / n);
        await evaluate(`shot(${JSON.stringify(eye)}, ${JSON.stringify(at)})`);
      }
      if (stills && !keep.has(f)) continue;
      const { data } = await page("Page.captureScreenshot", stills ? { format: "png" } : { format: "jpeg", quality: 95 });
      const image = Buffer.from(data, "base64");
      if (stills) fs.writeFileSync(path.join(out, `${name}.${String(f).padStart(4, "0")}.png`), image);
      else if (!ff.stdin.write(image)) await new Promise((ok) => ff.stdin.once("drain", ok));
    }
    if (ff) { ff.stdin.end(); await done; }
    const errs = clip.page ? await evaluate("window.anim.errors") : [];
    if (errs.length || problems.length) throw new Error(`${name}: ${[...errs, ...problems].join("; ")}`);
    console.log(stills ? `${name}: ${stills} stills of ${n} frames` : `${file}: ${width}x${height}, ${clip.seconds} s at ${fps}, ${(fs.statSync(file).size / 1e6).toFixed(1)} MB`);
  } finally { close(); }
}

fs.mkdirSync(out, { recursive: true });
const unknown = only.filter((n) => !CLIPS[n]);
if (unknown.length) { console.error(`no clip ${unknown.join(", ")}; there are ${Object.keys(CLIPS).join(", ")}`); process.exit(2); }
const server = await serve(path.resolve(site), { "clip-fly.html": path.join(here, "clip-fly.html") });
try {
  for (const n of only.length ? only : Object.keys(CLIPS)) await film(n, { ...CLIPS[n], ...(height > width ? CLIPS[n].tall : {}) }, server.address().port);
} finally { server.close(); server.closeAllConnections?.(); }
