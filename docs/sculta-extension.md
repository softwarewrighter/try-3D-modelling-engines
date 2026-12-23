# Proposal: a native `sculta` extension for X_eTaL-extensions

Status: proposed (saga step 18, 2026-12-09; the user chose to propose it).
This is the design. The asks themselves are in
[xetal-extensions-asks.md](xetal-extensions-asks.md) (E1 the extension,
E2 the X_eTaL pin); Sculta needs no change. The user relays them
(2026-12-17); where this file and the asks differ, the asks are right. Each
repository's own agent does its part; nothing here changes X_eTaL-extensions.

| Repository | Work | When |
| --- | --- | --- |
| X_eTaL-extensions | E1: `extensions/sculta`; E2: move its X_eTaL pin (done, 7263c7d7) | first |
| try-3D-modelling-engines | use it: "try-3D-modelling-engines's side" below | after E1 and E2 land |

## What it is for

In try-3D-modelling-engines an X_eTaL program writes Sculta-Pipe text, and a shell
script runs `sculta eval --strict` on it afterwards. The program never
sees what Sculta made of its text. It works: 21 models, all watertight.
What the program cannot do is look at the result and act on it:

- **Check itself.** `xtl/Sculta.xtl`'s 83 doc examples test the text it
  writes, not the solids. A doc example that said "this box is
  watertight, volume 6, size 1 2 3" would test both.
- **Fit things to what was built.** `xtl/Blocks.xtl` works out a
  label's width from the font's pitch (6/7 of the height a character);
  `xtl/Castle.xtl` seats a piece on the ground from the ground function,
  not from the piece. With Sculta's bounding boxes, a program places by
  what Sculta actually built: a label scaled to its block, a roof on the
  tower it is given.
- **Search.** The castles' terrain needed noise periods of several grid
  cells, or the thickened sheet passes through itself and `--strict`
  fails. That was found by trial, by hand. A program could try a
  period, ask Sculta whether the sheet is sound (`sl:e_val!` says OK or
  ERR: a sheet through itself still measures as watertight), and back off.
- **Find what the pictures hid.** Put together, the cell bench showed
  that the fixtures float (the microscope's posts stand 292 mm above
  the floor). `sculta lint --report-disjoint` reports every pair of
  parts as touching, intersecting or apart, with the distance
  (`arm_plate<->scope_beam=DISJOINT(689.9866)`); a test in X_eTaL could
  require that every fixture touches the bench.

## How: run the `sculta` program, as the blender extension runs Blender

X_eTaL-extensions' `extensions/blender` finds a Blender program and runs
it (`bl:r_un!`), returning text. A `sculta` extension would do the same
with the `sculta` program and its `--json` output, rather than linking
Sculta's Rust crates (`sculta-lang`'s `eval_script` returns the same
`Observation` in process):

- **No code dependency either way.** X_eTaL-extensions would not build
  Sculta, and its Cargo.lock would not carry Sculta's dependencies; Sculta
  changes on its own schedule (try-3D-modelling-engines builds against a sibling
  checkout; it was Forma at 089f2df when this was written).
- **The same Sculta as the build.** It finds the program the way
  try-3D-modelling-engines's `scripts/build.sh` does: `SCULTA`, then `sculta` on the
  `PATH`, then nothing (the facade says "" and the program can skip).
- **Fast enough.** A small model evaluates in about 40 ms with the
  process start (ring: 44 ms); the 25 cell models in 0.16 s. Linking in
  process would save the start, a few milliseconds a call, and could
  come later behind the same functions.

## The functions

The ABI (docs/abi-v1.md there) has Bool, Int, Float, Text and arrays,
no records, and two arguments at most. So a report comes back as text
and the numbers as a Float matrix, a row a part, with the names in the
same order (Sculta sorts parts by name).

| Function | Signature | What it gives |
| --- | --- | --- |
| `sl:a_bout @` | unit -> text | the extension's name and version |
| `sl:s_culta @` | unit -> text | the `sculta` program found, or "" |
| `script sl:e_val! flags` | text text -> text | `sculta eval` of the script with the flags (`--strict`, `--unit mm`, ...): Sculta's text report, "OK [ms] parts=N" and a line a part, or its error |
| `script sl:n_ames! flags` | text text -> text | the part names, one a line, in the rows' order |
| `script sl:m_easure! flags` | text text -> floats | a row a part: watertight (1 or 0), non-manifold edges, boundary edges, components, genus, volume, surface area, bbox min x y z, bbox max x y z (13 columns) |
| `script sl:l_int! flags` | text text -> text | `sculta lint` with the flags (`--report-disjoint`, `--contact-tolerance 0.5`): its findings and contacts |
| `script sl:b_uild! out` | text text -> text | `sculta eval --scene --out out` (and `--render` when out ends in .png): what it wrote, or the error |

Paths are confined to the working directory, as the blender extension
confines them. The script goes to Sculta on standard input (`sculta eval
-`), so nothing is written for an evaluation.

