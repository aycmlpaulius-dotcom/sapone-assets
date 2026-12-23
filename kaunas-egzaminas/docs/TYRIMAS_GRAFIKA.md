# Grafikos tyrimas: kaip padaryti gražiai

2026-12-23. Tikslas: three.js r188, WebGL2, pirmo asmens vairavimas, stalinis Chrome.

**Kaip skaityti.** ✅ = kodą sukompiliavau su three 0.188.0 ir mūsų tekstūromis bandomojoje scenoje, šeiderio klaidų nebuvo, vaizdą peržiūrėjau. ✎ = neišbandyta, parametrai pradiniai. Bandymas vyko su programiniu GPU (SwiftShader), todėl **milisekundės žemiau yra vertinimai, ne matavimai**. Tikras kainas reikia pamatuoti tavo Windows PC.

**Ribos.** YouTube, Codrops, X, three.js forumas ir dauguma tinklaraščių iš šios aplinkos neatsidaro. Nė vieno video nežiūrėjau ir nė vieno transkripto neskaičiau. Kur šaltinis pažymėtas (paieška), mačiau tik paieškos santrauką ar ištrauką. Pilnai skaityti: GitHub failai ir npm paketai.

## Ką radau mūsų kode (svarbiausia)

1. **Per daug užpildančios šviesos.** Su `clear` reikšmėmis (`sun 4.6, hemi .35, env .75`) pilkas kubas saulėje gauna 0.479, šešėlyje 0.322: santykis tik **1.5:1**. Giedrą dieną prie 45° turėtų būti apie 7:1. Todėl vaizdas plokščias. Pataisymas nemokamas (Nr. 1).
2. **`envMapIntensity` ant medžiagų neveikia**, kol medžiaga neturi savo `envMap`: three ima `scene.environmentIntensity` (`WebGLRenderer.js` ~2755 eil.). Mūsų fasadų `1.1` ir žolės `.6` ignoruojami.
3. **r188 išmetė SSAO, SAO, GTAO, SSR ir TAA pass'us.** Bet kuris senas tutorialas su `GTAOPass` lūš. Lieka `n8ao`. Be to, `HemisphereLight` nuo r188 duoda ir atspindžius, tad su `scene.environment` ji šviečia dvigubai. [Migration Guide](https://github.com/mrdoob/three.js/wiki/Migration-Guide)
4. **Dangus labai ryškus HDR:** mediana 3.7, 99 % iki 9.4. Bloom su įprastu slenksčiu ~1 užpila visą kadrą pienu (patikrinta).
5. **r188 turi `SunLight` su 2 šešėlių kaskadomis**, WebGL veikia iš karto.

## Reitingas

| Nr. | Kas | Nauda | Darbas | GPU 1080p, vidutinė korta (vertinimas) |
|---|---|---|---|---|
| 1 | Saulės ir dangaus santykis ✅ | labai didelė | 5 min | 0 |
| 2 | HDR grandinė: N8AO, AgX, SMAA ✅ | labai didelė | 1 h | 1.5 iki 3 ms |
| 3 | Langai: atskiros šviesos, netobulas stiklas ✅ | didelė | 20 min | ~0.1 ms |
| 4 | Žolė: tamsus pagrindas, šviesa kiaurai ✅ | didelė | 20 min | ~0.1 ms |
| 5 | Šlapias kelias: balos, raibuliai ✅ | didelė (lietus) | 30 min | ~0.3 ms |
| 6 | Oro perspektyva vietoj rūko ✅ | didelė | 15 min | ~0.1 ms |
| 7 | Spalvų korekcija ✅ | vidutinė | 15 min | ~0.1 ms |
| 8 | Kabinos judesys ✎ | didelė pojūčiui | 1 h | 0 |
| 9 | Kaskadiniai šešėliai ✅ | vidutinė | 30 min | panašiai kaip dabar |
| 10 | Medžių lapai prieš saulę ir vėjas ✅ | vidutinė | 20 min | ~0.1 ms |
| 11 | Kelio nusidėvėjimas: ratų vėžės ✎ | vidutinė | 1 h | ~0.2 ms |
| 12 | Priekinis stiklas: akinimas, lašai ✅ | vidutinė | 1 h | ~0.2 ms |
| 13 | Automobilių dažai ir vietiniai atspindžiai ✎ | vidutinė | 1 h | ~0.5 ms |
| 14 | Dinaminė raiška ir biudžetas ✎ | stabilumas | 1 h | taupo |
| 15 | Interjerai už stiklo, tik parduotuvėms ✅/✎ | maža | 2 h | ~0.2 ms |

Eilė: 1, 2, 7 kartu (keičia ekspoziciją), tada likę.

### 1. Saulės ir dangaus santykis ✅

