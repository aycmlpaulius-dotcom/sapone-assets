"""Iškepa tikrą Kauno (Vilijampolė + Regitra) žemėlapį žaidimui.
Naudojimas: python bake_map.py <data_dir su Overture JSON + dem.npz> <out_dir>
Duomenys: Overture Maps 2026-12-16 (© OpenStreetMap contributors, Microsoft; ODbL), AWS Terrain Tiles."""
import json,sys,math,struct,hashlib,time
from collections import defaultdict,Counter
import numpy as np, shapely
from shapely import wkt
from shapely.geometry import LineString,Point,Polygon,box,MultiPolygon
from shapely.ops import unary_union,substring
from shapely.strtree import STRtree
D,OUT=sys.argv[1:3]
T0=time.time()
def log(*a): print(f'[{time.time()-T0:5.1f}s]',*a,flush=True)
L=lambda t:json.load(open(f'{D}/{t}.json'))
LON0,LAT0=23.860,54.9120
KX=111320*math.cos(math.radians(LAT0));KZ=111250
P=lambda lo,la:((lo-LON0)*KX,-(la-LAT0)*KZ)
A=P(23.8165,54.9275);B=P(23.8995,54.8985)
AREA=box(A[0],A[1],B[0],B[1]); CELL=40;TILE=200
gx0=math.floor(A[0]/TILE)*TILE;gz0=math.floor(A[1]/TILE)*TILE
NX=int(math.ceil((B[0]-gx0)/TILE)*TILE/CELL);NZ=int(math.ceil((B[1]-gz0)/TILE)*TILE/CELL)
def G(w):
    g=wkt.loads(w) if isinstance(w,str) else w
    return shapely.transform(g,lambda c:np.c_[(c[:,0]-LON0)*KX,-(c[:,1]-LAT0)*KZ])
hsh=lambda s:int(hashlib.md5(str(s).encode()).hexdigest()[:8],16)
# ---------- reljefas
from numpy import pi
dem=np.load(f'{D}/dem.npz');DM=dem['D'];n=2**int(dem['z'])
def blur(a,s):
    r=int(3*s);k=np.exp(-.5*(np.arange(-r,r+1)/s)**2);k/=k.sum()
    a=np.pad(a,r,mode='edge');a=np.apply_along_axis(lambda v:np.convolve(v,k,'valid'),0,a);return np.apply_along_axis(lambda v:np.convolve(v,k,'valid'),1,a)
DS=blur(DM,4.5)
def demat(x,z,S=DS):
    lo=x/KX+LON0;la=-z/KZ+LAT0
    u=((lo+180)/360*n-dem['X0'])*256;v=((1-math.asinh(math.tan(math.radians(la)))/pi)/2*n-dem['Y0'])*256
    i,j=int(v),int(u);fv,fu=v-i,u-j
    return (S[i,j]*(1-fu)+S[i,j+1]*fu)*(1-fv)+(S[i+1,j]*(1-fu)+S[i+1,j+1]*fu)*fv
H=np.array([[demat(gx0+i*CELL,gz0+j*CELL) for i in range(NX+1)] for j in range(NZ+1)])
def h(x,z):
    u=(x-gx0)/CELL;v=(z-gz0)/CELL;i=min(max(int(u),0),NX-1);j=min(max(int(v),0),NZ-1);fu,fv=u-i,v-j
    a,b,c,d=H[j,i],H[j,i+1],H[j+1,i],H[j+1,i+1]
    return a+(b-a)*fu+(c-a)*fv if fu+fv<=1 else d+(c-d)*(1-fu)+(b-d)*(1-fv)
log('grid',NX,NZ,'h',H.min().round(1),H.max().round(1))
# ---------- keliai
CL={'motorway','trunk','primary','secondary','tertiary','residential','unclassified','living_street','service'}
RANK={'motorway':7,'trunk':6,'primary':5,'secondary':4,'tertiary':3,'unclassified':2,'residential':2,'living_street':1,'service':0}
seg=[s for s in L('segment') if s['subtype']=='road']
flags=lambda s,f:[r for r in s['road_flags'] or [] if f in r['values']]
nm=lambda s:((s['names'] or {}).get('primary') or '')
conn={}
for c in L('connector'): conn[c['id']]=G(c['geometry']).coords[0]
E=[];foot=[]
OVR={}
try: OVR=json.load(open(f'{D}/lanes.json'))
except FileNotFoundError: pass
for s in seg:
    g=G(s['geometry'])
    if not g.intersects(AREA): continue
    if s['class'] in('footway','path','pedestrian','cycleway','steps'):
        if not flags(s,'is_tunnel') and not flags(s,'is_bridge'): foot.append((g,s['class'],s['subclass']))
        continue
    if s['class'] not in CL or flags(s,'is_under_construction'): continue
    ow=0;priv=False
    for a in s['access_restrictions'] or []:
        w=a['when'] or {}
        if a['access_type']=='denied' and not w.get('mode') and not w.get('using') and not w.get('vehicle'):
            if w.get('heading')=='backward': ow=1
            elif w.get('heading')=='forward': ow=-1
            elif not w.get('during'): priv=True
    v=next((r['max_speed']['value'] for r in s['speed_limits'] or [] if r['max_speed'] and not r['when']),None)
    if v is None: v={'living_street':20,'service':20}.get(s['class'],50)
    cs=sorted(s['connectors'],key=lambda c:c['at'])
    ln=g.length;co=list(g.coords)
    lid=next((x['record_id'].split('@')[0] for x in s['sources'] if x['record_id'] and x['record_id'][0]=='w'),None)
    for a,b in zip(cs,cs[1:]):
        if b['at']-a['at']<1e-6: continue
        q=substring(g,a['at'],b['at'],normalized=True)
        if q.length<.3 or q.geom_type!='LineString': 
            if q.geom_type!='LineString': continue
        mid=(a['at']+b['at'])/2
        inr=lambda f:any((r['between'] or [0,1])[0]<=mid<=(r['between'] or [0,1])[1] for r in flags(s,f))
        if inr('is_tunnel') and s['class']!='service': pass
        e=dict(a=a['connector_id'],b=b['connector_id'],pts=[tuple(p) for p in q.coords],cls=s['class'],name=nm(s),v=v,ow=ow,priv=priv,sub=s['subclass'],link=s['subclass']=='link',br=inr('is_bridge'),sa=s['id'],sb=s['id'],osm=lid)
        if ow==-1: e['pts'].reverse();e['a'],e['b']=e['b'],e['a'];e['ow']=1
        E.append(e)
