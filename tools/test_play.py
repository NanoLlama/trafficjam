"""End-to-end tests for dist/traffic-jam.html in headless Chromium.

Usage:  pip install playwright && python3 -m playwright install chromium
        python3 tools/test_play.py      (from the project root, after tools/build.py)
Covers the basic build plus the full build (CLAUDE.md section 6, P1 and P2): progress saving, stars,
level select, timer, the puzzle set, seed versioning, daily puzzles, sound, win polish, keyboard and
accessibility, settings, wide layouts, touch dragging and running with localStorage disabled.
Screenshots go to tools/shots/.
"""
import asyncio, json, math, time
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "dist/traffic-jam.html").as_uri()
SHOTS = ROOT / "tools/shots"; SHOTS.mkdir(exist_ok=True)
NOT_BUSY = "!document.getElementById('busy').classList.contains('on')"
FALLBACK_CHROME = "/opt/pw-browsers/chromium"

# Snapshots of what the v1 generator produced before seed versioning existed. These must never change.
V1_SNAPSHOTS = {
    ("DFG7AL", "advanced"): (29, [["X",2,0,2,"H"],["A",1,4,2,"H"],["B",5,0,2,"H"],["C",0,2,2,"H"],["D",5,2,2,"H"],["E",1,2,2,"V"],["F",0,4,2,"H"],["G",0,0,2,"V"],["H",1,3,2,"V"],["I",3,2,2,"H"],["O",4,1,3,"H"],["P",3,4,3,"V"],["Q",2,5,3,"V"]]),
    ("ABC123", "beginner"): (4, [["X",2,0,2,"H"],["A",2,4,2,"V"],["B",1,0,2,"H"],["C",4,0,2,"V"],["D",1,2,2,"V"],["E",0,2,2,"H"],["F",1,4,2,"H"],["G",1,3,2,"V"],["O",3,1,3,"V"],["P",5,2,3,"H"]]),
    ("TJ2026", "intermediate"): (15, [["X",2,1,2,"H"],["A",4,4,2,"H"],["B",5,2,2,"H"],["C",5,4,2,"H"],["D",0,2,2,"V"],["E",4,1,2,"H"],["F",2,4,2,"V"],["G",1,3,2,"V"],["O",1,5,3,"V"],["P",0,3,3,"H"],["Q",3,1,3,"H"]]),
}

fails = []
def check(cond, label):
    print(("PASS " if cond else "FAIL ") + label, flush=True)
    if not cond: fails.append(label)

async def launch(p):
    try:
        return await p.chromium.launch()
    except Exception:
        return await p.chromium.launch(executable_path=FALLBACK_CHROME)

async def new_page(b, width=390, height=844, touch=True, **kw):
    ctx = await b.new_context(viewport={"width": width, "height": height}, device_scale_factor=2 if width < 900 else 1,
                              has_touch=touch, is_mobile=False, **kw)
    pg = await ctx.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.on("console", lambda m: pg.errs.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: pg.errs.append("network request: " + r.url) if not r.url.startswith(("file:", "data:", "blob:")) else None)
    await pg.goto(PAGE)
    return ctx, pg

async def drag(pg, pid, d, n):
    i = await pg.evaluate(f"pieces.findIndex(p => p.id == '{pid}')")
    bb = await pg.locator(f'.piece[data-i="{i}"]').bounding_box()
    cp = await pg.evaluate("cellPx()")
    x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
    dx, dy = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}[d]
    await pg.mouse.move(x, y); await pg.mouse.down()
    for s in range(1, 6):
        await pg.mouse.move(x + dx * n * cp * s / 5, y + dy * n * cp * s / 5)
    await pg.mouse.up(); await pg.wait_for_timeout(230)

async def touch_drag(pg, cdp, pid, d, n):
    i = await pg.evaluate(f"pieces.findIndex(p => p.id == '{pid}')")
    bb = await pg.locator(f'.piece[data-i="{i}"]').bounding_box()
    cp = await pg.evaluate("cellPx()")
    x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
    dx, dy = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}[d]
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for s in range(1, 7):
        await cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * n * cp * s / 6, "y": y + dy * n * cp * s / 6}]})
    await cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    await pg.wait_for_timeout(230)

