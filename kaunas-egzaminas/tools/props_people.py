"""Zmones: SDF modelis (drabuziai, veidas, plastakos) -> marching cubes -> decimate -> teksturos kepimas is SDF.
Mazgai: person_m / person_f, vaikai _legL / _legR su pradzia klube (sukti apie X)."""
from proplib import *

def vsin(p, f, s=0.):
    x, y, z = p[:, 0]*f+s, p[:, 1]*f*.8+s*1.7, p[:, 2]*f+s*.6; return np.sin(x+1.7*np.sin(y*.7+z*.5))*np.sin(y+1.3*np.sin(z*.8+x*.4))*.6+.4*np.sin(z*1.3+x*.9+y*.6)
def rc(p, a, b, r1, r2):
    a, b = np.asarray(a, float), np.asarray(b, float); d = b-a; t = np.clip((p-a)@d/(d@d), 0, 1); return np.linalg.norm(p-a-t[:, None]*d, axis=1)-(r1+(r2-r1)*t)
def el(p, c, r): q = (p-np.asarray(c))/np.asarray(r); k0 = np.linalg.norm(q, axis=1); k1 = np.linalg.norm(q/np.asarray(r), axis=1); return k0*(k0-1)/np.maximum(k1, 1e-6)
def smin(a, b, k): h = np.clip(.5+.5*(b-a)/k, 0, 1); return b*(1-h)+a*h-k*h*(1-h)
def smax(a, b, k): return -smin(-a, -b, k)
def sx(p): q = p.copy(); q[:, 0] = np.abs(q[:, 0]); return q