| `WX` | `env` | `hemi` | `exp` (AgX) | saulė:šešėlis |
|---|---|---|---|---|
| clear | `.14` | `.05` | `1.25` | 3.6:1 (buvo 1.5:1) |
| overcast | `.5` | `0` | `.9` | pradinis spėjimas |
| rain | `.5` | `0` | `.9` | 1.06:1, kaip ir turi būti |
| evening | `.4` | `.05` | `1.1` | 1.7:1, bandyta prie 4° saulės ir `sun 4.6` |

Jei norisi dar kontrasto, giedrai kelk `sun` iki 7 ir mažink `exp` iki `.9`, o ne grąžink `env`. Atspindžiai ant dažų nublanks: žr. Nr. 13.
Šaltinis fizikai (45°: difuzinė/tiesioginė 0.12, santykis 7:1): [threejs-lighting-and-gi](https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills), failas `sun-sky-and-hdri-lighting.md`.

### 2. HDR grandinė ✅

`npm i n8ao@2.1.2 postprocessing --legacy-peer-deps`. `postprocessing` reikia tik importui: jo peer riba dabar `< 0.188`, bet su mūsų `EffectComposer` sudėjimas ir vaizdas veikė.

```js
import { N8AOPass } from 'n8ao'; // + EffectComposer, OutputPass, SMAAPass, UnrealBloomPass iš three/addons
renderer = new T.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
renderer.toneMapping = T.AgXToneMapping;            // pritaiko OutputPass
const comp = new EffectComposer(renderer);          // r188: HalfFloat pagal nutylėjimą
const ao = new N8AOPass(scene, camera, w, h);       // PAKEIČIA RenderPass
ao.setQualityMode('Medium');
Object.assign(ao.configuration, { aoRadius: 1.6, distanceFalloff: 1, intensity: 2.2, halfRes: true, gammaCorrection: false, transparencyAware: false });
comp.addPass(ao);
const bloom = new UnrealBloomPass(new T.Vector2(w, h), .15, .4, 2.5); bloom.enabled = wx === 'evening'; comp.addPass(bloom);
comp.addPass(new OutputPass()); comp.addPass(new ShaderPass(Grade)); comp.addPass(new SMAAPass());
```

- `aoRadius` metrais. README: spindulys viena ar dviem eilėmis mažesnis už sceną, `intensity` 5 per stipru, 2 švelnu.
- MSAA su N8AO neveikia, todėl SMAA. Stiklams būtina `depthWrite: false`, kitaip AO pieš ant stiklo.
- **Bloom dieną išjungtas** (dangus). Vakare slenkstis 2.5 pagauna lempas (`emissive` 6), dangaus 99 % yra iki ~1.2.
- Kaina: autoriaus matavimas M5 Max 1080p Medium 0.70 ms pusine raiška. Mūsų 1.5 iki 3 ms yra spėjimas visai grandinei.

Šaltinis: [n8ao README](https://github.com/N8python/n8ao)

### 3. Langai ✅

Dabar vakare dega visi langai iš karto. Stiklo kaukę jau turime: `roughness` tekstūroje stiklas < 0.12. Vakare `night = 1`, `emissiveIntensity` lieka 1.1.

```js
const NS = `float hs(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hs(i),hs(i+vec2(1,0)),f.x),mix(hs(i+vec2(0,1)),hs(i+1.),f.x),f.y);}`;
export function windows(m, night = { value: 0 }) {
  m.onBeforeCompile = s => { s.uniforms.uNight = night;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWn;').replace('#include <begin_vertex>', '#include <begin_vertex>\n vWn=normal;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vWn;uniform float uNight;${NS}`)
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
 vec2 wc=floor(vec2(vMapUv.x*4.,vMapUv.y))+floor(vWn.xz*3.+.5)*31.; float wid=hs(wc), gl=(1.-smoothstep(.10,.18,roughnessFactor))*step(abs(vWn.y),.3);`)
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 if(gl>.01){vec2 j=(vec2(hs(wc+3.1),hs(wc+7.7))-.5)*.05+(vec2(ns(vMapUv*vec2(26.,7.)),ns(vMapUv*vec2(26.,7.)+40.))-.5)*.02;
  normal=normalize(normal+gl*(viewMatrix*vec4(-vWn.z*j.x,j.y,vWn.x*j.x,0.)).xyz);}`)
    .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
 totalEmissiveRadiance*=step(1.-.38*uNight,wid)*mix(.45,1.25,hs(wc+5.))*mix(vec3(1.),vec3(.72,.92,1.25),step(.86,hs(wc+11.)));`); };
  m.customProgramCacheKey = () => 'win2'; return m;
}
```

