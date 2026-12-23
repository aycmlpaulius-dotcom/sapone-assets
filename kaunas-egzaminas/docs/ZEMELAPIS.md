# Failų žemėlapis ir sutartis tarp modulių

Naršyklinis (Three.js, WebGL2) B kategorijos praktikos egzamino simuliatorius Kaune.

| Kelias | Kas tai |
|---|---|
| `game/index.html` | paleidimas, HUD, meniu |
| `game/src/` | žaidimo kodas (ES moduliai, sudedami su esbuild į `game/app.js`) |
| `game/assets/map.json` | iškeptas tikras Kauno žemėlapis (Overture / OSM, ODbL) |
| `game/assets/cars.glb` | mašinos, Blender |
| `game/assets/props.glb` | šviesoforai, stulpai, medžiai, stotelės, Blender |
| `game/assets/tex/` | tekstūros ir kelio ženklai |
| `game/assets/car_rs6.glb` | Audi RS6, licencija: `LICENCIJOS.md` |
| `game/assets/questions.json` | patikros klausimai |
| `tools/` | skriptai, kurie viską sugeneruoja iš naujo |

### Žaidimo kodas (`game/src/`)
| Failas | Kas viduje |
|---|---|
| `main.js` | paleidimas, meniu, klausimai, paruošimas, valdymas, kamera, veidrodžiai, HUD, aptarimas |
| `nav.js` | kelių grafas, posūkiai, juostos, šviesoforų fazės, aukščiai |
| `physics.js` | automobilio fizika (padangos, pavaros, sankaba, stabdžiai, ESP) |
| `exam.js` | trasos sudarymas, egzaminuotojo nurodymai, taisyklės, manevrai, rezultatas |
| `traffic.js` | kitos mašinos ir pėstieji |
| `world.js` | žemė, pastatai, medžiai, ženklai, dangus, oras |
| `fx.js` | medžiagos: langų stiklas, šlapias kelias, rūkas, lapija |
| `details.js` | durys, balkonai, lietvamzdžiai, tvoros, gyvatvorės, laidai, ratų vėžės |
| `extras.js` | žolė, lopai, stovinčios mašinos, lietus, Regitros iškaba |
| `audio.js`, `auto.js` | garsas ir balsas; bandomasis autopilotas |

### Įrankiai (`tools/`)
`bake_map.py` (žemėlapis), `build_cars.py`, `convert_rs6.py`, `build_props.py`, `build_signs.py`, `build_textures.py` (Blender ir tekstūros), `build.sh` (sudėjimas), `serve.mjs` (vietinis serveris), `test_*.mjs` (patikros).

## Kas tikra, o kas ne
Tikra: gatvės, jų pavadinimai, kryptys, pastatų kontūrai ir vietos, daug aukščių, reljefas, dalis stogų formų, perėjos ir šviesoforai.
Spėta: fasadų spalvos ir medžiagos, durys, tvoros, juostų skaičius daugelyje gatvių, medžių rūšys.

## Koordinatės
Metrai. glTF/Three ašys: x = rytai, y = aukštyn, z = pietūs. Objektų priekis žiūri į -Z.
Mašinos pradžios taškas: žemėje, kėbulo centre. Rekvizito pradžios taškas: žemėje, pagrindo centre.

## Mašinos (cars.glb)
Viršutiniai mazgai: `bmw3`, `cclass`, `golf`, `octavia`, `suv`, `van`, `bus` (+ `_lod` variantas kiekvienam, iki 3k trikampių, su ratais viduje).
Pilno modelio vaikai: `<id>_body`, `<id>_wheel_FL/FR/RL/RR` (pradžios taškas rato centre, sukasi apie X), herojui `<id>_steering` (sukasi apie savo lokalią Z).
Medžiagų vardai (žaidimas juos valdo pagal vardą): `paint`, `glass`, `chrome`, `black`, `tyre`, `rim`, `interior`, `screen`, `plate`, `light_head`, `light_tail`, `light_brake`, `light_ind_L`, `light_ind_R`, `light_rev`.

## Rekvizitas (props.glb)
Viršutiniai mazgai: `signal_pole` (lempos: medžiagos `lamp_red`, `lamp_yellow`, `lamp_green`), `ped_signal`, `street_lamp`, `sign_post`, `bus_shelter`, `bench`, `bin`, `hedge`, `fence`, `tree_linden`, `tree_birch`, `tree_maple`, `tree_spruce`, `cone`, `person_m`, `person_f`.