proh=set()
for s in seg:
    for t in s['prohibited_transitions'] or []:
        if len(t['sequence'])==1 and not (t['when'] or {}).get('during') : proh.add((s['id'],t['sequence'][0]['connector_id'],t['sequence'][0]['segment_id']))
log('edges raw',len(E),'proh',len(proh))
# sujungiam 2 laipsnio mazgus
def inc(E):
    N=defaultdict(list)
    for i,e in enumerate(E):
        if e: N[e['a']].append(i);N[e['b']].append(i)
    return N
N=inc(E)
for k in list(N):
    I=[i for i in N[k] if E[i]]
    if len(I)!=2 or I[0]==I[1]: continue
    x,y=E[I[0]],E[I[1]]
    if any(x[q]!=y[q] for q in('cls','name','v','ow','priv','br','sub')): continue
    if x['ow']:
        if x['b']==k and y['a']==k: pass
        elif y['b']==k and x['a']==k: x,y=y,x;I.reverse()
        else: continue
    else:
        if x['a']==k: x['pts'].reverse();x['a'],x['b']=x['b'],x['a'];x['sa'],x['sb']=x['sb'],x['sa']
        if y['b']==k: y['pts'].reverse();y['a'],y['b']=y['b'],y['a'];y['sa'],y['sb']=y['sb'],y['sa']
    if x['a']==k: continue
    x['pts']+=y['pts'][1:];x['b']=y['b'];x['sb']=y['sb'];E[I[1]]=None
    N[x['b']]=[I[0] if i==I[1] else i for i in N[x['b']]];N[k]=[]
E=[e for e in E if e];N=inc(E)
log('edges merged',len(E))
# žiedai
def bear(p,q): return math.atan2(q[1]-p[1],q[0]-p[0])
out1=defaultdict(list)
for i,e in enumerate(E):
    e['rb']=0
    if e['ow'] and e['cls']!='service': out1[e['a']].append(i)
rbs=[]
for i,e in enumerate(E):
    if not e['ow'] or e['rb'] or e['cls']=='service': continue
    st=[(e['b'],[i],LineString(e['pts']).length)]
    while st:
        k,path,l=st.pop()
        if k==e['a']:
            c=[p for j in path for p in E[j]['pts'][:-1]]
            if len(c)>5:
                pg=Polygon(c)
                if pg.is_valid and 4*pi*pg.area/pg.length**2>.80 and not pg.exterior.is_ccw: # z žemyn => prieš laikrodį realybėje
                    rbs.append(pg)
                    for j in path: E[j]['rb']=len(rbs)
                    break
            continue
        if l>330 or len(path)>14: continue
        for j in out1[k]:
            if j not in path: st.append((E[j]['b'],path+[j],l+LineString(E[j]['pts']).length))
log('roundabouts',[(round(p.centroid.x),round(p.centroid.y),round(p.length)) for p in rbs])
# juostos ir plotis
for e in E:
    c=e['cls'];two=not e['ow']
    lw={'primary':3.5,'trunk':3.6,'motorway':3.6,'secondary':3.4,'tertiary':3.3,'residential':2.9,'unclassified':3,'living_street':2.7,'service':2.4}[c]
    f,b=(1,1) if two else (1,0)
    if e['ow'] and not e['link']:
        if c in('trunk','motorway','primary'): f=2
        if ('Panerių' in e['name'] or 'Linkuvos' in e['name'] or 'Brastos' in e['name']): f=2
        if c in('residential','service','living_street'): lw=3.8 if c!='service' else 3.4
    if e['rb']: lw=max(lw,4.2)
    if e['link']: lw=4
    o=OVR.get(e['osm'] or '')
    if o: f,b=o
    if c=='service' and e['sub']=='parking_aisle': lw=2.8
    e['f'],e['bk'],e['lw']=f,b,lw;e['w']=lw*(f+b)+(0.5 if RANK[c]>=3 else 0)
    e['g']=LineString(e['pts'])
main=[e for e in E if RANK[e['cls']]>0]
# ---------- infrastruktūros taškai
inf=L('infrastructure');pt=defaultdict(list)
for x in inf:
    if x['class'] in('crossing','traffic_signals','stop','give_way','bus_stop','street_lamp','bench','waste_basket') and x['geometry'].startswith('POINT'):
        p=G(x['geometry'])
        if AREA.contains(p): pt[x['class']].append((p,dict(x['source_tags'] or [])))
log({k:len(v) for k,v in pt.items()})
mtree=STRtree([e['g'] for e in main])
def snap(p,d=6):
    r=mtree.query_nearest(p,max_distance=d,return_distance=False)
    return main[r[0]] if len(r) else None