38 % langų dega, 14 % jų šaltos spalvos, kiekvienas stiklas pasviręs iki ~1.5°, tad dangaus atspindys lūžta ties kiekvienu langu. Naudok vietoj esamos fasado medžiagos `onBeforeCompile` (jos ten nėra). Idėja su maiša kiekvienam langui: [three-fenestra](https://www.npmjs.com/package/three-fenestra) (`imWindowEmissive`).

### 4. Žolė ✅

`extras.js` žolei: palik geometriją, pakeisk `onBeforeCompile`. Bandyme skirtumas prieš saulę buvo didžiausias iš visų medžiagų. Dabartinis variantas keičia normalę tik vertex'e, o `DoubleSide` ją apverčia užpakalinėms pusėms, todėl pusė kuokštų juodi. Čia tai pataisyta.

```js
export function grassMat(m, U) {
  m.onBeforeCompile = s => { s.uniforms.uT = U.time;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uT;varying vec3 vG;').replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(0.,1.,0.);').replace('#include <begin_vertex>', `#include <begin_vertex>
 vec2 wp=instanceMatrix[3].xz; float g1=sin(dot(wp,vec2(.09,.06))-uT*1.1)*.5+.5, g2=sin(uT*5.3+wp.x*2.1+wp.y*1.7);
 transformed.xz+=uv.y*uv.y*(vec2(.10,.06)*g1+vec2(.018)*g2*(.4+g1)); vG=vec3(uv.y,fract(sin(dot(wp,vec2(12.9,78.2)))*43758.5),0.);`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vG;').replace('#include <color_fragment>', `#include <color_fragment>
 diffuseColor.rgb*=mix(.35,1.,smoothstep(0.,.7,vG.x))*mix(vec3(.86,.92,.8),vec3(1.12,1.06,.92),vG.y);`)
    .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n normal=normalize((viewMatrix*vec4(0.,1.,0.,0.)).xyz);')
    .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
 #if NUM_SUN_LIGHTS>0
  float bk=pow(saturate(dot(-geometryViewDir,sunLights[0].direction)*.67+.33),2.)*vG.x; reflectedLight.directDiffuse+=sunLights[0].color*bk*.35*BRDF_Lambert(diffuseColor.rgb*vec3(1.1,1.15,.55));
 #elif NUM_DIR_LIGHTS>0
  float bk=pow(saturate(dot(-geometryViewDir,directionalLights[0].direction)*.67+.33),2.)*vG.x; reflectedLight.directDiffuse+=directionalLights[0].color*bk*.35*BRDF_Lambert(diffuseColor.rgb*vec3(1.1,1.15,.55));
 #endif`); };
  m.customProgramCacheKey = () => 'grass2'; return m;
}
```

- Tekstūros pačios gradientą (`g * .42`) tada nuimk, nes tamsėtų dvigubai.
- Tankis: iki 12 m nuo kelio 6 iki 8 kuokštai/m², toliau 2 iki 3. Biudžetas 25k kuokštų = 150k trikampių.
- Viršūnės spalvą derink su `grass_c.webp` vidurkiu, kad 26 m riba nesimatytų.

Šaltiniai: [SimonDev Quick_Grass šeideris](https://github.com/simondevyoutube/Quick_Grass) (perskaitytas: `wrap 0.5`, „Backscatter fakery“ `0.5`, AO prie žemės `0.25`), kodas jo video „How do Major Video Games Render Grass?“. Taip pat [Codrops](https://tympanus.net/codrops/2025/02/04/how-to-make-the-fluffiest-grass-with-three-js/) (paieška).

### 5. Šlapias kelias ✅

Pakeičia `vary()` šlapią dalį. Sujunk su esama `mv` variacija: čia parodyta tik šlapia dalis.

```js
export function wetRoad(m, U) {
  m.onBeforeCompile = s => { s.uniforms.uWet = U.wet; s.uniforms.uT = U.time;
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float uWet,uT;${NS}
vec2 ripG(vec2 p){vec2 g=vec2(0.);for(int k=0;k<2;k++){vec2 q=p*(k==0?3.1:4.7)+float(k)*17.3,c=floor(q),f=fract(q)-.5;float h=hs(c),t=fract(uT*(.9+h*.5)+h*7.),r=length(f-(vec2(h,hs(c+9.))-.5)*.4);float w=sin((r-t*.5)*42.)*(1.-smoothstep(0.,.07,abs(r-t*.5)))*(1.-t);g+=normalize(f+1e-4)*w;}return g;}`)
    .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
 float pud=smoothstep(.44,.54,ns(vMapUv*.55+3.)*.75+ns(vMapUv*2.3)*.25)*uWet;
 diffuseColor.rgb*=mix(1.,.48,uWet); roughnessFactor=mix(mix(roughnessFactor,.55,uWet),.05,pud);`)
    .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\n reflectedLight.indirectSpecular*=mix(1.,mix(.35,1.,pud),uWet);`)
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 if(uWet>.01){vec2 rg=ripG(vMapUv*4.)*.22*pud*(1.-smoothstep(12.,45.,vViewPosition.z));
  normal=normalize(mix(normal,nonPerturbedNormal,pud*.92+uWet*.35*(1.-pud))+(viewMatrix*vec4(rg.x,0.,rg.y,0.)).xyz);}`); };
  m.customProgramCacheKey = () => 'wet2'; return m;
}
```

- Pamoka iš bandymo: drėgno asfalto `roughness .38` visą kelią pavertė pilku veidrodžiu. Reikia `.55` ir nuslopinto dangaus atspindžio (`.35`), o balose palikti pilną.
- Balos kaukė kelio plotyje: `.44` iki `.54`. Mažiau balų: kelk abu skaičius.
- Žibintų ir stabdžių atspindžiams vėliau: `Reflector` 512 px, tik šlapiam keliui, kas antrą kadrą. Brangu (antras scenos piešimas), daryk tik jei lieka biudžeto.

Šaltinis: `threejs-precipitation-surfaces` iš [to paties rinkinio](https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills) (balos 0.0 iki 0.1 roughness, atskira kaukė, analitiniai raibuliai). Kodas mano, jų pavyzdys turi GPL dalį, jo nekopijavau.

### 6. Oro perspektyva ✅

Kviesk vieną kartą **prieš** kuriant medžiagas. Rūkas plonėja į viršų ir šviesėja link saulės. Naujų uniformų nereikia.

```js
export function airFog(b = 1 / 90) {
  const C = T.ShaderChunk;
  C.fog_pars_vertex = `#ifdef USE_FOG\n varying float vFogDepth; varying vec3 vFogV;\n#endif`;
  C.fog_vertex = `#ifdef USE_FOG\n vFogDepth=-mvPosition.z; vFogV=mvPosition.xyz;\n#endif`;
  C.fog_pars_fragment = C.fog_pars_fragment.replace('varying float vFogDepth;', 'varying float vFogDepth; varying vec3 vFogV;');
  C.fog_fragment = `#ifdef USE_FOG
  #ifdef FOG_EXP2
    float fD=length(vFogV), fK=clamp((vec4(vFogV,0.)*viewMatrix).y*${b.toFixed(5)},-1.5,8.);
    float fH=abs(fK)<1e-3?1.:(1.-exp(-fK))/fK;
    float fogFactor=1.-exp(-fogDensity*fogDensity*fD*fD*fH);
  #else
    float fogFactor=smoothstep(fogNear,fogFar,vFogDepth);
  #endif
    vec3 fC=fogColor;
  #if defined(STANDARD) && NUM_SUN_LIGHTS>0
    fC+=sunLights[0].color*.10*pow(max(dot(normalize(vFogV),sunLights[0].direction),0.),8.);
  #elif defined(STANDARD) && NUM_DIR_LIGHTS>0
    fC+=directionalLights[0].color*.10*pow(max(dot(normalize(vFogV),directionalLights[0].direction),0.),8.);
  #endif
    gl_FragColor.rgb=mix(gl_FragColor.rgb,fC,fogFactor);
  #endif`;
}
```

- Veikia teisingai tik su HDR grandine (Nr. 2): be jos three rūką maišo jau po tone mapping.
- Skaidrūs `ShaderMaterial` su `fog: true` turi turėti `mvPosition`.
- Tikrink: ar arti (< 30 m) niekas nepapilkėjo.

Šaltinis: [Inigo Quilez, fog](https://iquilezles.org/articles/fog/) (paieška: spalva pagal kampą su saule ir tankis pagal aukštį).

### 7. Spalvų korekcija ✅

AgX sutvarko ryškias vietas, bet blunka, todėl po `OutputPass` grąžinam sotį ir kontrastą. LUT failo nereikia.

```js
export const Grade = { name: 'Grade', uniforms: { tDiffuse: { value: null }, uT: { value: 0 }, sat: { value: 1.12 }, con: { value: 1.08 }, vig: { value: .22 }, grain: { value: .018 }, sh: { value: new T.Color(.985, 1, 1.03) }, hi: { value: new T.Color(1.025, 1.005, .97) } },
  vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec2 vUv;uniform sampler2D tDiffuse;uniform float uT,sat,con,vig,grain;uniform vec3 sh,hi;
void main(){vec3 c=texture2D(tDiffuse,vUv).rgb;float l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,sat);c=mix(vec3(.46),c,con);c*=mix(sh,hi,smoothstep(.1,.8,l));
vec2 q=vUv-.5;c*=1.-vig*smoothstep(.25,.85,length(q)*1.25);c+=(fract(52.9829189*fract(dot(gl_FragCoord.xy+uT*37.,vec2(.06711056,.00583715))))-.5)*grain;gl_FragColor=vec4(clamp(c,0.,1.),1.);}` };
```

