# Treadmind – viso pokalbio santrauka (perkėlimui į naują sesiją)

Kalba: lietuvių. Vartotojas – idėjos autorius, nori išmanios padangos su AI ir pigaus DIY prototipo.
Naujoje sesijoje: perskaityk šį failą ir tęsk nuo „Kas toliau“.

## 1. Pradinė idėja (vartotojo)
- Inovacija: išmanios padangos + integruotas AI.
- **Pagrindinė idėja: AI pagauna, kad slidu (ledas), ir PATS IŠSTUMIA metalinius dyglius** (įtraukiamieji dygliai). Sausa – įtraukia.
  (Iš pradžių klaidingai supratau kaip „aptinka iškritusius dyglius“ – tai liko kaip papildoma funkcija.)
- Taip pat: aptikti ledą, protektoriaus dilimą / „susiaurėjimą“, kitas avarijų ir nepatogumų situacijas.
- Vėliau: **AI / jutiklis turi pats gamintis energiją iš padangos sukimosi.**
- Mąstymas: „Elon Musk mindset“ – viską klausinėti, daryti kuo pigiau.

## 2. Padaryta
- Animuotas investuotojo „video“ (auto-grojamas HTML pitch, 15 scenų, ~2:29, subtitrai LT):
  - Artifact: https://claude.ai/artifact/Ev2fZF7qgDefSFEH9zpugM (slug 70ae3f92-bfbe-4a0f-99f6-9e32dd6edba2)
  - Failas: `treadmind-pitch/index.html`, šaka `claude/funny-cannon-pj6q30` (repo aycmlpaulius-dotcom/sapone-assets)
  - Darbinis pavadinimas: **Treadmind**. Tamsus „naktinio žiemos kelio“ stilius, Archivo šriftas, ledo mėlyna + raudona-oranžinė.
  - Scenos: titulinis → problema → dyglių iškritimas → protektorius → juodas ledas → 6 kitos situacijos → sprendimas (12 g modulis) → kaip veikia (dyglių smūgių „parašas“) → produktas (HUD perspėjimai) → rinka → konkurencija → verslo modelis → startas Lietuvoje → rizikos → prašymas €750k pre-seed.
  - **Video dar NEatnaujintas** pagal įtraukiamų dyglių idėją ir energijos gamybą – pasiūlyta, vartotojas dar neatsakė.

## 3. Tyrimo faktai (su šaltiniais)
- NHTSA: 2023 m. JAV 646 žuvo su padangomis susijusiose avarijose (2017 – 738).
- FHWA: 24 % su oru susijusių avarijų – snieguotas/apledėjęs kelias; 1 300+ žuvusių, ~116 800 sužeistų per metus JAV.
- Continental: šlapiame kelyje stabdymas 124 m (3 mm protektorius) vs ~155 m (legalus minimumas).
- Lietuva: žieminės privalomos ~lapkr. 10 – kovo 31; dygliuotos leidžiamos ~lapkr. 1 – bal. 10; min. protektorius žiem. 3 mm, vasar. 1,6 mm; bauda 50–100 €.
- Dyglių įvažinėjimas: gamintojai rekomenduoja 500–1 000 km švelniai (Volvo/Polestar, Tire Rack). Viešų duomenų apie dyglių iškritimo dažnį NERASTA.
- Vilkikų ratų atsiskyrimas (Ontarijas): 65 % – tvirtinimo veržlės; 83 % – neseniai remontuotas ratas. JK TRL: 150–400 nukritusių ratų/metus.
- Rinka: vertinimai 2025 nuo $1,8 mlrd. (Fact.MR) iki $106 mlrd. (Mordor). Prijungtos padangos $18,5B (2025) → $54,2B (2035) (Radial Insights). TPMS $8,9B → $24,2B (2034) (GMI).
- Konkurentai: Pirelli Cyber Tyre (13 g BLE jutiklis, Aston Martin + Bosch 2025); Goodyear SightLine (autoparkai, iki 2027 visose naujose); NIRA Dynamics (VW grupė, sukibimas be jutiklių, Road Surface Alerts su Bosch 2025, paslaugos Latvijos keliams ir Trafikverket); Tactile Mobility (Izraelis, Porsche). **Niekas nedaro dyglių kontrolės / įtraukiamų dyglių su AI.**
- Nokian ~2013 rodė koncepciją su mygtuku išstumiamais dygliais (iš atminties, netikrinta).
- Euro 7: padangų dilimo ribos nuo 2028; ES ~450 000 t padangų mikroplastiko/metus.
- Girteka ~6 500 vilkikų (pilotų kandidatas).
- Energijos gamyba padangoje: pjezo harvesteriai realūs (IEEE Spectrum, NSF, Sensors 2014, SPIE). Galia ~dešimtys µW – ~1 mW (iš atminties) → užtenka jutikliui + TinyML + BLE pliūpsniams, NE dideliam AI ir NE dyglių išstūmimui.

