# Automobilio fizika: šaltiniai ir pasirinkti skaičiai

Kodas `game/src/physics.js`, testas `node tools/test_physics.mjs`.

**Kaip rinkta.** Naudota tik interneto paieška (2026-12-23): skaitytos paieškos santraukos, ne pilni puslapiai (tiesioginis atidarymas iš šios aplinkos blokuojamas). Vaizdo įrašai nežiūrėti, GitHub kodas neklonuotas ir neskaitytas. Kur šaltinio nerasta, pažymėta „prielaida“.

## Automobiliai

| | Golf 8 1.5 TSI | BMW 320i (G20) | C 200 (W206) | RS6 Avant (C8) |
|---|---|---|---|---|
| Masė žaidime, kg | 1380 (1310 + vairuotojas) [1] | 1535 (ES) [4] | 1650, prielaida (rasta 1575, 4MATIC 1630) [7] | 2150 (užduotis) |
| Galia / momentas | 96 kW / 200 Nm nuo 1400 [2] | 135 kW / 300 Nm [5]; nuo 1350, prielaida | 150 kW [7] / 300 Nm nuo 1800, prielaida | 441 kW [12] / 800 Nm nuo 2050 [13] |
| Pavaros | 4,11 2,12 1,36 0,97 0,77 0,63 R 4,0 [3] | 5,25 3,36 2,172 1,72 1,316 1 0,822 0,64 R 3,712 [6] | 5,354 3,243 2,252 1,636 1,211 1 0,865 0,717 0,601 R 4,798 [8] | 4,714 3,143 2,106 1,667 1,285 1 0,839 0,667 [12]; R 3,317, prielaida |
| Pagrindinė pavara | 3,39 [3] | 2,813 [6] | 2,65, prielaida | 3,204 [12] |
| Posūkio skersmuo, m | 10,9 [1a] | 11,4 [4] | 11,1 [9] | 12,1 [12] |
| Vairo santykis | 14,6 [10] | 14,1 [4] | 14,5, prielaida | 13,3, prielaida |
| 0–100 gamykla, s | 9,2 [2] | 7,4 (LCI) [5] | 7,3 [7] | 3,6 [13] |

