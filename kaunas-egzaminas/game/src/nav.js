// Kelių grafas: geometrija, juostos, posūkiai, maršrutai, aukščiai, paviršiai.
export const M = {}; // žemėlapio duomenys
export const TAU = Math.PI * 2;
export const wrap = a => { a = (a + Math.PI) % TAU; if (a < 0) a += TAU; return a - Math.PI; };
export const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
export const lerp = (a, b, t) => a + (b - a) * t;
export let E, NODES; let banSet, grid = new Map(), GC = 40;

export function terrain(x, z) {
  const u = (x - M.gx0) / M.cell, v = (z - M.gz0) / M.cell, W = M.nx + 1;
  const i = clamp(u | 0, 0, M.nx - 1), j = clamp(v | 0, 0, M.nz - 1), fu = u - i, fv = v - j, H = M.h;
  const a = H[j * W + i], b = H[j * W + i + 1], c = H[(j + 1) * W + i], d = H[(j + 1) * W + i + 1];
  return fu + fv <= 1 ? a + (b - a) * fu + (c - a) * fv : d + (c - d) * (1 - fu) + (b - d) * (1 - fv);
}
export function initNav(map) {
  Object.assign(M, map); E = M.edges; NODES = M.nodes.map((n, i) => ({ id: i, x: n[0], z: n[1], sig: n[2], arms: [] }));
  E.forEach((e, i) => {
    e.id = i; const p = e.p, n = p.length / 2; e.cum = new Float32Array(n);
    for (let k = 1; k < n; k++) e.cum[k] = e.cum[k - 1] + Math.hypot(p[2 * k] - p[2 * k - 2], p[2 * k + 1] - p[2 * k - 1]);
    e.len = e.cum[n - 1]; NODES[e.a].arms.push(i); if (e.b !== e.a) NODES[e.b].arms.push(i);
    const seen = new Set();
    for (let s = 0; s <= e.len + 9; s += 10) { const q = pos(e, Math.min(s, e.len), 1, 0), gx = Math.floor(q.x / GC), gz = Math.floor(q.z / GC); for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) seen.add((gx + a) + ',' + (gz + b)); }
    for (const k of seen) { let g = grid.get(k); if (!g) grid.set(k, g = []); g.push(i); }
  });
  for (const n of NODES) n.deg = n.arms.filter(i => E[i].c > 0).length;
  banSet = new Set(M.bans.map(b => b.join('_')));
  E.forEach(e => { e.zeb = []; }); M.cross.forEach((c, i) => { const e = E[c[0]]; e.zeb.push({ s: c[1], sig: c[2], id: i, e }); });
  bridges();
}
function bridges() {
  for (const e of E) if (e.br) {
    const n = Math.max(2, Math.ceil(e.len / 8)), h0 = terrain(...xz(e, 0)), h1 = terrain(...xz(e, e.len)), y = [];
    for (let i = 0; i <= n; i++) {
      const s = e.len * i / n, [x, z] = xz(e, s); let m = lerp(h0, h1, i / n);
      const g = grid.get(Math.floor(x / GC) + ',' + Math.floor(z / GC)) || [];
      for (const j of g) { const o = E[j]; if (o === e || o.br || o.a === e.a || o.b === e.b || o.a === e.b || o.b === e.a || !o.c) continue; const r = project(o, x, z); if (r.d < 16) m = Math.max(m, terrain(x, z) + 6); }
      y.push(i && i < n ? Math.max(m, terrain(x, z) + .3) : m);
    }
    for (let it = 0; it < 2; it++) { for (let i = 1; i <= n; i++) if (i < n) y[i] = Math.max(y[i], y[i - 1] - .4); for (let i = n - 1; i > 0; i--) y[i] = Math.max(y[i], y[i + 1] - .4); }
    for (let it = 0; it < 12; it++) for (let i = 1; i < n; i++) y[i] = (y[i - 1] + 2 * y[i] + y[i + 1]) / 4;
    e.prof = y;
  }
}
export const xz = (e, s) => { const q = pos(e, s, 1, 0); return [q.x, q.z]; };
export function roadY(e, s, x, z) { if (!e || !e.prof) return terrain(x, z); const u = clamp(s / e.len, 0, 1) * (e.prof.length - 1), i = Math.min(u | 0, e.prof.length - 2); return lerp(e.prof[i], e.prof[i + 1], u - i); }
// taškas ant briaunos: s skaičiuojamas pagal kryptį d, off = dešinėn
export function pos(e, s, d, off, out = {}) {
  const p = e.p, c = e.cum, t = d > 0 ? s : e.len - s, n = c.length; let lo = 0, hi = n - 2;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (c[m] <= t) lo = m; else hi = m - 1; }
  const l = c[lo + 1] - c[lo] || 1, f = (t - c[lo]) / l, x0 = p[2 * lo], z0 = p[2 * lo + 1], dx = (p[2 * lo + 2] - x0) / l, dz = (p[2 * lo + 3] - z0) / l;
  let ax = dx, az = dz; // glotnesnė kryptis ties lūžiais
  const near = Math.min(3, l / 2); const dd = (t - c[lo]);
  if (dd < near && lo > 0) { const l2 = c[lo] - c[lo - 1] || 1, w = .5 - .5 * dd / near; ax = lerp(dx, (x0 - p[2 * lo - 2]) / l2, w); az = lerp(dz, (z0 - p[2 * lo - 1]) / l2, w); }
  else if (l - dd < near && lo < n - 2) { const l2 = c[lo + 2] - c[lo + 1] || 1, w = .5 - .5 * (l - dd) / near; ax = lerp(dx, (p[2 * lo + 4] - p[2 * lo + 2]) / l2, w); az = lerp(dz, (p[2 * lo + 5] - p[2 * lo + 3]) / l2, w); }
  const m = Math.hypot(ax, az) || 1; ax = ax / m * d; az = az / m * d;
  out.x = x0 + dx * l * f - az * off; out.z = z0 + dz * l * f + ax * off; out.a = Math.atan2(az, ax); return out;
}
export function project(e, x, z) { // {s (a->b), d, off (dešinėn a->b)}
  const p = e.p; let b = 1e9, r = { s: 0, d: 1e9, off: 0 };
  for (let k = 0; k < p.length - 2; k += 2) {
    const dx = p[k + 2] - p[k], dz = p[k + 3] - p[k + 1], l2 = dx * dx + dz * dz || 1e-6; const t = clamp(((x - p[k]) * dx + (z - p[k + 1]) * dz) / l2, 0, 1);
    const qx = x - p[k] - dx * t, qz = z - p[k + 1] - dz * t, q = qx * qx + qz * qz;
    if (q < b) { b = q; const l = Math.sqrt(l2); r = { s: e.cum[k / 2] + l * t, d: Math.sqrt(q), off: (dx * qz - dz * qx) / l }; }
  } return r;
}
export const near = (x, z) => grid.get(Math.floor(x / GC) + ',' + Math.floor(z / GC)) || [];
export const lanes = (e, d) => d > 0 ? e.f : e.k;
export const laneOff = (e, i) => e.lw * (e.f + e.k) / 2 - e.lw * (i + .5);
export const endNode = (e, d) => d > 0 ? e.b : e.a;
export const startNode = (e, d) => d > 0 ? e.a : e.b;
export const ctl = (e, d) => e.ctl[d > 0 ? 'b' : 'a'] || 'none';
export const sbEnd = (e, d) => e.sb[d > 0 ? 'b' : 'a'], sbStart = (e, d) => e.sb[d > 0 ? 'a' : 'b'];
export const stopS = (e, d) => { const v = e.sl[d > 0 ? 'b' : 'a']; return v === undefined ? e.len - sbEnd(e, d) : d > 0 ? v : e.len - v; };
export const headEnd = (e, d) => { const a = pos(e, Math.max(0, e.len - Math.min(14, e.len)), d, 0), b = pos(e, e.len, d, 0); return Math.atan2(b.z - a.z, b.x - a.x); };
export const headStart = (e, d) => { const a = pos(e, 0, d, 0), b = pos(e, Math.min(14, e.len), d, 0); return Math.atan2(b.z - a.z, b.x - a.x); };
export const turnAng = (e, d, o, od) => wrap(headStart(o, od) - headEnd(e, d)); // >0 dešinė
export function exits(e, d, all) { // galimi tęsiniai [edge,dir]
  const n = endNode(e, d), r = [];
  for (const i of NODES[n].arms) { const o = E[i]; if (o === e) continue; for (const od of [1, -1]) { if (startNode(o, od) !== n || (od < 0 && o.o)) continue; if (!all && banSet.has(e.id + '_' + o.id + '_' + n)) continue; r.push([o, od]); } }
  return r;
}
export const banned = (e, d, o) => banSet.has(e.id + '_' + o.id + '_' + endNode(e, d));
export function kind(a) { return Math.abs(a) < .6 ? 'S' : Math.abs(a) > 2.7 ? 'U' : a > 0 ? 'R' : 'L'; }

