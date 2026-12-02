"""Generate data/puzzles.json: the 3 photographed deck cards + generated, solver-verified puzzles.

Usage:  python3 tools/gen_puzzles.py            (from the project root; ~5-8 min)
Difficulty = optimal solution length, where one move = sliding one piece any distance.
  beginner 4-10, intermediate 11-19, advanced 20+.  RNG is seeded, so output is reproducible.
Adjust the target counts in the while-loop / pick() calls to make more puzzles.
"""
import random, json
from collections import deque

N = 6
EXIT_ROW = 2
CARS = "ABCDEFGHIJK"
TRUCKS = "OPQR"

# piece: (id, row, col, length, 'H'|'V')

def occ(pieces):
    g = [[None]*N for _ in range(N)]
    for i,(pid,r,c,l,o) in enumerate(pieces):
        for k in range(l):
            rr, cc = (r, c+k) if o=='H' else (r+k, c)
            if g[rr][cc] is not None: return None
            g[rr][cc] = i
    return g

def key(pos): return tuple(pos)

def solve(pieces):
    """BFS; a move = one piece slid any distance. Returns list of (idx, delta) or None."""
    static = [(p[3], p[4], p[1] if p[4]=='H' else p[2]) for p in pieces]  # len, orient, fixed line
    xi = [i for i,p in enumerate(pieces) if p[0]=='X'][0]
    start = tuple(p[2] if p[4]=='H' else p[1] for p in pieces)
    def grid(pos):
        g = [[-1]*N for _ in range(N)]
        for i,v in enumerate(pos):
            l,o,f = static[i]
            for k in range(l):
                if o=='H': g[f][v+k]=i
                else: g[v+k][f]=i
        return g
    prev = {start: None}
    q = deque([start])
    while q:
        s = q.popleft()
        if s[xi] == N-2:
            path=[]
            while prev[s] is not None:
                p, mv = prev[s]; path.append(mv); s = p
            return path[::-1]
        g = grid(s)
        for i,v in enumerate(s):
            l,o,f = static[i]
            for d in (-1,1):
                nv = v
                while True:
                    nv += d
                    edge = nv if d<0 else nv+l-1
                    if edge<0 or edge>=N: break
                    cell = g[f][edge] if o=='H' else g[edge][f]
                    if cell!=-1: break
                    ns = s[:i]+(nv,)+s[i+1:]
                    if ns not in prev:
                        prev[ns]=(s,(i,nv-v)); q.append(ns)
    return None

def explore_hardest(pieces):
    """BFS the whole reachable cluster; return (state farthest from any solved state, dist)."""
    static = [(p[3], p[4], p[1] if p[4]=='H' else p[2]) for p in pieces]
    xi = [i for i,p in enumerate(pieces) if p[0]=='X'][0]
    start = tuple(p[2] if p[4]=='H' else p[1] for p in pieces)
    def grid(pos):
        g = [[-1]*N for _ in range(N)]
        for i,v in enumerate(pos):
            l,o,f = static[i]
            for k in range(l):
                if o=='H': g[f][v+k]=i
                else: g[v+k][f]=i
        return g
    def nbrs(s):
        g = grid(s)
        for i,v in enumerate(s):
            l,o,f = static[i]
            for d in (-1,1):
                nv=v
                while True:
                    nv+=d
                    edge = nv if d<0 else nv+l-1
                    if edge<0 or edge>=N: break
                    cell = g[f][edge] if o=='H' else g[edge][f]
                    if cell!=-1: break
                    yield s[:i]+(nv,)+s[i+1:]
    seen={start}; q=deque([start]); allst=[start]
    while q:
        s=q.popleft()
        for n in nbrs(s):
            if n not in seen:
                seen.add(n); q.append(n); allst.append(n)
        if len(seen)>40000: return None
    goals=[s for s in allst if s[xi]==N-2]
    if not goals: return None
    dist={g:0 for g in goals}; q=deque(goals)
    while q:
        s=q.popleft()
        for n in nbrs(s):
            if n not in dist:
                dist[n]=dist[s]+1; q.append(n)
    return dist, static

def to_pieces(base, state):
    out=[]
    for (pid,r,c,l,o),v in zip(base,state):
        if o=='H': out.append((pid,r,v,l,o))
        else: out.append((pid,v,c,l,o))
    return out