## 4. Kaip veikia (paaiškinta vartotojui)
1. Padanga kontakte įlinksta/išsitiesina kiekvieną apsisukimą.
2. Pjezo plokštelė tai paverčia elektra → kondensatorius kaupia → įsijungia lustas.
3. Ta pati plokštelė „jaučia“ virpesius: dyglių smūgiai, ledas (lygesni virpesiai), protektorius.
4. Lustas siunčia tik išvadą per BLE; telefonas/automobilis = „smegenys“ (didelis AI, žemėlapis).
- **Kada išstumti dyglius:** temperatūra ≤ ~0 °C IR (virpesiai rodo ledą ARBA ratų mikro-slydimas vs GPS/kiti ratai ARBA kiti vairuotojai pranešė apie ledą priekyje) → išstumti; sausas asfaltas kurį laiką → įtraukti.
- **Mechanizmas:** oro pūslė po dygliais; įpūti → dygliai išlenda, išleisti → guma įtraukia. Reikia kompresoriaus/vožtuvų.
- Nauda: saugumas netikėtose šalnose, mažiau kelio ardymo/triukšmo, viena padanga sezonui (teisėtumą ne sezonu reikia tikrinti). Iššūkiai: -30 °C, purvas, druska, ~250 g jėga, greitis išlindimo.

## 5. Kainų vertinimai (apytiksliai, iš atminties)
Jutiklio prototipas:
- 1 žingsnis: mikrofonas ratų arkoje + OBD2 – ~30–60 € (ar dygliai „girdisi“; testas – ištraukti 10–15 dyglių ir palyginti).
- 2 žingsnis: akselerometras prie pakabos (ESP32 / XIAO nRF52840 Sense, ADXL355) – ~80–150 €.
- 3 žingsnis: modulis padangos viduje – ~150–300 €/ratui; + energijos gamyba (pjezo plėvelė + LTC3588 + superkondensatorius) ~30–50 €.
Įtraukiamų dyglių prototipas:
- Mažas RC modelis su išlendančiais dygliais – ~300–1 000 €.
- Tikras ratas stende – ~5 000–20 000 €.
- Kelyje važiuojantis automobilis – ~50 000–200 000 €+ (presformos, bandymai, komanda).
„Musk“ pigūs variantai:
- Automatinės grandinės („grandinių ranka“, kaip Onspot) + AI + senas automobilis – ~1 000–2 000 €. Paaiškinta: svirtis su sukamu disku ir grandinėlėmis, nuleidžiama prie padangos, meta grandinėles po ratu.
- Smėlio barstytuvas prieš ratą + AI – ~100–300 € (pigiausias AI ledo atpažinimo testas).
- **Vartotojo pasirinktas kelias – DIY bandomasis ratas (~150–350 €):**
  - Sena padanga, išgręžti 20–30 skylių protektoriuje.
  - Viduje juosta su smeigiais („ledo varžtai“ moto/keturračiams), po ja vidinė kamera-pūslė, ventilis per ratlankį.
  - Pripūti pūslę → smeigiai išlenda; išleidi → grįžta.
  - Pjezo plėvelė + XIAO nRF52840 Sense kitoje rato pusėje (balansas).
  - Programėlė: pradžiai nRF Connect.
  - Testai: (1) rankinė pompa + AI tik rodo kada; (2) ratas tempiamas ant ledo, lyginti sukibimą; (3) 12 V pompa ant rato – pilnai automatinis.
  - Saugumas: tik privati teritorija/ledas, mažas greitis, ne viešuose keliuose; išgręžta padanga laiko orą prastai.

## 6. Kas toliau (atviri pasiūlymai, vartotojas dar neatsakė)
- Tikslus DIY bandomojo rato pirkinių sąrašas su nuorodomis.
- Lusto programa (XIAO nRF52840 Sense): virpesių įrašymas, ledo atpažinimas (TinyML / Edge Impulse), BLE siuntimas.
- Atnaujinti video: įtraukiamų dyglių idėja + padanga, pati gaminanti elektrą.
- Galbūt MP4 versija video arba įgarsinimas.
