// Searches for box positions that untangle one map, scoring each arrangement with the renderer's
// own layout. scripts/optimize_layout.py adds this file to a temporary copy of the chart and opens
// it with #optimize=<view>; the result is written into <script id="archproof-optimize">.
window.archproofOptimize = ({ layout, V }) => {
  const q = new URLSearchParams(location.hash.slice(1));
  const viewId = q.get('optimize'), ITER = +(q.get('iter') || 1500), SEEDS = +(q.get('seeds') || 3), FORCE = q.get('force') === '1';
  const view = V[viewId];
  const COLS = 7, ROWS = 5;

  // crossings, lines through boxes and overlapping groups, measured on the routed lines
  const grow = (r, d) => ({ x: r.x - d, y: r.y - d, w: r.w + 2 * d, h: r.h + 2 * d });
  const inside = (p, r) => p[0] > r.x && p[0] < r.x + r.w && p[1] > r.y && p[1] < r.y + r.h;
  const nearShared = (p, e, f) => [e.a, e.b].some(n => (n === f.a || n === f.b) && inside(p, grow(n, 22)));
  const cross = (p1, p2, p3, p4) => {
    const d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0]);
    if (Math.abs(d) < 1e-9) return null;
    const t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) - (p3[1] - p1[1]) * (p4[0] - p3[0])) / d;
    const u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) - (p3[1] - p1[1]) * (p2[0] - p1[0])) / d;
    return t > .01 && t < .99 && u > .01 && u < .99 ? [p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])] : null;
  };
  const measure = v => {
    const g = layout(v), E = g.edges;
    let crossings = 0, len = 0, bends = 0, through = 0, overlap = 0;
    for (let k = 0; k < E.length; k++) {
      const P = E[k].pts; bends += P.length - 2;
      for (let i = 1; i < P.length; i++) len += Math.abs(P[i][0] - P[i - 1][0]) + Math.abs(P[i][1] - P[i - 1][1]);
      for (let o = k + 1; o < E.length; o++) {
        const Q = E[o].pts;
        for (let i = 0; i < P.length - 1; i++) for (let j = 0; j < Q.length - 1; j++) {
          const x = cross(P[i], P[i + 1], Q[j], Q[j + 1]);
          if (x && !nearShared(x, E[k], E[o])) crossings++;
        }
      }
    }
    E.forEach(e => g.nodes.forEach(n => {
      if (n === e.a || n === e.b) return;
      const r = grow(n, -3);
      for (let i = 1; i < e.pts.length; i++) {
        const a = e.pts[i - 1], b = e.pts[i];
        if (Math.max(a[0], b[0]) > r.x && Math.min(a[0], b[0]) < r.x + r.w && Math.max(a[1], b[1]) > r.y && Math.min(a[1], b[1]) < r.y + r.h) { through++; break; }
      }
    }));
    const G = g.groups;
    for (let i = 0; i < G.length; i++) for (let j = i + 1; j < G.length; j++) {
      const A = G[i], B = G[j];
      if (Math.min(A.x + A.w, B.x + B.w) > Math.max(A.x, B.x) && Math.min(A.y + A.h, B.y + B.h) > Math.max(A.y, B.y)) overlap++;
    }
    return { crossings, through, overlap, len, bends };
  };

  // positions are [col, row]; a box without a group counts as a group of its own
  const ids = view.nodes.map(n => n.id);
  const grp = Object.fromEntries(view.nodes.map(n => [n.id, n.group || '\u0000' + n.id]));
  const start = Object.fromEntries(view.nodes.map(n => [n.id, [n.col ?? 0, n.row ?? 0]]));
  const C0 = Math.max(...ids.map(i => start[i][0])) + 1, R0 = Math.max(...ids.map(i => start[i][1])) + 1;
  const CMAX = Math.min(COLS, C0 + 1), RMAX = Math.min(ROWS, R0 + 1);
  const blocks = pos => {
    const box = {};
    ids.forEach(i => {
      const [c, r] = pos[i], b = box[grp[i]] ||= [c, c, r, r, 0];
      b[0] = Math.min(b[0], c); b[1] = Math.max(b[1], c); b[2] = Math.min(b[2], r); b[3] = Math.max(b[3], r); b[4]++;
    });
    return box;
  };
  // a group that starts left of (or above) another stays left of (or above) it
  const B0 = blocks(start), order = [];
  for (const a in B0) for (const b in B0) if (a !== b) {
    if (B0[a][1] < B0[b][0]) order.push([a, b, 1]);
    if (B0[a][3] < B0[b][2]) order.push([a, b, 3]);
  }
  const feasible = pos => {
    const cells = new Set();
    for (const i of ids) { const k = pos[i] + ''; if (cells.has(k)) return false; cells.add(k); }
    const B = blocks(pos);
    if (!order.every(([a, b, s]) => B[a][s] < B[b][s - 1])) return false;
    const gs = Object.keys(B);
    for (let i = 0; i < gs.length; i++) for (let j = i + 1; j < gs.length; j++) {
      const a = B[gs[i]], b = B[gs[j]];
      if (a[0] <= b[1] && b[0] <= a[1] && a[2] <= b[3] && b[2] <= a[3]) return false;
    }
    return true;
  };
  // empty columns and rows are dropped so the grid stays compact
  const compact = pos => {
    const cs = [...new Set(ids.map(i => pos[i][0]))].sort((a, b) => a - b), rs = [...new Set(ids.map(i => pos[i][1]))].sort((a, b) => a - b);
    return Object.fromEntries(ids.map(i => [i, [cs.indexOf(pos[i][0]), rs.indexOf(pos[i][1])]]));
  };
  // crossings dominate; lines through boxes and overlapping groups rule an arrangement out; empty
  // cells inside a group, a loose grid, long or bendy lines and arrows pointing left cost a little
  const cost = pos => {
    const s = measure({ ...view, nodes: view.nodes.map(n => ({ ...n, col: pos[n.id][0], row: pos[n.id][1] })) });
    let back = 0;
    view.edges.forEach(e => { if (pos[e.from] && pos[e.to]) back += Math.max(0, pos[e.from][0] - pos[e.to][0]); });
    let holes = 0;
    Object.values(blocks(pos)).forEach(b => { holes += (b[1] - b[0] + 1) * (b[3] - b[2] + 1) - b[4]; });
    const cols = Math.max(...ids.map(i => pos[i][0])) + 1, rows = Math.max(...ids.map(i => pos[i][1])) + 1;
    const c = s.crossings * 10 + s.through * 300 + s.overlap * 2000 + s.len / 150 + s.bends + back * 3 + holes * 12 + (cols * rows - ids.length) * 2;
    return { c, crossings: s.crossings, through: s.through, holes };
  };

  const init = compact(start), initCost = cost(init);
  let best = init, bestCost = initCost;
  // a map the layout check would not flag is left as it is, unless asked
  const tangled = initCost.through > 0 || initCost.crossings > Math.max(8, view.edges.length * .6);
  for (let sd = 1; sd <= (tangled || FORCE ? SEEDS : 0); sd++) {
    let seed = sd * 7919;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const pick = () => ids[(rnd() * ids.length) | 0];
    let cur = init, cc = initCost;
    for (let it = 0; it < ITER; it++) {
      const T = 40 * Math.pow(0.5 / 40, it / ITER), nxt = { ...cur }, m = rnd();
      if (m < .45) { const a = pick(), b = pick(); [nxt[a], nxt[b]] = [nxt[b], nxt[a]]; }
      else if (m < .8) nxt[pick()] = [(rnd() * CMAX) | 0, (rnd() * RMAX) | 0];
      else if (m < .9) { const x = (rnd() * CMAX) | 0, y = (rnd() * CMAX) | 0; ids.forEach(i => { const c = cur[i][0]; nxt[i] = [c === x ? y : c === y ? x : c, cur[i][1]]; }); }
      else { const x = (rnd() * RMAX) | 0, y = (rnd() * RMAX) | 0; ids.forEach(i => { const r = cur[i][1]; nxt[i] = [cur[i][0], r === x ? y : r === y ? x : r]; }); }
      if (!feasible(nxt)) continue;
      const p = compact(nxt), pc = cost(p);
      if (pc.c < cc.c || rnd() < Math.exp((cc.c - pc.c) / T)) {
        cur = p; cc = pc;
        if (cc.c < bestCost.c) { best = cur; bestCost = cc; }
      }
    }
  }
  const out = document.createElement('script');
  out.type = 'application/json'; out.id = 'archproof-optimize';
  out.textContent = JSON.stringify({
    view: viewId, pos: best, tangled,
    before: { cost: Math.round(initCost.c), crossings: initCost.crossings, through: initCost.through, holes: initCost.holes },
    after: { cost: Math.round(bestCost.c), crossings: bestCost.crossings, through: bestCost.through, holes: bestCost.holes },
  });
  document.body.appendChild(out);
};