deg=lambda k:sum(1 for i in N[k] if RANK[E[i]['cls']]>0)
npos={};
for e in E: npos[e['a']]=e['pts'][0];npos[e['b']]=e['pts'][-1]
# šviesoforų sankryžos
jn=[k for k in N if deg(k)>=3];jp=STRtree([Point(npos[k]) for k in jn])
par={};
def fd(a):
    while par.setdefault(a,a)!=a:a=par[a]
    return a
sigpt=defaultdict(list)
for p,t in pt['traffic_signals']:
    near=[jn[i] for i in jp.query(p.buffer(38)) if Point(npos[jn[i]]).distance(p)<38]
    if not near:
        e=snap(p,4)
        if e: e.setdefault('pedsig',[]).append(e['g'].project(p))
        continue
    near.sort(key=lambda k:Point(npos[k]).distance(p));near=[k for k in near if Point(npos[k]).distance(p)<Point(npos[near[0]]).distance(p)+14]
    for k in near[1:]: par[fd(k)]=fd(near[0])
    fd(near[0]);sigpt[near[0]].append(p)
S=defaultdict(list)
for k in list(par): S[fd(k)].append(k)
sig=[v for v in S.values()];sid={k:i+1 for i,v in enumerate(sig) for k in v}
log('signal junctions',len(sig),[(round(npos[v[0]][0]),round(npos[v[0]][1]),len(v)) for v in sig])
# prioritetai kiekvienam įvažiavimui
nid={k:i for i,k in enumerate(N)}
def ends(e):
    r=[('b',e['b'],e['pts'][-2],e['pts'][-1])]
    if not e['ow']: r.append(('a',e['a'],e['pts'][1],e['pts'][0]))
    return r
gw=STRtree([p for p,_ in pt['give_way']]) if pt['give_way'] else None;sp=STRtree([p for p,_ in pt['stop']])
used=set()
for e in E:
    e['ctl']={}
    for side,k,p0,p1 in ends(e):
        if deg(k)<3 and not (RANK[e['cls']]==0 and deg(k)>=2): e['ctl'][side]='none';continue
        if k in sid:
            mates=k and sid[k]; o=e['a'] if side=='b' else e['b']
            e['ctl'][side]='signal' if sid.get(o)!=mates or e['g'].length>45 else 'none'
            if RANK[e['cls']]==0:e['ctl'][side]='yield'
            continue
        if RANK[e['cls']]==0: e['ctl'][side]='yield';continue
        c=None
        L30=min(32,e['g'].length*.6);z=substring(e['g'],e['g'].length-L30,e['g'].length) if side=='b' else substring(e['g'],0,L30)
        for tr,nme,arr in((sp,'stop','stop'),(gw,'yield','give_way')):
            if tr is not None and len(tr.query(z.buffer(1.2),predicate='intersects')): c=nme;break
        if c is None:
            oth=[E[i] for i in N[k] if E[i] is not e and RANK[E[i]['cls']]>0]
            if any(o['rb'] for o in oth) and not e['rb']: c='yield'
            elif e['rb']: c='main'
            else:
                R=RANK[e['cls']]+(-.5 if e['link'] else 0);mx=max(RANK[o['cls']] for o in oth)
                same=[o for o in oth if o['name']==e['name'] and e['name']]
                rs=[RANK[o['cls']] for o in oth]
                if R<mx and sum(r>R for r in rs)>=2: c='yield'
                elif R>=3 and min(rs)<R: c='main'
                else: c='equal'
        e['ctl'][side]=c
# STOP/duoti kelią vienoje pusėje => kiti pagrindiniai
for k in N:
    I=[(E[i],s) for i in N[k] for s,kk,_,_ in ends(E[i]) if kk==k and s in E[i]['ctl'] and RANK[E[i]['cls']]>0]
    if any(e['ctl'][s] in('stop','yield') for e,s in I):
        for e,s in I:
            if e['ctl'][s]=='equal': e['ctl'][s]='main'
# atsitraukimas nuo sankryžos
for e in E:
    e['sb_']={}
    for side,k in(('a',e['a']),('b',e['b'])):
        d=0
        if deg(k)>=3 or (RANK[e['cls']]==0 and deg(k)>=2):
            p1,p2=(e['pts'][0],e['pts'][1]) if side=='a' else (e['pts'][-1],e['pts'][-2]);A0=bear(p1,p2)
            for i in N[k]:
                o=E[i]
                if o is e or RANK[o['cls']]==0: continue
                q1,q2=(o['pts'][0],o['pts'][1]) if o['a']==k else (o['pts'][-1],o['pts'][-2])
                an=abs((bear(q1,q2)-A0+pi)%(2*pi)-pi)
                if an>2.75: continue
                sn=max(.35,abs(math.sin(an)))
                d=max(d,(o['w']/2)/sn+(e['w']/2)*max(0,math.cos(an))/sn)
            d=min(d+3.2,19)
        elif deg(k)==2: # staigus posūkis be sankryžos: vieta švelniai kreivei
            p1,p2=(e['pts'][0],e['pts'][1]) if side=='a' else (e['pts'][-1],e['pts'][-2]);o=[E[i] for i in N[k] if E[i] is not e]
            if o:
                o=o[0];q1,q2=(o['pts'][0],o['pts'][1]) if o['a']==k else (o['pts'][-1],o['pts'][-2]);bn=pi-abs((bear(q1,q2)-bear(p1,p2)+pi)%(2*pi)-pi)
                if bn>.3: d=min(3+4*bn,9)
        e['sb_'][side]=min(d,e['g'].length*.45)