class Person:
    def __init__(s, fem): s.f = fem; s.s = .935 if fem else 1.0; s.hem = .84 if fem else .865
    # --- galva: (atstumas, dalis) dalys: 0 oda, 1 plaukai
    def head(s, p):
        m = sx(p); f = s.f; skin = el(p, (0, 1.705, .012), (.074, .098, .096)); skin = smin(skin, el(p, (0, 1.652, -.030), (.056 if f else .061, .082, .060)), .035); skin = smin(skin, el(p, (0, 1.598, -.060), (.022 if f else .030, .020, .022)), .035)
        skin = smin(skin, rc(m, (.030, 1.660, -.062), (.052, 1.672, -.040), .018, .014), .025); skin = smin(skin, rc(m, (0, 1.712, -.078), (.040, 1.708, -.066), .011, .008), .02)
        skin = smax(skin, -(np.linalg.norm(m-[.031, 1.688, -.103], axis=1)-.0165), .016); eye = np.linalg.norm(m-[.031, 1.688, -.0735], axis=1)-.0125; lid = np.maximum(np.linalg.norm(m-[.031, 1.688, -.0735], axis=1)-.0142, -(np.abs(m[:, 1]-1.6875)-.0045)); skin = smin(skin, lid, .006)
        nose = smin(rc(p, (0, 1.692, -.086), (0, 1.660, -.104), .0065, .0105 if f else .0125), rc(m, (0, 1.655, -.092), (.011, 1.654, -.088), .009, .0075), .010); skin = smin(skin, nose, .012)
        lip = np.minimum(rc(m, (0, 1.6305, -.0895), (.020, 1.628, -.076), .0052, .003), rc(m, (0, 1.6215, -.0885), (.016, 1.6245, -.077), .0062, .003)); skin = smin(skin, lip, .005)
        ear = smin(el(m, (.077, 1.678, .010), (.009, .030, .018)), -9+0*m[:, 0]+18, .01); ear = smax(ear, -el(m, (.088, 1.680, .006), (.008, .018, .010)), .005); skin = smin(skin, ear, .008)
        neck = rc(p, (0, 1.44, .022), (0, 1.62, .004), .054 if f else .060, .048 if f else .056); skin = smin(skin, neck, .025); body = np.minimum(skin, eye)
        n = vsin(p*[1, .45, 1], 150)*.0016+vsin(p*[1, .3, 1], 330, 2)*.0010
        if f:
            hair = el(p, (0, 1.712, .016), (.086, .102, .104)); pl = (p[:, 1]-1.752)*.80+(p[:, 2]+.082)*.60; hair = smax(hair, -pl, .012)
            back = el(p, (0, 1.60, .058), (.092, .155, .052)); side = rc(m, (.076, 1.72, -.004), (.086, 1.53, -.004), .022, .020); hair = smin(smin(hair, back, .03), side, .025); hair = smax(hair, -(np.linalg.norm((p-[0, 1.665, -.105])/[1, 1.35, 1], axis=1)-.062), .012); part = np.exp(-((p[:, 0]-.018)/.006)**2)*(p[:, 1] > 1.74); hair = hair+part*.004
        else:
            hair = el(p, (0, 1.714, .014), (.083, .102, .103)); pl = (p[:, 1]-1.752)*.74+(p[:, 2]+.085)*.67; hair = smax(hair, -pl, .010); hair = smax(hair, -(np.linalg.norm(m-[.090, 1.672, -.020], axis=1)-.034), .008); top = el(p, (.006, 1.780, -.022), (.060, .022, .068)); hair = smin(hair, top, .03)
        hair = hair+n; return np.minimum(body, hair), np.where(hair < body, 1, 0)
    A = [(.172, 1.428, .010), (.236, 1.165, .030), (.246, .930, -.040)]
    # --- liemuo: 2 striuke, 3 kelnes, 4 marskineliai/salikas, 5 rankine
    def torso(s, p):
        f = s.f; m = sx(p); A = [np.array(a) for a in s.A]
        if f: A = [a-[.020, 0, 0] for a in A]
        if f: d = smin(smin(el(p, (0, 1.32, .004), (.150, .20, .100)), el(p, (0, 1.12, .0), (.126, .20, .092)), .09), rc(p*[1, 1, 1.42], (0, 1.00, .006), (0, .76, .006), .158, .190), .09); d = smin(d, el(m, (.062, 1.315, -.070), (.058, .062, .050)), .05)
        else: d = smin(smin(el(p, (0, 1.315, .002), (.176, .215, .118)), el(p, (0, 1.10, -.006), (.158, .20, .112)), .09), rc(p*[1, 1, 1.36], (0, 1.02, 0), (0, .80, 0), .164, .188), .08)
        d = smin(d, rc(m, (0, 1.462, .012), (A[0][0]-.03, 1.425, .010), .056, .052 if f else .058), .07)
        d = smin(d, rc(m, (.035, 1.500, .018), (.150, 1.440, .012), .042, .050), .03)
        arm = smin(rc(m, A[0], A[1], .056 if f else .066, .043 if f else .052), rc(m, A[1], A[2]+[0, .012, 0], .043 if f else .052, .035 if f else .042), .025); cuff = rc(m, A[2]+[-.001, .040, -.006+.012], A[2]+[0, .010, 0], .037 if f else .045, .037 if f else .045); arm = np.minimum(arm, cuff); arm = smax(arm, (A[2][1]-.002)-m[:, 1], .006); d = smin(d, arm, .035)
        # klostes: alkunese, liemenyje, pazastyse
        el_ = np.exp(-(np.linalg.norm(m-A[1], axis=1)/.085)**2); wa = np.exp(-((p[:, 1]-1.06)/.10)**2); ax = np.exp(-(np.linalg.norm(m-[.150, 1.36, -.03], axis=1)/.10)**2); w = np.sin(p[:, 1]*95+vsin(p, 14)*2.2+p[:, 0]*22); d = d+w*(.55+.45*vsin(p, 17, 6))*(.0034*el_+.0017*wa)+np.sin((p[:, 1]*.6+m[:, 0])*85+vsin(p, 11, 3)*2)*.0030*ax+vsin(p, 22, 1)*.0016
        hem = s.hem+.006*np.sin(p[:, 0]*16); d = smax(d, hem-p[:, 1], .010)
        col = rc(p, (0, 1.480, .020), (0, 1.545, .010), .083, .072); col = np.maximum(col, -rc(p, (0, 1.45, .018), (0, 1.62, .004), .064, .062)); col = np.maximum(col, p[:, 1]-(1.548+p[:, 2]*.30)); opn = np.abs(p[:, 0])-np.clip((p[:, 1]-1.40)*.42, 0, .05); fr = (p[:, 2] < -.02); 
        d = smin(d, col, .012); d = np.where(fr, smax(d, -(np.maximum(opn, -(p[:, 2]+.02)*0-9)) if False else np.maximum(-opn, 1.40-p[:, 1])*0+d, .001), d)
        # atlapu V: iskirpte
        v = np.abs(p[:, 0])-(p[:, 1]-(1.37 if f else 1.39))*.34; cut = np.maximum(v, p[:, 2]+.005); cut = np.maximum(cut, (1.37 if f else 1.39)-p[:, 1]); d = smax(d, -cut, .006)
        inner = el(p, (0, 1.36, .002), (.110, .165, .078)); inner = smin(inner, rc(p, (0, 1.47, .02), (0, 1.505, .014), .066, .062), .03)
        if f: inner = smin(inner, rc(p, (0, 1.49, .014), (0, 1.535, .010), .078, .068)+.004*np.sin(p[:, 1]*160+vsin(p, 18)*2), .02)
        pel = smin(el(p, (0, .925, .004), (.150, .10, .106)), rc(m, (.088, .93, 0), (.092, .84, 0), .074, .076), .03)
        pel = smax(pel, p[:, 1]-(s.hem+.002), .004)
        ds = [d, pel, inner]
        if f:
            bag = np.linalg.norm(np.maximum(np.abs(p-[-.230, .655, -.045])-[.022, .085, .110], 0), axis=1)-.016; hb = [-.230, .772, -.045]
            for a, b in (([0, -.03, -.060], [0, .022, -.045]), ([0, .022, -.045], [0, .022, .045]), ([0, .022, .045], [0, -.03, .060])): bag = np.minimum(bag, rc(p, np.add(hb, a), np.add(hb, b), .006, .006))
            ds.append(bag)
        D = np.stack(ds); i = np.argmin(D, 0); return D.min(0), np.array([2, 3, 4, 5])[i]
    def hand(s, p):
        """kaire puse (+x): plastaka 0 oda"""
        k = .90 if s.f else 1.; o = np.array(s.A[2])-([.020, 0, 0] if s.f else [0, 0, 0]); q = (p-o)/k; d = rc(q, (0, .045, .004), (0, -.015, -.004), .026, .024); d = smin(d, el(q, (-.001, -.052, -.012), (.0155, .046, .036)), .018)
        for i, (z, L) in enumerate(((-.036, .066), (-.017, .076), (.002, .070), (.019, .055))):
            a = np.array([-.001, -.082+.006*abs(i-1), -.012+z*.8]); b = a+[-.006, -L*.52, -.006-.002*i]; c = b+[-.013, -L*.46, -.001]; d = smin(d, smin(rc(q, a, b, .0088, .0080), rc(q, b, c, .0080, .0068), .003), .005)
        d = smin(d, smin(rc(q, (-.004, -.026, -.034), (-.012, -.058, -.054), .0125, .0098), rc(q, (-.012, -.058, -.054), (-.016, -.086, -.056), .0098, .0078), .004), .012); return d*k, np.zeros(len(p), int)
    def leg(s, p):
        """desine zmogaus koja butu -x; cia +x. 3 kelnes, 6 batas, 7 padas"""
        f = s.f; H, Kn, An = (.092, .925, 0), (.098, .505, -.014), (.104, .085, .014); w = (.080, .058, .044) if f else (.083, .066, .056); d = smin(rc(p, H, Kn, w[0], w[1]), rc(p, Kn, An, w[1], w[2]), .03); d = smin(d, el(p, (.100, .37, .028), (.052, .13, .050)), .03) if f else d
        kn = np.exp(-(np.linalg.norm(p-Kn, axis=1)/.09)**2); an = np.exp(-((p[:, 1]-.13)/.07)**2); d = d+np.sin(p[:, 1]*88+vsin(p, 13)*2.4)*(.5+.5*vsin(p, 15, 7))*(.0024*kn+(.0018 if f else .0044)*an)+vsin(p, 20, 4)*.0014; d = smax(d, (.070 if f else .048)-p[:, 1]+.10*(p[:, 2]-.01)*.3, .006)
        t = np.array([.122, .0, -.165]); sh = rc(p, (.104, .050, .036), (.117, .036, -.135), .040, .037 if not f else .033); sh = smin(sh, el(p, (.106, .072, .0), (.040, .040, .066)), .03); sh = smax(sh, p[:, 1]-(.105+.10*np.maximum(p[:, 2], 0)), .01); sh = smax(sh, .012-p[:, 1], .006)
        sole = np.maximum(rc(p*[1, 0, 1], (.104, 0, .036), (.117, 0, -.135), .044, .041 if not f else .037), np.maximum(p[:, 1]-.026, .001-p[:, 1])); D = np.stack([d, sh, sole]); return D.min(0), np.array([3, 6, 7])[np.argmin(D, 0)]

