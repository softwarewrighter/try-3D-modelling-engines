# Asks of X_eTaL-extensions

What try-sculta needs from X_eTaL-extensions so its X_eTaL programs can
check and fit the solids Sculta builds from them, in the form of that
repository's docs/xetal-asks.md. Found while wrapping up the xetal-to-sculta
saga (try-sculta docs/plan.md, "Wrap-up"). The design behind E1 is
[sculta-extension.md](sculta-extension.md); what try-sculta does once these
land is its last section.

X_eTaL-extensions is read here, at 4d063029 (EXTENSIONS_COMMIT), and never
changed from this repository. These asks are drafts, not filed: whether and
when they go there is the user's decision. Each is work for that
repository's own agent; none needs a change in X_eTaL or Sculta.

Where they stand (2026-12-15):

| Ask | What | X_eTaL-extensions | Used here |
| --- | ---- | ----------------- | --------- |
| E1 | a `sculta` extension: run Sculta on a script, return its report | not filed | |
| E2 | move the X_eTaL pin past `d_ata<` | done without being filed: X_eTaL c8b09e7a since 7263c7d7 | nothing yet: waits on E1 |

Paths below are in X_eTaL-extensions unless marked try-sculta.

## E1. A `sculta` extension

Found: in try-sculta an X_eTaL program writes Sculta-Pipe text and a shell
script runs `sculta eval --strict` on it afterwards, so the program never
sees what Sculta built. It cannot test its solids (try-sculta's Sculta.xtl
has 83 doc examples, all on text), place things by their real size (a
label's width is worked out from the font's pitch), search (the castles'
terrain noise was tuned by hand until the thickened sheet stopped passing
through itself), or check an assembly (the cell bench's fixtures float
292 mm above the floor; `sculta lint --report-disjoint` says which parts
touch, which are apart and by how much).

- **Ask E1** (X_eTaL-extensions): `extensions/sculta`, built like
  `extensions/blender`: a Rust crate that finds the `sculta` program
  (`SCULTA`, then `sculta` on the PATH; "" when there is none) and runs it,
  the script on standard input (`sculta eval --json -`), and a facade
  `lib/ScultaRun.xtl`, alias `sc:` (not `Sculta.xtl`: try-sculta's library
  of that name, alias `f:`, writes the text and is on the same path).
  The functions, within ABI V1 (arity 2 at most, no records):

  | Function | Signature | What it gives |
  | --- | --- | --- |
  | `sc:a_bout @` | unit -> text | the extension's name and version |
  | `sc:s_culta @` | unit -> text | the `sculta` program found, or "" |
  | `script sc:e_val! flags` | text text -> text | Sculta's report ("OK [ms] parts=N", a line a part), or its error |
  | `script sc:n_ames! flags` | text text -> text | the part names, one a line, in the rows' order (sorted) |
  | `script sc:m_easure! flags` | text text -> Float matrix | a row a part: watertight (1 or 0), non-manifold edges, boundary edges, components, genus, volume, surface area, bbox min x y z, bbox max x y z (13 columns) |
  | `script sc:l_int! flags` | text text -> text | `sculta lint` with the flags (`--report-disjoint`): findings and contacts |
  | `script sc:b_uild! out` | text text -> text | `sculta eval --scene --out out` (`--render` for a .png): what it wrote, or the error |

  Output paths confined to the working directory, as `bl:w_rite!`
  confines them. Tests can skip when `sc:s_culta @` is "", as the blender
  extension's do without Blender.

  Expected, for a 1 by 2 by 3 box (measured with Forma 089f2df, Sculta's name then; Sculta bdf8553 gives the same):

  ```
  "sc:" u_se< "ScultaRun"
  "block = box(1, 2, 3)" sc:m_easure! "--strict"
  ## 1 0 0 1 0 6 22 -0.5 -1 -1.5 0.5 1 1.5
  ```

  Why run the program and not link Sculta's crates (`sculta-lang`'s
  `eval_script` gives the same observation in process): no Sculta code or
  dependencies in this repository's build, and the same Sculta the models
  are built with. A run costs about 40 ms with the process start
  (try-sculta's ring: 44 ms; its 25 cell models: 0.16 s in all).

## E2. An X_eTaL pin with `d_ata<`

Done (seen 2026-12-15): X_eTaL-extensions moved XETAL_COMMIT from bcdd3530
to c8b09e7a in its 7263c7d7, the X_eTaL X_eTaL-graphics uses, newer than
the ce7c608c try-sculta builds with. The ask as it was written:

Found: extensions run in `xetal-x`, built on the X_eTaL in XETAL_COMMIT
(bcdd3530). try-sculta runs on a newer X_eTaL (`../X_eTaL` at ce7c608c): its rigs and
animation programs import `.xtln` data with `d_ata<`, which bcdd3530 does
not have, so they cannot run in `xetal-x`. Programs using E1 would mostly
be checks (try-sculta's `xtl/tests/`), and those read the rigs' tables.
X_eTaL-graphics no longer waits on it: it took up T7 itself (57465fc,
2026-12-11), pinning X_eTaL c8b09e7a, newer than this repository's
bcdd3530, with the rule that its X_eTaL is the same as this repository's
or newer; this repository's SDK and loader still build there.

- **Ask E2** (X_eTaL-extensions): move XETAL_COMMIT to an X_eTaL with
  `d_ata<` and `.xtln` (ce7c608c or later; X_eTaL-graphics uses
  c8b09e7a), as its README's "Moving to a
  newer X_eTaL" describes.