log(Counter(c for e in main for c in e['ctl'].values()))
# ---------- perėjos
cross=[]
for p,t in pt['crossing']:
    e=snap(p,3)
    if not e or e['rb']: continue
    m=t.get('crossing') or t.get('crossing:markings') or ''
    if m in('unmarked','no'): continue
    s=e['g'].project(p)
    if s<2 or s>e['g'].length-2: continue
    if any(c['e'] is e and abs(c['s']-s)<7 for c in cross): continue
    cross.append(dict(e=e,s=s,sig='signal' in m,hump='table' in str(t.get('traffic_calming'))))
log('zebras',len(cross))
# ---------- geometrija
fil=lambda g,r:g.buffer(r,quad_segs=5).buffer(-r,quad_segs=5)
ground=[e for e in E if not e['br']]
rd=unary_union([e['g'].buffer(e['w']/2,cap_style='round' if RANK[e['cls']] else 'flat',quad_segs=6) for e in ground if RANK[e['cls']]>0])
rd=fil(rd,6.5)
sv=unary_union([e['g'].buffer(e['w']/2,quad_segs=4) for e in ground if RANK[e['cls']]==0])
pk=[]
for x in inf:
    if x['class']=='parking' and 'POLYGON' in x['geometry']:
        g=G(x['geometry'])
        if AREA.intersects(g) and dict(x['source_tags'] or []).get('parking') not in('underground','multi-storey'): pk.append(g.buffer(0))
bl=[b for b in L('building') if not b['is_underground'] and b['class']!='roof']
BG=[];
for b in bl:
    g=G(b['geometry'])
    if g.geom_type=='MultiPolygon': g=max(g.geoms,key=lambda q:q.area)
    if g.area<12 or not AREA.contains(g): continue
    g=g.simplify(.35)
    if g.is_valid and g.geom_type=='Polygon': BG.append((g,b))
rdt=STRtree([e['g'] for e in main])
def hitsroad(g):
    return any(main[i]['g'].distance(g)<main[i]['w']/2-.6 for i in rdt.query(g.buffer(6)))
n0=len(BG);BG=[x for x in BG if not hitsroad(x[0])];log('buildings',n0,len(BG))
def trim(g): # pastato kampas negali kyšoti į važiuojamąją dalį
    r=[main[i]['g'].buffer(main[i]['w']/2+.7) for i in rdt.query(g.buffer(14)) if main[i]['g'].distance(g)<main[i]['w']/2+.7]
    if not r: return g
    q=g.difference(unary_union(r)).buffer(-.2,join_style='mitre').buffer(.2,join_style='mitre')
    if q.geom_type=='MultiPolygon': q=max(q.geoms,key=lambda z:z.area)
    return q if q.geom_type=='Polygon' and q.area>12 else None
BG=[(t,b) for g,b in BG for t in [trim(g)] if t is not None]
bu=unary_union([g for g,_ in BG]).buffer(.05)
asph=unary_union([rd,fil(unary_union([sv]+pk),2).difference(rd)]).difference(bu)
svc=asph.difference(rd)
walk_src=[e['g'].buffer(e['w']/2+(2.4 if RANK[e['cls']]>=3 else 1.7),quad_segs=5) for e in ground if RANK[e['cls']]>1 and not e['link'] and not(e['rb'] and 0)]
walk=fil(unary_union(walk_src),4)
fw=unary_union([g.buffer(1.1 if c!='cycleway' else 1.3,cap_style='flat') for g,c,_ in foot if c in('footway','pedestrian','cycleway')])
isl=[Polygon(r) for g in(rd.geoms if rd.geom_type=='MultiPolygon' else [rd]) for r in g.interiors]
small=unary_union([p for p in isl if p.area<260])
walk=unary_union([walk,small,fw]).difference(asph.buffer(.01)).difference(bu)
wat=unary_union([G(w['geometry']).buffer(0) for w in L('water') if 'POLYGON' in w['geometry']]).intersection(AREA)
log('unions done')
# ---------- ženklinimas
mk=[]
def rect(e,s,l,off,w):
    s2=min(s+l,e['g'].length)
    if s2-s<.2: return
    q=substring(e['g'],s,s2)
    if off: q=q.offset_curve(-off) # + = dešinė (z žemyn)
    if q.is_empty: return
    mk.append(q.buffer(w/2,cap_style='flat'))
def at(e,s,off=0):
    p=e['g'].interpolate(s);q=e['g'].interpolate(min(s+.5,e['g'].length));r=e['g'].interpolate(max(s-.5,0))
    a=math.atan2(q.y-r.y,q.x-r.x);return p.x-math.sin(a)*off,p.y+math.cos(a)*off,a
zs=defaultdict(list)
for c in cross: zs[id(c['e'])].append(c['s'])
for e in main:
    if e['cls'] in('living_street',): continue
    lo,hi=e['sb_']['a'],e['g'].length-e['sb_']['b']
    if hi-lo<4: continue
    W=e['lw'];n_=e['f']+e['bk'];x0=-W*n_/2
    lines=[]
    for i in range(1,n_):
        off=x0+W*i
        lines.append((off,'c' if (i==e['bk'] and e['bk']) else 'l'))
    if RANK[e['cls']]>=3: lines+= [(x0+.12,'e'),(-x0-.12,'e')]
    elif e['w']<5.4: lines=[]
    for off,t in lines:
        s=lo
        while s<hi:
            nearj=(hi-s<22 and e['ctl'].get('b') in('signal','stop','yield','main') and hi-lo>40) or (s-lo<22 and e['ctl'].get('a') in('signal','stop','yield','main') and hi-lo>40)
            solid=t=='e' or (nearj and RANK[e['cls']]>=3)
            l=4 if solid else 3;gap=0 if solid else (6 if t=='c' else 9)
            if not any(z-3.5<s+l and s<z+3.5 for z in zs[id(e)]): rect(e,s,min(l,hi-s),off,.12)
            s+=l+gap
