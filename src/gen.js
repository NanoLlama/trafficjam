// Seeded random puzzle generator. Same seed + level => same board.
function genPuzzle(seed, level){
  const N = 6, EXIT = 2, CAP = 40000;
  const RANGE = {beginner:[4,10], intermediate:[11,19], advanced:[20,99]}[level];
  const CFG = {beginner:[4,8,1,3], intermediate:[6,10,2,4], advanced:[9,11,3,4]}[level];
  let h = 1779033703 ^ (seed+'|'+level).length;
  for (const ch of seed+'|'+level){ h = Math.imul(h ^ ch.charCodeAt(0), 3432918353); h = h<<13 | h>>>19; }
  let a = h >>> 0;
  const rng = () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a>>>15, 1 | a);
    t = t + Math.imul(t ^ t>>>7, 61 | t) ^ t; return ((t ^ t>>>14) >>> 0) / 4294967296; };
  const ri = (lo, hi) => lo + Math.floor(rng()*(hi-lo+1));

  function randomBoard(){
    const nc = ri(CFG[0], CFG[1]), nt = ri(CFG[2], CFG[3]);
    const g = Array.from({length:N}, () => Array(N).fill(0));
    const ps = [];
    const put = (id,r,c,len,o) => {
      for (let k=0;k<len;k++){ const rr=o==='H'?r:r+k, cc=o==='H'?c+k:c; if (g[rr][cc]) return false; }
      for (let k=0;k<len;k++){ const rr=o==='H'?r:r+k, cc=o==='H'?c+k:c; g[rr][cc]=1; }
      ps.push([id,r,c,len,o]); return true;
    };
    put('X', EXIT, ri(0,2), 2, 'H');
    const ids = 'ABCDEFGHIJK'.slice(0,nc).split('').concat('OPQR'.slice(0,nt).split(''));
    for (const id of ids){
      const len = 'OPQR'.includes(id) ? 3 : 2;
      let ok = false;
      for (let t=0;t<60 && !ok;t++){
        const o = rng()<.5 ? 'H' : 'V';
        if (o==='H'){ const r = ri(0,N-1); if (r===EXIT) continue; ok = put(id, r, ri(0,N-len), len, o); }
        else ok = put(id, ri(0,N-len), ri(0,N-1), len, o);
      }
      if (!ok) return null;
    }
    return ps;
  }

  function analyze(ps){
    const n = ps.length, len = ps.map(p=>p[3]), hor = ps.map(p=>p[4]==='H'), line = ps.map(p=>p[4]==='H'?p[1]:p[2]);
    const pw = []; for (let i=0,m=1;i<n;i++,m*=5) pw.push(m);
    const enc = s => { let k=0; for (let i=0;i<n;i++) k += s[i]*pw[i]; return k; };
    const dec = k => { const s=[]; for (let i=0;i<n;i++){ s.push(k%5); k=Math.floor(k/5);} return s; };
    const g = new Int8Array(36);
    const nbrs = (k, out) => {
      const s = dec(k); g.fill(-1);
      for (let i=0;i<n;i++) for (let j=0;j<len[i];j++) g[hor[i] ? line[i]*6+s[i]+j : (s[i]+j)*6+line[i]] = i;
      out.length = 0;
      for (let i=0;i<n;i++) for (const d of [-1,1]){
        let v = s[i];
        while (true){
          v += d; const e = d<0 ? v : v+len[i]-1;
          if (e<0 || e>=N) break;
          if (g[hor[i] ? line[i]*6+e : e*6+line[i]] !== -1) break;
          out.push(k + (v-s[i])*pw[i]);
        }
      }
    };
    const start = enc(ps.map(p => p[4]==='H' ? p[2] : p[1]));
    const seen = new Set([start]), all = [start], buf = [];
    for (let q=0;q<all.length;q++){
      nbrs(all[q], buf);
      for (const x of buf) if (!seen.has(x)){ seen.add(x); all.push(x); }
      if (all.length > CAP) return null;
    }
    const goals = all.filter(k => k%5===4); // X is piece 0, solved at col 4
    if (!goals.length) return null;
    const dist = new Map(goals.map(k=>[k,0])), q = goals.slice();
    for (let i=0;i<q.length;i++){ nbrs(q[i], buf); const d = dist.get(q[i]);
      for (const x of buf) if (!dist.has(x)){ dist.set(x, d+1); q.push(x); } }
    return {dist, dec};
  }

  for (let tries=1; tries<=4000; tries++){
    const b = randomBoard(); if (!b) continue;
    const r = analyze(b); if (!r) continue;
    let bestD = -1, cands = [];
    for (const [k,d] of r.dist){
      if (d < RANGE[0] || d > RANGE[1]) continue;
      if (d > bestD){ bestD = d; cands = [k]; } else if (d === bestD) cands.push(k);
    }
    if (bestD < 0) continue;
    const s = r.dec(cands[Math.floor(rng()*cands.length)]);
    const pieces = b.map((p,i) => p[4]==='H' ? [p[0],p[1],s[i],p[3],p[4]] : [p[0],s[i],p[2],p[3],p[4]]);
    return {pieces, min: bestD, tries};
  }
  return null;
}
if (typeof module !== 'undefined') module.exports = genPuzzle;
