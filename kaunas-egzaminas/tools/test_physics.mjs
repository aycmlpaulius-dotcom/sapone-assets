// Fizikos testas: node tools/test_physics.mjs [golf|bmw3|cclass|rs6]
import { M, initNav, addSurf } from '../game/src/nav.js';
import { SPEC, Car, obb } from '../game/src/physics.js';

const CELL = 50, NX = 80, NZ = 12, X0 = -2000, Z0 = -300;
initNav({ gx0: X0, gz0: Z0, cell: CELL, nx: NX, nz: NZ, h: new Float32Array((NX + 1) * (NZ + 1)), edges: [], nodes: [], bans: [], cross: [] });
const strip = (layer, z0, z1) => addSurf(layer, [X0, 2000, 2000, X0], [z0, z0, z1, z1], [0, 1, 2, 0, 2, 3]);
strip(0, -60, 60); strip(2, 60, 80); // kelias, už jo šaligatvis; toliau žolė
const slope = g => { for (let j = 0; j <= NZ; j++) for (let i = 0; i <= NX; i++) M.h[j * (NX + 1) + i] = (X0 + i * CELL) * g; };

let bad = 0, nan = 0; const t0 = performance.now(), only = process.argv[2];
const ok = (c, name, val) => { if (!c) bad++; console.log(`${c ? 'OK  ' : 'FAIL'} ${name}: ${val}`); };
const f2 = x => x.toFixed(2), within = (x, a, b) => x >= a && x <= b;
const I = o => ({ thr: 0, brk: 0, clutch: 0, hand: 0, steer: 0, wet: false, ...o });
const step = (c, dt, o) => { c.step(dt, I(o)); for (const k of ['x', 'z', 'yaw', 'v', 'vy', 'wr', 'rpm', 'steer', 'y', 'bp', 'br', 'bh', 'ax', 'ay', 'pitch', 'roll', 'spin', 'odo', 'grade']) if (!Number.isFinite(c[k])) nan++; };
const run = (c, T, o, dt = 1 / 60) => { for (let t = 0; t < T - 1e-9; t += dt) step(c, dt, typeof o === 'function' ? o(t, c) : o); };
const make = (id, man, x = 0, z = 0) => { const c = new Car(id, man); c.reset(x, z, 0); step(c, 1 / 60, { brk: 1, clutch: 1 }); if (c.start() !== 'ok') throw Error('neužsiveda'); run(c, 1, { brk: 1, clutch: 1 }); return c; };
const drive = (id, x) => { const c = make(id, false, x); while (c.gear !== 'D') if (!c.shift(1)) throw Error('D'); return c; };
const first = (id, x) => { const c = make(id, true, x); if (!c.shift(1)) throw Error('1'); return c; };

function accel(id, man, dt = 1 / 60) { // 0–50, 0–100 km/h; mechaninė: startas su pakeltais sūkiais, sankabos praslydimas, perjungimas per 0,3 s
  const c = man ? first(id, -1500) : drive(id, -1500), r = {}; let t = 0, sh = 0; run(c, .5, { brk: 1, clutch: 1, thr: man ? .35 : 0 });
  for (; t < 25 && !r.v100; t += dt) {
    if (man && sh <= 0 && c.rpm > c.S.red - 150 && c.v * c.ratio / c.S.r > c.rpm / 9.55 * .97) sh = .3;
    if (sh > 0) { sh -= dt; step(c, dt, { thr: .1, clutch: sh > .1 ? 1 : 0 }); if (sh < .25 && !c.sd) c.sd = c.shift(1); if (sh <= 0) c.sd = false; }
    else step(c, dt, { thr: 1, clutch: man && c.gear === 1 ? Math.max(0, .55 - t * .6) : 0 });
    if (c.v >= 50 / 3.6) r.v50 ??= t + dt; if (c.v >= 100 / 3.6) r.v100 = t + dt;
  } return r;
}
function stopDist(id, wet, dt = 1 / 60) { const c = drive(id, -500); c.v = 50 / 3.6; run(c, .3, { thr: .15, wet }, dt); c.v = 50 / 3.6; const s = c.odo; let t = 0; while (c.v > 0 && t < 10) { step(c, dt, { brk: 1, wet }); t += dt; } return c.odo - s; }
function circle(id) { // išorinio priekinio rato pėdsako skersmuo ropojant pilnu vairo pasukimu
  const c = drive(id); run(c, 4, { steer: 1, brk: .3 }); let a = [1e9, -1e9, 1e9, -1e9];
  for (let i = 0; i < 60 * 45; i++) { step(c, 1 / 60, { steer: 1 }); if (i > 600) for (const w of c.wheels.slice(0, 2)) a = [Math.min(a[0], w[0]), Math.max(a[1], w[0]), Math.min(a[2], w[2]), Math.max(a[3], w[2])]; }
  return ((a[1] - a[0]) + (a[3] - a[2])) / 2;
}
const release = (id, sec, o = {}) => { const c = first(id); run(c, .5, { ...o, clutch: 1 }); run(c, sec + 4, t => ({ clutch: Math.max(0, 1 - t / sec), ...o })); return c; };