def random_board(ncars, ntrucks):
    for _ in range(200):
        pieces=[('X',EXIT_ROW,random.randint(0,2),2,'H')]
        ids = list(CARS[:ncars]) + list(TRUCKS[:ntrucks])
        ok=True
        for pid in ids:
            l = 3 if pid in TRUCKS else 2
            placed=False
            for _ in range(60):
                o=random.choice('HV')
                if o=='H':
                    r=random.randrange(N)
                    if r==EXIT_ROW: continue
                    c=random.randrange(N-l+1)
                else:
                    r=random.randrange(N-l+1); c=random.randrange(N)
                cand=pieces+[(pid,r,c,l,o)]
                if occ(cand) is not None:
                    pieces=cand; placed=True; break
            if not placed: ok=False; break
        if ok: return pieces
    return None

# --- the three photographed cards ---
CARDS = {
 4: [('X',2,1,2,'H'),('O',0,0,3,'V'),('P',0,3,3,'V'),('A',3,2,2,'V'),('Q',3,3,3,'H'),('B',4,5,2,'V'),('R',5,2,3,'H')],
 11:[('X',2,1,2,'H'),('O',0,0,3,'V'),('A',0,1,2,'H'),('P',0,3,3,'V'),('B',3,2,2,'V'),('Q',3,3,3,'H'),('E',4,5,2,'V'),('R',5,2,3,'H')],
 29:[('X',2,0,2,'H'),('O',0,0,3,'H'),('A',1,2,2,'V'),('P',0,4,3,'V'),('B',2,5,2,'V'),('C',3,0,2,'V'),('D',3,1,2,'H'),('E',3,3,2,'H'),('F',4,1,2,'H'),('G',4,3,2,'V'),('H',4,5,2,'V'),('R',5,0,3,'H')],
}
for k,v in CARDS.items():
    assert occ(v) is not None, k
    print('card',k,'optimal moves',len(solve(v)))

random.seed(20261201)
buckets={'beginner':{}, 'intermediate':{}, 'advanced':{}}
def bucket(d):
    if 4<=d<=10: return 'beginner'
    if 11<=d<=19: return 'intermediate'
    if d>=20: return 'advanced'
seen_sig=set()
tries=0
while (len(buckets['beginner'])<60 or len(buckets['intermediate'])<60 or len(buckets['advanced'])<12) and tries<4000:
    if tries%200==0: print(tries,{k:sum(len(v) for v in b.values()) for k,b in buckets.items()},flush=True)
    tries+=1
    nc=random.randint(5,10); nt=random.randint(2,4)
    b=random_board(nc,nt)
    if not b: continue
    r=explore_hardest(b)
    if not r: continue
    dist,_=r
    # pick states at various distances
    bydist={}
    for s,d in dist.items(): bydist.setdefault(d,[]).append(s)
    for d in sorted(bydist, reverse=True)[:3]:
        bk=bucket(d)
        if not bk: continue
        s=random.choice(bydist[d])
        p=to_pieces(b,s)
        sig=tuple(sorted((x[1],x[2],x[3],x[4]) for x in p))
        if sig in seen_sig: continue
        seen_sig.add(sig)
        buckets[bk].setdefault(d,[]).append(p)
        break
print('tries',tries)
def pick(bk, n):
    items=[(d,p) for d,ps in buckets[bk].items() for p in ps]
    items.sort(key=lambda x:x[0])
    # spread evenly over difficulty
    if len(items)>n:
        step=len(items)/n
        items=[items[int(i*step)] for i in range(n)]
    return items

out={'beginner':[], 'intermediate':[], 'advanced':[]}
def enc(p): return [[a,b,c,d,e] for a,b,c,d,e in p]
out['beginner'].append({'name':'Card 4','min':len(solve(CARDS[4])),'pieces':enc(CARDS[4])})
out['intermediate'].append({'name':'Card 11','min':len(solve(CARDS[11])),'pieces':enc(CARDS[11])})
out['advanced'].append({'name':'Card 29','min':len(solve(CARDS[29])),'pieces':enc(CARDS[29])})
for bk,n in (('beginner',39),('intermediate',39),('advanced',9)):
    for d,p in pick(bk,n):
        sol=solve(p); assert sol is not None and len(sol)==d
        out[bk].append({'min':d,'pieces':enc(p)})
    out[bk][1:]=sorted(out[bk][1:], key=lambda x:x['min'])
for bk in out: print(bk, len(out[bk]), [x['min'] for x in out[bk]])
json.dump(out, open('data/puzzles.json','w'), separators=(',',':'))
