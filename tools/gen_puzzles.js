// Generate data/puzzles.json: the 3 photographed deck cards + generated, solver-verified puzzles.
//
// Usage:  node tools/gen_puzzles.js            (from the project root; uses every CPU core; roughly 5-30 minutes)
// Difficulty = optimal solution length, where one move = sliding one piece any distance.
//   beginner 4-10, intermediate 11-19, advanced 20+.  The PRNG is seeded, so output is reproducible.
// Replaces the slower tools/gen_puzzles.py (kept for reference). Uses the same integer-key BFS as src/gen.js.
'use strict';
const fs = require('fs');
const path = require('path');
const os = require('os');
const { Worker, isMainThread, parentPort, workerData } = require('worker_threads');

const N = 6, EXIT = 2, CAP = 60000;
const TARGET = { beginner: 100, intermediate: 100, advanced: 40 };
const BAND = { beginner: [4, 10], intermediate: [11, 19], advanced: [20, 99] };
const CARDS = {
  beginner: { name: 'Card 4', pieces: [['X',2,1,2,'H'],['O',0,0,3,'V'],['P',0,3,3,'V'],['A',3,2,2,'V'],['Q',3,3,3,'H'],['B',4,5,2,'V'],['R',5,2,3,'H']] },
  intermediate: { name: 'Card 11', pieces: [['X',2,1,2,'H'],['O',0,0,3,'V'],['A',0,1,2,'H'],['P',0,3,3,'V'],['B',3,2,2,'V'],['Q',3,3,3,'H'],['E',4,5,2,'V'],['R',5,2,3,'H']] },
  advanced: { name: 'Card 29', pieces: [['X',2,0,2,'H'],['O',0,0,3,'H'],['A',1,2,2,'V'],['P',0,4,3,'V'],['B',2,5,2,'V'],['C',3,0,2,'V'],['D',3,1,2,'H'],['E',3,3,2,'H'],['F',4,1,2,'H'],['G',4,3,2,'V'],['H',4,5,2,'V'],['R',5,0,3,'H']] },
};