SOLVE_BY_HINTS = """(() => { let n = 0; while (!solved && n < 80) { const m = solveFrom()[0]; commitMove(m.i, m.to, 0); n++; } return n; })()"""

async def solve_with_hints(pg):
    n = await pg.evaluate(SOLVE_BY_HINTS)
    await pg.wait_for_function("document.getElementById('win').classList.contains('on')", timeout=5000)
    return n

async def main():
    async with async_playwright() as p:
        b = await launch(p)

        # ---------- 1. Card 4 by real drags, stars, saved progress ----------
        ctx, pg = await new_page(b)
        await pg.screenshot(path=str(SHOTS / "01-start-390.png"))
        check(await pg.inner_text("#numText") == "1" and await pg.evaluate("level") == "beginner", "starts on Beginner #1")
        check(await pg.evaluate("sfx.ctx") is None, "no AudioContext before a user gesture")
        for m in "OD3 XL1 AU3".split(): await drag(pg, m[0], m[1], int(m[2]))
        check(await pg.inner_text("#moves") == "3", "drag moves counted")
        await pg.wait_for_timeout(1100)
        t = await pg.inner_text("#time")
        check(t != "0:00", f"timer runs after the first move ({t})")
        check(await pg.evaluate("sfx.ctx !== null"), "AudioContext created after a gesture")
        await pg.click("#hint"); await pg.wait_for_timeout(120)
        check("Hint:" in await pg.inner_text("#msg"), "hint message shown")
        await pg.screenshot(path=str(SHOTS / "02-hint.png"))
        # hint arrow chip must not sit on the roof: it is at the leading end of the piece
        await pg.click("#undo"); await pg.click("#reset")
        for m in "OD3 XL1 AU3 XR1 OU3 RL2 QL3 PD3 XR3".split(): await drag(pg, m[0], m[1], int(m[2]))
        await pg.wait_for_selector("#win.on", timeout=3000)
        check(await pg.inner_text("#wMoves") == "9", "Card 4 solved by dragging in 9 moves")
        check(await pg.locator("#winStars .s.on").count() == 3, "3 stars for an optimal, hint-free solve")
        check("First solve" in await pg.inner_text("#newBest"), "first solve noted")
        await pg.wait_for_timeout(200)
        check(await pg.evaluate("!document.getElementById('confetti').hidden"), "confetti plays on a win")
        check("Solved in 9 moves" in await pg.inner_text("#live"), "win announced via aria-live")
        await pg.screenshot(path=str(SHOTS / "03-win.png"))
        await pg.click("#nextWin")
        check(await pg.inner_text("#numText") == "2", "Next goes to puzzle 2")
        await pg.reload()
        check(await pg.inner_text("#numText") == "2", "reload reopens the last puzzle")
        rec = await pg.evaluate("JSON.parse(localStorage.getItem('trafficjam.v1')).puzzles['beginner:0']")
        check(rec and rec["solved"] and rec["best"] == 9 and rec["stars"] == 3 and rec["time"] > 0, f"progress saved {rec}")

        # replay worse keeps the best
        await pg.evaluate("load('beginner', 0)")
        for m in "OD3 XL1 AU3 XR1 OU3 RL2 QL3 PD3 XR1 XL1 XR3".split(): await drag(pg, m[0], m[1], int(m[2]))
        await pg.wait_for_selector("#win.on", timeout=3000)
        check(await pg.locator("#winStars .s.on").count() == 2, "11 moves on a 9-move puzzle = 2 stars")
        rec = await pg.evaluate("save.puzzles['beginner:0']")
        check(rec["best"] == 9 and rec["stars"] == 3, "replay keeps only the best result")
        await pg.click("#again")

        # star rules
        r = await pg.evaluate("[starsFor(9,9,0), starsFor(9,9,1), starsFor(14,9,0), starsFor(15,9,0), starsFor(14,9,3), starsFor(31,31,0), starsFor(48,31,0), starsFor(47,31,0)]")
        check(r == [3, 2, 2, 1, 2, 3, 1, 2], f"star rules {r}")

        # hint use while optimal = 2 stars
        await pg.evaluate("load('beginner', 3)")
        await pg.click("#hint")
        await solve_with_hints(pg)
        check(await pg.locator("#winStars .s.on").count() == 2, "optimal with hints = 2 stars")
        await pg.click("#nextWin")

        # ---------- 2. Timer pauses while hidden ----------
        await pg.evaluate("load('beginner', 5)")
        await pg.evaluate("timer.started = true; timerStart()")
        await pg.evaluate("Object.defineProperty(document, 'hidden', {configurable:true, get:() => true}); document.dispatchEvent(new Event('visibilitychange'))")
        t1 = await pg.evaluate("timerElapsed()"); await pg.wait_for_timeout(700); t2 = await pg.evaluate("timerElapsed()")
        check(abs(t2 - t1) < 1, "timer pauses while the tab is hidden")
        await pg.evaluate("Object.defineProperty(document, 'hidden', {configurable:true, get:() => false}); document.dispatchEvent(new Event('visibilitychange'))")
        await pg.wait_for_timeout(400)
        check(await pg.evaluate("timerElapsed()") > t2 + 200, "timer resumes when visible again")

        # ---------- 3. Level select ----------
        await pg.click("#num")
        check(await pg.is_visible("#picker"), "puzzle number opens the level select")
        summ = await pg.inner_text("#summary")
        check("2/" in summ and "5★" in summ, f"level summary ({summ})")
        check(await pg.locator("#tiles .tile.done").count() == 2, "solved tiles marked")
        await pg.screenshot(path=str(SHOTS / "04-picker.png"))
        await pg.click("#tiles .tile >> nth=11")
        check(await pg.inner_text("#numText") == "12" and not await pg.is_visible("#picker"), "any puzzle in two taps")
        await pg.click("#num"); await pg.click("#pickTabs .tab[data-l=advanced]")
        await pg.click("#tiles .tile >> nth=0")
        check(await pg.evaluate("level") == "advanced" and await pg.evaluate("current.name") == "Card 29", "picker switches level")
        await pg.click("#num"); await pg.keyboard.press("Escape")
        check(not await pg.is_visible("#picker"), "Escape closes the level select")

        # ---------- 4. Keyboard and accessibility ----------
        await pg.evaluate("load('beginner', 0)")
        xi = await pg.evaluate("pieces.findIndex(p => p.id == 'X')")
        lab = await pg.get_attribute(f'.piece[data-i="{xi}"]', "aria-label")
        check(lab.startswith("Red car, row 3, columns 2–3"), f"aria-label ({lab})")
        oi = await pg.evaluate("pieces.findIndex(p => p.id == 'O')")
        await pg.focus(f'.piece[data-i="{oi}"]')
        await pg.keyboard.press("ArrowDown")
        check(await pg.evaluate("pieces[%d].r" % oi) == 1 and await pg.evaluate("moves") == 1, "ArrowDown slides the focused piece one cell")
        await pg.keyboard.press("ArrowLeft")
        check(await pg.evaluate("moves") == 1, "cross-axis arrow does not move")
        await pg.keyboard.press("Shift+ArrowDown")
        check(await pg.evaluate("pieces[%d].r" % oi) == 3 and await pg.evaluate("moves") == 2, "Shift+arrow slides all the way")
        check("column 1, rows 4–6" in await pg.get_attribute(f'.piece[data-i="{oi}"]', "aria-label"), "aria-label follows the piece")
        await pg.keyboard.press("u")
        check(await pg.evaluate("moves") == 1, "U undoes")
        await pg.keyboard.press("Control+z")
        check(await pg.evaluate("moves") == 0, "Ctrl+Z undoes")
        await pg.keyboard.press("h")
        check("Hint:" in await pg.inner_text("#msg"), "H shows a hint")
        await pg.focus(f'.piece[data-i="{oi}"]'); await pg.keyboard.press("Shift+ArrowDown")
        check(await pg.evaluate("moves") == 1, "focus returns to pieces after undo")
        await pg.keyboard.press("r")
        check(await pg.evaluate("moves") == 0, "R resets")
        await pg.keyboard.press("n")
        check(await pg.inner_text("#numText") == "2", "N goes to the next puzzle")
        check(await pg.get_attribute("#msg", "aria-live") == "polite", "messages use aria-live")

        # ---------- 5. Seeds, versioning, stale replies ----------
        for (seed, lvl), (mn, pcs) in V1_SNAPSHOTS.items():
            for s in (seed, "1-" + seed, seed.lower()):
                await pg.click(f"#tabs .tab[data-l={lvl}]")
                await pg.fill("#seed", s); await pg.click("#go"); await pg.wait_for_function(NOT_BUSY)
                got = await pg.evaluate("JSON.stringify(current.pieces)")
                check(json.loads(got) == pcs and await pg.evaluate("current.min") == mn, f"v1 seed {s} ({lvl}) is frozen")
        check(await pg.evaluate("location.hash") == "#intermediate-1-TJ2026", "seed mirrored in the URL hash")
        await pg.fill("#seed", "9-ABCDEF"); await pg.click("#go")
        check("version 9" in await pg.inner_text("#msg"), "unknown seed version is rejected politely")
        for lvl in ["beginner", "intermediate", "advanced"]:
            await pg.click(f"#tabs .tab[data-l={lvl}]")
            t = time.time(); await pg.click("#rand"); await pg.wait_for_function(NOT_BUSY)
            seed = await pg.evaluate("current.seed")
            board = await pg.evaluate("JSON.stringify(current.pieces)")
            print(f"     {lvl}: seed {seed}, min {await pg.inner_text('#min')}, {time.time()-t:.2f}s")
            check(seed.startswith("1-"), "new seeds carry the generator version")
            await pg.fill("#seed", seed.lower()); await pg.click("#go"); await pg.wait_for_function(NOT_BUSY)
            check(board == await pg.evaluate("JSON.stringify(current.pieces)"), f"{lvl} seed is deterministic")
        check(await pg.is_visible("#back") and "Back to Advanced #" in await pg.inner_text("#back"), "random board shows a Back to #N label")
        await pg.screenshot(path=str(SHOTS / "05-random-advanced.png"))
        opt = await pg.evaluate("current.min")
        n = await solve_with_hints(pg)
        check(n == opt, f"hints solve a random board in the optimal {opt} moves (took {n})")
        await pg.click("#again")
        # stale worker reply: start an advanced generation, switch level right away
        await pg.click("#rand"); await pg.click("#tabs .tab[data-l=beginner]")
        await pg.wait_for_timeout(2500)
        check(await pg.evaluate("level") == "beginner" and await pg.evaluate("!current.seed"), "late generator result is ignored after switching level")
        # hash on startup
        await pg.goto(PAGE + "#advanced-DFG7AL"); await pg.reload(); await pg.wait_for_function(NOT_BUSY)
        await pg.wait_for_function("current && current.seed")
        check(json.loads(await pg.evaluate("JSON.stringify(current.pieces)")) == V1_SNAPSHOTS[("DFG7AL", "advanced")][1], "old #level-SEED links still load")
        await pg.evaluate("load('beginner', 1)")

        # ---------- 6. Daily ----------
        await pg.click("#tabs .tab[data-l=beginner]")
        await pg.click("#daily"); await pg.wait_for_function(NOT_BUSY)
        today = await pg.evaluate("today()")
        check(await pg.evaluate("current.seed") == f"1-D{today}" and await pg.evaluate("!!current.daily"), "Daily uses seed D+YYYYMMDD")
        await pg.screenshot(path=str(SHOTS / "06-daily.png"))
        await pg.evaluate("save.daily.beginner = {streak:4, last: yesterday()}")
        await solve_with_hints(pg)
        check(await pg.evaluate("save.daily.beginner.streak") == 5, "daily streak continues from yesterday")
        await pg.click("#again"); await solve_with_hints(pg)
        check(await pg.evaluate("save.daily.beginner.streak") == 5, "re-solving the same day does not double count")
        await pg.click("#nextWin")
        txt = await pg.inner_text("#daily")
        check("✓" in txt and "5" in txt, f"Daily button shows done + streak ({txt.strip()})")
        await pg.evaluate("save.daily.beginner = {streak:9, last:'20000101'}; updateDailyBtn()")
        check("🔥" not in await pg.inner_text("#daily"), "a broken streak shows as zero")

        # ---------- 7. Sound + settings ----------
        await pg.click("#mute")
        check(await pg.evaluate("save.settings.sound") is False, "mute toggle")
        await pg.reload()
        check(await pg.inner_text("#mute") == "🔇", "mute is remembered")
        await pg.click("#gear")
        check(await pg.is_visible("#settings"), "settings sheet opens from the gear")
        check(not await pg.is_checked("#optSound"), "settings shows sound off")
        await pg.click("label.setrow:has(#optLetters)")
        check(await pg.evaluate("grid.classList.contains('showlbl')"), "show letters from settings")
        await pg.click("#themeRow .btn[data-t=dark]")
        await pg.screenshot(path=str(SHOTS / "07-settings-dark.png"))
        await pg.click("#themeRow .btn[data-t=auto]")
        await pg.click("#resetProgress")
        check(await pg.is_visible("#confirmBox"), "reset progress asks in-page first")
        await pg.click("#confirmNo")
        check(await pg.evaluate("Object.keys(save.puzzles).length") > 0, "cancel keeps progress")
        await pg.click("#resetProgress"); await pg.click("#confirmYes")
        check(await pg.evaluate("Object.keys(save.puzzles).length") == 0 and await pg.evaluate("save.settings.letters") is True, "reset erases progress, keeps settings")
        check(not pg.errs, f"no page errors / network requests {pg.errs}")
        await ctx.close()

        # ---------- 8. Every puzzle is solvable in exactly min; deck cards ----------
        ctx, pg = await new_page(b, 1280, 800, touch=False)
        res = await pg.evaluate("""(() => { const out = {}; for (const l of LEVELS){
            out[l] = {n: PUZZLES[l].length, bad: []};
            PUZZLES[l].forEach((P, i) => { const ps = P.pieces.map(([id,r,c,len,o]) => ({id,r,c,len,o}));
              const s = solveFrom(ps); if (!s || s.length !== P.min) out[l].bad.push([i, P.min, s && s.length]); }); }
            out.cards = LEVELS.map(l => [PUZZLES[l][0].name, PUZZLES[l][0].min]);
            out.mins = Object.fromEntries(LEVELS.map(l => [l, PUZZLES[l].map(p => p.min)]));
            return out; })()""")
        for l, lo in (("beginner", 100), ("intermediate", 100), ("advanced", 40)):
            check(res[l]["n"] >= lo, f"{l} has {res[l]['n']} puzzles (need {lo})")
            check(not res[l]["bad"], f"every {l} puzzle solves in exactly min moves {res[l]['bad'][:5]}")
        check(res["cards"] == [["Card 4", 9], ["Card 11", 25], ["Card 29", 31]], f"deck cards first and match print {res['cards']}")
        band = {"beginner": (4, 10), "intermediate": (11, 19), "advanced": (20, 99)}
        for l, ms in res["mins"].items():
            ok = all(band[l][0] <= m <= band[l][1] for m in ms[1:]) and ms[1:] == sorted(ms[1:])
            check(ok, f"{l} difficulties in band and sorted")
            counts = {}
            for m in ms[1:]: counts[m] = counts.get(m, 0) + 1
            if l != "advanced":
                spread = max(counts.values()) - min(counts.values())
                check(len(counts) == band[l][1] - band[l][0] + 1 and spread <= 2, f"{l} spread evenly {counts}")
            else:
                check(len(counts) >= 8, f"advanced spans many difficulties {counts}")
        sigs = await pg.evaluate("""(() => { const all = []; for (const l of LEVELS) for (const P of PUZZLES[l])
            all.push(P.pieces.map(p => (p[0]==='X'?'X':'') + p.slice(1).join('')).sort().join('|')); return all.length - new Set(all).size; })()""")
        check(sigs == 0, "no duplicate boards")
        await ctx.close()

        # ---------- 9. Layout at 360 / 390 / 768 / 1280 ----------
        for w, h in ((360, 740), (390, 844), (768, 1024), (1280, 800)):
            ctx, pg = await new_page(b, w, h, touch=w < 900)
            await pg.wait_for_timeout(150)
            sw = await pg.evaluate("document.documentElement.scrollWidth")
            check(sw <= w, f"{w}px: no horizontal scroll ({sw})")
            boxes = await pg.evaluate("""['.boardwrap','.head','.ctrl','.top'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })""")
            def overlap(a, c): return a[0] < c[2] - 1 and c[0] < a[2] - 1 and a[1] < c[3] - 1 and c[1] < a[3] - 1
            check(not any(overlap(boxes[i], boxes[j]) for i in range(4) for j in range(i + 1, 4)), f"{w}px: no overlapping sections")
            small = await pg.evaluate("""[...document.querySelectorAll('button')].filter(b => b.offsetParent && b.closest('.app')).filter(b => { const r = b.getBoundingClientRect(); return r.height < 44 && !b.classList.contains('back'); }).map(b => b.id || b.textContent)""")
            check(not small, f"{w}px: tap targets at least 44px {small}")
            if w >= 900:
                check(boxes[0][2] <= boxes[1][0] and boxes[0][2] <= boxes[2][0], "wide layout: board left, controls right")
            await pg.screenshot(path=str(SHOTS / f"08-layout-{w}.png"))
            await pg.click("#num"); await pg.wait_for_timeout(450)
            sw = await pg.evaluate("Math.max(document.documentElement.scrollWidth, document.getElementById('tiles').scrollWidth - document.getElementById('tiles').clientWidth + innerWidth)")
            check(sw <= w, f"{w}px: level select fits without horizontal scroll")
            await pg.screenshot(path=str(SHOTS / f"09-picker-{w}.png"))
            check(not pg.errs, f"{w}px: no errors {pg.errs}")
            await ctx.close()

        # ---------- 10. Touch drag on a phone ----------
        ctx, pg = await new_page(b, 390, 844, touch=True)
        cdp = await ctx.new_cdp_session(pg)
        for m in "OD3 XL1 AU3 XR1 OU3 RL2 QL3 PD3 XR3".split(): await touch_drag(pg, cdp, m[0], m[1], int(m[2]))
        await pg.wait_for_selector("#win.on", timeout=3000)
        check(await pg.inner_text("#wMoves") == "9", "Card 4 solved with touch drags")
        await ctx.close()

        # ---------- 11. Reduced motion: no confetti ----------
        ctx, pg = await new_page(b, 390, 844, reduced_motion="reduce")
        await solve_with_hints(pg)
        await pg.wait_for_timeout(300)
        check(await pg.evaluate("document.getElementById('confetti').hidden"), "no confetti with prefers-reduced-motion")
        await ctx.close()

        # ---------- 12. localStorage throws ----------
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=True)
        await ctx.add_init_script("""Object.defineProperty(window, 'localStorage', {get(){ throw new Error('blocked'); }});""")
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(PAGE)
        for m in "OD3 XL1 AU3 XR1 OU3 RL2 QL3 PD3 XR3".split(): await drag(pg, m[0], m[1], int(m[2]))
        await pg.wait_for_selector("#win.on", timeout=3000)
        await pg.click("#nextWin"); await pg.click("#mute"); await pg.click("#num"); await pg.keyboard.press("Escape")
        check(not errs and await pg.inner_text("#numText") == "2", f"works with localStorage throwing {errs}")
        await ctx.close()

        await b.close()
    print("\nALL PASSED" if not fails else f"\n{len(fails)} FAILED: " + "; ".join(fails))
    raise SystemExit(1 if fails else 0)

asyncio.run(main())
