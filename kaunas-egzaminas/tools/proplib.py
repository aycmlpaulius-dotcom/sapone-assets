"""Bendri irankiai rekvizitui: geometrija (glTF asys: Y aukstyn, priekis -Z), GLB rasymas, lapu ir zieves teksturos."""
import io, json, math, struct
import numpy as np
from PIL import Image
from build_textures import lin, srgb, blur, noise, fbm, ss, mix, worley, normal, cavity, rng, flatten

def nrm(v): v = np.asarray(v, float); return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

# ---------- geometrija
class Geo:
    """trikampiu krepsys: pozicijos, normales, uv, spalvos"""
    def __init__(s): s.P, s.N, s.U, s.C, s.I = [], [], [], [], []; s.n = 0
    def add(s, P, N, U, I, C=None):
        P = np.asarray(P, float).reshape(-1, 3); k = len(P); s.P.append(P); s.N.append(nrm(np.asarray(N, float).reshape(-1, 3))); s.U.append(np.zeros((k, 2)) if U is None else np.asarray(U, float).reshape(-1, 2))
        s.C.append(np.ones((k, 3)) if C is None else np.broadcast_to(np.asarray(C, float), (k, 3))); s.I.append(np.asarray(I, int).reshape(-1, 3)+s.n); s.n += k; return s
    def get(s): return [np.concatenate(x) for x in (s.P, s.N, s.U, s.C, s.I)]
    @property
    def tris(s): return sum(len(i) for i in s.I)
    def merge(s, o, M=None):
        P, N, U, C, I = o.get()
        if M is not None: P = P@M[:3, :3].T+M[:3, 3]; N = N@np.linalg.inv(M[:3, :3])
        return s.add(P, N, U, I, C)
    # chamferuota deze: normales = sieneliu, todel krastai atrodo apvalinti
    def box(s, c, d, b=.004, R=None, C=None, uv=1.0):
        c = np.asarray(c, float); h = np.asarray(d, float)/2; b = min(b, h.min()*.49); R = np.eye(3) if R is None else np.asarray(R, float)
        P, N, U, I, idx = [], [], [], [], {}
        for ax in range(3):
            for sg in (-1, 1):
                a, e = [(1, 2), (2, 0), (0, 1)][ax]; q = []
                for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = np.zeros(3); p[ax] = sg*h[ax]; p[a] = u*(h[a]-b); p[e] = v*(h[e]-b); n = np.zeros(3); n[ax] = sg; key = [0, 0, 0]; key[ax] = sg; key[a] = u; key[e] = v
                    idx[(ax, *key)] = len(P); q.append(len(P)); P.append(p); N.append(n)
                    U.append([(p[a] if a != 1 else p[e])*uv, (p[1] if ax != 1 else p[e])*uv])
                if sg < 0: q = q[::-1]
                I += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        P = np.array(P); N = np.array(N)
        def tri(a, b_, c_):
            n = np.cross(P[b_]-P[a], P[c_]-P[a]); I.append([a, b_, c_] if n@(P[a]+P[b_]+P[c_]) > 0 else [a, c_, b_])
        for ax in range(3):
            a, e = [(1, 2), (2, 0), (0, 1)][ax]
            for u in (-1, 1):
                for v in (-1, 1):
                    k = []
                    for w in (-1, 1):
                        key = [0, 0, 0]; key[ax] = w; key[a] = u; key[e] = v; k.append((idx[(a, *key)], idx[(e, *key)]))
                    tri(k[0][0], k[1][0], k[1][1]); tri(k[0][0], k[1][1], k[0][1])
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1): tri(*[idx[(ax, sx, sy, sz)] for ax in range(3)])
        return s.add(P@R.T+c, N@R.T, U, I, C)
    def tube(s, path, rad, n=8, cap=True, C=None, vs=1.0, us=1.0, ref=None):
        """vamzdis isilgai kelio; rad skaicius arba sarasas; uv: u aplink, v metrais*vs"""
        P = np.asarray(path, float); m = len(P); r = np.broadcast_to(np.asarray(rad, float), (m,)); T = nrm(np.gradient(P, axis=0)); ref = np.array([0, 0, 1.]) if ref is None else np.asarray(ref, float)
        if abs(T[0]@ref) > .95: ref = np.array([1., 0, 0])
        u = nrm(np.cross(T[0], ref)); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); a = np.linspace(0, 2*np.pi, n+1); V, N, U = [], [], []; dr = np.gradient(r, np.maximum(L, 1e-6)) if m > 1 and L[-1] > 0 else np.zeros(m)
        for i in range(m):
            u = nrm(u-T[i]*(u@T[i])); w = np.cross(T[i], u); d = np.cos(a)[:, None]*u+np.sin(a)[:, None]*w; V.append(P[i]+d*r[i]); N.append(d-T[i]*np.clip(dr[i], -3, 3)); U.append(np.stack([a/(2*np.pi)*us, np.full(n+1, L[i]*vs)], -1))
        I = []
        for i in range(m-1):
            for j in range(n): q = i*(n+1)+j; I += [[q, q+1, q+n+2], [q, q+n+2, q+n+1]]
        cc = None if C is None else (np.repeat(np.asarray(C, float).reshape(-1, 3), n+1, 0) if np.asarray(C).ndim == 2 else C); s.add(V, N, U, I, cc)
        if cap:
            for i, sg in ((0, -1), (m-1, 1)):
                if r[i] < .002: continue
                q = V[i][:-1]; I = [[0, j, j+1] if sg > 0 else [0, j+1, j] for j in range(1, n-1)]; s.add(q, np.tile(T[i]*sg, (n, 1)), None, I, None if C is None else (np.asarray(C).reshape(-1, 3)[i if np.asarray(C).ndim == 2 else 0]))
        return s
    def lathe(s, prof, n=24, o=(0, 0, 0), R=None, C=None, split=True, us=1., vs=1.):
        """sukinys apie Y: prof [(r, y)] is apacios; aiskus kampai - atskiri segmentai"""
        prof = np.asarray(prof, float); a = np.linspace(0, 2*np.pi, n+1); R = np.eye(3) if R is None else np.asarray(R, float); L = 0
        for k in range(len(prof)-1):
            (r0, y0), (r1, y1) = prof[k], prof[k+1]; l = math.hypot(r1-r0, y1-y0)
            if l < 1e-6: continue
            nr, ny = (y1-y0)/l, -(r1-r0)/l; ring = np.stack([np.cos(a), np.zeros(n+1), -np.sin(a)], -1); P = np.concatenate([ring*r0+[0, y0, 0], ring*r1+[0, y1, 0]]); N = np.tile(ring*nr+[0, ny, 0], (2, 1)); U = np.concatenate([np.stack([a/(2*np.pi)*us, np.full(n+1, L*vs)], -1), np.stack([a/(2*np.pi)*us, np.full(n+1, (L+l)*vs)], -1)]); L += l; I = []
            for j in range(n):
                if r0 > 1e-6: I.append([j, j+1, j+n+2])
                if r1 > 1e-6: I.append([j, j+n+2, j+n+1])
                if r0 <= 1e-6: I[-1] = [j, j+n+2, j+n+1]
            s.add(P@R.T+np.asarray(o), N@R.T, U, I, C if C is None or np.asarray(C).ndim == 1 else C[k])
        return s
    def quad(s, p, uv=((0, 0), (1, 0), (1, 1), (0, 1)), C=None, n=None):
        p = np.asarray(p, float); n = np.cross(p[1]-p[0], p[3]-p[0]) if n is None else n; return s.add(p, np.tile(n, (4, 1)), uv, [[0, 1, 2], [0, 2, 3]], C)

