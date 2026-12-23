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
| `game/assets/questions.json` | patikros klausimai |
| `tools/` | skriptai, kurie viską sugeneruoja iš naujo |

## Koordinatės
Metrai. glTF/Three ašys: x = rytai, y = aukštyn, z = pietūs. Objektų priekis žiūri į -Z.
Mašinos pradžios taškas: žemėje, kėbulo centre. Rekvizito pradžios taškas: žemėje, pagrindo centre.

## Mašinos (cars.glb)
Viršutiniai mazgai: `bmw3`, `cclass`, `golf`, `octavia`, `suv`, `van`, `bus` (+ `_lod` variantas kiekvienam, iki 3k trikampių, su ratais viduje).
Pilno modelio vaikai: `<id>_body`, `<id>_wheel_FL/FR/RL/RR` (pradžios taškas rato centre, sukasi apie X), herojui `<id>_steering` (sukasi apie savo lokalią Z).
Medžiagų vardai (žaidimas juos valdo pagal vardą): `paint`, `glass`, `chrome`, `black`, `tyre`, `rim`, `interior`, `screen`, `plate`, `light_head`, `light_tail`, `light_brake`, `light_ind_L`, `light_ind_R`, `light_rev`.

## Rekvizitas (props.glb)
Viršutiniai mazgai: `signal_pole` (lempos: medžiagos `lamp_red`, `lamp_yellow`, `lamp_green`), `ped_signal`, `street_lamp`, `sign_post`, `bus_shelter`, `bench`, `bin`, `hedge`, `fence`, `tree_linden`, `tree_birch`, `tree_maple`, `tree_spruce`, `cone`, `person_m`, `person_f`.
