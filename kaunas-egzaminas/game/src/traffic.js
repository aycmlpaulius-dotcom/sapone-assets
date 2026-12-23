// Eismas ir pėstieji. Tie patys pirmumo dėsniai galioja ir botams, ir žaidėjui.
import * as T from 'three';
import { M, E, NODES, pos, terrain, roadY, lanes, laneOff, endNode, ctl, sbEnd, sbStart, stopS, headEnd, turnAng, kind, exits, signal, wrap, clamp, lerp } from './nav.js';
import { scene, lib, rotY, parts, scat } from './world.js';
export const cars = [], peds = []; export let player = null; export const setPlayer = p => player = p;
const PAINT = [0x1b1d20, 0xd9dcde, 0x8b9096, 0x2b3d5c, 0x6d1518, 0xf2f2f0, 0x3a4a42, 0x55585c, 0x7a6a55, 0x12305e]; const TYPES = ['golf', 'octavia', 'bmw3', 'cclass', 'suv', 'octavia', 'golf', 'van', 'bus']; const LEN = { golf: 4.3, octavia: 4.7, bmw3: 4.7, cclass: 4.75, suv: 4.72, van: 5.9, bus: 12 };
export function vehicle(id, color, full) { // {root, wheels, set(lights)}
  const root = new T.Group(), P = lib.cars, own = {}, w = {}; const fix = o => o.traverse(c => { if (!c.isMesh) return; c.castShadow = true; const n = c.material.name; if (n === 'paint' || /^light_/.test(n)) { own[n] ||= c.material.clone(); c.material = own[n]; } });
  const lod = P.getObjectByName(id + '_lod')?.clone(); if (lod) { lod.position.set(0, 0, 0); fix(lod); }
  let hi = null; if (full) { hi = new T.Group(); const src = P.getObjectByName(id); if (src) { const c = src.clone(); c.position.set(0, 0, 0); hi.add(c); fix(c); c.traverse(o => { const m = /_wheel_(..)/.exec(o.name); if (m) w[m[1]] ||= o; if (/_mirror_|_cluster|_steering|_eye/.test(o.name) && !/_steering/.test(o.name)) o.visible = false; }); } root.add(hi); }
  if (lod) root.add(lod); if (own.paint) own.paint.color.set(color); for (const k in w) w[k].rotation.order = 'YXZ'; scene.add(root);
  const set = (k, v) => { const m = own['light_' + k]; if (m) { m.emissive.set(k === 'head' || k === 'rev' ? 0xfff4e0 : k.startsWith('ind') ? 0xff8a00 : 0xff1408); m.emissiveIntensity = v; } };
  return { root, hi, lod, w, set, own };
}
const free = (x, z, r) => { for (const c of cars) if (Math.hypot(c.x - x, c.z - z) < r) return false; return !player || Math.hypot(player.x - x, player.z - z) > r; };
let spawnE; export function initTraffic(n) { spawnE = E.filter(e => e.core && e.c >= 1 && e.len > 30 && !e.pv); for (let i = 0; i < n; i++) { const id = TYPES[i % TYPES.length]; const c = { id, L: LEN[id], v: 0, on: false, ...vehicle(id, id === 'bus' ? 0xc22026 : PAINT[(i * 7) % PAINT.length], true), agg: .86 + Math.random() * .14, isCar: true }; c.root.visible = false; cars.push(c); } }
function choose(c) { const o = exits(c.e, c.d).filter(([x, xd]) => x.c > 0 && !x.pv && Math.abs(turnAng(c.e, c.d, x, xd)) < 2.5 && (x.core || x.c > 2)); { const g = o.filter(([x, xd]) => exits(x, xd).some(([y, yd]) => y.c > 0 && !y.pv && Math.abs(turnAng(x, xd, y, yd)) < 2.5)); if (g.length) o.splice(0, o.length, ...g); } if (!o.length) return null; let W = o.map(([x, d]) => { const k = kind(turnAng(c.e, c.d, x, d)); return (x.c + 1) * (k === 'S' ? 3 : 1) * (c.id === 'bus' && x.c < 3 ? .05 : 1); }), r = Math.random() * W.reduce((a, b) => a + b, 0), i = 0; while ((r -= W[i]) > 0) i++; const [x, d] = o[i], k = kind(turnAng(c.e, c.d, x, d)); return { e: x, d, k, lane: Math.min(lanes(x, d) - 1, k === 'L' ? lanes(x, d) - 1 : k === 'R' ? 0 : c.lane) }; }
function place(c, e, d, s, lane) { Object.assign(c, { e, d, s, lane, on: true, cur: null, v: e.v / 3.6 * .7, wait: 0, jam: 0, stopped: 0, a: 0, off: laneOff(e, lane) }); c.next = choose(c); c.root.visible = true; pose(c, 0); }
const Q = {}; function pose(c, dt) {
  if (c.cur) { const k = c.cur, u = clamp(c.s / k.len, 0, 1) * (k.p.length - 1), i = Math.min(u | 0, k.p.length - 2), f = u - i, a = k.p[i], b = k.p[i + 1]; c.x = lerp(a[0], b[0], f); c.z = lerp(a[1], b[1], f); const h = Math.atan2(b[1] - a[1], b[0] - a[0]); c.yaw = dt ? c.yaw + wrap(h - c.yaw) * Math.min(1, dt * 8) : h; c.y = terrain(c.x, c.z); }
  else { const t = laneOff(c.e, c.lane); c.off += clamp(t - c.off, -dt * 1.1, dt * 1.1); pos(c.e, clamp(c.s, 0, c.e.len), c.d, c.off, Q); c.x = Q.x; c.z = Q.z; c.yaw = dt ? c.yaw + wrap(Q.a - c.yaw) * Math.min(1, dt * 7) : Q.a; c.y = roadY(c.e, c.d > 0 ? c.s : c.e.len - c.s, c.x, c.z); }
}
export function curve(c, n) { const a = pos(c.e, c.e.len - sbEnd(c.e, c.d), c.d, c.off, {}), b = pos(n.e, Math.min(sbStart(n.e, n.d), n.e.len * .5), n.d, laneOff(n.e, n.lane), {}), D = Math.hypot(a.x - b.x, a.z - b.z), k = D * .38, p = []; for (let i = 0; i <= 12; i++) { const t = i / 12, u = 1 - t, q = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t]; p.push([q[0] * a.x + q[1] * (a.x + Math.cos(a.a) * k) + q[2] * (b.x - Math.cos(b.a) * k) + q[3] * b.x, q[0] * a.z + q[1] * (a.z + Math.sin(a.a) * k) + q[2] * (b.z - Math.sin(b.a) * k) + q[3] * b.z]); } let l = 0; for (let i = 1; i < p.length; i++) l += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return { p, len: Math.max(l, .5), node: endNode(c.e, c.d), k: n.k }; }
const RK = { main: 2, none: 2, signal: 2, equal: 1, yield: 0, stop: 0 };
// Ar "me" turi praleisti "o"? (abu artėja prie to paties mazgo)
export function mustYield(me, o, t) {
  if (!me.e || !o.e || me.e === o.e || o.cur || endNode(me.e, me.d) !== endNode(o.e, o.d)) return false; const a = ctl(me.e, me.d), b = ctl(o.e, o.d); if (b === 'signal' && 'r ry'.includes(signal(o.e, o.d, t))) return false;
  const h = wrap(headEnd(o.e, o.d) - headEnd(me.e, me.d)), mk = me.next?.k || 'S', ok = o.next?.k || 'S', opp = Math.abs(h) > 2.3, right = h < 0 && !opp, ra = RK[a], rb = RK[b];
  if (opp) { if (ra !== rb) { return rb > ra && (mk === 'L' || ok === 'L'); } return mk === 'L' && ok !== 'L'; }
  if (mk === 'R' && right) return false; if (mk === 'R' && !right && ok === 'R') return false; if (!right && ok === 'R' && mk !== 'L' && rb <= ra) return false;
  if (ra !== rb) return rb > ra; return ra === 1 || a === 'signal' ? right : right;
}
export const dNode = c => c.cur ? 0 : c.e.len - sbEnd(c.e, c.d) - c.s - c.L / 2;
export function updateTraffic(dt, t, cam) {
  const all = player && player.e ? [...cars.filter(c => c.on), player] : cars.filter(c => c.on);
  const gh = player && player.e && player.v > 1.2 ? [.7, 1.4, 2.1].map(k => ({ x: player.x + Math.cos(player.yaw) * player.v * k, z: player.z + Math.sin(player.yaw) * player.v * k, yaw: player.yaw, L: player.L, v: 0 })) : [];
  for (const c of cars) {
    const far = Math.hypot(c.x - cam.x, c.z - cam.z); if (c.on && far > 430) { c.on = false; c.root.visible = false; }
    if (!c.on) { if (Math.random() < dt * 1.6) for (let k = 0; k < 14; k++) { const e = spawnE[Math.random() * spawnE.length | 0], q = pos(e, e.len / 2, 1, 0, {}), D = Math.hypot(q.x - cam.x, q.z - cam.z); if (D < 120 || D > 390 || (Math.random() > (e.c + .5) / 5) || (c.id === 'bus' && e.c < 3)) continue; const d = e.o || Math.random() < .5 ? 1 : -1; if (free(q.x, q.z, 16)) { place(c, e, d, e.len / 2, Math.random() * lanes(e, d) | 0); break; } } continue; }
    const lim = c.e.v / 3.6 * c.agg; let tv = lim, gap = 1e9, lv = 0; if (c.cur) tv = Math.min(tv, c.cur.k === 'S' ? 11 : c.id === 'bus' ? 4.2 : 5.8); else if (c.e.rb) tv = Math.min(tv, 6.5);
    const curv = c.cur ? 0 : Math.abs(wrap(pos(c.e, Math.min(c.s + 16, c.e.len), c.d, 0, Q).a - c.yaw)); tv = Math.min(tv, 15 - clamp(curv, 0, 1) * 11);
    if (!c.cur) {
      const dn = dNode(c), n = c.next; if (n && n.k !== 'S' && dn < 45) tv = Math.min(tv, Math.sqrt(30 + 2 * 1.8 * Math.max(0, dn)));
      const cl = ctl(c.e, c.d), sl = stopS(c.e, c.d) - c.s - c.L / 2; let stop = false;
      if (sl > -1.5 && sl < 60) {
        if (cl === 'signal') { const g = signal(c.e, c.d, t); if (g === 'r' || g === 'ry' || (g === 'y' && sl > c.v * c.v / 7)) stop = true; }
        if (cl === 'stop' && !c.stopped) { stop = true; if (c.v < .15 && sl < 2) c.stopped = 1; }
        if (!stop && sl < c.v * 2.6 + 4) for (const o of all) if (o !== c && mustYield(c, o, t)) { const D = dNode(o); if (D < 0 && o.v < 1) continue; if (D / Math.max(o.v, o === player ? 1 : 2.5) < 4.2 && D < 60) { stop = true; break; } }
        if (stop && c.wait > 7 + c.agg * 4 && cl !== 'signal') stop = false;
      } if (stop && sl > -1.5) { gap = Math.min(gap, sl + 1); } c.wait = c.v < .3 && stop ? c.wait + dt : stop ? c.wait : 0;
      for (const z of c.e.zeb) { const s = c.d > 0 ? z.s : c.e.len - z.s, D = s - 3.2 - c.s - c.L / 2; if (D > -1 && D < c.v * c.v / 5 + 6 && peds.some(p => p.z === z && (p.st === 1 || (p.st === 0 && p.w > .4)))) gap = Math.min(gap, D + 1.2); }
      if (!n && dn < 40) gap = Math.min(gap, dn);
    }
    // kliūtys pagal kelią į priekį
    const cross = gh.length && Math.hypot(c.x - player.x, c.z - player.z) < 40 && Math.abs(wrap(c.yaw - player.yaw)) > .5 && (c.cur || dNode(c) < 12);
    const look = Math.min(45, 7 + c.v * 2.6); for (let D = 1.5; D < look && D < gap; D += 1.6) {
      let px, pz; const s = c.s + c.L / 2 + D; if (c.cur) { if (s < c.cur.len) { const u = s / c.cur.len * 12, i = Math.max(0, Math.min(u | 0, 11)); px = lerp(c.cur.p[i][0], c.cur.p[i + 1][0], u - i); pz = lerp(c.cur.p[i][1], c.cur.p[i + 1][1], u - i); } else { pos(c.next.e, Math.min(s - c.cur.len + sbStart(c.next.e, c.next.d), c.next.e.len), c.next.d, laneOff(c.next.e, c.next.lane), Q); px = Q.x; pz = Q.z; } } else if (s < c.e.len) { pos(c.e, s, c.d, c.off, Q); px = Q.x; pz = Q.z; } else if (c.next) { pos(c.next.e, Math.min(s - c.e.len, c.next.e.len), c.next.d, laneOff(c.next.e, c.next.lane), Q); px = Q.x; pz = Q.z; } else break;
      let hit = false; for (const o of cross ? [...all, ...gh] : all) { if (o === c || Math.abs(o.x - px) + Math.abs(o.z - pz) > o.L + 4) continue; const cx = Math.cos(o.yaw), sz = Math.sin(o.yaw), a = (px - o.x) * cx + (pz - o.z) * sz, b = -(px - o.x) * sz + (pz - o.z) * cx; if (Math.abs(a) < o.L / 2 + .4 && Math.abs(b) < (o === player || o.v === 0 ? 1.95 : 1.55)) { gap = D; lv = Math.max(0, o.v * Math.cos(wrap(o.yaw - c.yaw))); hit = true; break; } } if (hit) break;
      for (const p of peds) if (p.st === 1 && Math.abs(p.x - px) + Math.abs(p.zz - pz) < 1.7) { gap = D; break; }
    }
    const a0 = 1.7, b0 = 2.6, s0 = 2.2, ss = s0 + Math.max(0, c.v * 1.25 + c.v * (c.v - lv) / (2 * Math.sqrt(a0 * b0))); let a = a0 * (1 - Math.pow(c.v / Math.max(tv, .1), 4) - (gap < 1e8 ? Math.pow(ss / Math.max(gap, .3), 2) : 0)); a = clamp(a, -7.5, a0); c.a = lerp(c.a, a, .25); c.v = Math.max(0, c.v + a * dt); if (gap < 1.2) c.v = 0; c.s += c.v * dt;
    // užsikimšusios mašinos išnyksta, kad neliktų amžinos spūsties
    const queue = !c.cur && ctl(c.e, c.d) === 'signal'; c.jam = c.v < .15 && !queue ? (c.jam || 0) + dt : 0; if ((!c.next && c.jam > 4) || c.jam > (far > 45 ? 14 : 28)) { c.jam = 0; c.on = false; c.root.visible = false; continue; }
    if (c.cur) { if (c.s >= c.cur.len) { const n = c.next, r = c.s - c.cur.len; c.e = n.e; c.d = n.d; c.lane = n.lane; c.s = Math.min(sbStart(n.e, n.d), n.e.len * .5) + r; c.cur = null; c.stopped = 0; c.off = laneOff(c.e, c.lane); c.next = choose(c); const k = c.next?.k, L = lanes(c.e, c.d); if (L > 1) c.want = k === 'L' ? L - 1 : k === 'R' ? 0 : c.lane; else c.want = 0; } }
    else { if (c.want !== undefined && c.want !== c.lane && c.s > 12 && dNode(c) > 15 && free2(c)) c.lane = c.want; if (c.s >= c.e.len - sbEnd(c.e, c.d)) { if (c.next) { c.cur = curve(c, c.next); c.s = c.s - (c.e.len - sbEnd(c.e, c.d)); } else { c.on = false; c.root.visible = false; continue; } } }
    pose(c, dt); draw(c, dt, t, far);
  }
}
const free2 = c => cars.every(o => !o.on || o === c || o.e !== c.e || o.d !== c.d || o.lane !== c.want || Math.abs(o.s - c.s) > 12) && !(player && player.e === c.e && Math.abs(player.s - c.s) < 14);
function draw(c, dt, t, far) {
  const r = c.root; r.position.set(c.x, c.y, c.z); const cx = Math.cos(c.yaw), sz = Math.sin(c.yaw), g = c.e.prof ? 0 : Math.atan2(terrain(c.x + cx * 1.5, c.z + sz * 1.5) - terrain(c.x - cx * 1.5, c.z - sz * 1.5), 3); r.rotation.order = 'YXZ'; r.rotation.set(g + clamp(c.a * .006, -.03, .02), rotY(c.yaw), 0);
  const hi = far < 42 && c.hi?.children.length; if (c.hi) c.hi.visible = !!hi; if (c.lod) c.lod.visible = !hi; c.sp = (c.sp || 0) - c.v * dt / .32; if (hi) { const st = c.cur ? clamp(wrap((c.cur.k === 'R' ? 1 : c.cur.k === 'L' ? -1 : 0) * .4), -.5, .5) : 0; for (const k in c.w) { c.w[k].rotation.x = c.sp; if (k[0] === 'F') c.w[k].rotation.y = -st; } }
  const bl = (t * 1.5 + c.agg * 9) % 1 < .5 ? 5 : 0, k = c.cur ? c.cur.k : dNode(c) < 45 ? c.next?.k : 'S', out = c.next && !c.next.e.rb && c.e.rb; c.set('brake', c.a < -.6 || c.v < .2 ? 4 : 0); c.set('tail', .7); c.set('head', 1.6); c.set('ind_L', k === 'L' && !c.e.rb && !(c.next?.e.rb) ? bl : 0); c.set('ind_R', k === 'R' && !(c.next?.e.rb) || out ? bl : 0);
}
// ---- stovintys automobiliai (instancijos su spalva)
export function parked(items, Scatter) { }
// ---- pėstieji
let PM = []; export function initPeds(n) { for (let i = 0; i < n; i++) { const src = lib.props.getObjectByName(i % 2 ? 'person_f' : 'person_m'), o = src ? src.clone() : new T.Group(); const L = {}; const cl = {}; const sh = [0x33465c, 0x7a2f2f, 0xd8cfc0, 0x2f5144, 0x222426, 0xc79a3b, 0x6a6f8a][i % 7]; o.position.set(0, 0, 0); o.traverse(c => { if (/_legL/.test(c.name)) L.l ||= c; if (/_legR/.test(c.name)) L.r ||= c; if (c.isMesh) { c.castShadow = true; if (/shirt|top|jacket|coat|dress/i.test(c.material.name)) { cl.m ||= c.material.clone(); cl.m.color.set(sh); c.material = cl.m; } } }); o.visible = false; scene.add(o); PM.push({ o, L, u: false, ph: i }); } }
export function clearPeds() { for (const p of peds) { p.m.u = false; p.m.o.visible = false; } peds.length = 0; }
export function forcePed(z) { if (peds.some(p => p.z === z)) return; add(z); }
function add(z) { const m = PM.find(p => !p.u); if (!m) return; m.u = true; m.o.visible = true; const s = Math.random() < .5 ? 1 : -1; peds.push({ z, side: s, u: -s * (z.e.w / 2 + 1.6 + Math.random() * 3), st: -1, w: 0, m, sp: 1.15 + Math.random() * .4, j: Math.random() * 1.6 - .8 }); }
let near = [], nt = 0; export function updatePeds(dt, t, cam) {
  if ((nt -= dt) < 0) { nt = 1; near = []; for (const c of M.cross) { const z = E[c[0]].zeb.find(q => q.s === c[1]); if (!z.p) z.p = pos(z.e, z.s, 1, 0, {}); const D = Math.hypot(z.p.x - cam.x, z.p.z - cam.z); if (D < 220) near.push([z, D]); } for (const [z, D] of near) if (D > 55 && D < 170 && !peds.some(p => p.z === z) && Math.random() < .09) add(z); for (const w of walkers) if (w.m && Math.hypot(w.x - cam.x, w.z - cam.z) > 190) { w.m.u = false; w.m.o.visible = false; w.m = null; } walk(cam); }
  for (let i = peds.length - 1; i >= 0; i--) {
    const p = peds[i], z = p.z, W = z.e.w / 2; let mv = false;
    if (p.st === -1) { p.u += p.side * p.sp * dt; mv = true; if (Math.abs(p.u) < W + .55) p.st = 0; }
    else if (p.st === 0) { p.w += dt; let ok = p.w > .7; const sg = z.sig && [1, -1].map(d => ctl(z.e, d) === 'signal' && (d > 0 ? z.e.len - z.s : z.s) < 40 ? signal(z.e, d, t) : null).find(q => q); if (sg) ok = sg === 'r'; else for (const c of [...cars, player]) { if (!c || !c.e || c.e !== z.e || c.on === false || c.cur) continue; const D = (c.d > 0 ? z.s : z.e.len - z.s) - c.s - c.L / 2; if (D > -2 && D < c.v * c.v / 5.5 + 3 + c.v * .7 && c.v > .8) ok = false; } if (ok && !sg) for (const c of [...cars, player]) { if (!c || c.on === false || c.v < 1.5 || (c.e === z.e && !c.cur)) continue; const zp = z.p ||= pos(z.e, z.s, 1, 0, {}), dx = zp.x - c.x, dz = zp.z - c.z, D = Math.hypot(dx, dz); if (D < 6 + c.v * 1.8 && dx * Math.cos(c.yaw) + dz * Math.sin(c.yaw) > D * .3) ok = false; } if (ok) p.st = 1; }
    else if (p.st === 1) { p.u += p.side * p.sp * dt; mv = true; if (p.u * p.side > W + .3) p.st = 2; } else { p.u += p.side * p.sp * dt; mv = true; if (Math.abs(p.u) > W + 14) { p.m.u = false; p.m.o.visible = false; peds.splice(i, 1); continue; } }
    const q = pos(z.e, clamp(z.s + p.j, 0, z.e.len), 1, p.u, Q); p.x = q.x; p.zz = q.z; const o = p.m.o; o.position.set(q.x, terrain(q.x, q.z) + (Math.abs(p.u) > W ? .12 : .01), q.z); o.rotation.y = rotY(q.a + p.side * Math.PI / 2); legs(p.m, mv ? p.sp : 0, t);
    if (Math.hypot(q.x - cam.x, q.z - cam.z) > 260) { p.m.u = false; o.visible = false; peds.splice(i, 1); }
  }
  for (const w of walkers) if (w.m) { w.s += w.sp * dt; if (w.s > w.e.len - 6) { w.m.u = false; w.m.o.visible = false; w.m = null; continue; } const q = pos(w.e, w.s, w.d, w.e.w / 2 + 1.35, Q); w.x = q.x; w.z = q.z; w.m.o.position.set(q.x, terrain(q.x, q.z) + .12, q.z); w.m.o.rotation.y = rotY(q.a); legs(w.m, w.sp, t); }
}
const walkers = Array.from({ length: 12 }, () => ({ m: null, x: 0, z: 0 })); function walk(cam) { for (const w of walkers) if (!w.m) { for (let k = 0; k < 8; k++) { const e = spawnE[Math.random() * spawnE.length | 0]; if (e.c < 2 || e.br || e.rb) continue; const d = Math.random() < .5 ? 1 : -1, s = 6 + Math.random() * (e.len - 12), q = pos(e, s, d, e.w / 2 + 1.35, {}), D = Math.hypot(q.x - cam.x, q.z - cam.z); if (D < 50 || D > 170) continue; const m = PM.find(p => !p.u); if (!m) return; m.u = true; m.o.visible = true; Object.assign(w, { e, d, s, m, sp: 1.1 + Math.random() * .5, x: q.x, z: q.z }); break; } } }
function legs(m, v, t) { const a = v ? Math.sin(t * 6.2 * v / 1.3 + m.ph) * .5 : 0; if (m.L.l) m.L.l.rotation.x = a; if (m.L.r) m.L.r.rotation.x = -a; }