arrows=[]
for c in cross:
    e=c['e'];w=e['w']-.5;k=int(w//1);x=-(k-1)/2
    for i in range(k):
        X,Z,a=at(e,c['s'],x+i);
        u,v=(math.cos(a)*2,math.sin(a)*2);pz=(-math.sin(a)*.25,math.cos(a)*.25)
        mk.append(Polygon([(X-u-pz[0],Z-v-pz[1]),(X+u-pz[0],Z+v-pz[1]),(X+u+pz[0],Z+v+pz[1]),(X-u+pz[0],Z-v+pz[1])]))
# stop linijos
for e in main:
    e['sl']={}
    for side in e['ctl']:
        c=e['ctl'][side]
        d=e['sb_'][side]
        s=e['g'].length-d if side=='b' else d
        zz=[z for z in zs[id(e)] if abs(z-s)<9]
        if zz: s=(min(zz)-3.4) if side=='b' else (max(zz)+3.4)
        s=max(.5,min(e['g'].length-.5,s));e['sl'][side]=s
        if c in('signal','stop','yield') and e['cls']!='living_street':
            W=e['lw']*(e['f'] if side=='b' else e['bk'])
            tot=e['lw']*(e['f']+e['bk'])
            lo_=(tot/2-W) if side=='b' else -tot/2
            if c=='yield':
                x=lo_+.35
                while x<lo_+W-.3:
                    X,Z,a=at(e,s,x+.25);sg=-1 if side=='b' else 1;t=(math.cos(a)*sg,math.sin(a)*sg);pz=(-math.sin(a)*.25,math.cos(a)*.25)
                    mk.append(Polygon([(X-pz[0],Z-pz[1]),(X+pz[0],Z+pz[1]),(X-t[0]*-.65,Z-t[1]*-.65)]));x+=.75
            else:
                X,Z,a=at(e,s,lo_+W/2);u=(math.cos(a)*.2,math.sin(a)*.2);pz=(-math.sin(a)*(W/2-.15),math.cos(a)*(W/2-.15))
                mk.append(Polygon([(X-u[0]-pz[0],Z-u[1]-pz[1]),(X+u[0]-pz[0],Z+u[1]-pz[1]),(X+u[0]+pz[0],Z+u[1]+pz[1]),(X-u[0]+pz[0],Z-u[1]+pz[1])]))
# parkavimo vietos
pspots=[]
for g in pk:
    if g.area<120: continue
    r=g.minimum_rotated_rectangle;c=list(r.exterior.coords);a,b=c[0],c[1];q=c[2]
    if math.dist(a,b)<math.dist(b,q): a,b,q=b,q,c[3]
    Ln,Wd=math.dist(a,b),math.dist(b,q);u=((b[0]-a[0])/Ln,(b[1]-a[1])/Ln);v=((q[0]-b[0])/Wd,(q[1]-b[1])/Wd)
    rows=[2.6] if Wd<13 else [2.6,Wd-2.6]
    if Wd>32: rows+=[Wd/2-2.6,Wd/2+2.6]
    for r_ in rows:
        for i in range(int(Ln//2.6)):
            s=(i+.5)*2.6;X,Z=a[0]+u[0]*s+v[0]*r_,a[1]+u[1]*s+v[1]*r_
            bx=Polygon([(X+su*u[0]*1.25+sv_*v[0]*2.5,Z+su*u[1]*1.25+sv_*v[1]*2.5) for su,sv_ in((-1,-1),(1,-1),(1,1),(-1,1))])
            if not g.contains(bx) or bu.intersects(bx) or rd.intersects(bx): continue
            if any(o['g'].distance(bx)<1.4 for o in [E[j] for j in []]): continue
            pspots.append((X,Z,math.atan2(v[1],v[0]) if r_<Wd/2 else math.atan2(-v[1],-v[0])))
            for sg in(-1.3,1.3):
                l=LineString([(X+u[0]*sg-v[0]*2.5,Z+u[1]*sg-v[1]*2.5),(X+u[0]*sg+v[0]*2.5,Z+u[1]*sg+v[1]*2.5)]);mk.append(l.buffer(.05,cap_style='flat'))
svt=STRtree([e['g'] for e in E if RANK[e['cls']]==0])
pspots=[p for p in pspots if not len(svt.query(Point(p[0],p[1]).buffer(1.9),predicate='intersects'))]
log('parking spots',len(pspots),'marks',len(mk))
mark=unary_union(mk)
# ---------- karpymas pagal reljefo trikampius
def cells(g,layer,store):
    parts=[q for q in(g.geoms if hasattr(g,'geoms') else [g]) if q.geom_type=='Polygon' and q.area>.004]
    # skaidom rekursyviai
    def rec(gs,i0,j0,ni,nj):
        if not gs: return
        if ni==1 and nj==1:
            x,z=gx0+i0*CELL,gz0+j0*CELL
            for t in(Polygon([(x,z),(x+CELL,z),(x,z+CELL)]),Polygon([(x+CELL,z),(x+CELL,z+CELL),(x,z+CELL)])):
                for q in gs:
                    r=q.intersection(t)
                    for p in(r.geoms if hasattr(r,'geoms') else [r]):
                        if p.geom_type=='Polygon' and p.area>.003:
                            for tr in shapely.constrained_delaunay_triangles(p).geoms: store[(i0//(TILE//CELL),j0//(TILE//CELL),layer)].append(list(tr.exterior.coords)[:3])
            return
        if ni>=nj: h_=ni//2;sp_=((i0,j0,h_,nj),(i0+h_,j0,ni-h_,nj))
        else: h_=nj//2;sp_=((i0,j0,ni,h_),(i0,j0+h_,ni,nj-h_))
        for a,b,c,d in sp_:
            X0,Z0,X1,Z1=gx0+a*CELL,gz0+b*CELL,gx0+(a+c)*CELL,gz0+(b+d)*CELL;o=[]
            for q in gs:
                m=q.bounds
                if m[2]<=X0 or m[0]>=X1 or m[3]<=Z0 or m[1]>=Z1: continue
                if m[0]>=X0 and m[2]<=X1 and m[1]>=Z0 and m[3]<=Z1: o.append(q);continue
                r=shapely.clip_by_rect(q,X0,Z0,X1,Z1)
                if not r.is_valid: r=r.buffer(0)
                o+=[p for p in(r.geoms if hasattr(r,'geoms') else [r]) if p.geom_type=='Polygon' and p.area>.003]
            rec(o,a,b,c,d)
    rec(parts,0,0,NX,NZ)
store=defaultdict(list)
for g,l in((rd,0),(svc,1),(walk,2),(mark,3),(wat,4)):
    cells(g.simplify(.03) if l!=3 else g,l,store);log('layer',l,sum(len(v) for k,v in store.items() if k[2]==l))
# borteliai: kelio krašto linija ten, kur šalia šaligatvis
kerb=[]
wb=walk.buffer(.12)
ed=asph.boundary.intersection(wb)
for q in(ed.geoms if hasattr(ed,'geoms') else [ed]):
    if q.geom_type=='LineString' and q.length>.3: kerb.append(q.simplify(.03))
oute=walk.boundary.difference(asph.buffer(.15))
wall=[q.simplify(.05) for q in(oute.geoms if hasattr(oute,'geoms') else [oute]) if q.geom_type=='LineString' and q.length>.3]
lin=defaultdict(list)
def addline(q,l):
    c=list(q.coords)
    for a,b in zip(c,c[1:]):
        k=max(1,int(math.dist(a,b)//8)+1)
        for i in range(k):
            p=[a[0]+(b[0]-a[0])*i/k,a[1]+(b[1]-a[1])*i/k,a[0]+(b[0]-a[0])*(i+1)/k,a[1]+(b[1]-a[1])*(i+1)/k]
            t=(int((p[0]-gx0)//TILE),int((p[1]-gz0)//TILE),l);lin[t].append(p)
shapely.prepare(asph)
for q in kerb: addline(q,5)
for q in wall: addline(q,6)
log('kerbs',sum(map(len,lin.values())))
# binarinis failas: [u16 tx, tz, layer, pad, u32 count] + int16 cm nuo plytelės centro
blob=bytearray();ntri=0
for (a,b,l),v in list(store.items())+list(lin.items()):
    if not(0<=a<NX*CELL//TILE and 0<=b<NZ*CELL//TILE): continue
    cx,cz=gx0+(a+.5)*TILE,gz0+(b+.5)*TILE
    arr=(np.array(v,float).reshape(-1,2)-[cx,cz])*100
    if l<5: # vienoda orientacija (normalė aukštyn)
        t=arr.reshape(-1,3,2);cr=(t[:,1,0]-t[:,0,0])*(t[:,2,1]-t[:,0,1])-(t[:,1,1]-t[:,0,1])*(t[:,2,0]-t[:,0,0]);f=cr>0;t[f]=t[f][:,::-1];arr=t.reshape(-1,2)
        uq,ix=np.unique(np.round(arr).astype('<i2'),axis=0,return_inverse=True);ix=ix.reshape(-1)
        blob+=struct.pack('<HHHHII',a,b,l,0,len(uq),len(ix))+uq.tobytes()+ix.astype('<u4').tobytes();ntri+=len(ix)//3
    else:
        arr=np.round(arr).astype('<i2');blob+=struct.pack('<HHHHII',a,b,l,0,len(arr),0)+arr.tobytes()
open(f'{OUT}/ground.bin','wb').write(blob);log('ground.bin',len(blob)//1024,'KB tris',ntri)
# ---------- medžiai
lnd=L('land');rng=np.random.default_rng(7);trees=[]
bad=unary_union([asph.buffer(.8),bu.buffer(2.2),wat.buffer(1)]);shapely.prepare(bad);wk=walk.buffer(.0);shapely.prepare(wk)
def addtree(x,z,k=None,s=None,force=False):
    if not AREA.contains(Point(x,z)) or bad.contains(Point(x,z)) : return
    if k is None:k=int(rng.choice(4,p=[.4,.25,.27,.08]))
    trees.append((round(x,1),round(z,1),k,round(float(s or rng.uniform(.75,1.2)),2)))
woods=[]
for x in lnd:
    g=G(x['geometry'])
    if not g.intersects(AREA): continue
    if x['class']=='tree': addtree(g.x,g.y,s=rng.uniform(.8,1.1))
    elif x['class']=='tree_row' and g.geom_type=='LineString':
        for s in np.arange(2,g.length,8): p=g.interpolate(s);addtree(p.x,p.y,k=0)
    elif x['subtype'] in('forest',) and 'POLYGON' in x['geometry']: woods.append(g.buffer(0).intersection(AREA))
nr=unary_union([e['g'] for e in main]).buffer(130);shapely.prepare(nr);W=unary_union(woods)
def scatter(g,sp,pr=1,k=None):
    if g.is_empty: return
    shapely.prepare(g);m=g.bounds
    X=np.arange(m[0],m[2],sp);Z=np.arange(m[1],m[3],sp);xx,zz=np.meshgrid(X,Z);xx=xx+rng.uniform(-.45,.45,xx.shape)*sp;zz=zz+rng.uniform(-.45,.45,zz.shape)*sp
    ok=shapely.contains_xy(g,xx.ravel(),zz.ravel())&(rng.random(xx.size)<pr)
    for x,z in zip(xx.ravel()[ok],zz.ravel()[ok]): addtree(x,z,k)
n1=len(trees);scatter(W.intersection(nr),8.5);n2=len(trees)
res=unary_union([G(x['geometry']).buffer(0) for x in L('land_use') if x['class']=='residential' and 'POLYGON' in x['geometry']]).intersection(AREA).intersection(nr).difference(W).difference(wk)
scatter(res,15,.55);log('trees osm/wood/yard',n1,n2-n1,len(trees)-n2)
# ---------- pastatai
bout=[]
for g,b in BG:
    c=b['class'] or '';hh=b['height'];fl=b['num_floors'];hs=hsh(b['id'])
    if fl and (not hh or hh<fl*2.6): hh=fl*3
    if not hh: hh={'garage':2.8,'garages':2.8,'shed':2.6,'house':6,'detached':6.5,'apartments':15,'industrial':7}.get(c,5.5 if g.area<220 else 7)
    hh=max(2.5,min(hh,60))
    if c in('garage','garages','shed'): st='industrial' if hs%3 else 'brick_white'
    elif c in('industrial','warehouse'): st='industrial'
    elif c in('retail','supermarket','commercial','kiosk') and hh<9: st='retail'
    elif hh>=11 or c in('apartments','dormitory'):
        st=['panel','panel','brick_white','plaster_grey','plaster_yellow'][hs%5] if hh>=11 else ['brick_white','plaster_yellow','brick_red'][hs%3]
    elif g.area<260 and (g.area>=170 or hh>=8): st=['plaster_yellow','brick_red','plaster_grey','brick_white'][hs%4]
    elif g.area<260: st=['wood','wood','plaster_yellow','brick_red','plaster_grey','brick_white'][hs%6]
    else: st=['plaster_grey','brick_white','brick_red','plaster_yellow'][hs%4]
    r=g.minimum_rotated_rectangle;recty=g.area/r.area if r.area else 0
    roof=1 if hh<10.5 and g.area<420 and recty>.62 and c not in('garages','garage','retail','kiosk') and st not in('retail','industrial') else 0
    rs=b['roof_shape'];hip=rs in('hipped','pyramidal','half_hipped')
    if rs=='flat': roof=0
    elif rs and hh<14 and recty>.55: roof=1
    co=list(shapely.geometry.polygon.orient(g,1).exterior.coords)[:-1]
    rc=[round(v,1) for p in list(r.exterior.coords)[:4] for v in p] if roof else 0
    bout.append([[round(v,2) for p in co for v in p],round(hh,1),st,rc,hs%1000, nm(b) if b['names'] else '',2 if hip else 1])
# ---------- ženklai, stulpai
signs=[];lamps=[];poles=[]
def sg(e,s,side,k,extra=1.1,left=False):
    # side 'b' = važiuojant a->b
    o=(e['w']/2+extra)*(1 if side=='b' else -1)*(-1 if left else 1);X,Z,a=at(e,max(0,min(s,e['g'].length)),o)
    if any(math.hypot(X-t[0],Z-t[1])<1.3 for t in signs): return
    signs.append([round(X,2),round(Z,2),round(a if side=='b' else a+pi,3),k])
sigs=[]
for e in main:
    ln=e['g'].length
    for side in e['ctl']:
        c=e['ctl'][side];s=e['sl'][side];d=1 if side=='b' else -1
        k=e['b'] if side=='b' else e['a'];other=e['a'] if side=='b' else e['b']
        if c=='signal':
            lanes=e['f'] if side=='b' else e['bk'];o=e['w']/2+.8
            X,Z,a=at(e,s,o*d);poles.append([round(X,2),round(Z,2),round(a if side=='b' else a+pi,3),sid[k],E.index(e),side])
        elif c=='yield': sg(e,s-1.2*d,side,['give_way'] + (['roundabout'] if any(E[i]['rb'] for i in N[k]) else []))
        elif c=='stop': sg(e,s-1.2*d,side,['stop'])
        elif c=='main' and not e['rb'] and ln>25: sg(e,s-6*d,side,['main_road'])
    if e['ow'] and ln>30 and not e['rb']:
        back=[E[i] for i in N[e['a']] if E[i]['ow'] and E[i]['b']==e['a'] and E[i]['name']==e['name']]
        if not back and not e['link']: sg(e,e['sb_']['a']+3,'b',['one_way'])
        fwd=[E[i] for i in N[e['b']] if E[i]['ow'] and E[i]['a']==e['b'] and E[i]['name']==e['name']]
        if deg(e['b'])>=3 and not fwd and not e['link']: sg(e,ln-e['sb_']['b']-3,'a',['no_entry'])
    # greičio ribos
    for side,k in(('b',e['a']),('a',e['b'])):
        if side=='a' and e['ow']: continue
        if e['v']==50 or ln<40: continue
        inn=[E[i]['v'] for i in N[k] if E[i] is not e and RANK[E[i]['cls']]>0]
        if inn and any(v!=e['v'] for v in inn): sg(e,(e['sb_']['a']+8) if side=='b' else ln-e['sb_']['b']-8,side,['living_zone' if e['cls']=='living_street' else 'zone_30' if e['v']==30 else f"limit_{e['v']}"])
    if RANK[e['cls']]>=2 and not e['rb']:
        s=14
        while s<ln-10:
            X,Z,a=at(e,s,e['w']/2+.75);
            if not bu.contains(Point(X,Z)): lamps.append([round(X,1),round(Z,1),round(a,2)])
            s+=36
for c in cross:
    e=c['e'];sg(e,c['s']-2.6,'b',['ped_crossing'])
    if e['ow']: sg(e,c['s']-2.6,'b',['ped_crossing'],left=True)
    else: sg(e,c['s']+2.6,'a',['ped_crossing'])
stops=[]
for p,t in pt['bus_stop']:
    e=snap(p,14)
    if not e: continue
    s=e['g'].project(p);q=e['g'].interpolate(s);X,Z,a=at(e,s,1);side='b' if (e['ow'] or math.hypot(X-p.x,Z-p.y)<math.hypot(q.x-p.x,q.y-p.y)) else 'a'
    o=(e['w']/2+2.3)*(1 if side=='b' else -1);X,Z,a=at(e,s,o);stops.append([round(X,1),round(Z,1),round(a if side=='b' else a+pi,2),t.get('name','')])
log('signs',len(signs),Counter(k for s in signs for k in s[3]).most_common(),'lamps',len(lamps),'poles',len(poles),'stops',len(stops))
# stulpai, ženklai ir šviestuvai negali stovėti ant asfalto (sankryžų kampai suapvalinti)
shapely.prepare(rd);RB=rd.boundary;moved=0
for arr,m in((poles,.55),(signs,.5),(lamps,.5),(stops,1.2)):
    for q in arr:
        P0=Point(q[0],q[1])
        if rd.contains(P0) or RB.distance(P0)<m*.6:
            for _ in range(3):
                b=RB.interpolate(RB.project(Point(q[0],q[1])));dx,dz=b.x-q[0],b.y-q[1];L0=math.hypot(dx,dz) or 1
                if not rd.contains(Point(q[0],q[1])): dx,dz=-dx,-dz
                q[0],q[1]=round(b.x+dx/L0*m,2),round(b.y+dz/L0*m,2)
                if not rd.contains(Point(q[0],q[1])): break
            moved+=1
log('moved off road',moved)
# ---------- stiprusis komponentas
adj=defaultdict(list);radj=defaultdict(list)
for i,e in enumerate(E):
    adj[e['a']].append(e['b']);radj[e['b']].append(e['a'])
    if not e['ow']: adj[e['b']].append(e['a']);radj[e['a']].append(e['b'])
def reach(k,ad):
    s={k};q=[k]
    while q:
        for v in ad[q.pop()]:
            if v not in s: s.add(v);q.append(v)
    return s
seed=max(N,key=lambda k:sum(LineString(E[i]['pts']).length*(E[i]['name']=='Linkuvos g.') for i in N[k]));core=reach(seed,adj)&reach(seed,radj)
log('core nodes',len(core),'of',len(N))
idx={id(e):i for i,e in enumerate(E)}
eo=[]
for e in E:
    q=e['g'].simplify(.05)
    eo.append(dict(a=nid[e['a']],b=nid[e['b']],p=[round(v,2) for c in q.coords for v in c],c=RANK[e['cls']],cls=e['cls'],n=e['name'],v=e['v'],o=e['ow'],f=e['f'],k=e['bk'],lw=e['lw'],w=round(e['w'],2),rb=e['rb'],br=int(e['br']),pv=int(e['priv']),ln=round(e['g'].length,2),
        ctl=e['ctl'],sl={k:round(v,2) for k,v in e.get('sl',{}).items()},sb={k:round(v,2) for k,v in e['sb_'].items()},core=int(e['a'] in core and e['b'] in core)))
# draudžiami posūkiai: edge i per mazgą į edge j
bans=[]
for k in N:
    for i in N[k]:
        for j in N[k]:
            si=E[i]['sb'] if E[i]['b']==k else E[i]['sa'];sj=E[j]['sa'] if E[j]['a']==k else E[j]['sb']
            if (si,k,sj) in proh: bans.append([i,j,nid[k]])
wlev=[]
nodes=[[round(npos[k][0],2),round(npos[k][1],2),sid.get(k,0)] for k in N]
reg=P(23.8251,54.9217)
json.dump(dict(origin=[LON0,LAT0],kx=KX,kz=KZ,gx0=gx0,gz0=gz0,cell=CELL,tile=TILE,nx=NX,nz=NZ,h=[round(float(v),2) for v in H.ravel()],nodes=nodes,edges=eo,bans=bans,
  cross=[[idx[id(c['e'])],round(c['s'],2),int(c['sig'])] for c in cross],pedsig=[[idx[id(e)],round(s,2)] for e in main for s in e.get('pedsig',[])],
  buildings=bout,trees=[v for t in trees for v in t],signs=signs,lamps=lamps,poles=poles,stops=stops,spots=[[round(a,2),round(b,2),round(c,3)] for a,b,c in pspots],nsig=len(sig),regitra=[round(v,1) for v in reg],
  attribution='© OpenStreetMap contributors (ODbL), Overture Maps, Microsoft Building Footprints; reljefas: AWS Terrain Tiles'),open(f'{OUT}/map.json','w'),ensure_ascii=False,separators=(',',':'))
import os;log('map.json',os.path.getsize(f'{OUT}/map.json')//1024,'KB bans',len(bans),'bridges',[(e['name'],e['cls'],round(e['g'].length),[round(v) for v in e['pts'][0]]) for e in E if e['br']])