def Rx(a): c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def Ry(a): c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def Rz(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

# ---------- GLB
class Glb:
    def __init__(s): s.bin = bytearray(); s.j = dict(asset=dict(version='2.0', generator='kaunas-egzaminas build_props.py'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)]); s.ext = set(); s.mi = {}
    def view(s, b, target=None):
        while len(s.bin) % 4: s.bin.append(0)
        v = dict(buffer=0, byteOffset=len(s.bin), byteLength=len(b)); s.bin += b
        if target: v['target'] = target
        s.j['bufferViews'].append(v); return len(s.j['bufferViews'])-1
    def acc(s, a, ct, ty, target, norm=False, mm=False):
        d = dict(bufferView=s.view(a.tobytes(), target), componentType=ct, count=len(a), type=ty)
        if norm: d['normalized'] = True
        if mm: d['min'] = a.min(0).tolist(); d['max'] = a.max(0).tolist()
        s.j['accessors'].append(d); return len(s.j['accessors'])-1
    def tex(s, im, q=85):
        """im: PIL paveikslas -> webp tekstura"""
        b = io.BytesIO(); im.save(b, 'WEBP', quality=q, method=6, alpha_quality=90, exact=True); s.j['images'].append(dict(mimeType='image/webp', bufferView=s.view(b.getvalue()))); s.j['textures'].append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(s.j['images'])-1)))); s.ext.add('EXT_texture_webp'); return len(s.j['textures'])-1
    def mat(s, name, color=(1, 1, 1), rough=.6, metal=0., map=None, nmap=None, nscale=1., alpha=None, cutoff=None, double=False, emis=None, emap=None, rmap=None):
        m = dict(name=name, pbrMetallicRoughness=dict(baseColorFactor=[*map_f(color), 1. if alpha is None else alpha], roughnessFactor=rough, metallicFactor=metal))
        if map is not None: m['pbrMetallicRoughness']['baseColorTexture'] = dict(index=map)
        if nmap is not None: m['normalTexture'] = dict(index=nmap, scale=nscale)
        if alpha is not None: m['alphaMode'] = 'BLEND'
        if cutoff is not None: m['alphaMode'] = 'MASK'; m['alphaCutoff'] = cutoff
        if double: m['doubleSided'] = True
        if emis is not None: m['emissiveFactor'] = [float(x) for x in emis]
        if emap is not None: m['emissiveTexture'] = dict(index=emap)
        s.j['materials'].append(m); s.mi[name] = len(s.j['materials'])-1; return name
    def node(s, name, parts=None, parent=None, t=None):
        """parts: {medziaga: Geo}"""
        n = dict(name=name)
        if t is not None: n['translation'] = [float(x) for x in t]
        if parts:
            pr = []
            for m, g in parts.items():
                if not g.n: continue
                P, N, U, C, I = g.get(); U = np.stack([U[:, 0], 1-U[:, 1]], -1)
                at = dict(POSITION=s.acc(P.astype('<f4'), 5126, 'VEC3', 34962, mm=True), NORMAL=s.acc(N.astype('<f4'), 5126, 'VEC3', 34962))
                if 'baseColorTexture' in s.j['materials'][s.mi[m]]['pbrMetallicRoughness'] or 'normalTexture' in s.j['materials'][s.mi[m]]: at['TEXCOORD_0'] = s.acc(U.astype('<f4'), 5126, 'VEC2', 34962)
                if (C < .999).any() or (C > 1.001).any(): c4 = np.concatenate([np.clip(C, 0, 1), np.ones((len(C), 1))], 1); at['COLOR_0'] = s.acc((c4*255+.5).astype('u1'), 5121, 'VEC4', 34962, True)
                big = len(P) > 65535; pr.append(dict(attributes=at, indices=s.acc(I.reshape(-1).astype('<u4' if big else '<u2'), 5125 if big else 5123, 'SCALAR', 34963), material=s.mi[m]))
            s.j['meshes'].append(dict(name=name, primitives=pr)); n['mesh'] = len(s.j['meshes'])-1
        s.j['nodes'].append(n); i = len(s.j['nodes'])-1
        if parent is None: s.j['scenes'][0]['nodes'].append(i)
        else: s.j['nodes'][parent].setdefault('children', []).append(i)
        return i
    def write(s, path):
        j = {k: v for k, v in s.j.items() if v != []}
        if s.ext: j['extensionsUsed'] = sorted(s.ext); j['extensionsRequired'] = sorted(s.ext)
        while len(s.bin) % 4: s.bin.append(0)
        j['buffers'] = [dict(byteLength=len(s.bin))]; b = json.dumps(j, separators=(',', ':')).encode(); b += b' '*(-len(b) % 4)
        open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 12+8+len(b)+8+len(s.bin))+struct.pack('<II', len(b), 0x4E4F534A)+b+struct.pack('<II', len(s.bin), 0x004E4942)+bytes(s.bin))