// mulberry32. Every board k gets its own stream, so results do not depend on the number of threads.
let seedState = 0;
const seedBoard = k => { seedState = (20261202 ^ Math.imul(k + 1, 2654435761)) >>> 0; };
const rng = () => { seedState = seedState + 0x6D2B79F5 | 0; let t = Math.imul(seedState ^ seedState >>> 15, 1 | seedState);
  t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const ri = (lo, hi) => lo + Math.floor(rng() * (hi - lo + 1));

function randomBoard(nc, nt) {
  const g = Array.from({ length: N }, () => Array(N).fill(0));
  const ps = [];
  const put = (id, r, c, len, o) => {
    for (let k = 0; k < len; k++) { const rr = o === 'H' ? r : r + k, cc = o === 'H' ? c + k : c; if (g[rr][cc]) return false; }
    for (let k = 0; k < len; k++) { const rr = o === 'H' ? r : r + k, cc = o === 'H' ? c + k : c; g[rr][cc] = 1; }
    ps.push([id, r, c, len, o]); return true;
  };
  put('X', EXIT, ri(0, 2), 2, 'H');
  const ids = 'ABCDEFGHIJK'.slice(0, nc).split('').concat('OPQR'.slice(0, nt).split(''));
  for (const id of ids) {
    const len = 'OPQR'.includes(id) ? 3 : 2;
    let ok = false;
    for (let t = 0; t < 60 && !ok; t++) {
      const o = rng() < .5 ? 'H' : 'V';
      if (o === 'H') { const r = ri(0, N - 1); if (r === EXIT) continue; ok = put(id, r, ri(0, N - len), len, o); }
      else ok = put(id, ri(0, N - len), ri(0, N - 1), len, o);
    }
    if (!ok) return null;
  }
  return ps;
}

// Full reachable cluster + distance-to-solution for every state (X must be piece 0).
function analyze(ps) {
  const n = ps.length, len = ps.map(p => p[3]), hor = ps.map(p => p[4] === 'H'), line = ps.map(p => p[4] === 'H' ? p[1] : p[2]);
  const pw = []; for (let i = 0, m = 1; i < n; i++, m *= 5) pw.push(m);
  const enc = s => { let k = 0; for (let i = 0; i < n; i++) k += s[i] * pw[i]; return k; };
  const dec = k => { const s = []; for (let i = 0; i < n; i++) { s.push(k % 5); k = Math.floor(k / 5); } return s; };
  const g = new Int8Array(36);
  const nbrs = (k, out) => {
    const s = dec(k); g.fill(-1);
    for (let i = 0; i < n; i++) for (let j = 0; j < len[i]; j++) g[hor[i] ? line[i] * 6 + s[i] + j : (s[i] + j) * 6 + line[i]] = i;
    out.length = 0;
    for (let i = 0; i < n; i++) for (const d of [-1, 1]) {
      let v = s[i];
      for (;;) {
        v += d; const e = d < 0 ? v : v + len[i] - 1;
        if (e < 0 || e >= N) break;
        if (g[hor[i] ? line[i] * 6 + e : e * 6 + line[i]] !== -1) break;
        out.push(k + (v - s[i]) * pw[i]);
      }
    }
  };
  const start = enc(ps.map(p => p[4] === 'H' ? p[2] : p[1]));
  const seen = new Set([start]), all = [start], buf = [];
  for (let q = 0; q < all.length; q++) {
    nbrs(all[q], buf);
    for (const x of buf) if (!seen.has(x)) { seen.add(x); all.push(x); }
    if (all.length > CAP) return null;
  }
  const goals = all.filter(k => k % 5 === 4);
  if (!goals.length) return null;
  const dist = new Map(goals.map(k => [k, 0])), q = goals.slice();
  for (let i = 0; i < q.length; i++) { nbrs(q[i], buf); const d = dist.get(q[i]);
    for (const x of buf) if (!dist.has(x)) { dist.set(x, d + 1); q.push(x); } }
  return { dist, dec };
}

// Plain BFS solver used to re-verify every puzzle independently of analyze().
function solveLen(ps) {
  const st = ps.map(p => ({ len: p[3], o: p[4], line: p[4] === 'H' ? p[1] : p[2] }));
  const xi = ps.findIndex(p => p[0] === 'X');
  const start = ps.map(p => p[4] === 'H' ? p[2] : p[1]);
  const seen = new Set([start.join()]);
  let frontier = [start], depth = 0;
  while (frontier.length) {
    const next = [];
    for (const s of frontier) {
      if (s[xi] === N - 2) return depth;
      const g = Array.from({ length: N }, () => Array(N).fill(-1));
      s.forEach((v, i) => { const t = st[i]; for (let k = 0; k < t.len; k++) t.o === 'H' ? g[t.line][v + k] = i : g[v + k][t.line] = i; });
      for (let i = 0; i < s.length; i++) {
        const t = st[i];
        for (const d of [-1, 1]) {
          let nv = s[i];
          for (;;) {
            nv += d; const e = d < 0 ? nv : nv + t.len - 1;
            if (e < 0 || e >= N) break;
            if ((t.o === 'H' ? g[t.line][e] : g[e][t.line]) !== -1) break;
            const ns = s.slice(); ns[i] = nv; const k = ns.join();
            if (!seen.has(k)) { seen.add(k); next.push(ns); }
          }
        }
      }
    }
    frontier = next; depth++;
  }
  return -1;
}

// Layout signature ignoring piece labels (relabelled copies of a board are the same puzzle).
const layoutSig = ps => ps.map(p => (p[0] === 'X' ? 'X' : '') + p.slice(1).join('')).sort().join('|');
// The only mirror that keeps the exit in place: when row 5 is empty, flipping rows 0-4 (r -> 4-r)
// leaves X in row 2. A left/right or full top/bottom flip moves the exit, so it is a different puzzle.
function mirrorSig(ps) {
  if (ps.some(p => (p[4] === 'V' ? p[1] + p[3] - 1 : p[1]) === 5)) return null;
  return layoutSig(ps.map(p => p[4] === 'H' ? [p[0], 4 - p[1], p[2], p[3], p[4]] : [p[0], 4 - (p[1] + p[3] - 1), p[2], p[3], p[4]]));
}

function bandOf(d) { for (const l in BAND) if (d >= BAND[l][0] && d <= BAND[l][1]) return l; return null; }

// Build board k and return its hardest state (deterministic), or null.
function makeBoard(k, dense) {
  seedBoard(k);
  const nc = dense ? ri(8, 11) : ri(3, 11), nt = dense ? ri(2, 4) : ri(0, 4);
  const b = randomBoard(nc, nt); if (!b) return null;
  const r = analyze(b); if (!r) return null;
  let maxD = -1, cands = [];
  for (const [key, d] of r.dist) { if (d > maxD) { maxD = d; cands = [key]; } else if (d === maxD) cands.push(key); }
  if (!bandOf(maxD)) return null;
  let best = null, bestSig = null;   // among the hardest states: the smallest label-free layout
  for (const key of cands) {
    const s = r.dec(key);
    const ps = b.map((p, i) => p[4] === 'H' ? [p[0], p[1], s[i], p[3], p[4]] : [p[0], s[i], p[2], p[3], p[4]]);
    const sig = layoutSig(ps);
    if (bestSig === null || sig < bestSig) { best = ps; bestSig = sig; }
  }
  return { k, d: maxD, pieces: best };
}

if (!isMainThread) {
  const { from, to, dense } = workerData, out = [];
  for (let k = from; k < to; k++) { const r = makeBoard(k, dense); if (r) out.push(r); }
  parentPort.postMessage(out);
} else main();

async function main() {
const POOL = { beginner: 16, intermediate: 16, advanced: 10 };
const pools = { beginner: {}, intermediate: {}, advanced: {} };
const seen = new Set();
for (const l in CARDS) seen.add(layoutSig(CARDS[l].pieces));
const t0 = Date.now(), THREADS = Math.max(1, Math.min(8, os.cpus().length)), BATCH = 2000, TIME_LIMIT = 30 * 60 * 1000;
const full = l => Object.keys(pools[l]).length >= BAND[l][1] - BAND[l][0] + 1 && Object.values(pools[l]).every(b => b.length >= POOL[l]);
const advCount = () => Object.values(pools.advanced).reduce((a, b) => a + b.length, 0);
const hardCount = () => Object.keys(pools.advanced).filter(d => d >= 26).reduce((a, d) => a + pools.advanced[d].length, 0);
const enough = () => full('beginner') && full('intermediate') && advCount() >= 70 && hardCount() >= 14;
let k0 = 0;
while (!enough() && Date.now() - t0 < TIME_LIMIT) {
  const dense = full('beginner') && full('intermediate');
  const per = Math.ceil(BATCH / THREADS);
  const parts = await Promise.all(Array.from({ length: THREADS }, (_, t) => new Promise((res, rej) => {
    const w = new Worker(__filename, { workerData: { from: k0 + t * per, to: Math.min(k0 + BATCH, k0 + (t + 1) * per), dense } });
    w.once('message', res); w.once('error', rej);
  })));
  k0 += BATCH;
  for (const r of parts.flat().sort((a, b) => a.k - b.k)) {   // merge in board order: reproducible
    const lvl = bandOf(r.d), bucket = pools[lvl][r.d] || (pools[lvl][r.d] = []);
    if (bucket.length >= POOL[lvl]) continue;
    const sig = layoutSig(r.pieces), ms = mirrorSig(r.pieces);
    if (seen.has(sig) || (ms && seen.has(ms))) continue;
    seen.add(sig); if (ms) seen.add(ms);
    bucket.push(r.pieces);
  }
  const s = l => Object.keys(pools[l]).sort((a, b) => a - b).map(d => `${d}:${pools[l][d].length}`).join(' ');
  console.log(`${k0} boards ${((Date.now() - t0) / 1000).toFixed(0)}s${dense ? ' (dense)' : ''}\n  B ${s('beginner')}\n  I ${s('intermediate')}\n  A ${s('advanced')}`);
}
console.log(`generated pools in ${((Date.now() - t0) / 1000).toFixed(1)}s, ${k0} boards`);

// Pick evenly across the difficulty values in each band.
function pick(lvl, n) {
  const ds = Object.keys(pools[lvl]).map(Number).sort((a, b) => a - b);
  const out = [], take = {}; ds.forEach(d => take[d] = 0);
  // round-robin from the hardest down so leftovers go to harder values
  let added = true;
  while (out.length < n && added) {
    added = false;
    for (const d of ds.slice().reverse()) {
      if (out.length >= n) break;
      if (take[d] < pools[lvl][d].length) { out.push({ min: d, pieces: pools[lvl][d][take[d]++] }); added = true; }
    }
  }
  return out.sort((a, b) => a.min - b.min);
}

const result = {};
for (const lvl of ['beginner', 'intermediate', 'advanced']) {
  const card = CARDS[lvl];
  const list = [{ name: card.name, min: solveLen(card.pieces), pieces: card.pieces }, ...pick(lvl, TARGET[lvl] - 1)];
  for (const p of list) {
    const m = solveLen(p.pieces);
    if (m !== p.min) throw new Error(`verify failed: ${lvl} expected ${p.min} got ${m}`);
  }
  result[lvl] = list;
  const hist = {}; list.slice(1).forEach(p => hist[p.min] = (hist[p.min] || 0) + 1);
  console.log(lvl, list.length, 'card min', list[0].min, JSON.stringify(hist));
}
const json = '{\n' + Object.entries(result).map(([l, list]) =>
  `"${l}": [\n` + list.map(p => '  ' + JSON.stringify(p)).join(',\n') + '\n]').join(',\n') + '\n}\n';
fs.writeFileSync(path.join(__dirname, '..', 'data', 'puzzles.json'), json);
console.log(`wrote data/puzzles.json (${json.length.toLocaleString()} bytes)`);
}