// [0–100 pagal gamintoją, leistinas 0–50 intervalas]
const REAL = { golf: [9.2, 2.8, 3.9], bmw3: [7.4, 2.2, 3.4], cclass: [7.3, 2.2, 3.4], rs6: [3.6, 1.2, 2.0] };
for (const id of Object.keys(SPEC)) {
  if (only && only !== id) continue; const S = SPEC[id], [r100, lo, hi] = REAL[id]; console.log(`\n== ${S.name}`);
  const A = accel(id, id === 'golf'); ok(within(A.v100 / r100, .92, 1.08), `0-100 (gamykla ${r100} s)`, f2(A.v100) + ' s'); ok(within(A.v50, lo, hi), '0-50', f2(A.v50) + ' s');
  const d = stopDist(id, false), w = stopDist(id, true); ok(within(d, 10, 12), '50-0 sausa', f2(d) + ' m'); ok(w > d * 1.25 && w < 20, '50-0 šlapia', f2(w) + ' m');
  const D = circle(id); ok(Math.abs(D / S.tc - 1) < .05, `apsisukimas (${S.tc} m)`, f2(D) + ' m');
  let c = drive(id); run(c, 12, {}); ok(within(c.v * 3.6, 5, 7.5), 'automato ropojimas', f2(c.v * 3.6) + ' km/h');
  c = first(id); run(c, .3, { clutch: 1 }); run(c, 2, {}); ok(!c.on && c.stalls === 1, 'numesta sankaba be dujų užgęsta', `stalls=${c.stalls}, nuvažiavo ${f2(c.odo)} m`);
  c = release(id, 3); ok(c.on && c.v > 1, 'lėta sankaba (3 s) be dujų pajuda', f2(c.v * 3.6) + ' km/h, ' + Math.round(c.rpm) + ' rpm');
  c = release(id, 1.2, { thr: .3 }); ok(c.on && c.v > 2, 'sankaba 1,2 s su 30 % dujų', f2(c.v * 3.6) + ' km/h');

  slope(.08);
  c = first(id); let x = c.x; run(c, 10, { brk: .35, clutch: 1 }); ok(Math.abs(c.x - x) < 1e-6 && c.v === 0, '8 % įkalnė: stabdis laiko', f2(c.x - x) + ' m');
  x = c.x; run(c, 10, { hand: 1, clutch: 1 }); ok(c.x === x, '8 % įkalnė: rankinis laiko', f2(c.x - x) + ' m');
  run(c, 2, { clutch: 1 }); ok(c.x - x < -.8, '8 % įkalnė: be stabdžio rieda atgal per 2 s', f2(c.x - x) + ' m');
  c = first(id); x = c.x; let back = 0; run(c, 5, (t, k) => { back = Math.min(back, k.x - x); return { thr: .35, hand: t < 1.3 ? 1 : 0, clutch: Math.max(0, 1 - t / 2) }; }); ok(c.on && c.v > 1 && back > -.05, '8 % startas su rankiniu', `atgal ${f2(-back)} m, po 5 s ${f2(c.v * 3.6)} km/h`);
  slope(0);

  c = drive(id); run(c, 5, { thr: .3 }); run(c, 8, { brk: .3 }); const p = [c.x, c.z, c.yaw]; let jit = 0; run(c, 60, (t, k) => { jit = Math.max(jit, Math.abs(k.v), Math.abs(k.wr)); return { brk: .3, steer: Math.sin(t) }; });
  ok(jit === 0 && c.x === p[0] && c.z === p[1] && c.yaw === p[2], 'stovint 60 s nejuda ir nevirpa', `max |v|=${jit}`);
  c = make(id, true); run(c, 30, {}); ok(c.v === 0 && c.x === 0 && c.on, 'neutrali, be stabdžių, lygu: nejuda', `v=${c.v}, ${Math.round(c.rpm)} rpm`);

  // Švelnus stabdymas: paskutinio momento lėtėjimas mažesnis už vidurio (nėra „kirčio“)
  c = drive(id); c.v = 8; let mid = 0, end = 0; run(c, 12, (t, k) => { if (within(k.v, 3, 5)) mid = -k.ax; if (within(k.v, .02, .3)) end = -k.ax; return { brk: t < .3 ? 0 : .3 }; });
  ok(c.v === 0 && end < mid * .75 && mid > 1, 'švelnus galutinis sustojimas', `${f2(mid)} -> ${f2(end)} m/s²`);

  // dt nepriklausomumas ir staigus vairas 70 km/h
  const a30 = accel(id, id === 'golf', 1 / 30), a144 = accel(id, id === 'golf', 1 / 144); ok(Math.abs(a30.v100 - a144.v100) < .25, '0-100 esant dt 1/30 ir 1/144', `${f2(a30.v100)} / ${f2(a144.v100)} s`);
  for (const wet of [false, true]) { c = drive(id, -800); c.v = 70 / 3.6; let ay = 0, beta = 0; run(c, 6, (t, k) => { ay = Math.max(ay, Math.abs(k.ay)); beta = Math.max(beta, Math.abs(Math.atan2(k.vy, Math.max(k.v, 1)))); return { thr: .2, steer: t < 1 ? 1 : t < 2 ? -1 : 0, wet }; }, 1 / 30); ok(ay < (wet ? 7.2 : 10.3) && beta < .2 && Math.abs(c.wr) < .02, `70 km/h klaviatūros zigzagas ${wet ? 'šlapia' : 'sausa'}`, `ay ${f2(ay)} m/s², slydimas ${f2(beta * 57.3)}°, posūkis nurimo ${f2(c.wr)}`); }
}

