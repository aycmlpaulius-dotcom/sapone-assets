// Automobilio fizika: 2 ašių dinaminis modelis + variklis, sankaba, dėžė, stabdžiai, pakaba.
// Skaičių šaltiniai: docs/TYRIMAS_FIZIKA.md. Testas: node tools/test_physics.mjs
// Kryptys: x pirmyn, +z dešinėn; steer, wr, ay > 0 = dešinėn; pitch, bp > 0 = priekis aukštyn; roll > 0 = kairė pusė aukščiau.
// br > 0 sukant dešinėn (kėbulas virsta į kairę, į posūkio išorę), t. y. br ženklas priešingas roll.
import { clamp, lerp, roadY, terrain, surface } from './nav.js';

// m masė su vairuotoju, wf priekio svorio dalis, h svorio centro aukštis, r riedėjimo spindulys, tc posūkio skersmuo tarp bortelių,
// T/t0 didžiausias momentas ir nuo kokių sūkių, P galia (W), cda oro pasipriešinimas, sr vairo santykis, drv varomoji ašis (priekio dalis)
export const SPEC = {
  golf: { name: 'Volkswagen Golf 8', m: 1380, wb: 2.636, L: 4.284, W: 1.789, tr: 1.54, r: .312, wf: .6, h: .54, tc: 10.9, T: 200, t0: 1400, P: 96e3, red: 6200, idle: 800, cda: .62, sr: 14.6, drv: 1, gr: [4.11, 2.12, 1.36, .97, .77, .63], rr: 4.0, fd: 3.39 },
  bmw3: { name: 'BMW 3 serija', m: 1535, wb: 2.851, L: 4.709, W: 1.827, tr: 1.597, r: .32, wf: .5, h: .52, tc: 11.4, T: 300, t0: 1350, P: 135e3, red: 6500, idle: 750, cda: .56, sr: 14.1, drv: 0, gr: [5.25, 3.36, 2.172, 1.72, 1.316, 1, .822, .64], rr: 3.712, fd: 2.813 },
  cclass: { name: 'Mercedes-Benz C klasė', m: 1650, wb: 2.865, L: 4.751, W: 1.82, tr: 1.59, r: .322, wf: .52, h: .53, tc: 11.1, T: 300, t0: 1800, P: 150e3, red: 6200, idle: 750, cda: .54, sr: 14.5, drv: 0, gr: [5.354, 3.243, 2.252, 1.636, 1.211, 1, .865, .717, .601], rr: 4.798, fd: 2.65 },
  rs6: { name: 'Audi RS6 Avant', m: 2150, wb: 2.93, L: 4.995, W: 1.95, tr: 1.66, r: .353, wf: .55, h: .56, tc: 12.1, T: 800, t0: 2050, P: 441e3, red: 6700, idle: 700, cda: .86, sr: 13.3, drv: .4, gr: [4.714, 3.143, 2.106, 1.667, 1.285, 1, .839, .667], rr: 3.317, fd: 3.204 }
};
// Rato pasukimo riba apskaičiuojama taip, kad išorinis priekinis ratas brėžtų gamyklinį posūkio skersmenį.
for (const S of Object.values(SPEC)) S.steer = Math.atan(S.wb / (Math.sqrt(S.tc * S.tc / 4 - S.wb * S.wb) - S.tr / 2));

const G = 9.81, RPM = 60 / (2 * Math.PI), H = 1 / 240; // H: vidinis žingsnis
const IE = .17;                                        // variklio + smagračio inercija, kg·m²
const BITE0 = .3, BITE1 = .95;                         // sankabos „kibimo“ zona (0 = pedalas ant grindų, 1 = atleistas)
const MU = { dry: 1, wet: .68, grass: .5 }, CF = 15, CR = 21; // sukibimas; šoninis standumas vienam N apkrovos (1/rad)
const smooth = (x, a, b) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
// Fiala „šepetėlio“ padanga: C standumas, Fm riba, t = tan(slydimo kampo)
const brush = (C, Fm, t) => { if (Fm < 1) return 0; const u = Math.min(C * Math.abs(t) / (3 * Fm), 1); return -Math.sign(t) * Fm * u * (3 - 3 * u + u * u); };

