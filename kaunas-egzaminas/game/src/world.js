// Pasaulis: žemė, pastatai, medžiai, ženklai, šviesoforai, dangus.
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Sky } from 'three/addons/objects/Sky.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { M, E, NODES, terrain, roadY, pos, addSurf, signal, clamp, surface } from './nav.js';
import { windows, road, airFog, leaf, night } from './fx.js';
export const scene = new T.Scene(); export const U = { wet: { value: 0 }, time: { value: 0 } };
const TL = new T.TextureLoader(); export const lib = {}; let R, sun, hemi, sky, pm; export const solids = new Map(); const SC = 20;
export const rotY = a => -a - Math.PI / 2;
const WHITE = new T.Color(1, 1, 1), Y = new T.Vector3(0, 1, 0), _m = new T.Matrix4(), _q = new T.Quaternion(), _p = new T.Vector3(), _s = new T.Vector3();
function tex(n, srgb, rep = true) { const t = TL.load('assets/tex/' + n); if (rep) t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 8; if (srgb) t.colorSpace = T.SRGBColorSpace; return t; }
function pbr(n, o = {}, r = true) { return new T.MeshStandardMaterial({ map: tex(n + '_c.webp', 1), normalMap: tex(n + '_n.webp'), ...(r ? { roughnessMap: tex(n + '_r.webp') } : {}), ...o }); }
// stambi variacija, kad nesimatytų pasikartojimo, ir šlapias paviršius
function vary(m, amt, wet) {
  m.onBeforeCompile = s => { s.uniforms.uWet = U.wet; s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float uWet;float hs(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hs(i),hs(i+vec2(1,0)),f.x),mix(hs(i+vec2(0,1)),hs(i+1.),f.x),f.y);}`)
    .replace('#include <map_fragment>', `#include <map_fragment>\n float mv=ns(vMapUv*.31)*.6+ns(vMapUv*.087+7.)*.9+ns(vMapUv*1.7)*.25-.87; vec3 alt=texture2D(map,vMapUv*.37+.31).rgb; diffuseColor.rgb=mix(diffuseColor.rgb,alt,.35)*(1.+mv*${amt.toFixed(2)}); ${wet ? 'diffuseColor.rgb*=mix(1.,.55,uWet);' : ''}`)
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n ${wet ? 'float pud=smoothstep(.45,.75,ns(vMapUv*.9+3.)); roughnessFactor=mix(roughnessFactor,mix(.35,.04,pud),uWet);' : ''}`); }; m.customProgramCacheKey = () => 'v' + amt + wet; return m;
}
export async function build(renderer, prog) {
  R = renderer; airFog(); const map = lib.map; prog('Žemė ir keliai', .3);
  const mats = [road(pbr('asphalt', { roughness: 1 }), U, .22), road(pbr('asphalt', { roughness: 1, color: 0xd8d8dc }), U, .3), road(pbr('sidewalk'), U, .22), new T.MeshStandardMaterial({ color: 0xe9e9e4, roughness: .75, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, transparent: true, opacity: .88 }), new T.MeshPhysicalMaterial({ color: 0x20343a, roughness: .08, metalness: 0, normalMap: null })];
  const DY = [0, -.004, .12, .012, .1], UVS = [4, 4, 2, 4, 8], buf = await (await fetch('assets/ground.bin')).arrayBuffer(), dv = new DataView(buf);
  const kerbM = new T.MeshStandardMaterial({ color: 0xa9a7a1, roughness: .9, side: T.DoubleSide }); let o = 0, cnt = 0;
  while (o < buf.byteLength) {
    const tx = dv.getUint16(o, 1), tz = dv.getUint16(o + 2, 1), l = dv.getUint16(o + 4, 1), nv = dv.getUint32(o + 8, 1), ni = dv.getUint32(o + 12, 1); o += 16; const q = new Int16Array(buf.slice(o, o + nv * 4)); o += nv * 4; const cx = M.gx0 + (tx + .5) * M.tile, cz = M.gz0 + (tz + .5) * M.tile, g = new T.BufferGeometry();
    if (l < 5) {
      const ix = new Uint32Array(buf.slice(o, o + ni * 4)); o += ni * 4; const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), V = new Float32Array(nv * 2), X = new Float64Array(nv), Z = new Float64Array(nv);
      for (let i = 0; i < nv; i++) { const x = X[i] = cx + q[2 * i] / 100, z = Z[i] = cz + q[2 * i + 1] / 100; P[3 * i] = q[2 * i] / 100; P[3 * i + 1] = terrain(x, z) + DY[l]; P[3 * i + 2] = q[2 * i + 1] / 100; const nx = terrain(x - 4, z) - terrain(x + 4, z), nz = terrain(x, z - 4) - terrain(x, z + 4), h = Math.hypot(nx, 8, nz); N[3 * i] = nx / h; N[3 * i + 1] = 8 / h; N[3 * i + 2] = nz / h; V[2 * i] = x / UVS[l]; V[2 * i + 1] = -z / UVS[l]; }
      g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setAttribute('uv', new T.BufferAttribute(V, 2)); g.setIndex(new T.BufferAttribute(ix, 1)); if (l < 3) addSurf(l, X, Z, ix);
    } else {
      const P = [], N = [], lo = l === 5 ? -.01 : -.1, hi = .12; for (let i = 0; i < nv; i += 2) { const ax = q[2 * i] / 100, az = q[2 * i + 1] / 100, bx = q[2 * i + 2] / 100, bz = q[2 * i + 3] / 100, ya = terrain(cx + ax, cz + az), yb = terrain(cx + bx, cz + bz), L = Math.hypot(bx - ax, bz - az) || 1, nx = -(bz - az) / L, nz = (bx - ax) / L; P.push(ax, ya + lo, az, bx, yb + lo, bz, bx, yb + hi, bz, ax, ya + lo, az, bx, yb + hi, bz, ax, ya + hi, az); for (let k = 0; k < 6; k++) N.push(nx, 0, nz); }
      g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(N, 3));
    }
    const m = new T.Mesh(g, l < 5 ? mats[l] : kerbM); m.position.set(cx, 0, cz); m.receiveShadow = l !== 4; m.matrixAutoUpdate = false; m.updateMatrix(); scene.add(m); tile(m, cx, cz, l === 0 || l === 4 ? 2.4 : l === 1 ? 1.3 : l === 3 ? .8 : .6); if (++cnt % 250 === 0) await prog('Žemė ir keliai', .3 + cnt / 9000);
  }
  // reljefas
  const gm = vary(pbr('grass', { roughness: 1, vertexColors: true }), .35, 0), K = 12;
  for (let a = 0; a < M.nx; a += K) for (let b = 0; b < M.nz; b += K) {
    const w = Math.min(K, M.nx - a), h = Math.min(K, M.nz - b), P = [], N = [], V = [], C = [], I = [];
    for (let j = 0; j <= h; j++) for (let i = 0; i <= w; i++) { const x = M.gx0 + (a + i) * M.cell, z = M.gz0 + (b + j) * M.cell; P.push(x, terrain(x, z) - .06, z); const nx = terrain(x - 20, z) - terrain(x + 20, z), nz = terrain(x, z - 20) - terrain(x, z + 20), l = Math.hypot(nx, 40, nz); N.push(nx / l, 40 / l, nz / l); V.push(x / 4, -z / 4); const s = Math.sin(x * .013) * Math.cos(z * .017) * .06; C.push(.86 + s, .9 + s, .78 + s); }
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const p = j * (w + 1) + i, q = p + w + 1; I.push(p, q, p + 1, p + 1, q, q + 1); }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(N, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(V, 2)); g.setAttribute('color', new T.Float32BufferAttribute(C, 3)); g.setIndex(I); const m = new T.Mesh(g, gm); m.receiveShadow = true; scene.add(m);
  }
  decks(mats, kerbM); await prog('Pastatai', .6); buildings(); await prog('Medžiai ir ženklai', .72); await props(prog); skyInit();
}
function decks(mats, km) {
  for (const e of E) if (e.br) { const n = Math.ceil(e.len / 4), W = e.w / 2, P = [], V = [], I = [], P2 = [], I2 = []; const q = {}, rail = new T.MeshStandardMaterial({ color: 0x8d959b, metalness: .6, roughness: .5, side: T.DoubleSide });
    for (let i = 0; i <= n; i++) { const s = e.len * i / n; pos(e, s, 1, 0, q); const y = roadY(e, s, q.x, q.z) + .02, rx = -Math.sin(q.a), rz = Math.cos(q.a); for (const o of [-W, W]) { P.push(q.x + rx * o, y, q.z + rz * o); V.push((q.x + rx * o) / 4, -(q.z + rz * o) / 4); } for (const [o, h] of [[-W - 1.2, 1], [-W - 1.2, .1], [-W, .1], [-W - 1.2, -1], [W + 1.2, -1], [W, .1], [W + 1.2, .1], [W + 1.2, 1]]) P2.push(q.x + rx * o, y + h, q.z + rz * o); if (i < n) { const a = i * 2; I.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); const b = i * 8; for (let k = 0; k < 7; k++) I2.push(b + k, b + k + 8, b + k + 1, b + k + 1, b + k + 8, b + k + 9); } }
    const mk = (p, v, ix, m) => { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(p, 3)); if (v) g.setAttribute('uv', new T.Float32BufferAttribute(v, 2)); g.setIndex(ix); g.computeVertexNormals(); const x = new T.Mesh(g, m); x.castShadow = x.receiveShadow = true; scene.add(x); }; const top = mats[0]; mk(P, V, I.map((v, i) => I[i - i % 3 + [0, 2, 1][i % 3]]), top); mk(P2, null, I2, rail);
    // linijos ant tilto
    const LM = []; const LI = []; for (let s = 2; s < e.len - 4; s += 9) for (const off of e.o ? [-W + e.lw + .25] : [0]) { const b = LM.length / 3; for (const ss of [s, s + 3]) { pos(e, ss, 1, off, q); const y = roadY(e, ss, q.x, q.z) + .035, rx = -Math.sin(q.a) * .07, rz = Math.cos(q.a) * .07; LM.push(q.x - rx, y, q.z - rz, q.x + rx, y, q.z + rz); } LI.push(b, b + 1, b + 2, b + 1, b + 3, b + 2); } if (LI.length) { const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(LM, 3)); g.setIndex(LI); g.computeVertexNormals(); scene.add(new T.Mesh(g, new T.MeshStandardMaterial({ color: 0xe9e9e4, side: T.DoubleSide }))); } }
}
export const solid = (x, z, r, kind, poly) => { const k = Math.floor(x / SC) + ',' + Math.floor(z / SC); let g = solids.get(k); if (!g) solids.set(k, g = []); g.push({ x, z, r, kind, poly }); };
export function solidsNear(x, z) { const r = [], a = Math.floor(x / SC), b = Math.floor(z / SC); for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) { const g = solids.get((a + i) + ',' + (b + j)); if (g) r.push(...g); } return r; }
export const facades = [], glow = [];
function buildings() {
  const ST = ['panel', 'brick_white', 'brick_red', 'plaster_yellow', 'plaster_grey', 'wood', 'retail', 'industrial'], fm = {}; for (const s of ST) { fm[s] = pbr('facade_' + s, { emissiveMap: tex('facade_' + s + '_e.webp', 1), emissive: 0xffd9a0, emissiveIntensity: 0, envMapIntensity: 1.1, vertexColors: true }); windows(fm[s]); facades.push(fm[s]); }
  const rt = pbr('roof_tile', { roughness: .85, side: T.DoubleSide, vertexColors: true }, false), rm = pbr('roof_metal', { roughness: .5, metalness: .3, side: T.DoubleSide, vertexColors: true }, false), rb = pbr('roof_bitumen', { roughness: .95, vertexColors: true }, false), B = new Map();
  const bin = (t, k) => { const q = t + '|' + k; let b = B.get(q); if (!b) B.set(q, b = { p: [], n: [], u: [], c: [] }); return b; };
  const tri = (b, A, C, D, ua, uc, ud, col) => { const x1 = C[0] - A[0], y1 = C[1] - A[1], z1 = C[2] - A[2], x2 = D[0] - A[0], y2 = D[1] - A[1], z2 = D[2] - A[2]; let nx = y1 * z2 - z1 * y2, ny = z1 * x2 - x1 * z2, nz = x1 * y2 - y1 * x2; const l = Math.hypot(nx, ny, nz) || 1; for (const v of [A, C, D]) { b.p.push(...v); b.n.push(nx / l, ny / l, nz / l); b.c.push(...col); } b.u.push(...ua, ...uc, ...ud); };
  for (const [p, h, st, rc, hs, , rt2] of M.buildings) {
    let cx = 0, cz = 0, y0 = 1e9, y1 = -1e9; const n = p.length / 2; for (let i = 0; i < n; i++) { cx += p[2 * i]; cz += p[2 * i + 1]; const t = terrain(p[2 * i], p[2 * i + 1]); y0 = Math.min(y0, t); y1 = Math.max(y1, t); } cx /= n; cz /= n; const t = Math.floor((cx - M.gx0) / 200) + '_' + Math.floor((cz - M.gz0) / 200), b = bin(t, st), k = .86 + (hs % 17) / 17 * .22, tw = (hs % 7 - 3) * .012, col = [k + tw, k, k - tw];
    let eave = h, rh = 0; if (rc) { const w = Math.min(Math.hypot(rc[2] - rc[0], rc[3] - rc[1]), Math.hypot(rc[4] - rc[2], rc[5] - rc[3])); rh = clamp(w * (.32 + hs % 5 * .05), 1.2, 4.2); eave = Math.max(2.8, h - rh * .55); }
    const fl = Math.max(1, Math.round(eave / 3)), top = y1 + eave, base = y0 - .3; let ar = 0; for (let i = 0; i < n; i++) { const j = (i + 1) % n; ar += p[2 * i] * p[2 * j + 1] - p[2 * j] * p[2 * i + 1]; }
    for (let i = 0; i < n; i++) { let j = (i + 1) % n, a = i; if (ar < 0) [a, j] = [j, a]; const ax = p[2 * a], az = p[2 * a + 1], bx = p[2 * j], bz = p[2 * j + 1], L = Math.hypot(bx - ax, bz - az); if (L < .1) continue; let u0, u1; if (L < 2) { u0 = 0; u1 = .02; } else { const nb = Math.max(1, Math.round(L / 3.2)); u0 = ((hs + i * 3) % 4) / 4; u1 = u0 + nb / 4; } const v0 = -(y1 + .0 - base) / 3, v1 = fl, g = [ax, y1, az], gg = [bx, y1, bz], tA = [ax, top, az], tB = [bx, top, bz], bA = [ax, base, az], bB = [bx, base, bz];
      tri(b, g, tA, gg, [u0, 0], [u0, v1], [u1, 0], col); tri(b, gg, tA, tB, [u1, 0], [u0, v1], [u1, v1], col); const d = [.42, .41, .4]; const w = [0.004, .02]; if (y1 - base > .05) { tri(b, bA, g, bB, w, w, w, d); tri(b, bB, g, gg, w, w, w, d); } }
    if (rc) {
      let c = [[rc[0], rc[1]], [rc[2], rc[3]], [rc[4], rc[5]], [rc[6], rc[7]]]; if (Math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1]) < Math.hypot(c[2][0] - c[1][0], c[2][1] - c[1][1])) c = [c[1], c[2], c[3], c[0]]; const L = Math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1]), W = Math.hypot(c[2][0] - c[1][0], c[2][1] - c[1][1]), ux = (c[1][0] - c[0][0]) / L, uz = (c[1][1] - c[0][1]) / L, vx = (c[3][0] - c[0][0]) / W, vz = (c[3][1] - c[0][1]) / W, ov = .45, slope = rh / (W / 2), pt = (s, w, y) => [c[0][0] + ux * s + vx * w, y, c[0][1] + uz * s + vz * w], r = bin(t, hs % 3 ? 'roof_tile' : 'roof_metal'), yo = top - ov * slope, yr = top + rh, sl = Math.hypot(W / 2 + ov, rh + ov * slope) / 3, kk = hs % 3 ? [k, k * .95, k * .92] : [[.45, .5, .52], [.5, .3, .25], [.32, .42, .36]][hs % 3 + (hs >> 3) % 3] || [k, k, k];
      const hip = rt2 === 2, hi = hip ? Math.min(W / 2, L / 2 - .05) : -ov, A = pt(-ov, -ov, yo), B1 = pt(L + ov, -ov, yo), C = pt(L - hi, W / 2, yr), D = pt(hi, W / 2, yr), A2 = pt(-ov, W + ov, yo), B2 = pt(L + ov, W + ov, yo), ul = L / 3; tri(r, A, D, B1, [0, 0], [0, sl], [ul, 0], kk); tri(r, B1, D, C, [ul, 0], [0, sl], [ul, sl], kk); tri(r, A2, B2, D, [0, 0], [ul, 0], [0, sl], kk); tri(r, B2, C, D, [ul, 0], [ul, sl], [0, sl], kk);
      if (hip) { tri(r, A, A2, D, [0, 0], [W / 3, 0], [W / 6, sl], kk); tri(r, B1, C, B2, [0, 0], [W / 6, sl], [W / 3, 0], kk); } const w = [.004, .5]; if (!hip) for (const s of [0, L]) { const a = pt(s, 0, top), q = pt(s, W, top), m = pt(s, W / 2, yr - .02); tri(b, a, m, q, w, w, w, col); tri(b, q, m, a, w, w, w, col); }
      if (hs % 2) { const q = pt(L * .3, W * .42, yr - .4), s = .28; box(bin(t, 'brick_red'), q[0], q[1], q[2], s, 1.3, tri, [.8, .75, .7]); }
    } else {
      const sh = []; for (let i = 0; i < n; i++) sh.push(new T.Vector2(p[2 * i], p[2 * i + 1])); const f = T.ShapeUtils.triangulateShape(sh, []), r = bin(t, 'roof_bitumen'); for (const q of f) { const g = q.map(i => [sh[i].x, top - .01, sh[i].y]), uv = q.map(i => [sh[i].x / 3, sh[i].y / 3]); const cr = (g[1][0] - g[0][0]) * (g[2][2] - g[0][2]) - (g[1][2] - g[0][2]) * (g[2][0] - g[0][0]); cr < 0 ? tri(r, g[0], g[1], g[2], uv[0], uv[1], uv[2], [k, k, k]) : tri(r, g[0], g[2], g[1], uv[0], uv[2], uv[1], [k, k, k]); }
      if (h > 11) for (let q = 0; q < 1 + n % 3; q++) { const a = (hs * (q + 3)) % n, x = cx + (p[2 * a] - cx) * .4, z = cz + (p[2 * a + 1] - cz) * .4; box(b, x, top, z, 1.6, 2.2, tri, col, [.004, .02]); }
    }
    const poly = []; for (let i = 0; i < n; i++) poly.push([p[2 * i], p[2 * i + 1]]); const seen = new Set(); for (let i = 0; i < n; i++) { const a = poly[i], c = poly[(i + 1) % n], L = Math.hypot(c[0] - a[0], c[1] - a[1]); for (let s = 0; s <= L + 9; s += 10) { const f = Math.min(1, s / L), x = a[0] + (c[0] - a[0]) * f, z = a[1] + (c[1] - a[1]) * f, k = Math.floor(x / SC) + ',' + Math.floor(z / SC); if (!seen.has(k)) { seen.add(k); solid(x, z, 0, 'pastatas', poly); } } }
  }
  for (const [k, b] of B) { const s = k.split('|')[1], g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(b.p, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(b.n, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(b.u, 2)); g.setAttribute('color', new T.Float32BufferAttribute(b.c, 3)); const m = new T.Mesh(g, fm[s] || { roof_tile: rt, roof_metal: rm, roof_bitumen: rb }[s]); m.castShadow = m.receiveShadow = true; m.matrixAutoUpdate = false; scene.add(m); const [tx, tz] = k.split('|')[0].split('_').map(Number); tile(m, M.gx0 + tx * 200 + 100, M.gz0 + tz * 200 + 100, 2.2); }
}
function box(b, x, y, z, s, h, tri, col, w = [.1, .1]) { const c = [[x - s, z - s], [x + s, z - s], [x + s, z + s], [x - s, z + s]]; for (let i = 0; i < 4; i++) { const a = c[i], d = c[(i + 1) % 4], A = [a[0], y - .5, a[1]], B = [d[0], y - .5, d[1]], C = [a[0], y + h, a[1]], D = [d[0], y + h, d[1]]; const u = (p, q) => w[1] < .05 ? w : [p, q]; tri(b, A, C, B, u(0, 0), u(0, .4), u(.06, 0), col); tri(b, B, C, D, u(.06, 0), u(0, .4), u(.06, .4), col); } const q = c.map(v => [v[0], y + h, v[1]]); tri(b, q[0], q[2], q[1], w, w, w, col); tri(b, q[0], q[3], q[2], w, w, w, col); }

// Barstomi objektai: artimi pilni, tolimi supaprastinti
export class Scatter {
  constructor(near, far, items, rn, rf, cap, shadow = true) { this.items = items; this.rn = rn; this.rf = rf; this.g = new Map(); items.forEach(it => { const k = Math.floor(it.x / 80) + ',' + Math.floor(it.z / 80); let q = this.g.get(k); if (!q) this.g.set(k, q = []); q.push(it); });
    const mk = (parts, n, sh) => parts.map(({ geometry, material }) => { const m = new T.InstancedMesh(geometry, material, n); m.count = 0; m.frustumCulled = false; m.castShadow = sh; m.receiveShadow = sh; scene.add(m); return m; }); this.N = mk(near, cap, shadow); this.F = far ? mk(far, 6000, false) : []; this.cap = cap; }
  put(A, i, it) { for (const m of A) { m.setMatrixAt(i, it.m); if (it.c) m.setColorAt(i, m.material.name === 'paint' ? it.c : WHITE); } }
  update(cx, cz, dx, dz) {
    let n = 0, f = 0; const R = this.F.length ? this.rf : this.rn, c = Math.ceil(R / 80), a = Math.floor(cx / 80), b = Math.floor(cz / 80), cand = [];
    for (let i = -c; i <= c; i++) for (let j = -c; j <= c; j++) { const q = this.g.get((a + i) + ',' + (b + j)); if (!q) continue; for (const it of q) { const x = it.x - cx, z = it.z - cz, d = x * x + z * z; if (d > R * R || (d > 3600 && x * dx + z * dz < -.35 * Math.sqrt(d))) continue; if (d < this.rn * this.rn) cand.push([d, it]); else if (this.F.length && f < 6000) { this.put(this.F, f++, it); } } }
    cand.sort((p, q) => p[0] - q[0]); for (const [, it] of cand) { if (n < this.cap) { this.put(this.N, n++, it); } else if (this.F.length && f < 6000) { this.put(this.F, f++, it); } }
    for (const m of this.N) { m.count = n; m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true; } for (const m of this.F) { m.count = f; m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true; }
  }
}
export const mat = (x, y, z, r, s = 1, sy) => new T.Matrix4().compose(new T.Vector3(x, y, z), new T.Quaternion().setFromAxisAngle(Y, r), new T.Vector3(s, sy || s, s));
export function parts(root) { const o = []; if (!root) return o; root.updateWorldMatrix(true, true); const inv = root.matrixWorld.clone().invert(); root.traverse(c => { if (c.isMesh) { const g = c.geometry.clone(); g.applyMatrix4(inv.clone().multiply(c.matrixWorld)); o.push({ geometry: g, material: c.material, name: c.name }); } }); return o; }
export const scat = []; export const sigs = [];
async function props(prog) {
  const P = lib.props, get = n => P.getObjectByName(n), T4 = ['tree_linden', 'tree_birch', 'tree_maple', 'tree_spruce'];
  P.traverse(c => { if (c.isMesh) for (const m of [].concat(c.material)) { if (m.map && (m.alphaTest > 0 || m.transparent) && /leaf|lod|impost|needle/i.test(m.name + c.name)) { m.transparent = false; m.alphaTest = m.alphaTest || .4; m.side = T.DoubleSide; leaf(m, U); } } });
  const tr = [[], [], [], []], t = M.trees; for (let i = 0; i < t.length; i += 4) { const x = t[i], z = t[i + 1], s = t[i + 3], it = { x, z, m: mat(x, terrain(x, z) - .1, z, x * 7.1 + z, s, s * (.92 + (Math.abs(x * 13.7) % 1) * .2)) }; tr[t[i + 2]].push(it); solid(x, z, .28 * s, 'medis'); }
  T4.forEach((n, i) => scat.push(new Scatter(parts(get(n)), parts(get(n + '_lod')), tr[i], lib.q.tree, lib.q.far, lib.q.trees)));
  scat.push(new Scatter(parts(get('street_lamp')), null, M.lamps.map(([x, z, a]) => { solid(x, z, .12, 'stulpas'); return { x, z, m: mat(x, terrain(x, z) + .1, z, -a) }; }), 260, 0, 500));
  const seat = []; for (const [x, z, a] of M.stops) { seat.push({ x, z, m: mat(x, terrain(x, z) + .12, z, -a) }); solid(x, z, .9, 'stotelė'); } scat.push(new Scatter(parts(get('bus_shelter')), null, seat, 220, 0, 30));
  // ženklai
  const by = {}, posts = []; const seenS = [];
  const add = (k, x, y, z, a) => (by[k] ||= []).push(mat(x + Math.cos(a) * -.06, y, z + Math.sin(a) * -.06, Math.PI / 2 - a + Math.PI));
  for (const [x, z, a, ks] of M.signs) { const y = terrain(x, z) + .1; posts.push({ x, z, m: mat(x, y, z, 0) }); solid(x, z, .06, 'ženklas'); ks.forEach((k, i) => add(k, x, y + 2.25 + (ks.length - 1 - i) * .72, z, a)); }
  for (const [x, z, a, n] of M.stops) { const o = 3.2, X = x - Math.cos(a) * o + Math.sin(a) * 1.3, Z = z - Math.sin(a) * o - Math.cos(a) * 1.3, y = terrain(X, Z) + .1; posts.push({ x: X, z: Z, m: mat(X, y, Z, 0) }); add('bus_stop', X, y + 2.25, Z, a); }
  scat.push(new Scatter(parts(get('sign_post')), null, posts, 160, 0, 300)); const pl = new T.PlaneGeometry(.72, .72);
  for (const k in by) { if (!lib.signs[k]) continue; const tx = TL.load(`assets/tex/signs/${lib.signs[k] || k + '.png'}`); tx.colorSpace = T.SRGBColorSpace; tx.anisotropy = 8; for (const s of [T.FrontSide, T.BackSide]) { const m = new T.InstancedMesh(pl, new T.MeshStandardMaterial({ map: tx, alphaTest: .5, side: s, roughness: .45, color: s === T.BackSide ? 0x333638 : 0xffffff, emissive: s === T.BackSide ? 0 : 0xffffff, emissiveMap: s === T.BackSide ? null : tx, emissiveIntensity: .08 }), by[k].length); by[k].forEach((q, i) => m.setMatrixAt(i, q)); m.computeBoundingSphere(); m.castShadow = s === T.FrontSide; scene.add(m); } }
  // šviesoforai
  { // žibintų šviesos dėmės vakare
    const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'), g = x.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, 'rgba(255,205,140,1)'); g.addColorStop(.35, 'rgba(255,190,120,.45)'); g.addColorStop(1, 'rgba(255,170,90,0)'); x.fillStyle = g; x.fillRect(0, 0, 128, 128); const pg = new T.PlaneGeometry(17, 13); pg.rotateX(-Math.PI / 2); const pm2 = new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, opacity: .2, depthWrite: false, blending: T.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3 }), gg = new T.PlaneGeometry(1.5, 1.5), gm2 = new T.MeshBasicMaterial({ map: pm2.map, transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide, color: 0xffe0b0 }), gg2 = gg.clone(); gg2.rotateY(Math.PI / 2);
    const it = [], ig = []; for (const [X, Z, a] of M.lamps) { const x1 = X + Math.cos(a) * 1.6, z1 = Z + Math.sin(a) * 1.6; it.push({ x: x1, z: z1, m: mat(x1, terrain(x1, z1) + .14, z1, -a) }); ig.push({ x: x1, z: z1, m: mat(x1, terrain(X, Z) + 7.75, z1, 0) }); }
    for (const s of [new Scatter([{ geometry: pg, material: pm2 }], null, it, 240, 0, 260, false), new Scatter([{ geometry: gg, material: gm2 }, { geometry: gg2, material: gm2 }], null, ig, 260, 0, 260, false)]) { scat.push(s); glow.push(...s.N); }
  }
  const sp = get('signal_pole'); for (const [x, z, a, id, ei, side] of M.poles) { const o = sp.clone(), X = x + Math.cos(a) * 2.2, Z = z + Math.sin(a) * 2.2; o.position.set(X, terrain(X, Z) + .1, Z); o.rotation.y = Math.PI / 2 - a; const L = {}; o.traverse(c => { if (c.isMesh) { c.castShadow = true; const m = c.material.name || ''; for (const k of ['red', 'yellow', 'green']) if (m === 'lamp_' + k) { c.material = c.material.clone(); c.material.emissive.set({ red: 0xff1a08, yellow: 0xffa200, green: 0x12ff5a }[k]); L[k] = c.material; } } }); scene.add(o); solid(X, Z, .12, 'šviesoforas'); sigs.push({ o, L, e: E[ei], d: side === 'b' ? 1 : -1 }); }
  // suoliukai prie stotelių, gyvatvorės – smulkmenos
}
export function updateSignals(t, cam) { for (const s of sigs) { if (Math.abs(s.o.position.x - cam.x) + Math.abs(s.o.position.z - cam.z) > 500) continue; const c = signal(s.e, s.d, t), on = (m, v) => { if (m) { m.emissiveIntensity = v ? 6 : .02; m.color.setScalar(v ? .6 : .12); } }; on(s.L.red, c === 'r' || c === 'ry'); on(s.L.yellow, c === 'y' || c === 'ry'); on(s.L.green, c === 'g'); } }
export const tiles = []; const tile = (m, x, z, r) => tiles.push([m, x, z, r]);
let lx = 1e9, lz = 0, la = 0; export function updateScatter(c, a, force) { if (!force && Math.hypot(c.x - lx, c.z - lz) < 7 && Math.abs(a - la) < .35) return; lx = c.x; lz = c.z; la = a; for (const [m, x, z, r] of tiles) m.visible = Math.hypot(x - c.x, z - c.z) < r * lib.q.far + 150; for (const s of scat) s.update(c.x, c.z, Math.cos(a), Math.sin(a)); }
// Dangus ir šviesa
export const WX = {
  clear: { el: 41, az: 205, sun: 4.6, hemi: .35, cov: .34, den: .45, ray: 1.1, exp: .66, fog: [0xb9cbdc, .00062], env: .75, col: 0xfff1dc },
  overcast: { el: 38, az: 190, sun: .9, hemi: 1.1, cov: .97, den: .95, ray: 2.2, exp: .62, fog: [0xb4bcc2, .0012], env: .95, col: 0xe8eef5 },
  rain: { el: 35, az: 190, sun: .45, hemi: .95, cov: 1, den: 1, ray: 2.6, exp: .54, fog: [0x8b959c, .0026], env: .95, col: 0xdde6ee, wet: 1, cap: 1.5, gain: .62 },
  evening: { el: 7, az: 262, sun: 3.2, hemi: .75, cov: .42, den: .5, ray: 2.4, exp: 1.0, fog: [0xc9a78f, .0009], env: 1.15, col: 0xffb070, lamps: 1 }
};
export let sunDir = new T.Vector3();
function skyInit() {
  sky = new Sky(); sky.material.fragmentShader = sky.material.fragmentShader.replace('#include <tonemapping_fragment>', 'gl_FragColor.rgb=uGain*min(gl_FragColor.rgb,vec3(uCap));\n#include <tonemapping_fragment>'); sky.material.fragmentShader = 'uniform float uCap,uGain;\n' + sky.material.fragmentShader; sky.material.uniforms.uCap = { value: 2.6 }; sky.material.uniforms.uGain = { value: 1 }; sky.scale.setScalar(9000); scene.add(sky); sun = new T.DirectionalLight(0xffffff, 3); sun.castShadow = true; const s = sun.shadow; s.mapSize.set(lib.q.sh, lib.q.sh); const r = lib.q.shR; Object.assign(s.camera, { left: -r, right: r, top: r, bottom: -r, near: 1, far: 600 }); s.bias = -.00025; s.normalBias = .035; scene.add(sun, sun.target); hemi = new T.HemisphereLight(0xcfe2ff, 0x7c8060, .5); scene.add(hemi); pm = new T.PMREMGenerator(R);
}
let envRT; export let wx = 'clear';
export function setWeather(n) {
  wx = n; const w = WX[n], u = sky.material.uniforms, e = w.el * Math.PI / 180, a = (w.az - 90) * Math.PI / 180; sunDir.set(Math.cos(e) * Math.cos(a), Math.sin(e), Math.cos(e) * Math.sin(a)); u.sunPosition.value.copy(sunDir); u.rayleigh.value = w.ray; u.cloudCoverage.value = w.cov; u.cloudDensity.value = w.den; u.mieCoefficient.value = .004; u.uCap.value = w.cap || 2.6; u.uGain.value = w.gain || 1;
  sun.intensity = w.sun; sun.color.set(w.col); hemi.intensity = w.hemi; scene.fog = new T.FogExp2(w.fog[0], w.fog[1]); R.toneMappingExposure = w.exp; U.wet.value = w.wet || 0; for (const f of facades) f.emissiveIntensity = w.lamps ? 1.1 : 0; night.value = w.lamps ? 1 : 0; for (const g of glow) g.visible = !!w.lamps;
  const s2 = new T.Scene(), p = sky.parent; u.showSunDisc.value = 0; s2.add(sky); const g = new T.Mesh(new T.CircleGeometry(4000, 24), new T.MeshBasicMaterial({ color: n === 'evening' ? 0x4a4038 : 0x5b6050 })); g.rotation.x = -Math.PI / 2; g.position.y = -30; s2.add(g); envRT?.dispose(); envRT = pm.fromScene(s2, .02, .1, 12000); scene.environment = envRT.texture; scene.environmentIntensity = w.env; u.showSunDisc.value = 1; scene.add(sky);
}
export function followSun(x, y, z, a) { const f = lib.q.shR * .6, r = lib.q.shR * 2 / lib.q.sh, X = Math.round((x + Math.cos(a) * f) / (r * 8)) * r * 8, Z = Math.round((z + Math.sin(a) * f) / (r * 8)) * r * 8; sun.target.position.set(X, y, Z); sun.position.set(X, y, Z).addScaledVector(sunDir, 300); sky.position.set(x, 0, z); sky.material.uniforms.time.value = U.time.value; }
export async function loadAssets(prog) {
  if (!/^(localhost|127\.)/.test(location.hostname)) try { window.createImageBitmap = undefined; } catch { }
  const L = new GLTFLoader(), js = async u => (await fetch(u)).json(), g = (u, a, b, n) => new Promise((ok, no) => L.load(u, r => ok(r.scene), p => prog(n, a), no)); prog('Kauno žemėlapis', .02);
  const [m, q, r, s, c, p] = await Promise.all([js('assets/map.json'), js('assets/questions.json'), js('assets/rules.json'), js('assets/tex/signs/index.json').catch(() => ({})), g('assets/cars.glb', .12, .2, 'Automobiliai'), g('assets/props.glb', .2, .25, 'Gatvės detalės')]); Object.assign(lib, { map: m, questions: q, rules: r, cars: c, props: p, signs: {} }); for (const f in s) lib.signs[f.replace('.png', '')] = f.includes('.') ? f : f + '.png';
}