Vakarui: `sat 1.05`, `hi (1.05, 1.0, .93)`. Lietui: `sat .95`, `con 1.04`. Klaidos, kurių vengti: dvigubas tone mapping ir stipri S kreivė po jo ([threejs-exposure-color-grading](https://github.com/scottstts/Threejs-Awesome-Graphics-Agent-Skills)).

### 8. Kabinos judesys ✎

Kamera juda kabinos atžvilgiu, ne kartu. Tai ir yra „sėdžiu mašinoje“.

```js
const H = { x: 0, z: 0, r: 0, p: 0, yaw: 0 }, n1 = (t, s) => Math.sin(t * 1.7 + s) * .5 + Math.sin(t * 3.1 + s * 2.3) * .3 + Math.sin(t * 5.3 + s * 4.1) * .2;
function head(dt, t, ax, ay, v, steer, rough) { // ax: + gazas, ay: + į dešinę, m/s²; v m/s; rough 0 asfaltas, 1 grindinys
  const k = 1 - Math.exp(-dt / .12), gx = clamp(ax / 9.81, -1, 1), gy = clamp(ay / 9.81, -1, 1), D = Math.PI / 180;
  H.z += (clamp(gx * .08, -.08, .08) - H.z) * k; H.x += (clamp(-gy * .08, -.08, .08) - H.x) * k;
  H.r += (gy * 2 * D - H.r) * k; H.p += (gx * 1.2 * D - H.p) * k; H.yaw += (clamp(steer * 9, -14, 14) * D - H.yaw) * (1 - Math.exp(-dt / .35));
  const A = (.0006 + .0035 * rough) * Math.min(1, v / 14), f = 14 + v * .6;
  cam.position.set(seat.x + H.x, seat.y + n1(t * f, 1) * A, seat.z + H.z); cam.rotation.set(H.p + n1(t * f, 5) * A * .5, look - H.yaw, -H.r, 'YXZ');
}
```

- Skaičiai .12 s, 8 cm, 2°/G: [CameraTools](https://github.com/fbxx0/CameraTools) numatytosios. Vairuotojo FOV 62: [Forza kameros aprašas](https://github.com/arcanite24/pinyon-shift/issues/419). Mums siūlau vertikalų 55 iki 60.
- Variklio drebėjimas stovint: 25 Hz, 0.3 mm, vairui ir veidrodžiams, ne kamerai.
- Meniu duok jungiklį „mažiau judesio“. Motion blur egzamino žaidime nereikalingas.
- Judesio kryptis patikrink su savo fizikos ženklais.

### 9. Kaskadiniai šešėliai ✅

```js
import { SunLight } from 'three/addons/lights/SunLight.js';
sun = new SunLight(0xffffff, 4.6); sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);  // vienai kaskadai, iš viso tiek pat kaip 4096×2048
sun.shadow.camera.far = 220; sun.shadow.bias = -.0002; sun.shadow.normalBias = .03;
sun.position.copy(sunDir);           // tik kryptis; target ir followSun() stumdymo nebereikia
```

Ištrink `sun.target` ir `followSun` šešėlio dalį (dangaus stumdymą palik). Naudok `PCFShadowMap`: `PCFSoftShadowMap` pasenęs. Kai shader'iuose reikia saulės: `sunLights[0]`, ne `directionalLights[0]` (mano kodas palaiko abu). Kaina: objektai piešiami į dvi kaskadas, todėl tolimiems medžiams `castShadow = false`. Šaltinis: three r188 `examples/jsm/lights/SunLight.js`.

### 10. Medžių lapai ✅ (bandyta ant paprastos geometrijos)

Tik lapų medžiagoms, ne kamienui. `directLight.color` jau turi šešėlį, todėl šviesa neprasimuša per namus.

```js
export function leaf(m, U) { // lapija: šviesa kiaurai + vėjas
  m.onBeforeCompile = s => { s.uniforms.uT = U.time;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uT;').replace('#include <begin_vertex>', `#include <begin_vertex>
 #ifdef USE_INSTANCING
 vec2 wp=instanceMatrix[3].xz; float k=max(position.y-1.5,0.)*.12; transformed.xz+=vec2(sin(uT*.9+wp.x*.13),cos(uT*.7+wp.y*.11))*.035*k*k*6.+.012*sin(uT*6.+position.yzx.xy*5.+wp.x)*min(k,1.);
 #endif`);
    s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
 #if NUM_SUN_LIGHTS>0
  reflectedLight.directDiffuse+=directLight.color*pow(saturate(dot(-geometryViewDir,sunLights[0].direction)),3.)*.55*BRDF_Lambert(diffuseColor.rgb*vec3(1.15,1.2,.45));
 #elif NUM_DIR_LIGHTS>0
  reflectedLight.directDiffuse+=directLight.color*pow(saturate(dot(-geometryViewDir,directionalLights[0].direction)),3.)*.55*BRDF_Lambert(diffuseColor.rgb*vec3(1.15,1.2,.45));
 #endif`); };
  m.customProgramCacheKey = () => 'leaf1'; return m;
}
```

Taip pat pasuk lapų kortelių normales nuo lajos centro į išorę (Blenderyje, `build_props.py`): lapija atrodo tūrinė, o ne iš popieriaus.

### 11. Ratų vėžės ✎

Šuliniai, lopai ir įtrūkimai jau yra `extras.js`. Trūksta to, ką akis mato pirmiausia: šviesesnių, nušlifuotų vėžių išilgai juostos ir tamsios juostos per vidurį.

- Juosta kiekvienai eismo juostai: taškai iš `pos(e, s, 1, laneOff(e, i))` kas 4 m, plotis 2.6 m, aukštis `roadY + .008`, viena sujungta geometrija 200 m plytelei.
- `polygonOffsetFactor: -1`, `depthWrite: false`, `transparent: true`. Fragmente (`x` = −1..1 skersai juostos):

```glsl
float tr=exp(-pow((abs(x)-.58)*5.5,2.)), oil=exp(-pow(x*3.2,2.)); float n=ns(vec2(x*2.,along*.25));
vec3 col=mix(vec3(.02),vec3(.30),tr); float alpha=(tr*.10+oil*.16)*(.5+n); // roughness: .78 vėžėse, .6 alyvoje
```

- Prieš stop liniją (paskutiniai 12 m, `stopS`) alyvą ×2 ir juodos stabdymo žymės. Baltas linijas nudėvėk: `opacity *= mix(.45, 1., smoothstep(.3,.6,ns(uv*1.5)))` ten, kur kerta vėžes.

Šaltinis principui (kartojama tekstūra + dekalai): [polycount](https://polycount.com/discussion/237832/creating-roads-techniques) (paieška).

### 12. Priekinis stiklas ✅ (lašams dar reikia derinimo)

```js
export function windscreen(U, sunDir, sunCol) { // plokštuma/stiklas prieš kamerą, uv 0..1
  return new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor,
    uniforms: { uT: U.time, uWet: U.wet, uSun: { value: sunDir }, uCol: { value: sunCol }, uVis: { value: 1 }, uWipe: { value: 0 } },
    vertexShader: 'varying vec2 vUv;varying vec3 vW;void main(){vUv=uv;vec4 w=modelMatrix*vec4(position,1.);vW=w.xyz;gl_Position=projectionMatrix*viewMatrix*w;}',
    fragmentShader: `varying vec2 vUv;varying vec3 vW;uniform float uT,uWet,uVis,uWipe;uniform vec3 uSun,uCol;
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
void main(){vec3 V=normalize(vW-cameraPosition);float m=max(dot(V,uSun),0.);
 float dirt=.35+.65*n(vUv*vec2(9.,5.))*n(vUv*vec2(70.,40.)); float arc=abs(fract(length(vUv-vec2(.35,-.25))*34.)-.5)*2.; dirt*=.8+.2*arc;
 float glare=(pow(m,6.)*.05+pow(m,60.)*.35)*dirt*uVis;
 vec3 c=uCol*glare; float a=clamp(glare*.12,0.,.5);
 c+=vec3(.045,.045,.05)*(1.-smoothstep(0.,.75,vUv.y))*(.6+.4*n(vec2(vUv.x*7.,vUv.y*3.)))*clamp(uSun.y*2.,0.,1.); // prietaisų skydo atspindys
 if(uWet>.01){for(int k=0;k<2;k++){vec2 p=vUv*vec2(46.,28.)*(k==0?1.:1.9)+float(k)*9.,i=floor(p),f=fract(p)-.5;float r=h(i),l=fract(uT*.22+r*9.);float s=(1.-smoothstep(0.,max(.02,.24*(1.-l)*r),length(f-(vec2(r,h(i+4.))-.5)*.5)))*step(.25,r);c+=s*vec3(.20,.22,.24)*uWet*(1.-uWipe);a=max(a,s*.35*uWet*(1.-uWipe));}}
 gl_FragColor=vec4(c,a);}` });
}
```

- `uCol` = `sun.color * sun.intensity`. `uVis`: `solidsNear` spindulys link saulės, glotninti per .2 s, kad už namo akinimas dingtų.
- Skydo atspindys apatinėje stiklo dalyje: `.045`. Tikras stiklas statmenai atspindi ~4 %.
- Bandyme lašai kiek panašūs į sniegą: mažink `s*.35` iki `.18`, valytuvui varyk `uWipe`.
- Saulės skydelis (mygtukas) = įtikinamas ir naudingas egzaminui.

Šaltiniai: [dashboard veiling glare](https://www.diva-portal.org/smash/get/diva2:18109/FULLTEXT01.pdf), [MSFS dėl 4 %](https://devsupport.flightsimulator.com/t/have-glass-windshield-reflection-shaders-changed/4314) (paieška).

### 13. Dažai ir atspindžiai ✎

```js
paint = new T.MeshPhysicalMaterial({ color, metalness: .55, roughness: .42, clearcoat: 1, clearcoatRoughness: .04 }); // baltai, juodai: metalness 0
for (const m of [paint, glass, chrome]) { m.envMap = envRT.texture; m.envMapIntensity = .6; } // kitaip ims scene .14
```

- Oficialus three automobilio pavyzdys: `metalness 1, roughness .5, clearcoat 1, clearcoatRoughness .03` ([webgl_materials_car](https://github.com/mrdoob/three.js/blob/r188/examples/webgl_materials_car.html)).
- Physical tik savo mašinai ir artimiausioms 6. Kitoms `MeshStandardMaterial` su `roughness .25`.
- Kad atsispindėtų namai: `CubeCamera` 256 px, viena siena per kadrą, atnaujinti kas ~40 m, tik pastatai, dangus, kelias. Pigi versija: užfiksuoti vieną kartą užkraunant, taip daro [Grid Hour](https://discourse.threejs.org/t/grid-hour-a-multiplayer-racing-game-built-with-three-js-that-loads-in-1-8-mb-on-mobile/98966) (paieška).

### 14. Dinaminė raiška ir biudžetas ✎

```js
let pr = 1, acc = 0, n = 0, cool = 0; const cap = () => Math.min(devicePixelRatio, 1.5, Math.sqrt(3e6 / (innerWidth * innerHeight)));
function drs(dt) { if (dt > .25 || document.hidden) return; acc += dt; if (++n < 90) return; const fps = n / acc; acc = n = 0; if (cool-- > 0) return;
  const t = fps < 50 ? Math.max(.6, pr - .1) : fps > 58 ? Math.min(cap(), pr + .05) : pr; if (Math.abs(t - pr) > .01) { pr = t; renderer.setPixelRatio(pr); comp.setPixelRatio(pr); cool = t < pr ? 1 : 4; } }