def color(P, idp, p, n, ao):
    """albedas pagal dali; p - neskaluota vieta"""
    f = P.f; c = np.zeros((len(p), 3)); m = np.abs(p[:, 0]); x, y, z = p.T; fn = vsin(p, 700)*.5+vsin(p, 1300, 3)*.5; md = vsin(p, 60, 1)
    skin = lin([212, 152, 122] if f else [198, 138, 106])*np.ones((len(p), 3))*(1+.025*md+.02*fn)[:, None]; red = np.exp(-(((m-.042)/.020)**2+((y-1.652)/.018)**2))*(z < -.03)+.7*np.exp(-((m/.014)**2+((y-1.657)/.012)**2))*(z < -.08); skin *= 1+np.stack([.04*red, -.12*red, -.12*red], -1)
    if not f: beard = ss(1.655, 1.625, y+.4*np.maximum(0, .02-m)*0-.35*np.maximum(m-.03, 0))*(z < .01)*ss(1.575, 1.595, y); skin *= (1-.20*beard*(1+.5*fn))[:, None]
    lp = np.exp(-(np.clip((np.abs(y-1.6262)-.0055)/.0022, 0, 9))**2)*np.clip(1-((m/.021)**2-.6)/.4, 0, 1)*(z < -.07); skin = mix(skin, lin([168, 82, 78] if f else [164, 98, 86]), np.clip(lp, 0, 1)*.7); mo = np.exp(-((y-1.6262)/.0011)**2)*(m < .0215)*(z < -.07); skin = mix(skin, lin([84, 40, 36]), mo*.8)
    br = np.exp(-(((y-(1.7085+.004*np.sin(m*70)))/(.0026 if f else .0040))**2))*ss(.012, .017, m)*ss(.052, .042, m)*(z < -.05); skin = mix(skin, lin([62, 44, 34]), np.clip(br*(1+.3*fn), 0, 1)*.8)
    r3 = np.linalg.norm(np.stack([m-.031, y-1.688, z+.0735], -1), axis=1); ey = (r3 < .0136)&(z < -.07)&(np.abs(y-1.6876) < .0058)&(idp == 0); q = np.hypot(m-.031, y-1.688); ec = mix(lin([218, 214, 208])*np.ones((len(p), 3)), lin([72, 92, 104] if f else [86, 66, 46]), 1-ss(.0050, .0058, q)); ec = mix(ec, lin([12, 12, 14]), 1-ss(.0021, .0026, q)); ec *= (1-.35*ss(1.6895, 1.6935, y))[:, None]; skin = np.where(ey[:, None], ec, skin)
    la = np.exp(-((np.abs(y-1.6876)-.0062)/.0011)**2)*(q < .0145)*(z < -.066)*(y > 1.688); skin = mix(skin, lin([34, 24, 22]), la*(.85 if f else .5)); k = idp == 0; c[k] = skin[k]
    st = vsin(p*[1, .25, 1], 420, 5); hc = lin([112, 76, 48] if f else [58, 44, 34]); k = idp == 1; c[k] = (hc*(1+.28*st+.15*vsin(p*[1, .3, 1], 160))[:, None])[k]
    jk = lin([134, 48, 50] if f else [44, 56, 76]); j = jk*(1+.05*md+.07*fn)[:, None]
    for q_, w_ in ((np.abs(m-.155), .0016), (np.abs(y-P.hem-.030), .0016), (np.abs(y-1.40)+(m > .17)*9+(z > .0)*0+9*(z < 0), .0016)): j = j*(1-.40*np.exp(-(q_/w_)**2))[:, None]
    fz = z < -.03; zp = (m < .0045)&fz; j = np.where(zp[:, None], lin([150, 150, 152])*(.55+.45*(np.sin(y*1500) > 0))[:, None], j); j = j*(1-.35*np.exp(-((m-.011)/.0020)**2)*fz)[:, None]
    pk = np.maximum(np.abs((m-.098)*.9+(y-1.045)*.35)-.002, np.abs((y-1.045)*.93-(m-.098)*.35)-.062); j = j*(1-.55*(1-ss(0, .003, pk))*fz)[:, None]; k = idp == 2; c[k] = j[k]
    tr = lin([48, 60, 84] if f else [62, 60, 58]); fade = np.exp(-(((y-.62)/.22)**2))*np.clip(-n[:, 2], 0, 1); t = tr*(1+.10*fn+.05*md+(.45 if f else .12)*fade)[:, None]; sd = np.exp(-((z-.004)/.0014)**2)*(np.abs(n[:, 0]) > .6); t = t*(1-.40*sd)[:, None]; k = idp == 3; c[k] = t[k]
    k = idp == 4; c[k] = (lin([204, 196, 180] if f else [170, 172, 172])*(1+.05*fn+.05*np.sin(y*900)*.6)[:, None])[k]; k = idp == 5; c[k] = (lin([66, 44, 32])*(1+.10*md+.05*fn)[:, None])[k]
    sh = lin([196, 194, 188] if f else [54, 40, 32]); s_ = sh*(1+.06*md+.05*fn)[:, None]; lace = (np.sin(z*330) > .55)&(np.abs(m-.110) < .013)&(z < -.03)&(z > -.098)&(y > .045); s_ = np.where(lace[:, None], lin([230, 230, 226] if f else [28, 22, 20]), s_); k = idp == 6; c[k] = s_[k]; k = idp == 7; c[k] = (lin([206, 204, 198] if f else [30, 28, 27])*np.ones((len(p), 3)))[k]
    return np.clip(c*np.clip(ao, .25, 1)[:, None], 0, 1)

