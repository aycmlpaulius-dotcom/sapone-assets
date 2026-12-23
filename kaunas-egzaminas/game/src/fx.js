// Medžiagų efektai: langų stiklas, šlapias kelias, oro perspektyva, lapija. Pagal docs/TYRIMAS_GRAFIKA.md.
import * as T from 'three';
export const NS = `float hs(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hs(i),hs(i+vec2(1,0)),f.x),mix(hs(i+vec2(0,1)),hs(i+1.),f.x),f.y);}`;
export const night = { value: 0 };
export function windows(m) {
  m.onBeforeCompile = s => { s.uniforms.uNight = night;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWn;varying vec3 vWp;').replace('#include <begin_vertex>', '#include <begin_vertex>\n vWn=normal;vWp=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vWn;varying vec3 vWp;uniform float uNight;${NS}`)
      .replace('#include <map_fragment>', `#include <map_fragment>
 float side=dot(vWp.xz,vec2(-vWn.z,vWn.x)); float stain=ns(vec2(side*.55,vWp.y*.16))*.6+ns(vec2(side*2.3,vWp.y*.5))*.4; diffuseColor.rgb*=mix(.84,1.07,stain); diffuseColor.rgb*=mix(.72,1.,smoothstep(0.,.35,vMapUv.y));`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
 vec2 wc=floor(vec2(vMapUv.x*4.,vMapUv.y))+floor(vWn.xz*3.+.5)*31.+floor(vWp.xz*.02)*7.; float wid=hs(wc), gl=(1.-smoothstep(.10,.18,roughnessFactor))*step(abs(vWn.y),.3);`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 if(gl>.01){vec2 j=(vec2(hs(wc+3.1),hs(wc+7.7))-.5)*.05+(vec2(ns(vMapUv*vec2(26.,7.)),ns(vMapUv*vec2(26.,7.)+40.))-.5)*.02; normal=normalize(normal+gl*(viewMatrix*vec4(-vWn.z*j.x,j.y,vWn.x*j.x,0.)).xyz);}`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
 totalEmissiveRadiance*=step(1.-.38*uNight,wid)*mix(.45,1.25,hs(wc+5.))*mix(vec3(1.),vec3(.72,.92,1.25),step(.86,hs(wc+11.)));`); };
  m.customProgramCacheKey = () => 'win3'; return m;
}
export function road(m, U, amt) { // stambi variacija + balos
  m.onBeforeCompile = s => { s.uniforms.uWet = U.wet; s.uniforms.uT = U.time;
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float uWet,uT;${NS}
vec2 ripG(vec2 p){vec2 g=vec2(0.);for(int k=0;k<2;k++){vec2 q=p*(k==0?3.1:4.7)+float(k)*17.3,c=floor(q),f=fract(q)-.5;float h=hs(c),t=fract(uT*(.9+h*.5)+h*7.),r=length(f-(vec2(h,hs(c+9.))-.5)*.4);float w=sin((r-t*.5)*42.)*(1.-smoothstep(0.,.07,abs(r-t*.5)))*(1.-t);g+=normalize(f+1e-4)*w;}return g;}`)
      .replace('#include <map_fragment>', `#include <map_fragment>\n float mv=ns(vMapUv*.31)*.6+ns(vMapUv*.087+7.)*.9+ns(vMapUv*1.7)*.25-.87; vec3 alt=texture2D(map,vMapUv*.37+.31).rgb; diffuseColor.rgb=mix(diffuseColor.rgb,alt,.35)*(1.+mv*${amt.toFixed(2)});`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
 float pud=smoothstep(.62,.7,ns(vMapUv*.7+3.)*.7+ns(vMapUv*2.3)*.3)*uWet; diffuseColor.rgb*=mix(1.,.48,uWet); roughnessFactor=mix(mix(roughnessFactor,.55,uWet),.05,pud);`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\n reflectedLight.indirectSpecular*=mix(1.,mix(.22,.6,pud),uWet);`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
 if(uWet>.01){vec2 rg=ripG(vMapUv*4.)*.22*pud*(1.-smoothstep(12.,45.,vViewPosition.z)); normal=normalize(mix(normal,nonPerturbedNormal,pud*.92+uWet*.35*(1.-pud))+(viewMatrix*vec4(rg.x,0.,rg.y,0.)).xyz);}`); };
  m.customProgramCacheKey = () => 'road' + amt; return m;
}
export function airFog(b = 1 / 90) {
  const C = T.ShaderChunk; C.fog_pars_vertex = `#ifdef USE_FOG\n varying float vFogDepth; varying vec3 vFogV;\n#endif`; C.fog_vertex = `#ifdef USE_FOG\n vFogDepth=-mvPosition.z; vFogV=mvPosition.xyz;\n#endif`;
  C.fog_pars_fragment = C.fog_pars_fragment.replace('varying float vFogDepth;', 'varying float vFogDepth; varying vec3 vFogV;');
  C.fog_fragment = `#ifdef USE_FOG
  #ifdef FOG_EXP2
    float fD=length(vFogV), fK=clamp((vec4(vFogV,0.)*viewMatrix).y*${b.toFixed(5)},-1.5,8.); float fH=abs(fK)<1e-3?1.:(1.-exp(-fK))/fK; float fogFactor=1.-exp(-fogDensity*fogDensity*fD*fD*fH);
  #else
    float fogFactor=smoothstep(fogNear,fogFar,vFogDepth);
  #endif
    vec3 fC=fogColor;
  #if defined(STANDARD) && NUM_DIR_LIGHTS>0
    fC+=directionalLights[0].color*.06*pow(max(dot(normalize(vFogV),directionalLights[0].direction),0.),8.);
  #endif
    gl_FragColor.rgb=mix(gl_FragColor.rgb,fC,fogFactor);
  #endif`;
}
export function leaf(m, U) {
  m.onBeforeCompile = s => { s.uniforms.uT = U.time;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uT;').replace('#include <begin_vertex>', `#include <begin_vertex>
 #ifdef USE_INSTANCING
 vec2 wp=instanceMatrix[3].xz; float k=max(position.y-1.5,0.)*.12; transformed.xz+=vec2(sin(uT*.9+wp.x*.13),cos(uT*.7+wp.y*.11))*.03*k*k+.012*sin(uT*6.+position.yz*5.+wp.x)*min(k,1.);
 #endif`);
    s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
 #if NUM_DIR_LIGHTS>0
  reflectedLight.directDiffuse+=directLight.color*pow(saturate(dot(-geometryViewDir,directionalLights[0].direction)),3.)*.55*BRDF_Lambert(diffuseColor.rgb*vec3(1.15,1.2,.45));
 #endif`); };
  m.customProgramCacheKey = () => 'leaf1'; return m;
}
