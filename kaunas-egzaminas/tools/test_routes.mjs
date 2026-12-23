// Maršrutų testas: ar kiekvienas sugeneruotas egzaminas pravažiuojamas nepažeidžiant KET.
import fs from 'fs'; import os from 'os'; import path from 'path'; import { fileURLToPath } from 'url';
const B = path.join(path.dirname(fileURLToPath(import.meta.url)), '../game/'), nav = await import(B + 'src/nav.js');
nav.initNav(JSON.parse(fs.readFileSync(B + 'assets/map.json')));
const src = fs.readFileSync(B + 'src/exam.js', 'utf8').replace(/import \{ cars.*\n/, 'const cars=[],peds=[],mustYield=()=>false,dNode=()=>0;\n').replace("'./nav.js'", `'file://${B}src/nav.js'`), f = path.join(os.tmpdir(), 'exam_t.mjs'); fs.writeFileSync(f, src);
const { Exam } = await import('file://' + f), lib = { rules: JSON.parse(fs.readFileSync(B + 'assets/rules.json')) }; let bad = 0; const verbose = process.argv[2];
for (const mode of ['full', 'short']) { const L = [], N = [], T = {}, t0 = Date.now(); for (let q = 0; q < 25; q++) {
  const x = new Exam({ car: { S: { L: 4.3, W: 1.8 }, v: 8 }, say() {}, note() {}, lib, mode, addCone() {}, addParked() {} }); x.plan(); if (x.R.length < 5) { bad++; console.log(mode, 'tuščias'); continue; } L.push(x.len); x.tasks.forEach(t => T[t.type] = (T[t.type] || 0) + 1);
  for (let k = 0; k < x.R.length - 1; k++) { const [a, ad] = x.R[k], [b, bd] = x.R[k + 1]; if (nav.endNode(a, ad) !== nav.startNode(b, bd) || (b.o && bd < 0) || nav.banned(a, ad, b)) { bad++; console.log('KET pažeidimas', a.n, b.n); } if (Math.abs(nav.turnAng(a, ad, b, bd)) > 2.7) console.log('apsisukimas', a.n, b.n); }
  let i = 0, n = 0; while (i < x.R.length - 1) { const j = x.junction(i); if (!j) break; if (j.kind !== 'S') n++; if (verbose && !q) console.log(Math.round(j.D), x.phrase(j), x.R[j.k][0].n, nav.ctl(...x.R[j.k])); i = j.out ?? j.k + 1; } N.push(n); }
  const mm = a => `${Math.round(Math.min(...a))}..${Math.round(Math.max(...a))}`; console.log(mode, 'ilgis m', mm(L), 'posūkių', mm(N), 'manevrai', T, Date.now() - t0, 'ms'); }
console.log(bad ? 'BLOGAI ' + bad : 'OK'); process.exit(bad ? 1 : 0);