console.log('\n== Bendra');
{ const c = first('golf'); c.reset(0, 57, Math.PI / 2); c.gear = 0; let b = 0, h = 0; c.v = 3; run(c, 1.5, (t, k) => { b = Math.max(b, k.bump); h = Math.max(h, Math.abs(k.bh)); return { clutch: 1 }; }); ok(b > 0 && h > .01 && c.v < 3 && c.surf.includes(2), 'bortelis', `smūgis ${f2(b)}, kėbulas ${f2(h * 100)} cm, 3,00 -> ${f2(c.v)} m/s`); }
{ const c = drive('golf'); c.shift(-1); c.shift(-1); ok(c.gear === 'R', 'R įjungta', c.gear); run(c, 10, { steer: .5 }); ok(within(c.v * 3.6, -7.5, -4.5), 'atbulinis ropojimas su vairu', f2(c.v * 3.6) + ' km/h'); }
{ const c = make('golf', true); ok(c.shift(1) && (run(c, .5, { brk: 1 }), !c.on), 'pavara su atleista sankaba užgesina', `stalls=${c.stalls}`); }
{ // atsitiktinės įvestys, atsitiktinis dt iki 1/30
  let s = 7; const R = () => (s = (s * 16807) % 2147483647) / 2147483647; let vm = 0;
  for (const id of Object.keys(SPEC)) for (const man of [true, false]) { slope(R() * .2 - .1); const c = make(id, man); let o = {}; for (let i = 0; i < 12000; i++) { if (i % 20 === 0) { o = { thr: R() > .4 ? R() : 0, brk: R() > .7 ? R() : 0, clutch: R() > .7 ? R() : 0, hand: R() > .95 ? 1 : 0, steer: R() > .3 ? R() * 2 - 1 : 0, wet: R() > .5 }; if (R() > .7) c.shift(R() > .4 ? 1 : -1); if (!c.on) { c.gear = man ? 0 : 'P'; c.start(); } } step(c, 1 / 240 + R() * (1 / 30 - 1 / 240), o); vm = Math.max(vm, Math.abs(c.v)); if (Math.abs(c.x) > 1900 || Math.abs(c.z) > 280) { c.x = c.z = 0; } } }
  slope(0); ok(nan === 0 && vm < 90, '96 000 atsitiktinių žingsnių, NaN', `${nan}, max ${f2(vm * 3.6)} km/h`);
}
ok(obb([[0, 0], [2, 0], [2, 2], [0, 2]], [[1, 1], [3, 1], [3, 3], [1, 3]]) && !obb([[0, 0], [2, 0], [2, 2], [0, 2]], [[3, 3], [4, 3], [4, 4], [3, 4]]), 'obb', 'gerai');
const el = (performance.now() - t0) / 1000; ok(el < 60, 'trukmė', f2(el) + ' s');
console.log(bad ? `\n${bad} NEPAVYKO` : '\nVISKAS GERAI'); process.exit(bad ? 1 : 0);