export class Car {
  constructor(id, manual) { this.id = id; this.S = SPEC[id]; this.manual = manual; this.reset(0, 0, 0); }
  reset(x, z, yaw) {
    Object.assign(this, { x, z, yaw, v: 0, vy: 0, wr: 0, steer: 0, sw: 0, thr: 0, brk: 0, clu: 1, hand: 1, gear: this.manual ? 0 : 'P', ag: 0, rpm: 0, on: false, starter: 0,
      y: 0, pitch: 0, roll: 0, bp: 0, br: 0, bh: 0, bpv: 0, brv: 0, bhv: 0, spin: 0, ax: 0, ay: 0, edge: null, es: 0, stalls: 0, wheels: [], surf: [0, 0, 0, 0], odo: 0, back: 0,
      grade: 0, ratio: 0, bump: 0, st: 0, lk: 0, ii: 0, boost: 0, bpr: 0, esp: 0, kh: null });
    this.settle(1);
  }
  start() {
    if (this.on) return 'on';
    if (!this.manual && this.gear !== 'P' && this.gear !== 'N') return 'gear';
    if (this.manual && this.gear !== 0 && this.clu > .3) return 'gear';
    this.on = true; this.rpm = 1100; this.starter = .4; this.ii = 0; return 'ok';
  }
  stop() { this.on = false; }
  shift(d) {
    if (this.manual) {
      const g = clamp((this.gear === 'R' ? -1 : this.gear) + d, -1, this.S.gr.length > 6 ? 6 : this.S.gr.length);
      if ((this.clu > .35 && g !== 0) || (g === -1 && this.v > 1)) return false;
      this.gear = g === -1 ? 'R' : g; return true;
    }
    const o = ['P', 'R', 'N', 'D'], n = o[clamp(o.indexOf(this.gear) + d, 0, 3)];
    if (this.brk < .1 && this.gear === 'P') return false;
    if ((n === 'R' && this.v > 1) || (n === 'D' && this.v < -1) || (n === 'P' && Math.abs(this.v) > .5)) return false;
    this.gear = n; if (n === 'D') this.ag = 0; return true;
  }
  // Pilnos apkrovos momentas: kyla iki t0, plokščias, toliau riboja galia
  torque(rpm) { const S = this.S; return rpm > S.red ? 0 : Math.min(S.T * lerp(.55, 1, smooth(rpm, 500, S.t0)), S.P / Math.max(rpm / RPM, 60)); }
  fwd() { return [Math.cos(this.yaw), Math.sin(this.yaw)]; }

  step(dt, inp) {
    if (!(dt > 0)) return;
    dt = Math.min(dt, .1); const S = this.S, n = Math.ceil(dt / H - 1e-6), h = dt / n;
    this.thr = clamp(+inp.thr || 0, 0, 1); this.brk = clamp(+inp.brk || 0, 0, 1); this.hand = clamp(+inp.hand || 0, 0, 1);
    this.clIn = this.manual ? 1 - clamp(+inp.clutch || 0, 0, 1) : 1;
    const [c, s] = this.fwd(), e = S.wb / 2; // nuolydis ir danga imami kartą per kadrą
    this.grade = clamp((this.gy(this.x + c * e, this.z + s * e) - this.gy(this.x - c * e, this.z - s * e)) / S.wb, -.35, .35);
    this.off = this.surf.filter(k => k === 9).length;
    this.mu = lerp(inp.wet ? MU.wet : MU.dry, inp.wet ? MU.grass * .8 : MU.grass, this.off / 4);
    for (let i = 0; i < n; i++) { this.steering(h, clamp(+inp.steer || 0, -1, 1), inp.wheel); this.sub(h); }
    this.settle(dt);
  }