def map_f(c): return [float(x) for x in c]

# ---------- lapu sakeles: spalva+alfa ir normales
def shape_linden(t, u):  w = .47*np.clip(t, 0, 1)**.42*np.clip(1-t, 0, 1)**.62*1.45; w = np.where(t < .10, w*(.80+2*t), w); return w*(1+.05*np.sin(t*70))-np.abs(u)
def shape_birch(t, u):   w = .36*np.clip(t/.26, 0, 1)**.7*np.clip((1-t)/.74, 0, 1)**.95*1.1; return w*(1+.09*np.sin(t*62))-np.abs(u)
def shape_maple(t, u):
    x, y = u, t-.36; a = np.abs(np.arctan2(x, y)); r = np.hypot(x, y)
    R = np.interp(a, [0, .10, .20, .27, .34, .48, .58, .68, .78, .87, .96, 1.05, 1.15, 1.30, 1.48, 1.62, 1.76, 1.92, 2.2, 2.7, 3.14], [.63, .47, .45, .47, .37, .27, .37, .41, .47, .60, .47, .43, .38, .25, .31, .37, .42, .30, .24, .23, .07])
    return (R-r)*.8

def sprig(kind, N=1024, seed=0):
    """viena sakele N x N; koto pradzia apacioje viduryje"""
    r = np.random.default_rng(seed+{'linden': 1, 'birch': 2, 'maple': 3}[kind]*100); col = np.zeros((N, N, 3)); al = np.zeros((N, N)); nn = np.zeros((N, N, 3)); nn[..., 2] = 1; hh = np.zeros((N, N)); Y, X = np.mgrid[:N, :N]; X = (X+.5)/N; Y = 1-(Y+.5)/N
    S = {'linden': (.128, 210, shape_linden, [84, 118, 44], [58, 92, 34], [112, 140, 62]), 'birch': (.092, 300, shape_birch, [98, 128, 48], [70, 104, 38], [130, 150, 66]), 'maple': (.165, 135, shape_maple, [80, 116, 40], [54, 90, 32], [108, 138, 58])}[kind]; size, cnt, fn, c0, c1, c2 = S; c0, c1, c2 = lin(c0), lin(c1), lin(c2)
    def stem(a, b, w0, w1, bend):
        a, b = np.array(a), np.array(b); m = (a+b)/2+bend*np.array([-(b-a)[1], (b-a)[0]]); pts = [(1-t)**2*a+2*t*(1-t)*m+t*t*b for t in np.linspace(0, 1, 22)]
        for i in range(21):
            p, q = pts[i], pts[i+1]; w = w0+(w1-w0)*i/21; x0, x1 = min(p[0], q[0])-w*2, max(p[0], q[0])+w*2; y0, y1 = min(p[1], q[1])-w*2, max(p[1], q[1])+w*2; sl = slice(max(0, int((1-y1)*N)), max(0, int((1-y0)*N)+1)), slice(max(0, int(x0*N)), max(0, int(x1*N)+1)); xx, yy = X[sl], Y[sl]
            if xx.size == 0: continue
            d = q-p; t = np.clip(((xx-p[0])*d[0]+(yy-p[1])*d[1])/(d@d+1e-12), 0, 1); dist = np.hypot(xx-p[0]-t*d[0], yy-p[1]-t*d[1]); k = 1-ss(w*.75, w*1.15, dist); col[sl] = mix(col[sl], lin([92, 80, 54] if kind != 'birch' else [84, 62, 48])*(1.1-.5*dist/w)[..., None], k); al[sl] = np.maximum(al[sl], k)
        return pts
    def leaf(p, ang, sz, z):
        """z 0..1: gylis (0 = gale, tamsesni)"""
        d = np.array([math.cos(ang), math.sin(ang)]); e = np.array([-d[1], d[0]]); R = sz*1.05; c = p+d*sz*.5; sl = slice(max(0, int((1-c[1]-R)*N)), min(N, int((1-c[1]+R)*N)+1)), slice(max(0, int((c[0]-R)*N)), min(N, int((c[0]+R)*N)+1)); xx, yy = X[sl]-p[0], Y[sl]-p[1]
        if xx.size == 0: return
        fs = (.74 if kind == 'linden' else .62)+.36*r.random(); curl = r.normal()*.18; t = (xx*d[0]+yy*d[1])/sz; u = (xx*e[0]+yy*e[1])/sz/fs+curl*(t-.5)**2-curl*.12; f = fn(t, u); m = ss(0, 2.2/N/sz, f)
        # seselis ant apatiniu lapu
        if al[sl].any(): s2 = ss(-.10, .10, fn(t+.05, u+.05)); col[sl] *= (1-.42*s2*(1-m))[..., None]
        k = r.random(); base = mix(c1, c0, np.array(min(1, k*1.6)))if k < .72 else mix(c0, c2, np.array((k-.72)/.28)); base = base*(.50+.55*z)*(.9+.2*r.random())
        side = np.sign(u); vein = np.zeros_like(t)
        if kind == 'maple':
            a = np.abs(np.arctan2(u, t-.36)); q = np.hypot(u, t-.36)
            for c_ in (0, .88, 1.8): vein = np.maximum(vein, (1-ss(.006, .016, np.abs(a-c_)*q))*.8)
        else:
            vein = 1-ss(.006, .018, np.abs(u)); vv = np.abs(((t-np.abs(u)*.75)*7.5+.25) % 1-.5)/7.5; vein = np.maximum(vein, (1-ss(.003, .010, vv))*.5)
        cc = base*(1+.13*side*(1 if k > .5 else -1)+.10*np.cos((t-np.abs(u)*.75)*7.5*2*np.pi)*.5)[..., None]*(1-.18*np.clip(1-f/.05, 0, 1))[..., None]; cc = mix(cc, c2*(.75+.5*z), vein*.42)
        tl = r.normal(size=2)*.30; fold = .34; nx = tl[0]-side*fold*e[0]*(1-vein*.5)+.10*np.sin(t*20)*d[0]; ny = tl[1]-side*fold*e[1]+.10*np.sin(t*20)*d[1]; col[sl] = mix(col[sl], cc, m); nn[sl] = mix(nn[sl], nrm(np.stack([nx, ny, np.ones_like(nx)], -1)), m); al[sl] = np.maximum(al[sl], m)
    # skeletas
    tw = []; main = stem([.5, 0], [.5+r.normal()*.05, .90], .0075, .003, r.normal()*.08); tw += [(main[i], math.pi/2, i/21) for i in range(3, 22)]
    for i, h in enumerate(np.linspace(.10, .78, 9)):
        sd = 1 if i % 2 else -1; L = (.44-.24*h)*(.85+.3*r.random())*(1.12 if h > .15 else .95); a = math.pi/2-sd*(1.12-.45*h+.12*r.normal()); b = main[int(h/.9*21)]; e = b+L*np.array([math.cos(a), math.sin(a)]); pts = stem(b, e, .0045, .0018, sd*.10*r.random()); tw += [(pts[j], a, .5) for j in range(5, 22)]
    order = []
    for i in range(cnt):
        p, a, _ = tw[int(r.integers(len(tw)))]; sd = 1 if r.random() < .5 else -1; aa = a+sd*(.35+.85*r.random()); aa = aa+(-math.pi/2-aa)*(.10 if kind != 'birch' else .28)*r.random(); sz = size*(.68+.5*r.random()); pp = p+r.normal(size=2)*.012; tip = pp+sz*np.array([math.cos(aa), math.sin(aa)])
        if min(tip[0], 1-tip[0], 1-tip[1]) < .015 or tip[1] < .012: continue
        order.append((pp, aa, sz))
    for i, (p, a, sz) in enumerate(order): leaf(p, a, sz, i/len(order))
    # galiukai
    return finish_leaf(col, al, nn)