class Heap { constructor() { this.a = []; } push(k, v) { const a = this.a; a.push([k, v]); let i = a.length - 1; while (i) { const p = (i - 1) >> 1; if (a[p][0] <= a[i][0]) break; [a[p], a[i]] = [a[i], a[p]]; i = p; } } pop() { const a = this.a, r = a[0], l = a.pop(); if (a.length) { a[0] = l; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= a.length) break; if (c + 1 < a.length && a[c + 1][0] < a[c][0]) c++; if (a[i][0] <= a[c][0]) break; [a[c], a[i]] = [a[i], a[c]]; i = c; } } return r; } }
// trumpiausias kelias tarp kryptinių briaunų; grąžina [[edge,dir],...] su abiem galais
export function route(e0, d0, goal, avoid) {
  const key = (e, d) => e.id * 2 + (d > 0 ? 0 : 1), D = new Map(), P = new Map(), h = new Heap(), k0 = key(e0, d0); D.set(k0, 0); h.push(0, k0);
  while (h.a.length) {
    const [c, k] = h.pop(); if (c > D.get(k)) continue; const e = E[k >> 1], d = k & 1 ? -1 : 1;
    if (k !== k0 && goal(e, d)) { const r = []; let q = k; while (q !== undefined) { r.push([E[q >> 1], q & 1 ? -1 : 1]); q = P.get(q); } return r.reverse(); }
    for (const [o, od] of exits(e, d)) {
      if (o.pv && !goal(o, od)) continue; const an = Math.abs(turnAng(e, d, o, od));
      const w = o.len * (o.c === 0 ? 6 : o.c === 1 ? 2.2 : o.br ? 4 : 1) + (an > 2.6 ? 400 : an > .6 ? 12 : 0) + (avoid && avoid.has(o.id) ? 250 : 0), kk = key(o, od), nc = c + w;
      if (nc < (D.get(kk) ?? 1e12)) { D.set(kk, nc); P.set(kk, k); h.push(nc, kk); }
    }
  } return null;
}
// kur esu? parenka briauną pagal atstumą ir kryptį, su histereze
export function locate(x, z, yaw, cur) {
  let best = null, bs = 1e9;
  for (const i of near(x, z)) {
    const e = E[i], r = project(e, x, z); if (r.d > e.w / 2 + 6) continue; const h = pos(e, r.s, 1, 0).a, df = Math.abs(wrap(h - yaw)), al = Math.min(df, Math.PI - df);
    let sc = Math.max(0, r.d - e.w / 2) * 3 + r.d * .25 + al * 5 + (e.c === 0 ? 1.6 : 0) + (e.br ? 1 : 0); if (cur && cur.e === e) sc -= 1.3; if (e.o && df > 2) sc += .8;
    if (sc < bs) { bs = sc; best = { e, d: df < Math.PI / 2 ? 1 : -1, r }; }
  }
  if (!best) return null; const { e, d, r } = best; return { e, d, s: d > 0 ? r.s : e.len - r.s, off: r.off * d, dist: r.d };
}
// Paviršiai (trikampių rodyklė pagal 4 m langelius)
const SG = 4, surf = new Map();
export function addSurf(layer, X, Z, ix) {
  for (let i = 0; i < ix.length; i += 3) {
    const a = ix[i], b = ix[i + 1], c = ix[i + 2], t = [layer, X[a], Z[a], X[b], Z[b], X[c], Z[c]];
    const x0 = Math.floor(Math.min(t[1], t[3], t[5]) / SG), x1 = Math.floor(Math.max(t[1], t[3], t[5]) / SG), z0 = Math.floor(Math.min(t[2], t[4], t[6]) / SG), z1 = Math.floor(Math.max(t[2], t[4], t[6]) / SG);
    for (let u = x0; u <= x1; u++) for (let v = z0; v <= z1; v++) { const k = u * 100003 + v; let g = surf.get(k); if (!g) surf.set(k, g = []); g.push(t); }
  }
}
export function surface(x, z) { // 0 kelias, 1 kiemas, 2 šaligatvis, 9 žolė
  const g = surf.get(Math.floor(x / SG) * 100003 + Math.floor(z / SG)); let r = 9; if (!g) return r;
  for (const t of g) { if (t[0] >= r) continue; const s = (a, b, c, d) => (c - a) * (z - b) - (d - b) * (x - a), p = s(t[1], t[2], t[3], t[4]), q = s(t[3], t[4], t[5], t[6]), w = s(t[5], t[6], t[1], t[2]); if ((p >= -.01 && q >= -.01 && w >= -.01) || (p <= .01 && q <= .01 && w <= .01)) r = t[0]; } return r;
}
// Šviesoforai: 2 fazės kiekvienai grupei
const sigAx = [];
export function signal(e, d, t) { // 'g','y','r','ry' + likęs laikas
  const n = NODES[endNode(e, d)], id = n.sig; if (!id) return 'g';
  if (sigAx[id] === undefined) { let b = -1, h = 0; for (const m of NODES) if (m.sig === id) for (const i of m.arms) { const o = E[i]; if (o.c > b) { b = o.c; h = headEnd(o, o.a === m.id ? -1 : 1); } } sigAx[id] = h; }
  const df = Math.abs(wrap(headEnd(e, d) - sigAx[id])), main = Math.min(df, Math.PI - df) < .8; const C = 62, g1 = 30, p = (t + id * 17.3) % C;
  const f = (p0, g) => p0 < g ? 'g' : p0 < g + 3 ? 'y' : p0 > C - 2 ? 'ry' : 'r';
  return main ? f(p, g1) : f((p - g1 - 6 + C) % C, C - g1 - 12);
}