  // Klaviatūra: riba ir greitis mažėja važiuojant greičiau, atleidus vairas grįžta tuo greičiau, kuo greičiau važiuoji.
  // Tikras vairas (inp.wheel = true): tiesinis santykis be mastelio, tik greita glotninimo riba.
  steering(h, u, wheel) {
    const S = this.S, v = Math.abs(this.v), lim = wheel ? S.steer : Math.min(S.steer, S.wb * 6.5 * this.mu / Math.max(v * v, 1) + .035);
    const back = Math.abs(u * lim) < Math.abs(this.steer) || u * this.steer < 0;
    const rate = wheel ? 3 : lim * (back ? .7 + 2 * Math.min(v / 5, 1) : 1.5);
    this.steer += clamp((u * lim - this.steer) * (wheel ? 1 - Math.exp(-h * 30) : 1 - Math.exp(-h * 14)), -rate * h, rate * h);
    this.sw = this.steer * S.sr;
  }

  gearRatio(h) {
    const S = this.S; if (this.gear === 'R') return -S.rr * S.fd;
    if (this.manual) return this.gear ? S.gr[this.gear - 1] * S.fd : 0;
    if (this.gear !== 'D') return 0;
    this.st -= h; const rp = Math.max(this.v, 0) / S.r * S.fd * RPM, g = S.gr, t = this.thr, up = 1750 + (S.red - 2000) * Math.pow(t, 1.6), dn = (this.ag === 1 ? 850 : 1050) + 1900 * t * t;
    if (this.st < 0) {
      if (this.ag < g.length - 1 && rp * g[this.ag] > up && rp * g[this.ag + 1] > 1080) { this.ag++; this.st = t > .7 ? .3 : .6; if (t < .7) this.lk = Math.min(this.lk, .3); }
      else if (this.ag > 0 && rp * g[this.ag] < dn && rp * g[this.ag - 1] < up * .9) { this.ag--; this.st = .3; if (t < .7) this.lk = 0; }
    }
    return g[this.ag] * S.fd;
  }

  // Variklio momentas: dujos su turbinos vėlavimu, variklio stabdymas, tuščios eigos reguliatorius (riboto stiprumo, todėl numetus sankabą užgęsta)
  engine(h) {
    const S = this.S, drag = S.T * .05 + this.rpm * S.T * 5e-5, t = this.thr * (.8 + .2 * this.thr) * (1 - .8 * this.esp), full = this.torque(this.rpm);
    this.boost += (t - this.boost) * (1 - Math.exp(-h / (t > this.boost ? clamp(500 / Math.max(this.rpm, 1), .1, .32) : .1)));
    const drive = Math.min(t, .5 * t + .5 * this.boost) * (full + drag) - drag, err = S.idle - this.rpm;
    this.ii = clamp(this.ii + err * h * S.T * .003, 0, .1 * S.T);
    return Math.max(drive, clamp(err * S.T * .0014 + this.ii, -drag, .34 * S.T));
  }