A facade `lib/ScultaRun.xtl` (alias `sl:`; `sc:` is the scene extension's) would bind them with
`ffi:b_ind<`. It must not be called `Sculta.xtl`: try-3D-modelling-engines's
`xtl/Sculta.xtl` (alias `f:`) writes the text, and both are on
XETAL_PATH. The step that asked for this named it `f:e_val!`; that
would be `sl:e_val!`, beside the library that writes the text.

## How try-3D-modelling-engines would use it

```
"f:" u_se< "Sculta"
"sl:" u_se< "ScultaRun"
box := "box" f:p_art f:b_ox 1 2 3
row := 1 s_elect (f:s_cript e_nclose box) sl:m_easure! "--strict"
## row: 1 0 0 1 0 6 22 -0.5 -1 -1.5 0.5 1 1.5
```

- **Doc examples on solids** in `Sculta.xtl`, `Castle.xtl` and
  `Blocks.xtl`: each shape's example also gives its watertightness and
  size.
- **A gate step in X_eTaL**: `xtl/tests/solids.xtl` evaluates every
  generated script and checks what the models promise (the castles'
  pieces stand on the terrain, the bench's fixtures touch something,
  the rigs' pivots lie in their parts), beside `xtl/tests/kinematics.xtl`.
- **The terrain search** in `c:t_errain`: halve the noise amplitude
  until `sl:e_val!` says OK, and say so.

## What stands in the way

- **The pinned X_eTaL: no longer.** Extensions run in X_eTaL-extensions'
  host `xetal-x`, built on the X_eTaL it pins. That was bcdd3530, without
  the `d_ata<` the rigs and the animation read `.xtln` data with; since its
  7263c7d7 it is c8b09e7a, which has it (ask E2, done).
- **Two kinds of run.** Plain `xetal run` has no extensions, so
  `Sculta.xtl` must not import `ScultaRun.xtl`; the checks go in their own
  files, run with `xetal-x`, and are skipped when it is not built.
- **Text in, text out.** The report is parsed back in X_eTaL only where
  the matrix does not carry it (lint's contacts). A records type in the
  ABI (demo-extensions has one) would make this a table, not text.

## Now, without the extension (saga step 20)

The checks run today in two passes, in the gate (scripts/check.sh):

1. `node tools/solids.mjs SCULTA OUT [SPOILED]` runs `sculta eval --strict
   --json` on every models/gen/*.sculta (and `sculta lint --report-disjoint
   --json` on the castles, where its contact check is complete) and
   writes OUT/<name>.xtln: `names`, `measure` (the 13 columns of
   `sl:m_easure!` above), `touch` (pairs that touch, from lint), and a
   rig's `pivots`, `jointParent`, `partJoint`. About 5 s for 21 models.
2. `xetal run xtl/tests/solids.xtl OUT` reads them with `[]X_GET` and
   `[]L_IST` at run time and checks, as arrays:
   - every part of every model watertight and manifold (621 parts);
   - each castle: every part reaches the terrain or the sea through
     parts that touch (a turret through its keep, a stair through its
     landing), a closure of the touch matrix by `i_nner` and `p_ower`;
   - the cell bench, by bounding boxes (lint stops at its pair budget
     there): only the arm's 14 parts reach the floor, and the 122 fixture
     parts standing on nothing are reported as known (docs/plan.md, "The
     assembly cell"); the two parts that touch no other part are the
     clip's pads (found by this check; so is the microscope body standing
     apart from its carriage, seen while writing it);
   - the tensor models: as many same-sized cubes as their shapes have
     elements, C's shape from Contract's `cn:m_atmul`;
   - the rigs: each pivot inside a part of its joint or of its parent.

The gate also writes a spoiled copy (five faults: a leaking part, a
turret off its keep, the arm's plate lifted, a missing block, a pivot
moved) and requires the run to fail on exactly the six checks they touch.

What E1 would replace: step 1 and the data directory. The checks stay;
`h:m_easure` would call `sl:m_easure!` on the script instead of reading
a file, and a program could then act on the answer while it runs (the
terrain search), which a second pass cannot do.

## try-3D-modelling-engines's side (after E1 and E2)

Work for this repository's agent once the extension is there:

1. `scripts/xetal-path.sh`: find `xetal-x` (beside X_eTaL-extensions, as
   `gx-bridge.sh` finds `xetal-xg`) and put `extensions/sculta/lib` on
   XETAL_PATH for it; never build it from here.
2. `xtl/tests/solids.xtl` (written in step 20) reading through the
   extension, run with `xetal-x` by `scripts/check.sh`; the two-pass run
   stays for when `xetal-x` is not built.
3. Doc examples on solids in `Sculta.xtl`, `Castle.xtl` and `Blocks.xtl`
   only if `xetal doc --test` can run them with the extension; otherwise
   they stay in `xtl/tests/`.
4. The terrain search in `c:t_errain`, as a separate step: it changes
   generated models, so it is published and looked at like any model
   change.
