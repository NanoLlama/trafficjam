# Traffic Jam

A browser version of the classic sliding-block traffic puzzle. Slide the cars and trucks along their lanes until the
red car can drive out the exit on the right.

**Play:** open `dist/traffic-jam.html`. It is one self-contained file with no network requests, and it works on
phones (touch drag) and desktops (mouse drag or keyboard).

- 240 puzzles: 100 Beginner, 100 Intermediate, 40 Advanced (each level opens with a real card from the deck)
- Stars, best moves and best time per puzzle, saved in the browser; a level-select grid shows your progress
- Hints from a built-in solver, Undo, Reset, a timer, random boards from shareable seeds, and a Daily puzzle with a streak
- Sound (synthesized, with a mute toggle), confetti on a win, light and dark themes
- Keyboard: Tab or click a piece, then arrow keys (Shift = all the way). `H` hint, `U`/Ctrl+Z undo, `R` reset, `N` next

## Getting it onto an iPhone

Opening the HTML file straight from the Files app shows a preview that does not run the game, so open it from a URL:

- **GitHub Pages:** in the repository settings, Pages → deploy from the branch, then open
  `https://<user>.github.io/<repo>/dist/traffic-jam.html` in Safari.
- **Claude artifact:** `dist/traffic-jam.artifact.html` is the same game shaped for publishing as a Claude artifact.

In Safari, Share → **Add to Home Screen** gives it an icon and opens it full screen.

## Development

```bash
python3 tools/build.py && python3 tools/test_play.py
```

Edit `src/*`, never `dist/`. `node tools/gen_puzzles.js` regenerates `data/puzzles.json`. See `CLAUDE.md` for the full brief.