  sub(h) {
    const S = this.S, m = S.m, M = m * 1.04, ETA = this.manual ? .95 : .87, wb = S.wb, a = wb * (1 - S.wf), b = wb * S.wf, W = m * G, av = Math.abs(this.v);
    // Sankabos atleidimą riboja hidraulika, spaudimas momentinis
    this.clu = Math.min(this.clIn, this.clu + h * 9); this.starter = Math.max(0, this.starter - h);
    // Ašių apkrovos su persiskirstymu dėl pagreičio ir nuokalnės
    const dW = (m * this.ax + W * this.grade) * S.h / wb, Nf = clamp(W * b / wb - dW, W * .1, W * .9), Nr = W - Nf, mu = this.mu;
    // Stabdžiai: progresyvus pedalas, trumpas slėgio vėlavimas, ABS/EBD riba pagal ašies apkrovą
    this.bpr += (this.brk - this.bpr) * (1 - Math.exp(-h / .06));
    const roll = W * (.011 + .012 * this.off) + (this.gear === 'P' ? W * .6 : 0), hb = Math.min(this.hand * W * .3, mu * Nr * .9);
    const foot = Math.min(this.bpr * (.4 + .6 * this.bpr) * 11.5 * m, mu * W * .97);
    // Jėgos be trinties: įkalnė, oras
    const F = -W * this.grade / Math.hypot(1, this.grade) - .5 * 1.2 * S.cda * this.v * av;
    const R = this.gearRatio(h), k = R / S.r, wd = this.v * k; let we = this.rpm / RPM, T = 0, Bx = 0; this.ratio = R;
    // Variklio pusė: Te, cap = kiek momento gali perduoti sankaba (ir padangos)
    const Nd = S.drv * Nf + (1 - S.drv) * Nr, tyre = R ? mu * (S.drv === 1 ? Nf : S.drv === 0 ? Nr : Nd * 2) * .95 / Math.abs(k) / ETA : 0;
    let Te = this.on ? this.engine(h) : 0, cap = 0, conv = 0;
    if (R && this.manual) cap = 1.7 * S.T * Math.pow(clamp((this.clu - BITE0) / (BITE1 - BITE0), 0, 1), 2.2);
    else if (R && this.on) {
      const wt = wd * RPM; // hidrotransformatorius + blokavimo sankaba
      this.lk = clamp(this.lk + h * (wt > (this.lk > 0 ? 1000 : 1200) && (this.ag || this.thr > .1) ? (this.st > .15 ? -2 : 4) : -8), 0, 1); cap = 1.5 * S.T * this.lk * this.lk;
      const sr = wd / Math.max(we, 20), tr = 1 + .8 * clamp(1 - sr / .85, 0, 1), stall = S.T * Math.pow(this.rpm / 2500, 2), wi = this.rpm / S.idle;
      const creep = .6 * m / (Math.abs(k) * ETA * 1.8) * wi * wi, cp = lerp(Math.min(creep, stall), stall, clamp(this.thr * 5, 0, 1));
      const g = sr < 1 ? 1 - Math.pow(Math.max(sr, 0), 6) : -Math.min((sr - 1) * 3, 1);
      conv = clamp(cp * g * (1 - this.lk) * (g > 0 ? tr : 1), -tyre, tyre); Te -= conv / (g > 0 ? tr : 1);
    } else this.lk = 0;
    if (!this.on && R && this.manual) { Bx = Math.min(cap, S.T * .35) * Math.abs(k); cap = 0; } // užgesęs variklis su pavara stabdo
    cap = Math.min(cap, Math.max(0, tyre - Math.abs(conv)));
    if (cap && this.rpm > 1500 && Te > cap && this.clu > .9 && (this.manual || this.lk > .9)) Te = cap; // ASR
    // Minkštas sustojimas: paskutiniais cm/s švelnus pedalas atleidžiamas, bet niekada tiek, kad automobilis nesustotų
    const Fc = conv * k * ETA + F, soft = foot * (1 - .6 * (1 - this.bpr) * (1 - smooth(av, 0, 1.4)));
    const need = Math.max(0, Math.sign(this.v) * Fc) + .3 * m, hold = foot + hb + roll + Bx, B = Math.max(soft, Math.min(foot, need)) + hb + roll + Bx;
    const v0 = this.v; let v1 = 0, ayT = 0;
    // Trinties sankaba sprendžiama tiksliai: momentas, kuris per žingsnį suvienodintų greičius, apribotas cap (nėra virpėjimo)
    const Tst = clamp(we * IE / h + Te, -cap, cap);
    if (v0 === 0 && Math.abs(Tst * k * ETA + Fc) <= hold) T = Tst;
    else {
      const Fo = Fc - Math.sign(v0) * B;
      if (cap) T = clamp((we - wd + h * (Te / IE - k * Fo / M)) / (h * (1 / IE + k * k * ETA / M)), -cap, cap);
      v1 = v0 + h * (T * k * ETA + Fc) / M; const q = h * B / M; v1 = Math.abs(v1) <= q ? 0 : v1 - Math.sign(v1) * q;
    }
    if (this.on) {
      we = Math.max(0, we + h * (Te - T) / IE); this.rpm = we * RPM;
      if (this.rpm < 380 && this.starter <= 0) { this.on = false; this.stalls++; }
    } else this.rpm = Bx > 1 && av > .3 ? lerp(this.rpm, Math.max(wd, 0) * RPM, .1) : Math.max(0, this.rpm - h * 2500);

    // Šoninė dinamika; lėtai (ir atbulomis) ratai rieda be slydimo – kinematika
    const Fd = (T + conv) * k * ETA, br = Math.sign(v0) * (soft * (Nf / W) + roll * .5), bb = Math.sign(v0) * (soft * (Nr / W) + roll * .5 + hb);
    const side = (N, fx) => Math.sqrt(Math.max(.06 * mu * N * mu * N, mu * N * mu * N - fx * fx)); // trinties elipsė
    const cs = Math.cos(this.steer), sn = Math.sin(this.steer), sp = Math.hypot(v0, this.vy), dyn = v0 > 0 ? smooth(sp, 2, 4) : v0 < 0 ? 0 : smooth(sp, 2, 4);
    if (dyn > 0) {
      const vf = this.vy + a * this.wr, vr = this.vy - b * this.wr;
      const Ff = brush(CF * Nf, side(Nf, S.drv * Fd - br), (vf * cs - v0 * sn) / Math.max(v0 * cs + vf * sn, 1)), Fr = brush(CR * Nr, side(Nr, (1 - S.drv) * Fd - bb), vr / Math.max(v0, 1));
      v1 += h * dyn * (this.wr * this.vy - Ff * sn / m); if (v1 * v0 < 0) v1 = 0;
      // ESP: jei automobilis sukasi greičiau nei prašo vairas ir leidžia sukibimas, stabdo sukimąsi ir mažina dujas
      const lim = mu * G / Math.max(v0, 3), ref = clamp(v0 * Math.tan(this.steer) / wb, -lim, lim), ex = this.wr - clamp(this.wr, Math.min(ref, 0) - .06, Math.max(ref, 0) + .06);
      this.esp = lerp(this.esp, clamp(Math.abs(ex) * 12, 0, 1), 1 - Math.exp(-h / .05)); this.wr -= clamp(ex * 15, -1, 1) * mu * W * .3 * S.tr / 2 / (m * a * b) * h;
      ayT = (Ff * cs + Fr) / m * dyn;
      this.vy += h * ((Ff * cs + Fr) / m - this.wr * v0); this.wr += h * (a * Ff * cs - b * Fr) / (m * a * b);
    }
    else this.esp = 0;
    if (dyn < 1) {
      const lim = mu * G * .9 / Math.max(Math.abs(v1), .5), wk = clamp(v1 * Math.tan(this.steer) / wb, -lim, lim), f = dyn > 0 ? 1 - Math.exp(-h * 40 * (1 - dyn) / dyn) : 1;
      this.wr = lerp(this.wr, wk, f); this.vy = lerp(this.vy, wk * b, f);
    }
    // Padėtis: x, z yra tarpuačio vidurys, vy matuojamas svorio centre
    const ym = this.yaw + this.wr * h / 2, vm = this.vy + this.wr * (a - wb / 2), vx = (v0 + v1) / 2;
    this.x += (Math.cos(ym) * vx - Math.sin(ym) * vm) * h; this.z += (Math.sin(ym) * vx + Math.cos(ym) * vm) * h; this.yaw += this.wr * h; this.v = v1;
    this.spin += vx / S.r * h; this.odo += Math.abs(vx) * h;
    const f = 1 - Math.exp(-h / .06); this.ax += ((v1 - v0) / h - this.ax) * f; this.ay += (ayT + this.wr * v1 * (1 - dyn) - this.ay) * f;
    if (v1 === 0 && Math.abs(this.ax) < 1e-4) this.ax = 0;
    // Kėbulas ant spyruoklių: ~1,5 Hz, slopinimas ~0,35–0,45
    this.bpv += ((clamp(this.ax, -10, 10) * .0042 - this.bp) * 90 - this.bpv * 8) * h; this.bp += this.bpv * h;
    this.brv += ((clamp(this.ay, -10, 10) * .0065 - this.br) * 95 - this.brv * 8) * h; this.br += this.brv * h;
    this.bhv += (-this.bh * 70 - this.bhv * 6.5) * h; this.bh += this.bhv * h;
  }

