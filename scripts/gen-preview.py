#!/usr/bin/env python3
"""Generate the preview pages into a site directory (default out/).

index.html: every hand-written model in models/*.sculta, with its Sculta-Pipe
source and build command. xetal.html: every X_eTaL-controlled model,
models/xetal/<name>.xtl, with the X_eTaL program, the Sculta-Pipe it generated
(models/gen/<name>.sculta) and the commands. On both, each card shows the
results: the 4-view render, the SVG blueprint and an interactive 3D view of the
.glb, with links to every file. anim.html: the rigs animated in Three.js by
kinematics computed in X_eTaL (its script is web/anim.js). bob.html: every
model by both engines, sculta's preview beside bob's path-traced render from
scripts/bob-sweep.sh, the sweep's timing line, and a 3D tab on bob's GLB
(its script is web/bob.js). holiday.html: the holiday set,
models/holiday/*.pipe in Bob-Pipe, rendered by scripts/holiday.sh, a tab per
model. The pages link to each other.

X_eTaL sources (.xtl, .xtln) are shown as X_eTaL renders them (decorated, by
`xetal render --html`, syntax-colored), not as typed: a link to one opens a
collapsed view of it in the page (the server sends such files as downloads),
which links the file as typed. Links to Sculta-Pipe sources open the card's
own source the same way.

A site directory holds the pages, the built files under files/ (GLB, PNG,
SVG) and copies of the sources the pages link to (models/, xtl/), so it can
be served as a site root. scripts/build.sh builds out/; scripts/publish.py
copies what changed to www/, the published site.

Usage: gen-preview.py [SITE_DIR]
"""
from __future__ import annotations  # list[str] | None hints on python3 3.9 (macOS system)
import datetime
import html
import json
import os
import pathlib
import re
import socket
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = sorted((ROOT / "models").glob("*.sculta"))
XETAL_MODELS = sorted((ROOT / "models" / "xetal").glob("*.xtl"))

# Tabs on each page: (id, label, model names in display order).
# A model not listed goes under "Other".
GROUPS = [
    ("mechanical", "Mechanical parts", ["flange", "gears", "bolt", "robot_arm", "turntable", "pick_and_place"]),
    ("objects", "Everyday objects", ["mug", "table", "rocket"]),
    ("characters", "Characters", ["goblin", "elf", "dwarf", "orc", "troll"]),
]
XETAL_GROUPS = [
    ("basics", "Basics", ["ring"]),
    ("arrays", "Array geometry", ["staircase", "vase", "truss_bridge", "geodesic_dome"]),
    ("castles", "Castles", ["castle_coast", "castle_plains", "plains_tree"]),
    ("rigs", "Rigs", ["robot_arm_rig", "goblin_rig"]),
    ("libraries", "Library demos", ["bar_chart", "bottle", "space_frame"]),
    ("cell", "The assembly cell", ["cell_parts", "cell_pcb", "pick_and_place_pcb", "cell_bench"]),
    ("city", "The neon city", ["neon_city"]),
    ("tensors", "Tensors as blocks", ["tensor_rank3", "tensor_layouts", "tensor_matmul"]),
]

# The libraries of X_eTaL-libraries (../X_eTaL-libraries, at LIBRARIES_COMMIT):
# a program importing one needs every libs/<Name>/src on XETAL_PATH.
LIBS_PATH = "xtl:$(ls -d ../X_eTaL-libraries/libs/*/src | paste -sd: -)"


# X_eTaL-extensions' libraries (../X_eTaL-extensions, at EXTENSIONS_COMMIT):
# the cell's CellModels.xtl and the Bpy.xtl it imports, the blender demos'
# NeonCity.xtl and its Cycles.xtl (scripts/xetal-path.sh).
EXT_PATH = ("../X_eTaL-extensions/extensions/cell/lib:../X_eTaL-extensions/extensions/blender/lib:"
            "../X_eTaL-extensions/extensions/blender/demos")
EXT_LIBS = {"CellModels", "Bpy", "Blender", "Cycles", "NeonCity"}

# X_eTaL-tensors' libraries (../X_eTaL-tensors, at TENSORS_COMMIT): every
# libs/<Name>/src (scripts/xetal-path.sh).
TEN_PATH = "$(ls -d ../X_eTaL-tensors/libs/*/src | paste -sd: -)"
TEN_LIBS = {"Tensor", "Layout", "Contract", "Neural", "Conv", "Quantize"}


def imports(src: str, seen=None) -> list:
    """The libraries a program imports, its xtl/ libraries' imports with them,
    in the order first met."""
    seen = [] if seen is None else seen
    for n in re.findall(r'u_se< "([A-Za-z]+)"', src):
        if n in seen:
            continue
        seen.append(n)
        lib = ROOT / "xtl" / f"{n}.xtl"
        if lib.exists():
            imports(lib.read_text(), seen)
    return seen


def uses_libraries(src: str) -> bool:
    """Does the program need X_eTaL-libraries (a library not in xtl/ nor the
    cell extension's)?"""
    return any(not (ROOT / "xtl" / f"{n}.xtl").exists() and n not in EXT_LIBS | TEN_LIBS
               for n in imports(src))


def uses_extensions(src: str) -> bool:
    """Does the program need the cell extension's libraries?"""
    return any(n in EXT_LIBS for n in imports(src))


def xetal_path(src: str) -> str:
    """XETAL_PATH for a program, as scripts/xetal-path.sh sets it."""
    path = LIBS_PATH if uses_libraries(src) else "xtl"
    return (path + (":" + EXT_PATH if uses_extensions(src) else "")
            + (":" + TEN_PATH if any(n in TEN_LIBS for n in imports(src)) else ""))

XETAL_CMD = ("XETAL_PATH=xtl xetal run models/xetal/{n}.xtl models/gen/{n}.sculta\n"
             "sculta eval --strict --critique --scene \\\n"
             "  --out out/files/{n}.glb --render out/files/{n}.png --draw out/files/{n}.svg \\\n"
             "  models/gen/{n}.sculta")

CMD = ("sculta eval --strict --critique --scene \\\n"
       "  --out out/files/{n}.glb --render out/files/{n}.png --draw out/files/{n}.svg \\\n"
       "  models/{n}.sculta")


def title_of(src: str, name: str) -> str:
    """The first comment line: `# ...` in Sculta, `## ...` in X_eTaL."""
    first = src.splitlines()[0] if src else ""
    return first.lstrip("# ").strip() if first.startswith("#") else name


def xetal_summary(src: str, name: str) -> str:
    """An X_eTaL program's opening `##` paragraph, up to its `Run:` line."""
    words = []
    for line in src.splitlines():
        if not line.startswith("##") or line.lstrip("# ").startswith("Run:"):
            break
        words.append(line.lstrip("# ").strip())
    return " ".join(words) or name


# --- X_eTaL sources, rendered ------------------------------------------------

_RENDERED = {}