- Golf pavarų skaičiai yra iš TrueCar „Golf TSI Manual“, šaltinis nepatvirtina, kad tai būtent 130 AG versija. C 200 perdavimai yra vienas iš 9G-TRONIC variantų; paieška nepatvirtino, kad būtent W206.
- Prielaidos be šaltinio: riedėjimo spindulys (apskaičiuotas iš tipinių 205/55 R16, 225/50 R17, 21–22" padangų), svorio pasiskirstymas ir centro aukštis, oro pasipriešinimo plotas, raudona riba, tuščia eiga, RS6 momento dalijimas 40/60.
- Visi keturi modeliai gali važiuoti ir mechanine, ir automatine dėže. Golf automatas naudoja tuos pačius 6 perdavimus, ne tikrus DSG7. BMW, Mercedes ir RS6 mechaninė dėžė išgalvota: pirmos 6 pavaros iš automato.
- RS6 galinių ratų vairavimas atskirai neskaičiuojamas, jo poveikis įtrauktas į posūkio skersmenį.

## Modelis

| Dalis | Sprendimas | Skaičiai |
|---|---|---|
| Šoninė dinamika | 2 ašys, svorio persiskirstymas, Fiala „šepetėlio“ kreivė, trinties elipsė [14][15] | sukibimas 1,0 sausa, 0,68 šlapia, 0,5 žolė; standumas 15 / 21 × apkrova (prielaida) |
| Lėtas važiavimas | Slydimo formulės prie nulio netinka [15], todėl < 2 m/s ir atbulomis gryna kinematika, 2–4 m/s perėjimas | stovint greitis lygiai 0 |
| Sankaba | Momentas, suvienodinantis sūkius per žingsnį, apribotas pedalo; kibimas 30–95 % atleidimo. Kibimo taškas realiai skiriasi pagal automobilį [16] | iki 1,7 × T, laipsnis 2,2 |
| Tuščia eiga | Reguliatorius prideda iki 34 % momento (ECU gelbsti nuo užgesimo [16]); užgęsta < 380 rpm | prielaida |
| Automatas | Hidrotransformatorius + blokavimas nuo ~1200 rpm; perjungimas pagal dujas | ropoja 5,7–6,3 km/h. Šaltinių skaičiai: 6–10 km/h savininko pasakojimas [17] |
| Stabdžiai | Progresyvus pedalas, 60 ms vėlavimas, ABS/EBD riba, švelnus paskutinis metras | iki ~9,5 m/s². Kvinslando lentelė: 14 m sausa, 20 m šlapia (atsargesnė) [18] |
| Vairas | Klaviatūra: riba ir greitis mažėja greitėjant, grįžta pats tuo greičiau, kuo greičiau važiuoji [19]. `inp.wheel = true`: tiesiai, be mastelio | pilnas pasukimas ~0,75 s stovint |
| Kėbulas | Spyruoklės, slopinimas ~0,4 (šaltiniai 0,2–0,4, ~1 Hz [20]) | ~1,3–1,5 Hz |
| ESP / ASR | Stabdo per greitą sukimąsi, mažina dujas | prielaida |

Nemodeliuojama: atskiras rato slydimas (ABS/ASR tiesiog riboja jėgą), šoninis kelio nuolydis, įkalnės laikymo asistentas (tyčia, kad mokytųsi startuoti įkalnėje), variklio užvedimas stumiant.

## Išmatuota (testas, 1/60 s)

| | Golf (mech.) | BMW | C klasė | RS6 |
|---|---|---|---|---|
| 0–50 / 0–100, s | 3,57 / 9,77 | 2,80 / 7,07 | 2,92 / 7,15 | 1,58 / 3,47 |
| 50–0 sausa / šlapia, m | 10,7 / 14,9 | 10,4 / 14,3 | 10,5 / 14,5 | 10,3 / 13,9 |
| Posūkio skersmuo, m | 10,90 | 11,40 | 11,10 | 12,10 |
| Ropojimas (automatas), km/h | 6,3 | 5,7 | 6,0 | 5,8 |

0–50 tikriems modeliams nerasta; palyginimui silpnesnis Golf 1.2 TSI: 3,3 s, 0–100 per 10,6 s [11]. Žaidimo Golf iki 50 lėtesnis už jį. Posūkio skersmuo tikslus, nes rato riba iš jo ir apskaičiuojama; testas tikrina, kad judėjimas tą lanką išlaiko.

## Papildomi laukai kitiems moduliams

`bh` kėbulo vertikalus poslinkis (m), `sw` vairaračio kampas (rad), `bump` 0–1 bortelio smūgis per kadrą, `esp` 0–1, `vy`, `wr`, `lk`. `bp > 0` nosis aukštyn; `br > 0` sukant dešinėn (kėbulas virsta į kairę).

## Šaltiniai

1. https://zeperfs.com/en/fiche8446-vw-golf-viii-1-5-tsi.htm ; 1a. https://autotijd.be/en/specs/volkswagen/golf/15-tsi-130-hp-manual-2478
2. https://www.auto-data.net/en/volkswagen-golf-viii-1.5-tsi-130hp-38151 ; https://volkswagen-newsroom.com/en/the-new-golf-international-vehicle-presentation-5609/new-drive-systems-5622
3. https://www.truecar.com/volkswagen/golf/specs/
4. BMW spaudos lapai: https://press.bmwgroup.com/global/article/attachment/T0299451EN/437354 ; https://www.press.bmwgroup.com/italy/article/attachment/T0328309IT/475169 ; https://www.press.bmwgroup.com/czech/article/attachment/T0299456CS/436276 (paieška nenurodė, kuris skaičius iš kurio lapo)
5. https://www.auto-data.net/en/bmw-3-series-sedan-g20-lci-facelift-2022-320i-184hp-steptronic-45812
6. https://www.press.bmwgroup.com/united-kingdom/article/attachment/T0285581EN_GB/426446 ; https://www.fcpeuro.com/blog/zf-8-speed-transmission-guide-8hp45-specs-common-problems-diagnostics-maintenance
7. https://www.auto-data.net/de/mercedes-benz-c-class-w206-c-200-204hp-eq-boost-9g-tronic-42344
8. https://www.worddisk.com/wiki/9G-Tronic
9. https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/mercedes-benz/c-klasse/206/338873
10. https://www.volkswagen-newsroom.com/en/the-new-golf-international-vehicle-presentation-5609/the-perfected-running-gear-5624
11. https://www.auto-motor-und-sport.de/test/vw-golf-1-2-tsi-im-einzeltest/technische-daten/
12. https://uploads.audi-mediacenter.com/system/production/car_motorizations/1184/file_de/6124caef9007249169df603b05d8cb70b2982f3f/TD-Audi-RS6-Avant-TFSI-441kW_240613.pdf
13. https://www.evo.co.uk/audi/rs6?page=2 ; https://www.ultimatespecs.com/de/car-specs/Audi/177114/Audi-A6-(C8-2023)-Avant-RS6-tiptronic.html
14. Marco Monster „Car Physics for Games“: https://rsms.me/etc/car-physics/ (tik santrauka: apkrovos persiskirstymas, slydimo kampas)
15. Chalmers darbai apie šepetėlio modelį, pvz. https://research.chalmers.se/publication/530309/file/530309_Fulltext.pdf ; https://webthesis.biblio.polito.it/27480/1/tesi.pdf
16. BeamNG forumas: https://www.beamng.com/posts/1069164/ ; https://beamng.com/posts/1397653/
17. DSG / S tronic savininkų forumai, pvz. https://audiownersclub.com/forums/topic/7448-automatic-transmission (paieška nenurodė, kurioje temoje skaičius)
18. https://www.qld.gov.au/transport/safety/road-safety/driving-safely/stopping-distances/graph
19. https://www.beamng.com/posts/728213 ; https://github.com/adam10603/BeamNG-Advanced-Steering (tik paieškos aprašas)
20. https://bamason2.github.io/ttc066-module/notes/Section_5.html ; https://www.slideshare.net/BrianWiegand/4-automotive-vertical-dynamics-damping-shock-vibration-pitch-bounce-flat-ride

YouTube: rastas Unite Europe 2016 „Gearboxes and Gas Pedals“ (https://www.classcentral.com/course/youtube-unite-europe-2016-gearboxes-and-gas-pedals-vehicle-physics-in-unity-135660), perskaitytas tik aprašas; skaičių iš jo nepaimta.
