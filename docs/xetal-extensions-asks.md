# Asks of X_eTaL-extensions

For the agent working in X_eTaL-extensions. try-3D-modelling-engines
(https://github.com/softwarewrighter/try-3D-modelling-engines) asks for one thing: **E1, a
`sculta` extension**. This file is all that is needed to build it; the
reasons behind the design are in [sculta-extension.md](sculta-extension.md).

| Ask | What | Status (2026-12-17) |
| --- | ---- | ------------------- |
| E1 | a `sculta` extension: run Sculta on a script and return what it built | open; relayed by the user |
| E2 | move the X_eTaL pin past `d_ata<` | done: X_eTaL c8b09e7a since X_eTaL-extensions 7263c7d7; nothing to do |

try-3D-modelling-engines does not change X_eTaL-extensions: the work, its place in the
queue and its details are that repository's. Nothing is asked of X_eTaL or
of Sculta. No date is set; try-3D-modelling-engines has a workaround (the last section).

## E1. A `sculta` extension

### Why

[Sculta](https://github.com/wrong-nebula/sculta) (Forma until 2026-12) is a
command-line solid modeler: a script in, watertight meshes and a report out.
try-3D-modelling-engines's X_eTaL programs write such scripts, and a shell script runs
`sculta` on them afterwards, so a program never sees what was built. With E1
a program can:

- test its solids, not only the text it wrote;
- place things by their real size (a label by its measured width);
- search: try a terrain, ask whether it is sound, soften it and try again;
- check an assembly: which parts touch, and how far apart the others are.

### What

`extensions/sculta`, built like `extensions/blender`: a crate that finds the
`sculta` program and runs it, with no Sculta code or dependency.

- **Facade:** `lib/ScultaRun.xtl`, alias `sl:`.
  - Not `Sculta.xtl`, the name `scripts/new-ext.sh` gives: try-3D-modelling-engines's own
    library has that name and is on the same XETAL_PATH. Rename the file and
    set `facade` in `extension.toml`.
  - Not `sc:`, which is the scene extension's alias (earlier drafts of this
    ask said `sc:`).
- **Finding the program:** `SCULTA` (a path), then `sculta` on the PATH, else
  none.

| Function | Signature | What it gives |
| --- | --- | --- |
| `sl:a_bout @` | unit -> text | the extension's name and version |
| `sl:s_culta @` | unit -> text | the `sculta` program found, or "" |
| `script sl:e_val! flags` | text text -> text | `sculta eval FLAGS -`: what it printed, report or error |
| `script sl:n_ames! flags` | text text -> text | the part names, one a line, in the matrix's row order |
| `script sl:m_easure! flags` | text text -> floats | `sculta eval --json FLAGS -` as a matrix, 13 columns, a row a part |
| `script sl:l_int! flags` | text text -> text | `sculta lint FLAGS -`: what it printed, findings and contacts |
| `script sl:b_uild! out` | text text -> text | `sculta eval --scene --out OUT -` (`--render OUT` when OUT ends in .png): what it printed |

`script` is Sculta-Pipe text, many lines, given to Sculta on standard input.
`flags` are split at spaces; "" is none.

The 13 columns, from each part's fields in the JSON (`parts`, keyed by name,
already sorted by byte; keep that order):

| Columns | Field |
| --- | --- |
| 1 | `watertight` (1 or 0) |
| 2, 3 | `non_manifold_edges`, `boundary_edges` |
| 4, 5 | `components`, `genus` |
| 6, 7 | `volume`, `surface_area` |
| 8 to 10 | `bbox_min` x y z |
| 11 to 13 | `bbox_max` x y z |

### What Sculta does, as measured

With Sculta 0.4.8-dev (bdf8553) on macOS; other versions not tried.

| Exit | When | Printed (always on standard output) |
| --- | --- | --- |
| 0 | it ran | `OK [ms] parts=N`, a line a part; with `--no-strict`, `ERR [ms] parts=N` when a part is bad |
| 1 | the script or an export failed | `ERR: line 1: ...`; with `--json`, `{"error": "...", "ok": false}` |
| 2 | an unknown flag | `ERR: unknown flag ...` |
| 3 | a part broke a strict rule | as for 1; the parts are rolled back, so there is nothing to measure |

Four things that are easy to get wrong:

1. **Strict is the default**, with or without `--strict`, for `eval` and
   `lint`. A bad part then gives an error and no numbers, so column 1 can only
   be 0 under `--no-strict`.
2. **Under `--no-strict` the exit status is 0 even for a bad part**, and the
   JSON has `"ok": false` along with `parts`. That is a measurement: return
   it. The JSON is an error when it has `error`.
3. **The 13 columns do not show a surface that passes through itself.** Such a
   part measures as watertight 1, with no bad edges. The verdict is
   `sl:e_val!`'s answer: under strict it starts with `OK` or `ERR`. Please say
   so in `sl:m_easure!`'s doc block.