def mesh(fn, lo, hi, h, target, name):
    """SDF -> trikampiai -> Blender decimate + UV"""
    import bpy; from skimage.measure import marching_cubes
    ax = [np.arange(a, b+h, h) for a, b in zip(lo, hi)]; g = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3); v = np.concatenate([fn(q)[0] for q in np.array_split(g, max(1, len(g)//400000))]).reshape([len(a) for a in ax]); V, F, _, _ = marching_cubes(v, 0., spacing=(h, h, h)); V += lo
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; [q.select_set(q == o) for q in bpy.context.scene.objects]
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, target/len(F)); bpy.ops.object.modifier_apply(modifier='d'); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.012); bpy.ops.object.mode_set(mode='OBJECT'); me = o.data; me.calc_loop_triangles()
    P = np.array([q.co[:] for q in me.vertices]); L = np.array([[*t.loops] for t in me.loop_triangles]); lv = np.array([l.vertex_index for l in me.loops]); uv = np.array([u.uv[:] for u in me.uv_layers[0].data]); 
    # viename taske skirtingi uv -> atskiros virsunes
    key = {}; idx = []; VP, VU = [], []
    for l in L.reshape(-1):
        k = (lv[l], round(uv[l][0], 5), round(uv[l][1], 5))
        if k not in key: key[k] = len(VP); VP.append(P[lv[l]]); VU.append(uv[l])
        idx.append(key[k])
    VP, VU, I = np.array(VP), np.array(VU), np.array(idx).reshape(-1, 3); N = grad(fn, VP); fnn = np.cross(VP[I[:, 1]]-VP[I[:, 0]], VP[I[:, 2]]-VP[I[:, 0]]); fl = (fnn*N[I].mean(1)).sum(1) < 0; I[fl] = I[fl][:, ::-1]
    # normales is paties tinklo (glotnios), kad atitiktu silueta; detales - normaliu zemelapyje
    vid = np.array([k[0] for k in key]); acc = np.zeros((len(P), 3)); fnn = np.cross(VP[I[:, 1]]-VP[I[:, 0]], VP[I[:, 2]]-VP[I[:, 0]]); [np.add.at(acc, vid[I[:, j]], fnn) for j in range(3)]; print(name, len(I), flush=True); return VP, nrm(acc[vid]), VU, I
def grad(fn, p, e=.0006): return nrm(np.stack([fn(p+d)[0]-fn(p-d)[0] for d in np.eye(3)*e], -1))

def bake(P, fn, M, S):
    """tekseliams: vieta ant SDF pavirsiaus -> spalva, normale (liestineje erdveje), AO"""
    VP, VN, VU, I = M; pos = np.zeros((S, S, 3)); nor = np.zeros((S, S, 3)); tan = np.zeros((S, S, 3)); bit = np.zeros((S, S, 3)); ok = np.zeros((S, S), bool)
    for t in I:
        uv = VU[t]*S-.5; x0, y0 = np.floor(uv.min(0)).astype(int)-1; x1, y1 = np.ceil(uv.max(0)).astype(int)+1; x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, S-1), min(y1, S-1); xx, yy = np.meshgrid(np.arange(x0, x1+1), np.arange(y0, y1+1)); a, b, c = uv; det = (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(det) < 1e-9: continue
        w1 = ((xx-a[0])*(c[1]-a[1])-(c[0]-a[0])*(yy-a[1]))/det; w2 = ((b[0]-a[0])*(yy-a[1])-(xx-a[0])*(b[1]-a[1]))/det; w0 = 1-w1-w2; e = -.75/max(1., math.sqrt(abs(det))*.5); k = (w0 >= e)&(w1 >= e)&(w2 >= e)
        if not k.any(): continue
        W = np.stack([w0[k], w1[k], w2[k]], -1); yy, xx = yy[k], xx[k]; pos[yy, xx] = W@VP[t]; nor[yy, xx] = W@VN[t]; ok[yy, xx] = True; e1, e2 = VP[t[1]]-VP[t[0]], VP[t[2]]-VP[t[0]]; d1, d2 = VU[t[1]]-VU[t[0]], VU[t[2]]-VU[t[0]]; q = d1[0]*d2[1]-d2[0]*d1[1]; tan[yy, xx] = (e1*d2[1]-e2*d1[1])/q; bit[yy, xx] = (e2*d1[0]-e1*d2[0])/q
    p = pos[ok]; n0 = nrm(nor[ok])
    for _ in range(3): d = fn(p)[0]; g = grad(fn, p); p = p-g*np.clip(d, -.006, .006)[:, None]
    g = grad(fn, p); ao = np.ones(len(p))
    for h, k in ((.006, .30), (.016, .35), (.04, .30)): ao -= k*np.clip(1-fn(p+g*h)[0]/h, 0, 1)
    ids = fn(p)[1]; col = np.zeros((S, S, 3)); col[ok] = color(P, ids, p, g, .22+.78*ao); T = nrm(tan[ok]-n0*(tan[ok]*n0).sum(1, keepdims=True)); B = nrm(bit[ok]-n0*(bit[ok]*n0).sum(1, keepdims=True)); nm = np.zeros((S, S, 3)); nm[..., 2] = 1; nm[ok] = nrm(np.stack([(g*T).sum(1), (g*B).sum(1), np.maximum((g*n0).sum(1), .25)], -1))
    from scipy.ndimage import distance_transform_edt
    _, (iy, ix) = distance_transform_edt(~ok, return_indices=True); return col[iy, ix][::-1], nm[iy, ix][::-1]             # eilute 0 = v=1

def add_people(G):
    import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, fem in (('person_m', False), ('person_f', True)):
        P = Person(fem); S = 1024; h = S//2; C = np.zeros((S, S, 3)); N = np.zeros((S, S, 3)); parts = {}
        for k, fn, lo, hi, st, tg, sl in (('head', P.head, (-.13, 1.42, -.14), (.13, 1.84, .15), .0036, 1420, (0, 0)), ('torso', P.torso, (-.36, .53 if fem else .80, -.20), (.36, 1.58, .19), .0052, 1520, (1, 0)), ('leg', P.leg, (-.02, -.02, -.22), (.22, 1.04, .13), .0045, 640, (0, 1)), ('hand', P.hand, (.17, .74, -.14), (.31, 1.0, .03), .0028, 290, (1, 1))):
            M = mesh(fn, np.array(lo), np.array(hi), st, tg, name+k); c, n = bake(P, fn, M, h); C[sl[1]*h:(sl[1]+1)*h, sl[0]*h:(sl[0]+1)*h] = c; N[sl[1]*h:(sl[1]+1)*h, sl[0]*h:(sl[0]+1)*h] = n; VP, VN, VU, I = M; U = np.stack([(VU[:, 0]+sl[0])/2, (VU[:, 1]+1-sl[1])/2], -1); parts[k] = (VP*P.s, VN, U, I)
        G.mat(name, rough=.78, map=G.tex(pil(C), 88), nmap=G.tex(piln(N), 82), nscale=1.); mir = np.array([-1, 1, 1]); body = Geo()
        for k in ('head', 'torso', 'hand'): body.add(*[parts[k][i] for i in (0, 1, 2, 3)])
        V, n, U, I = parts['hand']; body.add(V*mir, n*mir, U, I[:, ::-1]); nd = G.node(name, {name: body}); V, n, U, I = parts['leg']; hip = np.array([.092, .925, 0])*P.s
        # priekis -Z, tad kaire zmogaus puse = -X
        l = Geo(); l.add((V-hip)*mir, n*mir, U, I[:, ::-1]); G.node(name+'_legL', {name: l}, nd, hip*mir); r = Geo(); r.add(V-hip, n, U, I); G.node(name+'_legR', {name: r}, nd, hip); print(name, 'tris', body.tris+2*r.tris, flush=True)
