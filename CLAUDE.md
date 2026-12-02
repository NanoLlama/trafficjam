# Traffic Jam: build brief

A browser version of the classic sliding-block traffic puzzle, modeled on a physical set (photos in `reference/`). Slide the cars and trucks along their own lanes until the red car (**X**) can drive out the exit on the right side of row 3.

The **full build (§6 Priority 1 and 2) is done and tested** (`dist/traffic-jam.html`). This brief covers what exists, how it works, and what was required; Priority 3 is still open.

---

## 1. Ground rules

- **Single self-contained HTML file** is the deliverable: `dist/traffic-jam.html`. No network requests at runtime. No frameworks are needed; keep it vanilla JS/CSS.
- **Mobile first.** The owner plays on a phone. Drag must work with touch (Pointer Events, `touch-action:none` on the board). No horizontal scroll at 360px wide. Tap targets at least 44px.
- **Keep the look of the physical game**: a grey board with an embossed frame, a card slot at the top and the exit notch on the right. Use the piece colors from `reference/color-code.jpg` (tokens in §5). Do not use the "Rush Hour" or "ThinkFun" names or logos; the game is called **Traffic Jam**.
- **localStorage** may be missing or may throw (private mode, sandboxed frames). Wrap every read and write in `try/catch`, and the game must still work without it.
- If the file will be re-published as a Claude artifact: inline everything. Scripts may come only from cdnjs/jsdelivr/unpkg, fonts only from Google Fonts. `alert`, `confirm`, `prompt` and downloads are blocked, so build dialogs into the page. Only a plain `#name` hash survives (the current `#level-SEED` format is fine).

## 2. Project layout

```
CLAUDE.md                 this brief
src/template.html         the game: HTML + CSS + JS, with two injection markers
src/gen.js                seeded random-board generator (runs in a Web Worker in-page; also a Node module)
data/puzzles.json         the curated puzzle set (deck cards + generated, all solver-verified)
tools/build.py            injects puzzles.json -> __PUZZLES__ and gen.js -> __GEN__  => dist/traffic-jam.html
                          (+ dist/traffic-jam.artifact.html, the same game without the document skeleton)
tools/gen_puzzles.js      regenerates data/puzzles.json (Node, all CPU cores, reproducible; 5-30 min)
tools/gen_puzzles.py      the original Python generator (slow; kept for reference)
tools/test_play.py        Playwright end-to-end tests for §6 P1+P2 (phone, tablet, desktop); screenshots to tools/shots/
dist/traffic-jam.html     current built game (full build)
reference/*.jpg           photos of the real cards, pieces and board
```

**Workflow:** edit `src/*`, then run `python3 tools/build.py && python3 tools/test_play.py`. Never hand-edit `dist/`.
Test setup: `pip install playwright && python3 -m playwright install chromium` (the test falls back to `/opt/pw-browsers/chromium` if the bundled browser is missing). `node` is needed to regenerate puzzles.

## 3. What already works (basic build)

- 6×6 board. Pieces are dragged along their axis, clamped to free space, and snap to cells with an ease-out.
- Levels: **Beginner** (40), **Intermediate** (40) and **Advanced** (10) from `puzzles.json`. Puzzle #1 in each level is a real card from the deck: Card 4, Card 11 and Card 29.
- Move counter plus "Best possible" (the optimal move count). The win dialog says "Perfect!" when you match the optimum.
- **Hint:** a BFS from the current position finds the first move of an optimal solution. That piece pulses, an arrow and a dashed outline show where it goes, and the text says how far to slide it and how many moves are left.
- Undo, Reset, ‹ › navigation and level tabs. A "Show letters" toggle labels pieces so the card solutions can be followed.
- **Full build additions:** saved progress (`trafficjam.v1`), stars, level-select grid, timer, 100/100/40 puzzles, versioned seeds (`1-DFG7AL`; bare = v1), Daily puzzle + streak, WebAudio sound + mute, confetti (off with reduced motion), keyboard play + aria labels, settings sheet (letters, sound, theme, reset progress), two-column layout at 900px+, dark theme.
- **Seeds:** 🎲 Random makes a 6-character seed for the current level. Typing a seed and pressing Play rebuilds the same board. The seed is mirrored in the URL hash (`#advanced-DFG7AL`) and loaded on startup. Generation runs in a Web Worker, falling back to the main thread, and shows a "Building a new jam…" overlay.

## 4. Technical reference