def rendered(rel: str) -> str:
    """An X_eTaL source (path from the repo root) as HTML, decorated by
    `xetal render --html --rainbow`: spans with classes c-builtin, c-number,
    ... (SOURCE_CSS colors them), escaped."""
    if rel not in _RENDERED:
        r = subprocess.run(["xetal", "render", "--html", "--rainbow", str(ROOT / rel)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"gen-preview: xetal render {rel} failed:\n{r.stderr}")
        _RENDERED[rel] = r.stdout.rstrip("\n")
    return _RENDERED[rel]


def src_id(scope: str, rel: str) -> str:
    return "src-" + re.sub(r"[^a-z0-9]+", "-", f"{scope} {rel}".lower()).strip("-")


class Sources:
    """The X_eTaL sources one part of a page (a card, the lead) links to:
    `link` gives the link, which opens the source's collapsed view, and
    `panels` the views, to be placed under the links."""

    def __init__(self, scope: str):
        self.scope, self.rels = scope, []

    def link(self, rel: str, label: str = "") -> str:
        if rel not in self.rels:
            self.rels.append(rel)
        sid = src_id(self.scope, rel)
        return f'<a href="#{sid}" class="src" data-src="{sid}">{html.escape(label or rel.split("/")[-1])}</a>'

    def panels(self) -> str:
        return "".join(
            f'\n<details class="source" id="{src_id(self.scope, rel)}">'
            f'<summary><span class="path">{html.escape(rel)}</span> '
            + (f'<span class="how">as X_eTaL renders it</span> <a href="{rel}" download>as typed</a></summary>'
               f'<pre class="xtl"><code>{rendered(rel)}</code></pre></details>'
               if rel.endswith((".xtl", ".xtln")) else
               f'<a href="{rel}" download>the file</a></summary>'
               f'<pre><code>{html.escape((ROOT / rel).read_text())}</code></pre></details>')
            for rel in self.rels)


# Token colors from X_eTaL's own doc site (xetal doc --out), light and dark;
# local fonts only (JuliaMono if installed: it has every glyph the decorated
# form uses).
SOURCE_CSS = """
  :root {{ --builtin: #1f5fbf; --userfunc: #1e7a34; --libfunc: #0b7d8a; --lambdaarg: #9b2f9b;
    --number: #9a6a00; --string: #8a6d00; --symbol: #2c6fb8; --macro: #9a6a00; --doc: #2f7a40;
    --dim: #626874; --error: #c62828; --d0: #6b6b6b; --d1: #c25e00; --d2: #c2307a; --d3: #20242c; }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --builtin: #5b9cff; --userfunc: #3fbf5f; --libfunc: #22b8c8; --lambdaarg: #d25fd2;
      --number: #e0b400; --string: #e8d27a; --symbol: #7fbfff; --macro: #e0b400; --doc: #8fc79a;
      --dim: #8a90a0; --error: #ff6b6b; --d0: #9a9a9a; --d1: #ff9a3c; --d2: #ffa8d2; --d3: #f4f4f4; }}
  }}
  pre.xtl, pre.xtl code {{ font-family: "JuliaMono", "DejaVu Sans Mono", ui-monospace, Menlo, Consolas, monospace; }}
  .c-builtin {{ color: var(--builtin); }} .c-userfunc {{ color: var(--userfunc); }}
  .c-libfunc {{ color: var(--libfunc); }} .c-lambdaarg {{ color: var(--lambdaarg); }}
  .c-number, .c-exponent {{ color: var(--number); }} .c-string {{ color: var(--string); }}
  .c-symbol {{ color: var(--symbol); }} .c-quote {{ font-weight: bold; }}
  .c-comment {{ color: var(--dim); }} .c-macro {{ color: var(--macro); font-weight: bold; }}
  .c-doc {{ color: var(--doc); font-style: italic; }} .c-heading {{ color: var(--doc); font-weight: bold; }}
  .c-applied {{ text-decoration: underline; text-decoration-thickness: .14em; text-underline-offset: .18em; }}
  .c-depth0 {{ color: var(--d0); }} .c-depth1 {{ color: var(--d1); }} .c-depth2 {{ color: var(--d2); }} .c-depth3 {{ color: var(--d3); }}
  .c-unmatched {{ color: var(--error); text-decoration: underline wavy; }} .c-error {{ color: var(--error); }}
  details.source {{ margin: 10px 0 0; border: 1px solid var(--line); border-radius: 8px; background: var(--code); }}
  details.source > summary {{ cursor: pointer; padding: 6px 12px; font: 13px ui-monospace, Menlo, monospace; }}
  details.source .how {{ color: var(--muted); font-family: system-ui, sans-serif; margin: 0 6px; }}
  details.source pre {{ margin: 0; border-radius: 0 0 8px 8px; border-top: 1px solid var(--line);
    max-height: 70vh; overflow: auto; font-size: 12.5px; line-height: 1.5; }}
  a.src::after {{ content: " \\25BE"; font-size: .85em; }}
"""

# A link to a source opens its view (or, data-tab, its card's code tab) and
# scrolls to it; again, closes it. A URL naming a view opens it.
SOURCE_JS = """
<script>
  function showSource(a) {{
    if (a.dataset.tab) {{
      const card = a.closest(".card");
      card.querySelector(`.ctabs button[data-code="${{a.dataset.tab}}"]`)?.click();
      const pane = card.querySelector(`[data-codepane="${{a.dataset.tab}}"], #${{a.dataset.src}}`);
      pane?.scrollIntoView({{ block: "nearest" }});
      return;
    }}
    const d = document.getElementById(a.dataset.src);
    d.open = !d.open;
    if (d.open) d.scrollIntoView({{ block: "nearest" }});
  }}
  document.querySelectorAll("a.src").forEach(a => a.addEventListener("click", e => {{
    e.preventDefault();
    showSource(a);
  }}));
  function sourceFromHash() {{
    const d = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (d && d.matches("details.source")) {{ d.open = true; d.scrollIntoView(); }}
  }}
  window.addEventListener("hashchange", sourceFromHash);
  sourceFromHash();
</script>"""


def grouped(models, group_spec):
    by_name = {p.stem: p for p in models}
    groups, seen = [], set()
    for gid, label, names in group_spec:
        paths = [by_name[n] for n in names if n in by_name]
        seen.update(p.stem for p in paths)
        if paths:
            groups.append((gid, label, paths))
    rest = [p for p in models if p.stem not in seen]
    if rest:
        groups.append(("other", "Other", rest))
    return groups


# The site being written (main sets it): a view tab shows only what was built.
SITE = ROOT / "out"

GITHUB = "https://github.com/softwarewrighter"


def head(repo: pathlib.Path):
    """The commit checked out in a sibling repository, or None."""
    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def pinned(name: str):
    f = ROOT / name
    return f.read_text().strip() if f.exists() else None


def sculta_checkout() -> pathlib.Path:
    """The Sculta checkout the build used: SCULTA's (a binary in its target/), else the sibling."""
    if os.environ.get("SCULTA"):
        return pathlib.Path(os.environ["SCULTA"]).resolve().parent
    return ROOT / "../../wrong-nebula/sculta"


def footer(extra: str = "") -> str:
    """The pages' footer, as the X_eTaL repositories' live pages have it: copyright,
    license, the repository, the commits the site was built from, and the build
    (host, this repository's commit, UTC time; data-sha for scripts that check
    which build is live). scripts/publish.py ignores the build span when it
    compares pages, so a page is republished only when its content changes."""
    sep = '<span class="sep">&middot;</span>'
    sha = head(ROOT) or "0000000"
    deps = [("Sculta", "https://github.com/wrong-nebula/sculta", head(sculta_checkout())),
            ("X_eTaL", f"{GITHUB}/X_eTaL", head(ROOT / "../X_eTaL")),
            ("X_eTaL-libraries", f"{GITHUB}/X_eTaL-libraries", pinned("LIBRARIES_COMMIT")),
            ("X_eTaL-extensions", f"{GITHUB}/X_eTaL-extensions", pinned("EXTENSIONS_COMMIT")),
            ("X_eTaL-tensors", f"{GITHUB}/X_eTaL-tensors", pinned("TENSORS_COMMIT")),
            ("X_eTaL-graphics", f"{GITHUB}/X_eTaL-graphics", head(ROOT / "../X_eTaL-graphics"))]
    items = ["<span>Copyright (c) 2026 Michael A Wright</span>",
             '<span><a href="https://github.com/softwarewrighter/try-3D-modelling-engines/blob/main/LICENSE">MIT License</a></span>',
             f'<a href="{GITHUB}/try-3D-modelling-engines">GitHub</a>']
    items += [f'<span>{name} <a href="{url}/commit/{c}">{c[:7]}</a></span>' for name, url, c in deps if c]
    if extra:
        items.append(f"<span>{extra}</span>")
    host = socket.gethostname().split(".")[0]
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M")
    items.append(f'<span class="build" data-sha="{sha[:7]}">build({host} {sha[:7]} {stamp})</span>')
    return "<footer>\n  " + f"{sep}\n  ".join(items) + "\n</footer>"

# Models drawn through X_eTaL-graphics by a gx/ program (scripts/gx-bridge.sh):
# name -> (program, caption).
GX = {
    "castle_plains": ("gx/castle_plains.xtl",
                      "Drawn by X_eTaL-graphics (wgpu, offscreen) from X_eTaL: the castle as one lit "
                      "mesh (gx:m_esh!, Sculta's GLB as arrays) and its 144 trees as one tree mesh "
                      "(plains_tree) at 144 instance rows in one draw (gx:i_nstances!)."),
    "neon_city": ("gx/neon_city.xtl",
                  "Drawn by X_eTaL-graphics (wgpu, offscreen) from X_eTaL, in fog: Sculta's GLB as "
                  "parts (tools/glb-to-gx.mjs --parts), its neon, screens, lamps and beacons glowing "
                  "(gx:g_low!, from the GLB's emissive colors) and its 244 cars and fliers as six "
                  "sets of full transforms (gx:t_ransforms!), each vehicle turned its own way. "
                  "The renderer's light is fixed, so the city is not at night."),
    "robot_arm_rig": ("gx/robot_arm_rig.xtl",
                      "Drawn by X_eTaL-graphics (wgpu, offscreen) from X_eTaL: Sculta's GLB loaded "
                      "whole as a node tree (gx:g_ltf!) and posed by rows (gx:p_ose!) that the "
                      "program works out from the joint table with xtl/Kinematics.xtl, as anim.html "
                      "poses it in Three.js: the pose robot_arm.sculta is built in, and another "
                      "keyframe of arm_poses.xtl seen from the side."),
}


def gx_tab(n: str, srcs: "Sources | None"):
    """The X_eTaL-graphics view tab and pane, when the bridge drew the model."""
    if n not in GX or srcs is None or not (SITE / "files" / f"{n}.gx.png").exists():
        return "", ""
    program, caption = GX[n]
    shots = "".join(
        f'<a href="files/{n}.{s}.png"><img src="files/{n}.{s}.png" alt="{n} drawn by X_eTaL-graphics" loading="lazy"></a>'
        for s in ("gx", "gx_near") if (SITE / "files" / f"{n}.{s}.png").exists())
    return ('\n        <button data-view="gx">X_eTaL-graphics</button>',
            f'\n      <div class="pane gx" data-pane="gx" hidden>{shots}'
            f'<p class="note">{html.escape(caption)} The program: {srcs.link(program, program)}; '
            f'see docs/graphics-bridge.md.</p></div>')


def views(n: str, srcs: "Sources | None" = None) -> str:
    """The results column: render, blueprint and 3D view tabs (and the
    X_eTaL-graphics tab, for a model drawn through it)."""
    gx_button, gx_pane = gx_tab(n, srcs)
    return f"""
    <div class="views">
      <div class="tabs" role="tablist">
        <button class="on" data-view="render">Render</button>
        <button data-view="blueprint">Blueprint</button>
        <button data-view="3d">3D</button>{gx_button}
      </div>
      <div class="pane" data-pane="render">
        <a href="files/{n}.png"><img src="files/{n}.png" alt="{n}: front, right, top and iso views" loading="lazy"></a>
      </div>
      <div class="pane" data-pane="blueprint" hidden>
        <a href="files/{n}.svg"><img src="files/{n}.svg" alt="{n}: dimensioned blueprint" loading="lazy"></a>
      </div>
      <div class="pane" data-pane="3d" hidden data-glb="files/{n}.glb"></div>{gx_pane}
    </div>"""


def results_links(n: str, srcs: Sources) -> str:
    links = (f'<a href="files/{n}.glb" download>{n}.glb</a>\n'
             f'      <a href="files/{n}.png">{n}.png</a>\n'
             f'      <a href="files/{n}.svg">{n}.svg</a>')
    # A rig-ready model also has its joint table beside its script.
    if (ROOT / "models" / "gen" / f"{n}.joints.json").exists():
        links += f'\n      <a href="models/gen/{n}.joints.json">{n}.joints.json</a>'
    if (ROOT / "models" / "gen" / f"{n}.joints.xtln").exists():
        links += f'\n      {srcs.link(f"models/gen/{n}.joints.xtln")}'
    return links


def card(path: pathlib.Path, gid: str) -> str:
    """A hand-written Sculta model: its source and command beside the results."""
    n = path.stem
    src = path.read_text()
    desc = html.escape(title_of(src, n))
    srcs = Sources(n)
    links = results_links(n, srcs)
    return f"""
<section class="card" id="{n}" data-group="{gid}">
  <header>
    <h2>{n}</h2>
    <p>{desc}</p>
    <nav>
      <a href="#{n}-input" class="src" data-src="{n}-input" data-tab="input">{n}.sculta</a>
      {links}
    </nav>{srcs.panels()}
  </header>
  <div class="body">
    <div class="code">
      <h3>Input</h3>
      <pre id="{n}-input"><code>{html.escape(src)}</code></pre>
      <h3>Command</h3>
      <pre class="cmd"><code>{html.escape(CMD.format(n=n))}</code></pre>
    </div>{views(n)}
  </div>
</section>"""


def xetal_card(path: pathlib.Path, gid: str) -> str:
    """An X_eTaL-controlled model: the program, the Sculta-Pipe it generated
    and the commands (code tabs), beside the results."""
    n = path.stem
    src = path.read_text()
    gen_path = ROOT / "models" / "gen" / f"{n}.sculta"
    gen = gen_path.read_text() if gen_path.exists() else "(not generated yet: run scripts/build.sh)"
    desc = html.escape(xetal_summary(src, n))
    srcs = Sources(n)
    cmd = XETAL_CMD.format(n=n)
    if xetal_path(src) != "xtl":
        cmd = cmd.replace("XETAL_PATH=xtl ", f'XETAL_PATH="{xetal_path(src)}" \\\n  ', 1)
    # The data files a program reads (models/data/), as source views.
    data = "".join(f"\n      {srcs.link(d)}" for d in sorted(set(re.findall(r'"(models/data/[^"]+)"', src))))
    # The libraries of xtl/ it imports (but Sculta.xtl, which every one does).
    libs = "".join(f"\n      {srcs.link(f'xtl/{m}.xtl')}" for m in imports(src)
                   if m != "Sculta" and (ROOT / "xtl" / f"{m}.xtl").exists())
    links = results_links(n, srcs) + data + libs
    results = views(n, srcs)
    return f"""
<section class="card" id="{n}" data-group="{gid}">
  <header>
    <h2>{n}</h2>
    <p>{desc}</p>
    <nav>
      <a href="#{n}-program" class="src" data-src="{n}-program" data-tab="xetal">{n}.xtl</a>
      <a href="#{n}-sculta" class="src" data-src="{n}-sculta" data-tab="sculta">{n}.sculta</a>
      {links}
    </nav>{srcs.panels()}
  </header>
  <div class="body">
    <div class="code">
      <div class="ctabs" role="tablist">
        <button class="on" data-code="xetal">X_eTaL program</button>
        <button data-code="sculta">Generated Sculta-Pipe</button>
        <button data-code="cmd">Commands</button>
      </div>
      <pre data-codepane="xetal" id="{n}-program" class="xtl"><code>{rendered(f"models/xetal/{n}.xtl")}</code></pre>
      <pre data-codepane="sculta" id="{n}-sculta" hidden><code>{html.escape(gen)}</code></pre>
      <pre data-codepane="cmd" class="cmd" hidden><code>{html.escape(cmd)}</code></pre>
      <p class="note">{gen.count(chr(10))} lines of Sculta-Pipe from {src.count(chr(10))} lines of X_eTaL.</p>
    </div>{results}
  </div>
</section>"""


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="icon" href="data:,">
{head_js}
<style>
  :root {{
    --bg: #f6f7f9; --fg: #1d2330; --muted: #5d6677; --card: #fff;
    --line: #dde1e8; --code: #f1f3f6; --accent: #2f6fd1;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #14171d; --fg: #e4e7ee; --muted: #9aa3b4; --card: #1c2028;
      --line: #2c323d; --code: #232832; --accent: #7aa7f0;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--fg);
    font: 15px/1.5 system-ui, -apple-system, Segoe UI, sans-serif; }}
  .layout {{ margin: 0; padding: 20px 24px 64px;
    display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 24px; }}
  @media (max-width: 1000px) {{ .layout {{ grid-template-columns: 1fr; }} aside {{ position: static !important; }} }}
  aside {{ position: sticky; top: 16px; align-self: start; max-height: calc(100vh - 32px); overflow-y: auto; }}
  aside h2 {{ font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin: 0 0 8px; }}
  aside ol {{ list-style: none; margin: 0 0 14px; padding: 0; }}
  aside li a {{ display: block; padding: 3px 10px; border-radius: 6px; color: var(--fg);
    text-decoration: none; font-size: 14px; }}
  aside li a:hover {{ background: var(--card); }}
  aside li a.current {{ background: var(--accent); color: #fff; }}
  aside .group {{ font-weight: 600; font-size: 13px; margin: 0 0 4px; }}
  aside .group a {{ color: var(--fg); text-decoration: none; }}
  .gtabs {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 24px; border-bottom: 1px solid var(--line); }}
  .gtabs button {{ font: inherit; padding: 8px 14px; cursor: pointer; background: none; border: 0;
    border-bottom: 2px solid transparent; color: var(--muted); margin-bottom: -1px; }}
  .gtabs button.on {{ color: var(--fg); border-bottom-color: var(--accent); font-weight: 600; }}
  .gtabs .count {{ color: var(--muted); font-weight: 400; font-size: 12px; margin-left: 4px; }}
  h1 {{ margin: 0 0 4px; font-size: 28px; }}
  .lead {{ color: var(--muted); margin: 0 0 16px; max-width: 70ch; }}
  a {{ color: var(--accent); }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px;
    margin-bottom: 28px; overflow: hidden; scroll-margin-top: 16px; }}
  .card header {{ padding: 16px 20px; border-bottom: 1px solid var(--line); }}
  .card h2 {{ margin: 0; font-size: 20px; }}
  .card header p {{ margin: 2px 0 8px; color: var(--muted); }}
  .card nav {{ display: flex; flex-wrap: wrap; gap: 14px; font: 13px ui-monospace, Menlo, monospace; }}
  .body {{ display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); }}
  @media (max-width: 860px) {{ .body {{ grid-template-columns: 1fr; }} }}
  .code {{ padding: 16px 20px; border-right: 1px solid var(--line); min-width: 0; }}
  h3 {{ margin: 0 0 6px; font-size: 12px; text-transform: uppercase;
    letter-spacing: .06em; color: var(--muted); }}
  pre {{ margin: 0 0 16px; padding: 12px 14px; background: var(--code); border-radius: 8px;
    overflow-x: auto; font: 12.5px/1.5 ui-monospace, Menlo, monospace; }}
  .views {{ padding: 16px 20px; min-width: 0; }}
  .tabs {{ display: flex; gap: 6px; margin-bottom: 10px; }}
  .tabs button {{ font: inherit; font-size: 13px; padding: 4px 12px; cursor: pointer;
    border: 1px solid var(--line); border-radius: 6px; background: transparent; color: var(--fg); }}
  .tabs button.on {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .pane.gx img {{ margin-bottom: 10px; }}
  .pane img {{ display: block; width: 100%; height: auto; border-radius: 8px;
    border: 1px solid var(--line); background: #fff; }}
  model-viewer {{ width: 100%; height: calc(100vh - 120px); min-height: 560px; border-radius: 8px;
    border: 1px solid var(--line); background: #eef1f5; }}
  .note {{ color: var(--muted); font-size: 13px; }}
  .pages {{ display: flex; gap: 6px; margin: 0 0 18px; }}
  .pages a {{ padding: 5px 14px; border: 1px solid var(--line); border-radius: 999px;
    text-decoration: none; color: var(--fg); background: var(--card); font-size: 14px; }}
  .pages a.here {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .ctabs {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
  .ctabs button {{ font: inherit; font-size: 13px; padding: 4px 12px; cursor: pointer;
    border: 1px solid var(--line); border-radius: 6px; background: transparent; color: var(--fg); }}
  .ctabs button.on {{ background: var(--fg); border-color: var(--fg); color: var(--bg); }}
  .code pre[data-codepane] {{ max-height: calc(100vh - 160px); overflow: auto; }}
  footer {{ color: var(--muted); font-size: 13px; margin-top: 40px; padding-top: 12px; border-top: 1px solid var(--line); }}
  footer .sep {{ margin: 0 6px; }}
  footer a {{ color: var(--accent); }}
  .timing {{ font: 13px ui-monospace, Menlo, monospace; color: var(--fg); }}
  .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  @media (max-width: 700px) {{ .pair {{ grid-template-columns: 1fr; }} }}
  .pair figure {{ margin: 0; min-width: 0; }}
  .pair figcaption {{ color: var(--muted); font-size: 12px; margin-top: 4px; }}
  .pair .missing {{ display: grid; place-items: center; min-height: 200px; height: 100%;
    border: 1px dashed var(--line); border-radius: 8px; color: var(--muted);
    font-size: 13px; padding: 12px; text-align: center; }}
  .pane[data-pane="3d"] canvas {{ display: block; width: 100%; height: calc(100vh - 160px);
    min-height: 560px; border-radius: 8px; border: 1px solid var(--line); touch-action: none; cursor: grab; }}
{source_css}</style>
</head>
<body>
<div class="layout">
<aside>
  <h2>Contents</h2>
  {toc}
</aside>
<main>
  <nav class="pages">{switcher}</nav>
  <h1>{heading}</h1>
  <p class="lead">{lead}</p>{lead_panels}
  <div class="gtabs" role="tablist">{tabs}</div>
  {cards}
  {viewer_note}
  {footer}
</main>
</div>
<script>
  // Group tabs: show one group's cards (or all). The URL hash keeps the choice:
  // #g-<group> selects a tab, #<model> selects that model's tab and scrolls to it.
  const cards = [...document.querySelectorAll(".card")];
  const gbtns = [...document.querySelectorAll(".gtabs button")];
  function showGroup(g) {{
    gbtns.forEach(b => b.classList.toggle("on", b.dataset.group === g));
    cards.forEach(c => c.hidden = !(g === "all" || c.dataset.group === g));
  }}
  function fromHash() {{
    const h = decodeURIComponent(location.hash.slice(1));
    if (h.startsWith("g-")) {{ showGroup(h.slice(2)); window.scrollTo(0, 0); return; }}
    const card = h && document.getElementById(h);
    if (card && card.classList.contains("card")) {{
      showGroup(gbtns.some(b => b.classList.contains("on") && b.dataset.group === "all") ? "all" : card.dataset.group);
      card.scrollIntoView();
    }} else showGroup("all");
  }}
  gbtns.forEach(b => b.addEventListener("click", () => {{ history.replaceState(null, "", "#g-" + b.dataset.group); showGroup(b.dataset.group); }}));
  window.addEventListener("hashchange", fromHash);
  fromHash();
  // Highlight the card in view in the contents list.
  const links = new Map([...document.querySelectorAll("aside li a")].map(a => [a.hash.slice(1), a]));
  const io = new IntersectionObserver(es => es.forEach(e => {{
    if (e.isIntersecting) links.forEach((a, id) => a.classList.toggle("current", id === e.target.id));
  }}), {{ rootMargin: "-20% 0px -70% 0px" }});
  cards.forEach(c => io.observe(c));

  // Code tabs (X_eTaL page): program, generated Sculta-Pipe, commands.
  document.querySelectorAll(".code").forEach(code => {{
    code.querySelectorAll(".ctabs button").forEach(btn => {{
      btn.addEventListener("click", () => {{
        code.querySelectorAll(".ctabs button").forEach(b => b.classList.toggle("on", b === btn));
        code.querySelectorAll("[data-codepane]").forEach(p => p.hidden = p.dataset.codepane !== btn.dataset.code);
      }});
    }});
  }});

  document.querySelectorAll(".views").forEach(views => {{
    views.querySelectorAll(".tabs button").forEach(btn => {{
      btn.addEventListener("click", () => {{
        views.querySelectorAll(".tabs button").forEach(b => b.classList.toggle("on", b === btn));
        views.querySelectorAll(".pane").forEach(p => {{
          const show = p.dataset.pane === btn.dataset.view;
          p.hidden = !show;
          {make_viewer}
        }});
      }});
    }});
  }});
</script>{source_js}
</body>
</html>
"""


# The 3D tab of index.html and xetal.html: <model-viewer> on the sculta GLB.
MV_HEAD = '<script type="module" src="https://unpkg.com/@google/model-viewer@3/dist/model-viewer.min.js"></script>'
MV_NOTE = ('<p class="note">The 3D tab loads the .glb with &lt;model-viewer&gt;. Browsers block that\n'
           '  from a file:// page; serve the folder instead, e.g. <code>basic-http-server -a 0.0.0.0:8765 www</code>.</p>')
MV_MAKE = """if (show && p.dataset.glb && !p.firstChild) {
            const mv = document.createElement("model-viewer");
            mv.setAttribute("src", p.dataset.glb);
            mv.setAttribute("camera-controls", "");
            mv.setAttribute("auto-rotate", "");
            mv.setAttribute("shadow-intensity", "1");
            mv.setAttribute("alt", "3D view of " + p.dataset.glb);
            p.appendChild(mv);
          }"""

# The 3D tab of bob.html: the vendored Three.js GLTFLoader viewer (web/bob.js,
# as anim.html loads its rigs); the inline script only shows the pane.
BOB_HEAD = ('<script type="importmap">{"imports": {"three": "./vendor/three/three.module.min.js"}}</script>\n'
            '<script type="module" src="bob.js"></script>')
BOB_NOTE = ('<p class="note">The 3D tab loads bob\'s .glb (PBR materials) with the vendored Three.js\n'
            '  GLTFLoader (bob.js). Browsers block that from a file:// page; serve the folder instead,\n'
            '  e.g. <code>basic-http-server -a 0.0.0.0:8765 www</code>.</p>')


# --- bob.html: sculta beside bob, per model ----------------------------------

def bob_rows() -> dict:
    """docs/bob-compat.md's table (scripts/bob-sweep.sh regenerates it):
    model name ("flange", "gen/vase") -> dict(parts, sculta_ms, bob_ms, ratio,
    notes)."""
    doc = ROOT / "docs" / "bob-compat.md"
    rows = {}
    if not doc.exists():
        return rows
    for line in doc.read_text().splitlines():
        m = re.match(r"\| (\S+) \| (\d+) \| (\d+) \| (\d+) \| (\S+) \| (.*) \|$", line)
        if m:
            rows[m[1]] = dict(parts=int(m[2]), sculta_ms=int(m[3]), bob_ms=int(m[4]),
                              ratio=m[5], notes=m[6].strip())
    return rows


def bob_card(path: pathlib.Path, gid: str, row: dict | None) -> str:
    """One model compared: sculta's committed 4-view preview beside bob's
    shaded render from the sweep, the timing line, and a 3D tab on bob's GLB.
    A model bob rejected (or not yet swept) keeps the sculta side and shows
    the error line in the render's place."""
    n = path.stem
    xetal = path.suffix == ".xtl"
    src = path.read_text()
    desc = html.escape(xetal_summary(src, n) if xetal else title_of(src, n))
    page = "xetal.html" if xetal else "index.html"
    png = f"files/{n}_bob.png" if (SITE / "files" / f"{n}_bob.png").exists() else None
    glb = f"files/{n}_bob.glb" if (SITE / "files" / f"{n}_bob.glb").exists() else None
    failed = row and row["notes"].startswith("bob FAILED: ")
    if row:
        timing = (f"{row['parts']} part{'' if row['parts'] == 1 else 's'} &middot; sculta {row['sculta_ms'] / 1000:.2f}s"
                  f" / bob {row['bob_ms'] / 1000:.2f}s"
                  + (f" ({row['ratio']}x sculta's time)" if row["ratio"] != "-" else ""))
        if row["notes"] not in ("-", ""):
            timing += f" &middot; {html.escape(row['notes'])}"
    else:
        timing = "not swept yet: run scripts/bob-sweep.sh"
    if png and not failed:
        bob_side = (f'<figure><a href="{png}"><img src="{png}" alt="{n} path-traced by bob" loading="lazy"></a>'
                    f'<figcaption>bob: path-traced (960x540, 8 spp, denoised; studio lights, auto camera)</figcaption></figure>')
    else:
        why = html.escape(row["notes"][len("bob FAILED: "):]) if failed else "no render yet: run scripts/bob-sweep.sh"
        bob_side = (f'<figure><div class="missing">bob did not render this model<br>{why}</div>'
                    f'<figcaption>bob</figcaption></figure>')
    tab_3d, pane_3d, links = "", "", ""
    if glb and not failed:
        tab_3d = '\n        <button data-view="3d">3D</button>'
        pane_3d = f'\n      <div class="pane" data-pane="3d" hidden data-glb="{glb}"></div>'
        links = f'\n      <a href="{glb}" download>{n}_bob.glb</a>'
    if png and not failed:
        links += f'\n      <a href="{png}">{n}_bob.png</a>'
    return f"""
<section class="card" id="{n}" data-group="{gid}">
  <header>
    <h2>{n}</h2>
    <p>{desc}</p>
    <p class="timing">{timing}</p>
    <nav>
      <a href="{page}#{n}">the model's card</a>{links}
    </nav>
  </header>
  <div class="views">
    <div class="tabs" role="tablist">
      <button class="on" data-view="compare">Side by side</button>{tab_3d}
    </div>
    <div class="pane" data-pane="compare">
      <div class="pair">
        <figure><a href="files/{n}.png"><img src="files/{n}.png" alt="{n}: sculta's 4-view preview" loading="lazy"></a>
        <figcaption>sculta: 4-view studio preview (GLB + PNG + SVG blueprint)</figcaption></figure>
        {bob_side}
      </div>
    </div>{pane_3d}
  </div>
</section>"""


def write_bob(site) -> None:
    """bob.html: every model the site builds, sculta's output beside bob's,
    with the sweep's timing line (docs/bob-plan.md step 2)."""
    rows = bob_rows()
    groups = ([("s-" + gid, label, paths) for gid, label, paths in grouped(MODELS, GROUPS)]
              + [("x-" + gid, label, paths) for gid, label, paths in grouped(XETAL_MODELS, XETAL_GROUPS)])
    toc = "".join(
        f'<p class="group"><a href="#g-{gid}">{html.escape(label)}</a></p><ol>'
        + "".join(f'<li><a href="#{p.stem}">{p.stem}</a></li>' for p in paths)
        + "</ol>"
        for gid, label, paths in groups)
    count = sum(len(paths) for _, _, paths in groups)
    tabs = f'<button data-group="all">All<span class="count">{count}</span></button>' + "".join(
        f'<button data-group="{gid}">{html.escape(label)}<span class="count">{len(paths)}</span></button>'
        for gid, label, paths in groups)
    key = lambda p: f"gen/{p.stem}" if p.suffix == ".xtl" else p.stem
    cards = "".join(bob_card(p, gid, rows.get(key(p)))
                    for gid, _, paths in groups for p in paths)
    done = [r for r in rows.values() if not r["notes"].startswith("bob FAILED: ")]
    totals = ""
    if rows:
        s, b = sum(r["sculta_ms"] for r in rows.values()), sum(r["bob_ms"] for r in rows.values())
        faster = sum(1 for r in done if r["bob_ms"] <= r["sculta_ms"])
        totals = (f" Over the sweep, sculta took {s / 1000:.1f}s and bob {b / 1000:.1f}s for "
                  f"{len(rows)} models ({len(done)} build under bob; bob at or under sculta's "
                  f"time on {faster}); timings are single runs, informative, not exact.")
    lead = ('Every model the site builds, by both engines: '
            '<a href="https://github.com/wrong-nebula/sculta">Sculta</a>\'s flat 4-view preview beside '
            '<a href="https://github.com/Bndrwe/bob">bob</a>\'s path-traced render, with the time each '
            'engine took for its whole job (sculta: GLB + 4-view PNG + SVG blueprint; bob: GLB + one '
            'shaded render at 960x540, 8 spp, denoised). The table behind the timing lines is '
            '<a href="https://github.com/softwarewrighter/try-3D-modelling-engines/blob/main/docs/bob-compat.md">docs/bob-compat.md</a>, '
            'regenerated by scripts/bob-sweep.sh; the renders here are the sweep\'s (auto camera, studio '
            'lights) -- hero framings, materials and skies come in later steps.' + totals)
    out = site / "bob.html"
    bobv = pinned("BOB_VERSION")
    extra = f'<a href="https://github.com/Bndrwe/bob">bob</a> {bobv}' if bobv else ""
    out.write_text(PAGE.format(title="try-3D-modelling-engines: bob vs sculta", heading="try-3D-modelling-engines: bob vs sculta",
                               lead=lead, switcher=switcher("bob.html"), toc=toc, tabs=tabs, cards=cards,
                               lead_panels="", footer=footer(extra),
                               head_js=BOB_HEAD, viewer_note=BOB_NOTE, make_viewer="",
                               source_css=SOURCE_CSS.format(), source_js=SOURCE_JS.format()))
    print(f"wrote {out.relative_to(ROOT)} ({count} models compared, {len(rows)} swept)")

# --- holiday.html: the holiday set, made with bob ----------------------------

HOLIDAY_MODELS = sorted((ROOT / "models" / "holiday").glob("*.pipe"))
# A tab per model, in this order (a model not listed goes under "Other").
HOLIDAY_GROUPS = [(n, label, [n]) for n, label in [
    ("christmas_tree", "Christmas tree"), ("snowman", "Snowman"), ("candy_cane", "Candy canes"),
    ("elf", "Elf"), ("santa", "Santa"), ("sleigh", "Sleigh"), ("reindeer", "Reindeer"),
    ("snowflake", "Snowflake"), ("santas_village", "Santa's village")]]
HOLIDAY_CMD = ("bob eval --strict --scene \\\n"
               "  --out out/files/holiday_{n}.glb --render out/files/holiday_{n}.png \\\n"
               "  models/holiday/{n}.pipe")


def pipe_summary(src: str, name: str) -> str:
    """A Bob-Pipe model's opening comment paragraph."""
    words = []
    for line in src.splitlines():
        if not line.startswith("#"):
            break
        words.append(line.lstrip("# ").strip())
    return " ".join(words) or name


def holiday_rows() -> dict:
    """docs/holiday.md's table (scripts/holiday.sh regenerates it)."""
    doc = ROOT / "docs" / "holiday.md"
    rows = {}
    if doc.exists():
        for line in doc.read_text().splitlines():
            m = re.match(r"\| (\w+) \| (\d+) \| (\d+) \| (\w+) \| (\S+) \| (\S+) \| ([\d.]+) \|$", line)
            if m:
                rows[m[1]] = dict(parts=int(m[2]), faces=int(m[3]), watertight=m[4], size=m[5], spp=m[6], secs=m[7])
    return rows


def holiday_card(path: pathlib.Path, gid: str, row: dict | None) -> str:
    """One holiday model: its Bob-Pipe source and command beside bob's
    path-traced render and a 3D tab on its scene GLB."""
    n = path.stem
    src = path.read_text()
    desc = html.escape(pipe_summary(src, n))
    png, glb = f"files/holiday_{n}.png", f"files/holiday_{n}.glb"
    has_png, has_glb = (SITE / png).exists(), (SITE / glb).exists()
    if row:
        timing = (f"{row['parts']} parts &middot; {row['faces']:,} faces &middot; watertight: {row['watertight']}"
                  f" &middot; {row['size']}, {row['spp']} spp &middot; bob {row['secs']}s (model, GLB and render)")
    else:
        timing = "not rendered yet: run scripts/holiday.sh"
    if has_png:
        render = f'<a href="{png}"><img src="{png}" alt="{n}, path-traced by bob" loading="lazy"></a>'
    else:
        render = '<div class="missing">no render yet: run scripts/holiday.sh (needs bob)</div>'
    tab_3d = '\n        <button data-view="3d">3D</button>' if has_glb else ""
    pane_3d = f'\n      <div class="pane" data-pane="3d" hidden data-glb="{glb}"></div>' if has_glb else ""
    links = (f'\n      <a href="{glb}" download>holiday_{n}.glb</a>' if has_glb else "") + \
            (f'\n      <a href="{png}">holiday_{n}.png</a>' if has_png else "")
    return f"""
<section class="card" id="{n}" data-group="{gid}">
  <header>
    <h2>{n}</h2>
    <p>{desc}</p>
    <p class="timing">{timing}</p>
    <nav>
      <a href="#{n}-input" class="src" data-src="{n}-input" data-tab="input">{n}.pipe</a>{links}
    </nav>
  </header>
  <div class="body">
    <div class="code">
      <h3>Bob-Pipe</h3>
      <pre id="{n}-input"><code>{html.escape(src)}</code></pre>
      <h3>Command</h3>
      <pre class="cmd"><code>{html.escape(HOLIDAY_CMD.format(n=n))}</code></pre>
    </div>
    <div class="views">
      <div class="tabs" role="tablist">
        <button class="on" data-view="render">Render</button>{tab_3d}
      </div>
      <div class="pane" data-pane="render">
        {render}
      </div>{pane_3d}
    </div>
  </div>
</section>"""


def write_holiday(site) -> None:
    """holiday.html: the holiday set (models/holiday/*.pipe), a tab per model."""
    rows = holiday_rows()
    groups = grouped(HOLIDAY_MODELS, HOLIDAY_GROUPS)
    toc = "".join(
        f'<p class="group"><a href="#g-{gid}">{html.escape(label)}</a></p><ol>'
        + "".join(f'<li><a href="#{p.stem}">{p.stem}</a></li>' for p in paths)
        + "</ol>"
        for gid, label, paths in groups)
    tabs = f'<button data-group="all">All<span class="count">{len(HOLIDAY_MODELS)}</span></button>' + "".join(
        f'<button data-group="{gid}">{html.escape(label)}</button>' for gid, label, paths in groups)
    cards = "".join(holiday_card(p, gid, rows.get(p.stem)) for gid, _, paths in groups for p in paths)
    total = sum(float(r["secs"]) for r in rows.values())
    lead = ('Happy holidays! A Christmas set modelled and rendered with '
            '<a href="https://github.com/Bndrwe/bob">Bob</a>: each model is a short Bob-Pipe script '
            '(the Sculta-Pipe language plus cameras, lights, skies, fur and falling snow), checked '
            'watertight by <code>bob eval --strict</code> and path-traced by bob with its own camera, '
            'lights and sky. Pick a tab for one model, or All for the set; the 3D tab turns the scene '
            'GLB (fur and falling snow are in the renders only).'
            + (f' All {len(rows)} built and rendered in {total:.0f}s; the table is '
               '<a href="https://github.com/softwarewrighter/try-3D-modelling-engines/blob/main/docs/holiday.md">docs/holiday.md</a>, '
               'regenerated by scripts/holiday.sh.' if rows else ""))
    out = site / "holiday.html"
    bobv = HOLIDAY_BOB_VERSION or pinned("BOB_VERSION")
    extra = f'<a href="https://github.com/Bndrwe/bob">bob</a> {bobv}' if bobv else ""
    out.write_text(PAGE.format(title="try-3D-modelling-engines: holiday models", heading="try-3D-modelling-engines: holiday models",
                               lead=lead, switcher=switcher("holiday.html"), toc=toc, tabs=tabs, cards=cards,
                               lead_panels="", footer=footer(extra),
                               head_js=BOB_HEAD, viewer_note=BOB_NOTE, make_viewer="",
                               source_css=SOURCE_CSS.format(), source_js=SOURCE_JS.format()))
    print(f"wrote {out.relative_to(ROOT)} ({len(HOLIDAY_MODELS)} holiday models, {len(rows)} rendered)")


def _holiday_bob_version():
    doc = ROOT / "docs" / "holiday.md"
    m = re.search(r"rendered by bob ([\d.]+)", doc.read_text()) if doc.exists() else None
    return m[1] if m else None


HOLIDAY_BOB_VERSION = _holiday_bob_version()


# --- bloodshot.html: films made with Bloodshot, and the farm benchmark -----------

BLOODSHOT_FILMS = [  # (film, video, stills, what it shows)
    ("holiday_night", "holiday_night.mp4", "holiday_night_sheet.png",
     "Native Blood: a snowy village at night, a sleigh crossing the sky, 2500 falling flakes; 10 s at 30 fps."),
    ("turntable", "turntable_snowman.mp4", "turntable_sheet.png",
     "One binary for any of our GLBs (Sculta's or Bob's): here Bob's holiday snowman, plus the village and gears."),
    ("data_chart", "data_chart.mp4", "data_chart_sheet.png",
     "Remotion's videos-from-data: a bar chart read from a JSON file (films/data/holiday_times.json, Bob's "
     "times for the holiday set); --set data= renders any other chart with the same binary."),
    ("title_card", "title_card.mp4", "title_card_sheet.png",
     "Kinetic typography: a headline rising letter by letter, a credit line swept in, and a lower third "
     "that slides in and out, over drifting snow."),
    ("wrapped", "wrapped.mp4", "wrapped_sheet.png",
     "A vertical (1080x1920) social clip: stat cards that pop in with rolling counters, then an end card."),
]
BLOODSHOT_CMD = {
    "holiday_night": ("scripts/bloodshot-build.sh holiday_night\n"
                      "work/bloodshot/bin/holiday_night --lint\n"
                      "work/bloodshot/bin/holiday_night --size 960x540 --scale 1 \\\n"
                      "  -o work/bloodshot/holiday_night.mp4"),
    "data_chart": ("scripts/bloodshot-build.sh data_chart\n"
                   "work/bloodshot/bin/data_chart --lint\n"
                   "work/bloodshot/bin/data_chart --set data=films/data/holiday_times.json \\\n"
                   "  --size 960x540 --scale 1 --fps 30 --crf 28 -o work/bloodshot/data_chart.mp4"),
    "title_card": ("scripts/bloodshot-build.sh title_card\n"
                   "work/bloodshot/bin/title_card --lint\n"
                   "work/bloodshot/bin/title_card --size 960x540 --scale 1 --crf 28 -o work/bloodshot/title_card.mp4"),
    "wrapped": ("scripts/bloodshot-build.sh wrapped\n"
                "work/bloodshot/bin/wrapped --lint\n"
                "work/bloodshot/bin/wrapped --size 540x960 --scale 1 --crf 28 -o work/bloodshot/wrapped.mp4"),
    "turntable": ("scripts/bloodshot-build.sh turntable\n"
                  "work/bloodshot/bin/turntable --set glb=www/files/holiday_snowman.glb \\\n"
                  "  --size 960x540 --scale 1 -o work/bloodshot/snowman.mp4"),
}


def md_table(text: str) -> str:
    """The first markdown table in text, as an HTML table."""
    rows = [l for l in text.splitlines() if l.startswith("|")]
    if len(rows) < 2:
        return ""
    cells = lambda l: [html.escape(c.strip()) for c in l.strip().strip("|").split("|")]
    head_row = "".join(f"<th>{c}</th>" for c in cells(rows[0]))
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in cells(l)) + "</tr>" for l in rows[2:])
    return f'<table class="bench"><thead><tr>{head_row}</tr></thead><tbody>{body}</tbody></table>'


def farm_plan() -> str:
    """render_macs --dry-run's plan (work/bloodshot/bench/dryrun.json) as a table of shards."""
    f = ROOT / "work" / "bloodshot" / "bench" / "dryrun.json"
    try:
        plan = json.loads(f.read_text())
    except (OSError, ValueError):
        return '<p class="missing">no dry run yet: run scripts/bloodshot-bench.sh</p>'
    rows = []
    for w in plan.get("workers", []):
        ranges = ", ".join(b.get("range", "") for b in w.get("batches", []))
        rows.append(f"<tr><td>{html.escape(str(w.get('name', '?')))}</td><td>{w.get('weight', '')}</td>"
                    f"<td>{w.get('assigned_frames', '')}</td><td>{html.escape(ranges)}</td></tr>")
    if not rows:
        return '<p class="missing">the dry run listed no workers</p>'
    return ('<table class="bench"><thead><tr><th>worker</th><th>weight</th><th>frames</th><th>batches</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>"
            + f'<p class="notes">schedule {html.escape(str(plan.get("schedule")))}, {plan.get("requested_frames")} frames, '
              f'mode {html.escape(str(plan.get("mode")))}, film args <code>{html.escape(" ".join(plan.get("extra_args", [])))}</code>; '
              'each worker gets one contiguous block (one scene bake), in proportion to its weight.</p>')


def bloodshot_card(film: str, video: str, sheet: str, desc: str) -> str:
    src_path = ROOT / "films" / f"{film}.blood"
    src = src_path.read_text() if src_path.exists() else ""
    vid, png = f"files/bloodshot_{video}", f"files/bloodshot_{sheet}"
    has_vid, has_png = (SITE / vid).exists(), (SITE / png).exists()
    poster = f"files/bloodshot_{film}_poster.jpg"
    poster_attr = f' poster="{poster}"' if (SITE / poster).exists() else ""
    video_pane = (f'<video src="{vid}"{poster_attr} controls loop muted playsinline preload="metadata"></video>' if has_vid
                  else '<div class="missing">no video yet: see the command</div>')
    stills_pane = (f'<a href="{png}"><img src="{png}" alt="{film} frames" loading="lazy"></a>' if has_png
                   else '<div class="missing">no stills yet</div>')
    return f"""
<section class="card" id="{film}" data-group="{film}">
  <header>
    <h2>{film}</h2>
    <p>{html.escape(desc)}</p>
    <nav>
      <a href="#{film}-input" class="src" data-src="{film}-input" data-tab="input">{film}.blood</a>
      {f'<a href="{vid}">{video}</a>' if has_vid else ""}
    </nav>
  </header>
  <div class="body">
    <div class="code">
      <h3>Blood</h3>
      <pre id="{film}-input"><code>{html.escape(src)}</code></pre>
      <h3>Command</h3>
      <pre class="cmd"><code>{html.escape(BLOODSHOT_CMD[film])}</code></pre>
    </div>
    <div class="views">
      <div class="tabs" role="tablist">
        <button class="on" data-view="render">Video</button>
        <button data-view="blueprint">Stills</button>
      </div>
      <div class="pane" data-pane="render">
        {video_pane}
      </div>
      <div class="pane" data-pane="blueprint" hidden>
        {stills_pane}
      </div>
    </div>
  </div>
</section>"""


# Scenes written by X_eTaL programs (models/bloodshot/*.xtl, on xtl/Bloodshot.xtl)
# and rendered by films/xscene.blood: (name, what it redoes, description).
XSCENES = [
    ("vase", "models/xetal/vase.xtl",
     "Turned vases from one computed profile (an array expression for the radius), revolved by "
     "Bloodshot's lathe; they turn on their plinths while the camera circles."),
    ("staircase", "models/xetal/staircase.xtl",
     "The spiral staircase, built in time: one index vector gives each step's angle, height and "
     "landing time; steps drop in turn, balusters grow with them, the handrail sweeps in last."),
    ("bar_chart", "models/xetal/bar_chart.xtl",
     "Castle visitors from a CSV file (X_eTaL-libraries' Csv): one unit box scaled by keys, the "
     "bars growing month by month."),
]
XSCENE_CMD = ("XETAL_PATH=xtl:... xetal run models/bloodshot/{n}.xtl models/gen/bloodshot/{n}.json\n"
              "xscene --set scene=models/gen/bloodshot/{n}.json --size 960x540 --scale 1 -o {n}.mp4\n"
              "xscene --set scene=models/gen/bloodshot/{n}.json --set studio=0 --export-glb {n}.glb --at f{last}")


def xscene_card(n: str, redoes: str, desc: str) -> str:
    """One X_eTaL scene: its program (rendered), the JSON it wrote, and the film's
    video, stills and a 3D tab on the GLB Bloodshot exported."""
    srcs = Sources(f"x-{n}")
    rel = f"models/bloodshot/{n}.xtl"
    jrel = f"models/gen/bloodshot/{n}.json"
    base = f"files/bloodshot_x_{n}"
    vid, jpg, glb, sheet = (f"{base}.{e}" for e in ("mp4", "jpg", "glb", "sheet.png"))
    has = {f: (SITE / f).exists() for f in (vid, jpg, glb, sheet)}
    try:
        secs = float(json.loads((ROOT / jrel).read_text())["seconds"])
    except (OSError, ValueError, KeyError):
        secs = 0.0
    last = max(int(secs * 30) - 1, 0)
    poster = f' poster="{jpg}"' if has[jpg] else ""
    video_pane = (f'<video src="{vid}"{poster} controls loop muted playsinline preload="metadata"></video>' if has[vid]
                  else '<div class="missing">no video yet: run scripts/bloodshot-films.sh xscene</div>')
    stills_pane = (f'<a href="{sheet}"><img src="{sheet}" alt="{n} frames" loading="lazy"></a>' if has[sheet]
                   else '<div class="missing">no stills yet</div>')
    tab_3d = '\n        <button data-view="3d">3D</button>' if has[glb] else ""
    pane_3d = f'\n      <div class="pane" data-pane="3d" hidden data-glb="{glb}"></div>' if has[glb] else ""
    links = srcs.link(rel) + " " + srcs.link("xtl/Bloodshot.xtl") + " " + srcs.link(redoes, "the Sculta version") + \
        f' <a href="{jrel}">{n}.json</a>' + (f' <a href="{glb}" download>{n}.glb</a>' if has[glb] else "")
    return f"""
<section class="card" id="x-{n}" data-group="xetal">
  <header>
    <h2>{n} <span class="timing">X_eTaL to Bloodshot</span></h2>
    <p>{html.escape(desc)}</p>
    <nav>{links}</nav>{srcs.panels()}
  </header>
  <div class="body">
    <div class="code">
      <h3>X_eTaL</h3>
      <pre class="xtl"><code>{rendered(rel)}</code></pre>
      <h3>Commands</h3>
      <pre class="cmd"><code>{html.escape(XSCENE_CMD.format(n=n, last=last))}</code></pre>
    </div>
    <div class="views">
      <div class="tabs" role="tablist">
        <button class="on" data-view="render">Video</button>
        <button data-view="blueprint">Stills</button>{tab_3d}
      </div>
      <div class="pane" data-pane="render">
        {video_pane}
      </div>
      <div class="pane" data-pane="blueprint" hidden>
        {stills_pane}
      </div>{pane_3d}
    </div>
  </div>
</section>"""


def bench_card() -> str:
    doc = ROOT / "docs" / "bloodshot-bench.md"
    text = doc.read_text() if doc.exists() else ""
    intro = next((l for l in text.splitlines() if l.startswith("Generated by")), "not run yet: scripts/bloodshot-bench.sh")
    notes = "".join(f"<li>{html.escape(l[2:])}</li>" for l in text.splitlines() if l.startswith("- "))
    prose = " ".join(l for l in text.splitlines() if l.startswith("A byte difference") or l.startswith("in a pixel"))
    script = (ROOT / "scripts" / "bloodshot-bench.sh").read_text()
    return f"""
<section class="card" id="benchmark" data-group="benchmark">
  <header>
    <h2>benchmark</h2>
    <p>{html.escape(intro.replace("`", ""))}</p>
    <nav><a href="#bench-input" class="src" data-src="bench-input" data-tab="input">bloodshot-bench.sh</a></nav>
  </header>
  <div class="body">
    <div class="code">
      <h3>Script</h3>
      <pre id="bench-input"><code>{html.escape(script)}</code></pre>
      <h3>Command</h3>
      <pre class="cmd"><code>scripts/bloodshot-bench.sh</code></pre>
    </div>
    <div class="views">
      <div class="tabs" role="tablist">
        <button class="on" data-view="render">This Mac</button>
        <button data-view="blueprint">Farm plan (dry run)</button>
      </div>
      <div class="pane" data-pane="render">
        {md_table(text) or '<div class="missing">not run yet</div>'}
        <ul class="notes">{notes}</ul>
        <p class="notes">{html.escape(prose)}</p>
      </div>
      <div class="pane" data-pane="blueprint" hidden>
        <p class="notes">What <code>render_macs</code> would send to each Mac for the 300-frame film
        (placeholder hosts; no SSH was opened).</p>
        {farm_plan()}
      </div>
    </div>
  </div>
</section>"""


BLOODSHOT_CSS = """<style>
  .views video { display: block; width: 100%; max-height: 80vh; background: #000; border-radius: 6px; object-fit: contain; }
  table.bench { border-collapse: collapse; margin: 8px 0; font-size: 14px; }
  table.bench th, table.bench td { border: 1px solid var(--line); padding: 4px 10px; text-align: left; }
  .notes { color: var(--muted); font-size: 14px; }
</style>
"""


def write_bloodshot(site) -> None:
    """bloodshot.html: Bloodshot films (films/*.blood) and the farm benchmark, a tab each."""
    groups = ([(f, f.replace("_", " ").capitalize(), [f]) for f, *_ in BLOODSHOT_FILMS]
              + [("xetal", "From X_eTaL", [n for n, *_ in XSCENES]), ("benchmark", "Benchmark", ["benchmark"])])
    toc = "".join(f'<p class="group"><a href="#g-{gid}">{html.escape(label)}</a></p>' for gid, label, _ in groups)
    tabs = f'<button data-group="all">All<span class="count">{len(groups)}</span></button>' + "".join(
        f'<button data-group="{gid}">{html.escape(label)}</button>' for gid, label, _ in groups)
    cards = "".join(bloodshot_card(*f) for f in BLOODSHOT_FILMS) + "".join(xscene_card(*x) for x in XSCENES) + bench_card()
    lead = ('Films written in <a href="https://github.com/anomalyco/blood">Blood</a> and rendered by '
            '<a href="https://github.com/anomalyco/bloodshot">Bloodshot</a>, a code-first film studio: '
            'each film compiles to one native binary, and every frame is a pure function of its time, so '
            'frames can be rendered in any order on any number of Macs. The benchmark tab times one fixed '
            'shot on this Mac and through Bloodshot\'s render farm dispatcher, and checks that the frames agree. '
            'The From X_eTaL tab drives Bloodshot from X_eTaL: a program (on xtl/Bloodshot.xtl) writes a scene '
            'as JSON, films/xscene.blood renders it, and the same binary exports a GLB for the 3D tab.')
    out = site / "bloodshot.html"
    out.write_text(PAGE.format(title="try-3D-modelling-engines: Bloodshot films", heading="try-3D-modelling-engines: Bloodshot films",
                               lead=lead, switcher=switcher("bloodshot.html"), toc=toc, tabs=tabs, cards=cards,
                               lead_panels="", footer=footer(),
                               head_js=BLOODSHOT_CSS + BOB_HEAD, viewer_note=BOB_NOTE, make_viewer="",
                               source_css=SOURCE_CSS.format(), source_js=SOURCE_JS.format()))
    print(f"wrote {out.relative_to(ROOT)} ({len(BLOODSHOT_FILMS)} films, {len(XSCENES)} X_eTaL scenes and the benchmark)")


PAGES = [
    # (file, title, heading, lead, models, groups, card builder)
    ("index.html", "try-3D-modelling-engines: Sculta models", "try-3D-modelling-engines: Sculta models",
     'Models written by hand in Sculta-Pipe and built with '
     '<a href="https://github.com/wrong-nebula/sculta">Sculta</a>, a pure-Rust headless 3D '
     'modeling engine. Each card shows the input, the command that built it, and the '
     'results: a 4-view studio render, a dimensioned SVG blueprint and the glTF model '
     '(open the 3D tab to turn it).',
     MODELS, GROUPS, card),
    ("xetal.html", "try-3D-modelling-engines: X_eTaL models", "try-3D-modelling-engines: X_eTaL models",
     'Models computed by <a href="https://github.com/softwarewrighter/X_eTaL">X_eTaL</a> '
     'programs: each program imports {{xtl/Sculta.xtl}} and writes '
     'a Sculta-Pipe script, which Sculta builds. Each card shows the program, the script it '
     'generated and the commands, beside the results.',
     XETAL_MODELS, XETAL_GROUPS, xetal_card),
]


# The animations on anim.html (each a card there).
ANIMATIONS = ["arm", "goblin"]


def switcher(here: str) -> str:
    links = []
    for f, label, count in (("index.html", "Sculta models", len(MODELS)),
                            ("xetal.html", "X_eTaL models", len(XETAL_MODELS)),
                            ("anim.html", "Animation", len(ANIMATIONS)),
                            ("bob.html", "Bob vs Sculta", len(MODELS) + len(XETAL_MODELS)),
                            ("holiday.html", "Holiday", len(HOLIDAY_MODELS)),
                            ("bloodshot.html", "Bloodshot", len(BLOODSHOT_FILMS) + len(XSCENES))):
        cls = ' class="here"' if f == here else ""
        links.append(f'<a href="{f}"{cls}>{label} ({count})</a>')
    return "".join(links)


ANIM_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>try-3D-modelling-engines: animation</title>
<link rel="icon" href="data:,">
<style>
  :root {{
    --bg: #f6f7f9; --fg: #1d2330; --muted: #5d6677; --card: #fff;
    --line: #dde1e8; --code: #f1f3f6; --accent: #2f6fd1;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #14171d; --fg: #e4e7ee; --muted: #9aa3b4; --card: #1c2028;
      --line: #2c323d; --code: #232832; --accent: #7aa7f0;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--fg);
    font: 15px/1.5 system-ui, -apple-system, Segoe UI, sans-serif; }}
  main {{ padding: 20px 24px 64px; }}
  h1 {{ margin: 0 0 4px; font-size: 28px; }}
  .lead {{ color: var(--muted); margin: 0 0 16px; max-width: 90ch; }}
  a {{ color: var(--accent); }}
  .pages {{ display: flex; gap: 6px; margin: 0 0 18px; }}
  .pages a {{ padding: 5px 14px; border: 1px solid var(--line); border-radius: 999px;
    text-decoration: none; color: var(--fg); background: var(--card); font-size: 14px; }}
  .pages a.here {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px;
    margin-bottom: 28px; overflow: hidden; }}
  .card header {{ padding: 16px 20px; border-bottom: 1px solid var(--line); }}
  .card h2 {{ margin: 0; font-size: 20px; }}
  .card header p {{ margin: 2px 0 8px; color: var(--muted); max-width: 110ch; }}
  .card nav {{ display: flex; flex-wrap: wrap; gap: 14px; font: 13px ui-monospace, Menlo, monospace; }}
  canvas {{ display: block; width: 100%; touch-action: none; cursor: grab; }}
  #arm-view {{ height: calc(70vh); min-height: 420px; }}
  #goblin-view {{ height: calc(100vh - 140px); min-height: 560px; cursor: crosshair; }}
  .controls {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px 18px; padding: 12px 20px;
    border-top: 1px solid var(--line); font-size: 14px; }}
  .controls button {{ font: inherit; padding: 4px 14px; cursor: pointer; border: 1px solid var(--line);
    border-radius: 6px; background: transparent; color: var(--fg); }}
  .controls input[type=range] {{ width: min(420px, 50vw); }}
  .status {{ color: var(--muted); font-variant-numeric: tabular-nums; }}
  .error {{ color: #c0392b; white-space: pre-wrap; }}
  footer {{ color: var(--muted); font-size: 13px; margin-top: 40px; padding-top: 12px; border-top: 1px solid var(--line); }}
  footer .sep {{ margin: 0 6px; }}
  footer a {{ color: var(--accent); }}
{source_css}</style>
<script type="importmap">{{"imports": {{"three": "./vendor/three/three.module.min.js"}}}}</script>
</head>
<body>
<main>
  <nav class="pages">{switcher}</nav>
  <h1>try-3D-modelling-engines: animation</h1>
  <p class="lead">The rigs from the X_eTaL page, moved by kinematics written in X_eTaL
  ({lead_kinematics}). The motions are baked ahead of
  time by X_eTaL programs into per-frame tracks; the goblin's head and arm also answer
  the pointer live, from an X_eTaL program running in this page, compiled to
  WebAssembly. Drawn with Three.js (vendored: nothing is loaded from another site).</p>{lead_panels}

  <section class="card" id="arm">
    <header>
      <h2>Robot arm: a sequence of poses</h2>
      <p>Five keyframes of joint angles, eased from one to the next, played on the arm's
      rig. The second keyframe is the pose <a href="index.html#robot_arm">robot_arm.sculta</a>
      is built in; at it the page compares where Three.js puts each joint with where
      X_eTaL's forward kinematics puts it.</p>
      <nav>{arm_poses}
        <a href="models/gen/arm_poses.anim.json">arm_poses.anim.json</a>
        <a href="models/gen/robot_arm_rig.joints.json">robot_arm_rig.joints.json</a>
        <a href="files/robot_arm_rig.glb">robot_arm_rig.glb</a></nav>{arm_panels}
    </header>
    <canvas id="arm-view"></canvas>
    <div class="controls">
      <button id="arm-play">Pause</button>
      <input type="range" id="arm-time" min="0" max="1" step="1" value="0" aria-label="frame">
      <span id="arm-pose" class="status"></span>
      <span id="arm-check" class="status"></span>
    </div>
  </section>

  <section class="card" id="goblin">
    <header>
      <h2>Goblin on the wall walk: walk cycle, look-at, reach</h2>
      <p>The goblin patrols the seaward wall walk of
      {castle_coast} (the path from the castle's
      own layout data, its feet on the wall top), turning about at the towers; its legs and
      arms swing in a walk cycle. Move the pointer over the view and its head turns toward
      it, within the neck's limits; click and its right hand reaches for the point (two-bone
      IK, clamped). Drag to turn the camera, scroll to zoom.</p>
      <nav>{goblin_patrol}
        <a href="models/gen/goblin_patrol.anim.json">goblin_patrol.anim.json</a>
        {goblin_live}
        {walls}
        <a href="models/gen/goblin_rig.joints.json">goblin_rig.joints.json</a>
        <a href="files/goblin_rig.glb">goblin_rig.glb</a>
        <a href="files/castle_coast.glb">castle_coast.glb</a></nav>{goblin_panels}
    </header>
    <canvas id="goblin-view"></canvas>
    <div class="controls">
      <button id="goblin-play">Pause</button>
      <label><input type="checkbox" id="goblin-follow" checked> camera follows</label>
      <label><input type="checkbox" id="goblin-look" checked> look at the pointer</label>
      <button id="goblin-drop">Drop the reach</button>
      <span id="goblin-live" class="status"></span>
      <span id="goblin-answer" class="status"></span>
    </div>
  </section>
  <p id="anim-error" class="error" hidden></p>
  <p class="status">WebGL and WebAssembly modules do not load from a file:// page; serve the
  folder instead, e.g. <code>basic-http-server -a 0.0.0.0:8765 www</code>.</p>
  {footer}
</main>
<script type="module" src="anim.js"></script>{source_js}
</body>
</html>
"""


def write_anim(site) -> None:
    out = site / "anim.html"
    lead, arm, goblin = Sources("lead"), Sources("arm"), Sources("goblin")
    links = dict(
        lead_kinematics=lead.link("xtl/Kinematics.xtl", "xtl/Kinematics.xtl"),
        arm_poses=arm.link("models/anim/arm_poses.xtl"),
        castle_coast=goblin.link("models/xetal/castle_coast.xtl", "castle_coast"),
        goblin_patrol=goblin.link("models/anim/goblin_patrol.xtl"),
        goblin_live=goblin.link("live/goblin.xtl", "live/goblin.xtl"),
        walls=goblin.link("models/gen/castle_coast.walls.xtln"))
    out.write_text(ANIM_PAGE.format(switcher=switcher("anim.html"), **links,
                                    lead_panels=lead.panels(), arm_panels=arm.panels(),
                                    goblin_panels=goblin.panels(),
                                    footer=footer('the script <a href="anim.js">anim.js</a>; Three.js r170 '
                                                  '(<a href="vendor/three/LICENSE">MIT</a>)'),
                                    source_css=SOURCE_CSS.format(), source_js=SOURCE_JS.format()))
    print(f"wrote {out.relative_to(ROOT)} ({len(ANIMATIONS)} animations)")


def write_page(site, file, title, heading, lead, models, group_spec, builder) -> None:
    groups = grouped(models, group_spec)
    toc = "".join(
        f'<p class="group"><a href="#g-{gid}">{html.escape(label)}</a></p><ol>'
        + "".join(f'<li><a href="#{p.stem}">{p.stem}</a></li>' for p in paths)
        + "</ol>"
        for gid, label, paths in groups)
    tabs = f'<button data-group="all">All<span class="count">{len(models)}</span></button>' + "".join(
        f'<button data-group="{gid}">{html.escape(label)}<span class="count">{len(paths)}</span></button>'
        for gid, label, paths in groups)
    cards = "".join(builder(p, gid) for gid, _, paths in groups for p in paths)
    lead_srcs = Sources("lead")
    lead = re.sub(r"\{\{([^}]+)\}\}", lambda m: lead_srcs.link(m[1], m[1]), lead)
    out = site / file
    out.write_text(PAGE.format(title=title, heading=heading, lead=lead, switcher=switcher(file),
                               toc=toc, tabs=tabs, cards=cards, lead_panels=lead_srcs.panels(), footer=footer(),
                               head_js=MV_HEAD, viewer_note=MV_NOTE, make_viewer=MV_MAKE,
                               source_css=SOURCE_CSS.format(), source_js=SOURCE_JS.format()))
    print(f"wrote {out.relative_to(ROOT)} ({len(models)} model{'' if len(models) == 1 else 's'})")


def main() -> None:
    global SITE
    site = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "out")
    SITE = site
    site.mkdir(parents=True, exist_ok=True)
    for page in PAGES:
        write_page(site, *page)
    write_anim(site)
    write_bob(site)
    write_holiday(site)
    write_bloodshot(site)


if __name__ == "__main__":
    main()