def finish_leaf(col, al, nn):
    # isplecia spalva po permatoma sritimi
    w = al+1e-4; bg = np.zeros_like(col); W = np.zeros_like(al)
    for s_ in (2, 6, 20, 80): g = blur(w*(al > .5), s_).clip(0)+1e-9; b = np.stack([blur(col[..., i]*(al > .5), s_) for i in range(3)], -1)/g[..., None]; k = np.clip(g*40, 0, 1)*(1-W); bg += b*k[..., None]; W += k
    bg += (1-W)[..., None]*(col*al[..., None]).sum((0, 1))/al.sum(); col = mix(bg, col, np.clip(al, 0, 1)); return np.clip(col, 0, 1), np.clip(al, 0, 1), nn

def spruce_bough(N=1024, seed=5):
    """egles saka is virsaus: kotas apacioje viduryje, spygliai"""
    from PIL import ImageDraw
    r = np.random.default_rng(seed); S = 2; M = N*S; ci = Image.new('RGB', (M, M)); ai = Image.new('L', (M, M)); xi = Image.new('RGB', (M, M), (128, 128, 255)); dc, da, dx = ImageDraw.Draw(ci), ImageDraw.Draw(ai), ImageDraw.Draw(xi); P = lambda q: (q[0]*M, (1-q[1])*M); twigs = []
    def tw(a, ang, L, lvl):
        n = max(3, int(L*24)); p = np.array(a, float); pts = [p.copy()]; an = ang
        for _ in range(n): an += r.normal()*.035; p = p+L/n*np.array([math.cos(an), math.sin(an)]); pts.append(p.copy())
        twigs.append((pts, lvl))
        if lvl < 2:
            k = int(L/(.019 if lvl == 0 else .026)); 
            for i in range(1, k):
                t = i/k; q = pts[min(n, int(t*n))]; sd = 1 if i % 2 else -1; l = (.40*(1-t*.86)*(.55+.45*min(1, t*5)) if lvl == 0 else L*.20*(1-t*.6))*(.8+.35*r.random()); tw(q, an*0+ang+sd*((.95 if lvl == 0 else .75)-.22*t+.08*r.normal()), l, lvl+1)
    tw([.5, .0], math.pi/2, .93, 0); jobs = []
    for pts, lvl in twigs:
        for i in range(len(pts)-1):
            d = pts[i+1]-pts[i]; l = np.linalg.norm(d); a = math.atan2(d[1], d[0]); jobs.append((r.random()*.2, 's', pts[i], pts[i+1], lvl, 0)); k = max(2, int(l/.0008)); tipness = i/(len(pts)-1)
            for q in range(k): sd = 1 if r.random() < .5 else -1; jobs.append((.2+.8*r.random(), 'n', pts[i]+d*r.random(), a+sd*(.35+.65*r.random()), tipness if lvl else .2, .0135*(.75+.4*r.random())))
    jobs.sort(key=lambda j: j[0]); c1, c2, c3 = np.array([42, 68, 40.]), np.array([72, 104, 58.]), np.array([116, 144, 78.])
    for z, k, p, q, lv, L in jobs:
        if k == 's': dc.line([P(p), P(q)], fill=(84, 64, 44), width=int(M*(.0085 if lv == 0 else .0045 if lv == 1 else .003))); da.line([P(p), P(q)], fill=255, width=int(M*(.0085 if lv == 0 else .0045 if lv == 1 else .003)))
        else:
            e = p+L*np.array([math.cos(q), math.sin(q)]); t = r.random(); c = c1*(1-t)+c2*t; c = c*(1-.55*max(0, lv-.55))+c3*.55*max(0, lv-.55) if lv > .55 else c; c = c*(.55+.55*z); w = int(M*.0021); dc.line([P(p), P(e)], fill=tuple(int(x) for x in c), width=w); da.line([P(p), P(e)], fill=255, width=w); nx, ny = r.normal(size=2)*.35; dx.line([P(p), P(e)], fill=(int(128+80*np.clip(nx, -1, 1)), int(128+80*np.clip(ny, -1, 1)), 225), width=w)
    f = lambda im: np.asarray(im.resize((N, N), Image.LANCZOS)).astype(float)/255; a = f(ai); c = lin(f(ci)*255)/np.maximum(a, .05)[..., None]; return finish_leaf(np.clip(c, 0, 1)*(a > .02)[..., None], a, nrm(f(xi)*2-1))