```

Leidžia greitai žemyn, lėtai aukštyn, kad nesiūbuotų. Slenksčiai iš [atlas-drive](https://github.com/MohammedSafwan10/atlas-drive): < 45 minus .1, > 58 plius .05, pikselių lubos 1.6 M vidutinei ir 3 M aukštai kokybei. Mes imam 50, nes komponavimas brangesnis. Keičiant raišką perskiriami buferiai, todėl galimas trūktelėjimas: siūlyk ir fiksuotą kokybę.

| Rodiklis (blogiausias kadras) | Riba | Šaltinis |
|---|---|---|
| Draw calls | 300 | [threejs-game-skills](https://github.com/majidmanzarpour/threejs-game-skills) `technical-art.md` |
| Trikampiai | 750k | ten pat |
| Šešėlių žemėlapis | 2048 kaskadai | ten pat |
| Kadro laikas | 16.6 ms, tikslas 11 | mūsų |

Kelią, pastatus ir reljefą matyk per `renderer.info.render`. Slow Roads detales laiko tik siaurame koridoriuje prie kelio, o ciklo atmintį skiria iš anksto. Net ten tik 52 % žaidėjų turi virš 55 FPS ([web.dev](https://web.dev/articles/slow-roads), pilnai skaityta GitHub kopija). Mums: `Scatter.update` kaskart kuria `cand` masyvą, jį verta perpanaudoti.

### 15. Interjerai už stiklo: tik parduotuvėms

Išbandžiau interior mapping ant butų langų: **atrodė prasčiau** nei mūsų atlasas su užuolaidomis ir gėlėmis, nes dingo detalės. Palik tik `retail` pirmam aukštui iki 40 m. Paruošta: [three-fenestra](https://www.npmjs.com/package/three-fenestra) `glslCore` funkcija `imRoomBoxUV()` ir 4×4 kambarių atlasas.

## Ko nedaryti

- WebGPU/TSL perėjimas dabar: gražiausi 2026 m. pavyzdžiai (Threejs-Punk, Porsche Driving Experience) juo remiasi, bet mums tektų perrašyti visus `onBeforeCompile`.
- Bloom visam vaizdui, chromatinė aberacija, stiprus grūdas: slepia ženklus, o jie egzamine svarbiausi.
- `transmission` stiklams: papildomas scenos piešimas.

## AI promptų šablonai

Citatos tikslios, originalo kalba. „Skaityta“ = mačiau visą failą.

**A. Prašyk efektų vardais, ne „AAA“.** alex saint, X gidas „How to make a three.js game that looks like Unreal Engine with Claude“ ([šaltinis](https://x.com/alexsssaint/status/2118297765092442622), paieška, viso gido nemačiau):
> "Make it look AAA" gets you bloom on everything.

Jo eilė pagal ištrauką: `RenderPass -> GTAOPass (half-res) -> motion blur -> UnrealBloomPass (only lamps, emissives, sun) -> OutputPass (ACES + sRGB) -> TAA -> film grain`. r188 GTAO ir TAA pass'ų nebėra, todėl mūsų variantas yra Nr. 2.

**B. Forma, medžiagos, šviesa, efektai: tokia tvarka.** [threejs-aaa-graphics-builder](https://github.com/majidmanzarpour/threejs-game-skills) (skaityta):
> Glow does not make primitives look AAA. Build authored forms first, then materials, then lighting, then effects — in that order.

**C. Pradėk nuo ekrano nuotraukos ir balo.** Ten pat (skaityta):
> For an existing game, score the affected views and pick the weakest surfaces.

> Score active-play screenshots — not title screens, not isolated showroom models.

Jų automatinis nesėkmės kriterijus: „Fog, darkness, bloom, or particles are standing in for missing authored geometry.“

**D. Pasakyk, kuo tai NETURI būti.** [3d-prompt-collection](https://github.com/petergpt/3d-prompt-collection), „Clear-Air Cockpit“ (skaityta):
> It must not be an arcade ring course, a toy dashboard with fake gauges, an exterior-only flyby, or a hazy low-detail terrain.

Ten pat pirmas kadras aprašomas atskirai: „FIRST FRAME - ALREADY FLYING, ALREADY GLORIOUS“.

**E. Medžiagas aprašyk per nusidėvėjimą ir šviesą.** Ten pat (skaityta):
> brushed panel metal, worn screws, glass over instruments with faint reflections of the pilot-side window light, sun flare crossing gauge glass in turns

**F. Techniniai rėmai prompte.** Good FortuneX, vyšnių miestelis ([awesome-opus-5-5-prompts](https://github.com/TripoGrowthLab/awesome-opus-5-5-prompts), skaityta):
> Merge static objects by material into a small number of meshes so it runs on ordinary computers; provide a High / Medium / Low quality switch.

**G. Lygiagretūs agentai su sutartimi.** [turbo-kart-rally](https://github.com/bridge-mind/turbo-kart-rally) (skaityta). Visas promptas trumpas:
> I need you to launch five opus 5.5 sub-agents and help me build a triple A quality game that is a clone of Mario Kart. What I want you to do is I want you to launch these sub-agents, build the game without asking me any questions at all, and use 3JS to build the game. And once you're done, report back to me.

Rezultatą nulėmė ne promptas, o darbo būdas: pirma architektūros sutartis, tada „No sub-agent edited another's files.“

**H. Automatinė juodo kadro patikra.** Tikro Liuksemburgo žaidimas iš OSM, [donmutti/city CLAUDE.md](https://github.com/donmutti/city) (skaityta):
> The black-frame check is the one that earns its keep: a camera trapped inside a building renders nothing, throws nothing, and passes every other test.

**I. Žaidžiantis testas.** [vibegamer.io](https://vibegamer.io/blog/claude-fable-5-2-threejs-3d-game) (paieška):
> Write a Playwright script that starts a local server, plays the game automatically from start to finish, takes screenshots at key moments, and fails on console errors.

**J. Nuoroda vietoj aprašymo.** Ralio simuliatorius su Opus 5.6: autorius parodė 45 s klipą ir paprašė „make me a rally“ (korėjiškai), tada šešios versijos per parą, o kameros drebėjimas matuotas pikseliais ([riskyrecipe](https://www.riskyrecipe.com/en/posts/rally-simulator/), paieška). Mums: tikro Kauno kadras iš tos pačios vietos šalia žaidimo kadro.

### Mūsų promptas pagal šiuos šablonus

```text
Atidaryk žaidimą taškuose [Regitra], [Vilijampolė], [žiedas], oru clear/rain/evening. Nufotografuok 1920x1080 iš vairuotojo vietos.
Kiekvieną kadrą palygink su tikra tos vietos nuotrauka ir įvertink 0-3: geometrija, medžiagos, šviesa, oras, kelias, augalija, kabina.
Taisyk TIK silpniausią paviršių, viena priežastis vienu metu. Tvarka: forma, medžiaga, šviesa, efektai.
Neturi būti: pieniško bloom, plokščių šešėlių, vienodų langų, pilko veidrodinio kelio lyjant, juodų žolės kuokštų.
Ženklai ir šviesoforai turi likti įskaitomi iš 60 m visais orais.
Ribos: draw calls <= 300, trikampiai <= 750k, kadras <= 11 ms. Keisk tik game/src/[failas].
Pabaigoje: tie patys kadrai prieš ir po, renderer.info skaičiai, konsolės klaidos = 0, nė vieno juodo kadro. Jei balas nepakilo, atšauk pakeitimą.
```

## Video, kuriuos verta pažiūrėti pačiam (nežiūrėti, transkriptų neturiu)

- [How I Built a 3D Game With AI (Claude Code + Three.js)](https://www.youtube.com/watch?v=urtH2VynIfA): pagal aprašą promptas nuo 2:14.
- [Claude Code Built My 3D Game: Full Three.js Tutorial](https://www.youtube.com/watch?v=oYoi67-O1B8): lenktynės su savais GLSL šeideriais.
- [Turn your drawing into a playable game](https://www.youtube.com/watch?v=dP8yHfIQHSE): darbas pagal nuorodinį paveikslą.
- [Blosm Add-on: Build Realistic Cities in Blender](https://www.youtube.com/watch?v=y5fEy3nmBgo): OSM miestas Blenderyje.
- SimonDev, „How do Major Video Games Render Grass?“: kodas perskaitytas, žr. Nr. 4.

Artimiausias konkurentas: [Roadarium](https://discourse.threejs.org/t/roadarium-drive-the-real-streets-of-119-cities-in-your-browser/95169) (three.js + OSM, kodą rašė AI agentai, paieška). Jų grafikos techninio aprašo neradau.
