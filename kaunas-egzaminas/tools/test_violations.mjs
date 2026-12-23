import {open,S} from './browser.mjs';const {p,done}=await open('q=low&mode=short',8094,{width:320,height:180});
const r=await p.evaluate(()=>{G.hold=1;const N=G.Nav,W=G.W,out={},V=e=>e.core&&e.c>1&&!e.rb&&!e.br&&e.len>70;
const clear=()=>{for(const c of G.cars){c.on=false;c.root.visible=false;}};
function run(name,want,pick,o={}){G.start();G.ex.tasks=[];G.X.clearTemp();G.ex.obst=null;G.begin();G.setBelt(o.belt!==false);const x=G.ex,c=G.car;const q0=pick();if(!q0){out[name]='NĖRA VIETOS';return;}const [e,d,s]=q0,off=o.off??N.laneOff(e,0);const q=N.pos(e,s,d,o.off0??off,{});c.reset(q.x,q.z,q.a+(o.rev?Math.PI:0));x.C=null;x.ap=null;x.R=[];c.start();if(!c.manual)c.gear='D';else{c.gear=o.gear??1;}c.hand=0;c.v=o.v??8;if(c.manual)c.rpm=2000;
G.auto=(i,dt)=>{if(!o.stay)clear();const l=N.project(e,c.x,c.z),ss=d>0?l.s:e.len-l.s,ahead=N.pos(e,Math.min(ss+7*(o.rev?-1:1),e.len),d,off,{});let h=N.wrap(Math.atan2(ahead.z-c.z,ahead.x-c.x)-c.yaw);if(o.str)h=N.wrap(q.a-c.yaw);if(ss>e.len-3)h=0;i.wheel=true;i.steer=N.clamp(h*1.2,-1,1);if(o.turn&&ss>e.len-N.sbEnd(e,d)-2)i.steer=o.turn;i.hand=0;i.clutch=o.clutch||0;const er=(o.v??8)-c.v;i.thr=o.thr??N.clamp(er*.4+.1,0,1);i.brk=er<-1?.4:0;o.tick?.(e,d,ss,x);};
for(let i=0;i<(o.T||10)*50&&G.state==='drive';i++)G.step(.02);const ids=[...new Set(x.errs.map(e=>e.id))];out[name]=(ids.includes(want)?'OK ':'NEPAGAUTA ')+ids.join(',');G.auto=null;}
const find=(f,back=35)=>()=>{for(const e of G.E)if(V(e))for(const d of e.o?[1]:[1,-1])if(f(e,d))return[e,d,Math.max(5,N.stopS(e,d)-back)];};
let t=0;run('raudona','red_light',()=>{for(let k=0;k<200;k++){const r=find((e,d)=>N.ctl(e,d)==='signal'&&'r'===N.signal(e,d,G.simT??0)&&'r'===N.signal(e,d,(G.simT??0)+7))();return r;}},{T:7});
run('stop zenklas','stop_sign',find((e,d)=>N.ctl(e,d)==='stop'),{T:7});
run('greitis','speeding',find((e,d)=>e.v===30&&e.len>150,130),{v:14,T:7});
run('dirzas','no_seatbelt',find((e,d)=>e.len>150,130),{belt:false,T:8});
run('priespriesine','oncoming_lane',find((e,d)=>!e.o&&e.len>150,130),{off:-1.5,T:6});
run('vienpusis','no_entry',()=>{const e=G.E.find(e=>e.n.startsWith('Panerių')&&e.o&&e.len>90&&V(e));return[e,1,e.len*.7]},{rev:true,T:6});
run('pesciasis','crosswalk_unchecked',()=>{const e=G.E.find(e=>V(e)&&e.zeb.length&&e.zeb[0].s>40&&N.ctl(e,1)!=='signal');return[e,1,e.zeb[0].s-32]},{T:6,tick:(e)=>{if(G.peds.every(p=>p.z!==e.zeb[0]))G.force(e.zeb[0]);}});
G.start();G.ex.tasks=[];G.X.clearTemp();G.ex.obst=null;G.begin();G.demo();G.ap.ui={belt:v=>G.setBelt(v),ind(){}};for(let i=0;i<9000&&G.state==='drive';i++)G.step(.02);out['be posukio']=JSON.stringify(G.ex.errs.reduce((a,e)=>(a[e.id]=(a[e.id]||0)+1,a),{}));G.demo(false);
run('bortelis','kerb',find((e,d)=>e.len>120&&e.c===2,100),{off:3.6,off0:1.4,T:5,v:5});
run('susidurimas','collision',find((e,d)=>e.len>120&&e.c===2,100),{T:9,v:7,tick:(e,d,s,x)=>{const c=G.cars[0];if(!x.pk){x.pk=[G.car.x+25*Math.cos(G.car.yaw),G.car.z+25*Math.sin(G.car.yaw),G.car.yaw];}Object.assign(c,{on:true,x:x.pk[0],z:x.pk[1],yaw:x.pk[2],v:0,s:s+25,e,d,L:4.5,cur:null});}});
run('staigus','harsh_brake',find((e,d)=>e.len>150&&e.zeb.length===0,120),{v:12,T:5,tick:(e,d,s,x)=>{if(x.t>1.5)G.inp.brk=1,G.inp.thr=0;}});
G.O.gear='man';run('uzgeso','stall',find((e,d)=>e.len>150,120),{v:0,thr:0,gear:2,T:5});run('zema pavara','low_gear',find((e,d)=>e.len>200&&e.v>=50,180),{v:10.5,gear:2,T:9});run('neutrali','neutral',find((e,d)=>e.len>200,180),{v:9,gear:0,T:6});G.O.gear='auto';
// lygiagretus ir garažinis: teisinga ir neteisinga padėtis
const park=(ok)=>{G.start();const x=G.ex;let k=0;while(!x.tasks.find(t=>t.type==='parallel')&&k++<30)G.start();const X=G.ex,t=X.tasks.find(t=>t.type==='parallel');if(!t)return'nėra';G.begin();G.setBelt(true);const q=N.pos(t.e,t.s,t.d,t.o+(ok?0:-1.6),{});G.car.reset(q.x,q.z,q.a);X.task={...t,st:0,t:0};X.runTask(.02,{enter:true});return JSON.stringify(X.passed);};out.lygiagretus_gerai=park(1);out.lygiagretus_blogai=park(0);
return out;}).catch(e=>e.message);console.log(JSON.stringify(r,null,1));await done();