# ---------- zieve, 512x1024 (1 = visas perimetras x ~2 m)
def bark(kind):
    r = rng('bark'+kind); H, W = 1024, 512; sh = (H, W); f = noise(r, sh, .8); m = fbm(r, sh, 14, 5)
    if kind == 'birch':
        lo = fbm(r, sh, 60, 5); c = mix(lin([214, 210, 200]), lin([186, 178, 164]), ss(-1, 1.8, lo+m*.4))*(1+.03*f)[..., None]; h = .0006*m
        le = noise(r, sh, 1.3, 16); lm = ss(1.65, 2.2, le); c = mix(c, lin([66, 58, 52]), lm*.8); h -= lm*.0015
        pl = ss(1.7, 2.3, noise(r, sh, 2.2, 60)); c = mix(c, lin([232, 226, 214]), pl*.5); h += pl*.0014
        bl = ss(1.75, 2.15, fbm(r, sh, 34, 5, .6)+.25*noise(r, sh, 30, 60)); c = mix(c, lin([46, 41, 38])*(1+.25*m+.15*f)[..., None], bl*.94); h -= bl*(.004+.004*np.abs(m)); return c, normal(h, .9/W, 1, 1.4)
    if kind == 'spruce':
        d, i = worley(r, sh, 900); e = d[..., 1]-d[..., 0]; pl = ss(.5, 9, e+m*1.6); a = r.standard_normal(900)[i[..., 0]]; c = mix(lin([54, 42, 35]), lin([112, 92, 78]), pl*(.75+.15*a))*(1+.14*m+.10*f)[..., None]; return flatten(c, 80, .6), normal(pl*.010+a*.002+m*.0014+f*.0003, .9/W, 1, 1.6)
    g = noise(r, sh, 34, 4)+.55*noise(r, sh, 15, 2.2)+.25*m; rd = np.abs(g); cr = 1-ss(.05, .42, rd); base = ([64, 57, 49], [118, 109, 96]) if kind == 'linden' else ([68, 62, 56], [130, 123, 112]); c = mix(lin(base[1])*np.ones((*sh, 3)), lin(base[0]), cr*.85)*(1+.10*m+.09*f)[..., None]
    lich = ss(1.0, 2.0, fbm(r, sh, 40, 5)); c = mix(c, lin([124, 130, 104]), lich*.28); return flatten(c, 80, .5), normal(-(cr*.011)+m*.0014+f*.0003, .9/W, 1, 1.6)

def pil(c, a=None, s=None):
    x = srgb(c); x = x if a is None else np.concatenate([x, a[..., None]], -1); im = Image.fromarray((np.clip(x, 0, 1)*255+.5).astype(np.uint8)); return im if s is None else im.resize(s, Image.LANCZOS)
def piln(n, s=None): im = Image.fromarray((np.clip(n*.5+.5, 0, 1)*255+.5).astype(np.uint8)); return im if s is None else im.resize(s, Image.LANCZOS)