  gy(x, z) { return this.edge && this.edge.prof ? roadY(this.edge, this.es, x, z) : terrain(x, z); }
  // Ratų aukščiai, važiuoklės plokštuma, bortelio smūgis. y/pitch/roll = ratų plokštuma, bh/bp/br = kėbulo poslinkis jos atžvilgiu.
  settle(dt) {
    const S = this.S, [c, s] = this.fwd(), P = [], kh = []; let i = 0; this.bump = 0;
    for (const f of [1, -1]) for (const r of [-1, 1]) {
      const x = this.x + c * f * S.wb / 2 - s * r * S.tr / 2, z = this.z + s * f * S.wb / 2 + c * r * S.tr / 2, k = this.edge && this.edge.prof ? 0 : surface(x, z);
      kh[i] = k === 2 ? .12 : k === 9 ? .03 : 0; P.push([x, this.gy(x, z) + kh[i], z]); this.surf[i] = k;
      const up = this.kh && dt < 1 ? kh[i] - this.kh[i] : 0;
      if (Math.abs(up) > .05) { // borteliui įveikti reikia energijos: lėtai atsitrenkus beveik sustoja
        this.bump = Math.max(this.bump, clamp(Math.abs(this.v) / 6, .15, 1));
        if (up > 0) this.v = Math.sign(this.v) * Math.sqrt(Math.max(this.v * this.v - 3 * G * up / 4, this.v * this.v * .05));
      }
      i++;
    }
    this.kh = kh; this.wheels = P; const y = (P[0][1] + P[1][1] + P[2][1] + P[3][1]) / 4;
    const pt = Math.atan2((P[0][1] + P[1][1] - P[2][1] - P[3][1]) / 2, S.wb), rl = Math.atan2((P[0][1] + P[2][1] - P[1][1] - P[3][1]) / 2, S.tr);
    if (dt >= 1) { this.y = y; this.pitch = pt; this.roll = rl; return; }
    const t = 1 - Math.exp(-dt * 25), dy = (y - this.y) * t, dp = (pt - this.pitch) * t, dr = (rl - this.roll) * t;
    this.y += dy; this.pitch += dp; this.roll += dr; // kėbulas dėl inercijos atsilieka nuo ratų
    this.bh = clamp(this.bh - dy * .6, -.08, .08); this.bp = clamp(this.bp - dp * .6, -.08, .08); this.br = clamp(this.br + dr * .6, -.1, .1);
  }
  corners(k = 0) {
    const S = this.S, [c, s] = this.fwd(), l = S.L / 2 + k, w = S.W / 2 + k;
    return [[1, -1], [1, 1], [-1, 1], [-1, -1]].map(([f, r]) => [this.x + c * f * l - s * r * w, this.z + s * f * l + c * r * w]);
  }
}

export function obb(A, B) { // ar du keturkampiai kertasi (atskiriančios ašys)
  for (const [P, Q] of [[A, B], [B, A]]) for (let i = 0; i < P.length; i++) {
    const a = P[i], b = P[(i + 1) % P.length], nx = b[1] - a[1], nz = a[0] - b[0]; let p0 = 1e9, p1 = -1e9, q0 = 1e9, q1 = -1e9;
    for (const p of P) { const d = p[0] * nx + p[1] * nz; p0 = Math.min(p0, d); p1 = Math.max(p1, d); }
    for (const q of Q) { const d = q[0] * nx + q[1] * nz; q0 = Math.min(q0, d); q1 = Math.max(q1, d); }
    if (p1 < q0 || q1 < p0) return false;
  }
  return true;
}