### Board and pieces
- Rows and columns run 0–5 from the top-left. The exit is at **row 2**, right side. **One move = one piece slid any distance** (the cards count moves this way).
- A piece is `[id, row, col, length, orient]`, where orient is `'H'` or `'V'` and (row, col) is its top-left cell.
- IDs: `X` is the red target car (always horizontal, always in row 2). Cars `A`–`K` have length 2. Trucks `O P Q R` have length 3. At most 11 cars and 4 trucks.
- The puzzle is solved when X's col equals 4. The game then animates X out through the exit.

### `data/puzzles.json`
```json
{ "beginner":     [ {"name":"Card 4", "min":9,  "pieces":[["X",2,1,2,"H"], ...]}, {"min":4, "pieces":[...]}, ... ],
  "intermediate": [ ... ],
  "advanced":     [ ... ] }
```
`min` is the optimal move count, verified by BFS. `name` appears only on the deck cards. Each level is sorted by `min`, with the deck card first.
Difficulty bands: beginner 4–10, intermediate 11–19, advanced 20 or more (the deck's Card 11 is 25 moves but stays in Intermediate, as printed).

### Deck cards (transcribed from photos; the solver matches the printed solutions)
| Card | Level | Optimal | Pieces |
|---|---|---|---|
| 4 | Beginner | 9 | X(2,1,H) O(0,0,V3) P(0,3,V3) A(3,2,V) Q(3,3,H3) B(4,5,V) R(5,2,H3) |
| 11 | Intermediate | 25 | X(2,1,H) O(0,0,V3) A(0,1,H) P(0,3,V3) B(3,2,V) Q(3,3,H3) E(4,5,V) R(5,2,H3) |
| 29 | Advanced | 31 | X(2,0,H) O(0,0,H3) A(1,2,V) P(0,4,V3) B(2,5,V) C(3,0,V) D(3,1,H) E(3,3,H) F(4,1,H) G(4,3,V) H(4,5,V) R(5,0,H3) |

### Solver (`solveFrom()` in template.html)
BFS over states. A state is each piece's position along its own axis. Neighbors are every legal slide of every piece by any distance. It returns the move list `{i, to}`. It is fast enough in the browser: an Advanced hint takes under 100 ms.

### Seeded generator (`src/gen.js`, `genPuzzle(seed, level) -> {pieces, min, tries} | null`)
1. A seeded PRNG (string hash, then mulberry32) is keyed on `seed + '|' + level`.
2. Place X and then random cars and trucks. Piece counts depend on the level: `CFG = [minCars, maxCars, minTrucks, maxTrucks]`.
3. BFS the whole reachable state space (capped at 40k states). Then run a multi-source BFS back from every solved state to get each state's distance to a solution.
4. Choose a state whose distance is the largest one inside the level's band, picking among ties with the PRNG. If none fits, try a new board.

**Determinism is a contract:** any change to `gen.js` (constants, PRNG, iteration order) changes what existing seeds produce. See the seed-versioning task in §6.
Measured timings (desktop): beginner about 0.03 s, intermediate about 0.1 s, advanced about 0.4 s on average and about 1.2 s at worst. Phones are about 2–3× slower.

## 5. Design tokens (match the photos)

| Piece | Color | | Piece | Color |
|---|---|---|---|---|
| X red | `#d8262c` | | G charcoal | `#30363c` |
| A light green | `#7cc49a` | | H beige | `#cdbd9e` |
| B orange | `#f5902a` | | I pale yellow | `#f1e46e` |
| C sky blue | `#3d9be0` | | J brown | `#8b5a3a` |
| D pink | `#f4a2b6` | | K olive | `#55702c` |
| E purple | `#5a3db5` | | O yellow truck | `#f7c31d` |
| F dark green | `#1e8456` | | P lavender truck | `#b99ad8` |
| Q blue truck | `#2b5fc9` | | R teal truck | `#33b8a8` |

- Board frame `#c6c7ca` with a `#6f7175` border; floor `#d3d4d7`; cells `#dcdde0` with an inset bevel. Page background is warm cream `#f4f1e8`.
- Level colors come from the card bands: beginner green `#1f8a3c`, intermediate orange `#ee7d1c`, advanced blue `#1d5cc2`. The color-code card's band is red.
- Title: heavy italic "TRAFFIC" in red and "JAM" in orange, with a hard drop shadow like the card logo. The puzzle number is a red italic numeral, as on the cards.
- Cars are drawn as a rounded body with a raised roof square and a windshield highlight. Trucks have ribbed cargo and a cab at one end. Everything is pure CSS; keep it that way or move to inline SVG.

## 6. Full build: scope and acceptance criteria

Work through these in order. Each item lists what "done" means, and every item gets a test in `tools/test_play.py` (or a new test file).

### Priority 1
1. **Progress saving.** Save, per puzzle: solved, best move count, best time and stars. Also save the last level and puzzle, which reopen on load. Key: `trafficjam.v1`.
   *Done when:* solving, reloading and returning shows the saved progress; the page still works when localStorage throws.
2. **Star rating.** 3 stars = solved in the optimal count with no hints; 2 stars = solved within `ceil(min*1.5)` moves, or optimal but with hints; 1 star = any other solve. Show the stars in the win dialog. A replay keeps only the best result.
3. **Level select screen.** A grid of numbered tiles per level, colored by the level band. Each tile shows solved/unsolved and its stars. Show a per-level summary (e.g. "23/40 solved · 61★"). It opens from the puzzle number in the header and can be closed.
   *Done when:* any puzzle can be opened in two taps, and the grid fits at 360px without horizontal scroll.
4. **Timer.** Starts on the first move and pauses when the tab is hidden. Show it next to Moves and in the win dialog, and save the best time.
5. **Expand the puzzle set** to at least **100 Beginner, 100 Intermediate and 40 Advanced**. Raise the targets in `tools/gen_puzzles.py` and keep the deck cards first. Spread difficulty evenly across each band (the current set leans toward the easy end of each band, e.g. thirteen 11-move intermediates). Deduplicate boards, including mirror images, and check every `min` again with the solver. The file is about 18 KB now, so about 50 KB is fine to inline.

### Priority 2
6. **Seed versioning.** Make the generator version part of the seed contract, e.g. accept `1-DFG7AL` and treat bare seeds as v1. Keep the v1 code path frozen so old seeds and links still work if the generator changes.
7. **Daily puzzle.** A "Daily" button per level, using the seed `D` plus the date (YYYYMMDD) in local time. Mark it done when solved and show a streak count.
8. **Sound.** Synthesize with WebAudio (no files): a soft click on each slide, a dull bump when a piece hits a blocker, a short jingle on a win. Add a mute toggle that is remembered. Only start audio after a user gesture.
9. **Win polish.** Keep the red car's exit animation, then add a short celebration (e.g. confetti in the piece colors). Respect `prefers-reduced-motion`.
10. **Keyboard and accessibility.** Pieces can be focused (Tab or click). Arrow keys slide the selected piece one cell, and Shift+arrow slides it all the way. Shortcuts: `H` hint, `U`/Ctrl+Z undo, `R` reset, `N` next. Each piece gets an aria-label (e.g. "Red car, row 3, columns 2–3"), and wins are announced through `aria-live`.
11. **Settings sheet** (a gear in the header): show letters, sound, and reset progress (needs an in-page confirm step, not `confirm()`).
12. **Wider layouts.** At 900px and up, put the board on the left and the controls, stats and seed bar on the right. Check at 360, 390, 768 and 1280 widths.

### Priority 3 (only if the owner asks)
- Redo, a hint budget per puzzle, a "show full solution" replay, an editor for entering new physical cards, and PWA/offline install.

## 7. Known issues and cleanup

- The hint arrow sits on top of the car roof graphic. Offset it or give it a backing chip.
- Switching level tabs while a random board is being generated: the late result still loads into the new level. Ignore stale worker replies by checking `jobId`.
- In the basic build, ‹ › on a random board returns to the deck puzzle you were on. Keep that, but make it obvious (e.g. a "Back to #12" label).
- The top-level `undoStack` was renamed from `history`, which hid `window.history`. Don't reintroduce the name.
- `tools/gen_puzzles.py` is slow because it uses pure-Python BFS. If a bigger set is too slow, port it to Node using `src/gen.js`'s faster integer-key BFS.

## 8. Definition of done for the full build

- `python3 tools/build.py && python3 tools/test_play.py` passes, with tests extended to cover §6 P1 and P2.
- Screenshots at 360, 390, 768 and 1280 widths show no overflow or overlap. Dragging works with touch emulation (`has_touch=True`).
- Every puzzle in `puzzles.json` is solvable in exactly `min` moves (a test checks this).
- The deck cards still match their printed solutions (9, 25, 31).
- The output is one HTML file with no network requests, and the game works with localStorage disabled.