4. **`--fs-root` limits what a script may `load`, not where `--out` writes.**
   The extension has to confine `--out` itself.

### Behavior asked for

- **Refusals by Sculta** (exit 1 or 3): `sl:e_val!`, `sl:l_int!` and
  `sl:b_uild!` return the `ERR: ...` text, so a program can react to it.
  `sl:n_ames!` and `sl:m_easure!` cannot carry it: they fail (code 2) with
  Sculta's message.
- **No program, an unknown flag (exit 2), or a timeout:** every function that
  runs Sculta fails, saying which.
- **No parts** (an empty script): 0 rows and 13 columns; names "".
- **Paths:** `OUT` is confined as `bl:w_rite!` confines its paths. Always pass
  `--fs-root` with the working directory, so a script loads only from there.
- **Flags that name files, or that the extension sets itself,** are refused in
  `flags`: `--out` `-o`, `--render`, `--draw`, `--fs-root`,
  `--allow-import-dir`, `--json`, `--scene`, and a file name or `-`.
- **Speed:** a run is short (17 ms for try-3D-modelling-engines's 25-model cell bench, 41 ms
  for its ring, with the process start). The blender extension's `run_with`
  looks every 50 ms whether the run has ended; that would be most of the
  time here.
- **Pipes:** the bench's JSON is 101 KB, more than a pipe holds. Read standard
  output while writing standard input, or the two can block each other.

### Examples to test with

The output lines were computed from Sculta's JSON; how X_eTaL prints the
matrix is for the goldens to settle.

```
"sl:" u_se< "ScultaRun"
"block = box(1, 2, 3)" sl:m_easure! ""
## 1 0 0 1 0 6 22 -0.5 -1 -1.5 0.5 1 1.5
```

| Script | Call | Expected |
| --- | --- | --- |
| `a = box(1,1,1)`, then on a new line `b = box(1,2,1) \| move(3,0,0)` | `sl:n_ames! ""` | `a` and `b`, a line each |
| the same | `sl:m_easure! ""` | `1 0 0 1 0 1 6 -0.5 -0.5 -0.5 0.5 0.5 0.5` and `1 0 0 1 0 2 10 2.5 -1 -0.5 3.5 1 0.5` |
| the same | `sl:l_int! "--report-disjoint"` | `OK lint: 0 findings`, `contacts: a<->b=DISJOINT(2.0000)` |
| `a = bx(1)` | `sl:e_val! ""` | starts `ERR: line 1: bx(): unknown function 'bx'` |
| the same | `sl:m_easure! ""` | fails, with that message |
| OPEN below | `sl:m_easure! "--no-strict"` | `0 0 3 1 0 0 0.5 0 0 0 1 1 0` |
| OPEN below | `sl:m_easure! ""` | fails: `invariant violation on 'a': non-manifold result` |
| CROSSED below | `sl:e_val! ""` | starts `ERR: line 1: invariant violation on 'p': self-intersecting surface` |
| CROSSED below | `sl:m_easure! "--no-strict"` | begins `1 0 0 1 0`: watertight, though it is not sound |

OPEN loads a mesh of one triangle, `tri.obj`, in the working directory:

```
v 0 0 0
v 1 0 0
v 0 1 0
f 1 2 3
```

```
a = load("tri.obj")
```

CROSSED is a sheet folded through itself:

```
p = sheet([[(0,0,0),(1,0,1),(0,0,1),(1,0,0)],[(0,1,0),(1,1,1),(0,1,1),(1,1,0)]], t=0.1)
```

Tests that run Sculta can skip when `sl:s_culta @` is "". Reading the JSON,
refusing flags and confining paths can be tested without it.

### Done when

- the functions above are in `extensions/sculta`, with that repository's own
  requirements for an extension (tests, page, catalog row, gate);
- the examples give what is expected, run with a real `sculta`;
- its commit is known to the user, so try-3D-modelling-engines can pin it
  (`EXTENSIONS_COMMIT`).

Useful even in part: `sl:s_culta`, `sl:e_val!` and `sl:m_easure!` cover
testing and searching; `sl:n_ames!`, `sl:l_int!` and `sl:b_uild!` can follow.

### Not asked

- Linking Sculta's crates, or installing or building Sculta.
- Functions that write Sculta-Pipe: try-3D-modelling-engines's `xtl/Sculta.xtl` does that.
- Records in the ABI, or any change to ABI V1.
- A browser version.

## Until then

try-3D-modelling-engines's gate runs `tools/solids.mjs`, which saves the same 13 columns as
`.xtln` files, and then `xtl/tests/solids.xtl`, which checks them. It works,
but a program cannot act on an answer while it runs. What try-3D-modelling-engines does
once E1 lands is the last section of [sculta-extension.md](sculta-extension.md).
