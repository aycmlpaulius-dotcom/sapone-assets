"""Beruscios PBR teksturos (numpy). Paleidimas: python build_textures.py [vardai...]
Viskas periodiska: triuksmas filtruojamas FFT, formos piesiamos su modulo."""
import os, sys, zlib
import numpy as np
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../game/assets/tex')
os.makedirs(OUT, exist_ok=True)

# ---------- bendri irankiai
def rng(name): return np.random.default_rng(zlib.crc32(name.encode()))
def lin(c): c = np.asarray(c, float)/255; return np.where(c < .04045, c/12.92, ((c+.055)/1.055)**2.4)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x < .0031308, x*12.92, 1.055*x**(1/2.4)-.055)
def filt(a, fn):
    fy = np.fft.fftfreq(a.shape[0])[:, None]; fx = np.fft.rfftfreq(a.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(a)*fn(fy, fx), s=a.shape)
def blur(a, s, sx=None):
    sx = s if sx is None else sx
    return filt(a, lambda fy, fx: np.exp(-2*np.pi**2*(fy**2*s**2+fx**2*sx**2)))
def noise(r, sh, s, sx=None):
    n = blur(r.standard_normal(sh), s, sx); return n/n.std()
def fbm(r, sh, s, octv=5, p=.55):
    o = 0; a = 1
    for i in range(octv): o = o+a*noise(r, sh, max(s/2**i, .4)); a *= p
    return o/o.std()
def ss(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def mix(a, b, t):
    a = np.asarray(a, float); b = np.asarray(b, float)
    if a.ndim == 3 or b.ndim == 3 or a.shape == (3,) or b.shape == (3,): t = t[..., None]
    return a*(1-t)+b*t
def worley(r, sh, n, k=2):
    """periodinis Voronoi: atstumai iki k artimiausiu ir lasteles nr"""
    from scipy.spatial import cKDTree
    p = r.random((n, 2))*[sh[0], sh[1]]; t = cKDTree(p, boxsize=[sh[0], sh[1]])
    y, x = np.mgrid[:sh[0], :sh[1]]; d, i = t.query(np.stack([y+.25, x+.25], -1).reshape(-1, 2) % [sh[0], sh[1]], k=k)
    return d.reshape(*sh, k), i.reshape(*sh, k)
def normal(h, px, k=1.0, lim=1.6):
    """h metrais, px = metrai/pikseliui; OpenGL (+Y aukstyn, eilute 0 = virsus)"""
    dx = (np.roll(h, -1, 1)-np.roll(h, 1, 1))/(2*px)*k; dy = (np.roll(h, 1, 0)-np.roll(h, -1, 0))/(2*px)*k
    m = np.sqrt(dx*dx+dy*dy)+1e-9; q = np.minimum(1, lim/m); dx *= q; dy *= q
    n = np.stack([-dx, -dy, np.ones_like(h)], -1); return n/np.linalg.norm(n, axis=-1, keepdims=True)
def cavity(h, sig, k): return np.clip(1-k*np.maximum(0, blur(h, sig)-h), 0, 1)
def flatten(c, sig, k):
    """isima zemu dazniu demes, kad klojant nesimatytu kartojimo"""
    g = c.mean(-1); b = blur(g, sig); return c*((1-k)+k*g.mean()/b)[..., None]
def down(a, f): return a if f == 1 else a.reshape(a.shape[0]//f, f, a.shape[1]//f, f, *a.shape[2:]).mean((1, 3))
def save(name, c=None, n=None, r=None, e=None, f=1, qc=82, qn=80, qr=60):
    def w(a, s, q):
        im = Image.fromarray((np.clip(a, 0, 1)*255+.5).astype(np.uint8)); im.save(f'{OUT}/{name}_{s}.webp', quality=q, method=6)
    if c is not None: w(srgb(down(c, f)), 'c', qc)
    if n is not None: n = down(n, f); n /= np.linalg.norm(n, axis=-1, keepdims=True); w(n*.5+.5, 'n', qn)
    if r is not None: w(down(r, f), 'r', qr)
    if e is not None: w(down(e, f), 'e', 70)

def crack_field(r, sh, warp_s, warp_a, n, width):
    """plysiai = iskreiptu Voronoi lasteliu krastai"""
    from scipy.ndimage import map_coordinates
    d, i = worley(r, sh, n); e = d[..., 1]-d[..., 0]
    y, x = np.mgrid[:sh[0], :sh[1]].astype(float)
    y += noise(r, sh, warp_s)*warp_a+noise(r, sh, warp_s/4)*warp_a*.3; x += noise(r, sh, warp_s)*warp_a+noise(r, sh, warp_s/4)*warp_a*.3
    e = map_coordinates(e, [y, x], order=1, mode='grid-wrap'); return 1-ss(width*.4, width, e)

# ---------- danga
def asphalt():
    r = rng('asphalt3'); N = 2048; sh = (N, N); px = 4/N
    # skaldele: dvi frakcijos
    d1, i1 = worley(r, sh, 150000, 2); d2, i2 = worley(r, sh, 42000, 2)
    v1 = r.random(150000)[i1[..., 0]]; v2 = r.random(42000)[i2[..., 0]]
    s1 = np.clip((d1[..., 1]-d1[..., 0])/3.2, 0, 1)**.6; s2 = np.clip((d2[..., 1]-d2[..., 0])/5, 0, 1)**.55
    big = v2 > .62
    stone = np.where(big, s2, s1*.8); val = np.where(big, v2*1.6-.6, v1)
    lo = fbm(r, sh, 170, 5, .6); mid = fbm(r, sh, 26, 4)
    wear = ss(-1.2, 1.6, lo)                                   # kur bitumas nusidevejas - matosi akmenukai
    h = stone*.0021*(.55+.6*wear)+mid*.00022
    base = .060+.012*lo*.5+.006*mid
    expose = ss(.35, .8, stone)*(.35+.65*wear)
    g = base*(.62+.38*stone)+expose*(val*val*.11)
    col = np.stack([g*1.02, g*1.0, g*.965], -1)
    warm = (r.random(42000)[i2[..., 0]] > .9)&big; col[warm] *= [1.22, 1.03, .86]
    rough = .93-.10*expose-.03*wear
    # lopai: tamsesnis naujesnis asfaltas, istisi netaisyklingi staciakampiai (tik du, kad nekristu i akis kartojimas)
    y, x = np.mgrid[:N, :N]*px
    wob = noise(r, sh, 34)*.007+noise(r, sh, 7)*.003
    for cx, cy, w, l, dk in ((1.05, 2.9, .33, .55, .90), (3.1, .75, .26, .42, .94)):
        dx = np.abs((x-cx+2) % 4-2)-w; dy = np.abs((y-cy+2) % 4-2)-l; sd = np.maximum(dx, dy)+wob
        m = 1-ss(-.012, .012, sd); seam = np.exp(-(sd/.011)**2)
        col = mix(col, col*dk*.93+.004, m); col *= (1-.34*seam*ss(-1.5, .5, mid))[..., None]; h = h-seam*.0012+m*.0004; rough = rough+m*.015-seam*.08
    # smulkus plysiai, tik vietomis
    c = crack_field(r, sh, 60, 26, 16, 3.4)*ss(.35, 1.0, fbm(r, sh, 210, 3))
    c2 = crack_field(r, sh, 34, 16, 260, 2.8)*ss(1.35, 1.9, fbm(r, sh, 120, 3))
    c = np.maximum(c, c2*.8); col *= (1-.68*c)[..., None]; h -= c*.0026
    # tepalo demes, dulkes
    o = ss(1.9, 2.9, fbm(r, sh, 46, 4)); col *= (1-.28*o)[..., None]; rough -= .16*o
    dust = ss(.6, 2.6, fbm(r, sh, 90, 5)); col = mix(col, lin([128, 121, 108])*.42, dust*.16)
    save('asphalt', flatten(col, 90, .82)*1.12, normal(h, px, 1.0, 1.0), rough, f=2, qc=86, qn=84)

def sidewalk():
    r = rng('walk2'); N = 2048; sh = (N, N); px = 2/N
    # 200x100 mm trinkeles (Lietuvoje iprasta pilka), eglute nereikalinga: perrisimas per puse
    y, x = np.mgrid[:N, :N]*px; row = np.floor(y/.1).astype(int); xo = x+(row % 2)*.1
    col_i = np.floor(xo/.2).astype(int) % 10; u = xo % .2; v = y % .1; ident = row*10+col_i
    jit = r.standard_normal((200, 6))
    e = np.minimum(np.minimum(u, .2-u), np.minimum(v, .1-v))+noise(r, sh, 5)*.00055
    # apvalus kampai
    qx = np.maximum(.012-np.minimum(u, .2-u), 0); qy = np.maximum(.012-np.minimum(v, .1-v), 0); e = np.minimum(e, .012-np.hypot(qx, qy)+noise(r, sh, 5)*.0004)
    body = ss(.0012, .0065, e); joint = 1-ss(.0012, .0036, e)
    fine = noise(r, sh, .8); med = fbm(r, sh, 22, 5); lo = fbm(r, sh, 200, 4)
    pits = ss(1.5, 2.3, noise(r, sh, 1.7))
    tilt = (jit[ident, 0]*(u-.1)+jit[ident, 1]*(v-.05)*1.4)*.012
    h = body*.0042+tilt+jit[ident, 2]*.0006+fine*.00008+med*.00012-pits*.0006*body
    g = .235*(1+.085*jit[ident, 3]+.06*med+.075*lo+.05*fine-.22*pits)
    tint = np.stack([1.02+.012*jit[ident, 4], np.ones(sh), .955-.018*jit[ident, 4]], -1); c = g[..., None]*tint
    dark = (jit[ident, 5] > 1.75); c = np.where(dark[..., None], c*.84, c)
    sand = lin([120, 110, 92])*.62; moss = lin([84, 92, 52])*.6; mm = ss(.5, 1.7, fbm(r, sh, 120, 4))
    jc = mix(sand*np.ones((*sh, 3)), moss, mm*.8)*(1+.2*fine)[..., None]
    c = mix(c, jc, joint); c *= (1-.30*np.exp(-(np.maximum(e, 0)/.0035)))[..., None]
    st = ss(1.1, 2.4, fbm(r, sh, 60, 5)); c *= (1-.16*st)[..., None]
    gum = np.zeros(sh)
    for _ in range(9):
        cy, cx = r.random(2)*2; gum = np.maximum(gum, 1-ss(.010, .014, np.hypot((x-cx+1) % 2-1, (y-cy+1) % 2-1)*(1+.12*med)))
    c *= (1-.30*gum)[..., None]
    save('sidewalk', flatten(c, 160, .6), normal(h, px, 1.0, 1.4), .86+.05*joint-.05*gum+.02*med, f=2, qc=88, qn=86)

def blades(r, N, n, L, W, cols, lean=.9, clump=None, S=2):
    """zoles stiebai is virsaus: piesiami PIL, perlenkiami per krasta. Grazina spalva, auksti, kauke"""
    from PIL import ImageDraw
    H = np.zeros((N, N)); 
    ci = Image.new('RGB', (N, N)); hi = Image.new('L', (N, N)); dc = ImageDraw.Draw(ci); dh = ImageDraw.Draw(hi)
    P = r.random((n, 2))*N; A = r.random(n)*2*np.pi; Ls = L*(.55+.75*r.random(n)); K = np.arange(n)/n
    for j in range(n):
        x, y = P[j]; a = A[j]; l = Ls[j]; w = W*(.7+.6*r.random()); b = a+r.normal()*.5
        x1, y1 = x+np.cos(a)*l*.5, y+np.sin(a)*l*.5; x2, y2 = x1+np.cos(b)*l*.5, y1+np.sin(b)*l*.5
        nx, ny = -np.sin(a)*w, np.cos(a)*w
        cb, ct = cols(j, x/N, y/N, K[j]); h0 = 40+130*K[j]
        for ox in (-N, 0, N):
            if not -L*2 < x+ox < N+L*2: continue
            for oy in (-N, 0, N):
                if not -L*2 < y+oy < N+L*2: continue
                q1 = [(x-nx+ox, y-ny+oy), (x+nx+ox, y+ny+oy), (x1+nx*.8+ox, y1+ny*.8+oy), (x1-nx*.8+ox, y1-ny*.8+oy)]
                q2 = [(x1-nx*.8+ox, y1-ny*.8+oy), (x1+nx*.8+ox, y1+ny*.8+oy), (x2+ox, y2+oy)]
                dc.polygon(q1, fill=cb); dc.polygon(q2, fill=ct); dh.polygon(q1, fill=int(h0)); dh.polygon(q2, fill=int(h0+70))
    return np.asarray(ci).astype(float)/255, np.asarray(hi).astype(float)/255

def grass():
    r = rng('grass2'); N = 2048; sh = (N, N); px = 4/N
    lo = fbm(r, sh, 200, 5, .62); dry = ss(.5, 2.0, fbm(r, sh, 110, 5)); lush = ss(.2, 1.8, fbm(r, sh, 150, 4))
    G1 = np.array([70, 98, 34.]); G2 = np.array([96, 124, 48.]); Y = np.array([146, 138, 80.]); D = np.array([44, 74, 26.])
    def cols(j, u, v, k):
        i = int(v*N) % N, int(u*N) % N; t = r.random(); c = G1*(1-t)+G2*t
        if r.random() < .035+.30*dry[i]: c = c*.35+Y*.65
        c = c*(1-.4*lush[i])+D*.4*lush[i]*1.15; c = c*(.52+.55*k)*(1+.10*lo[i])
        return tuple(int(min(255, q)) for q in c*.88), tuple(int(min(255, q)) for q in c*1.12)
    c, h = blades(r, N, 92000, 34, 1.25, cols)
    c = lin(c*255); bare = h < .02; soil = lin([72, 62, 44]); c = np.where(bare[..., None], soil*.6, c)
    # dobilai
    from PIL import ImageDraw
    hh = blur(h, .7); ao = np.clip(1-1.0*np.maximum(0, blur(h, 7)-h), .45, 1); c = c*ao[..., None]
    c *= (1+.07*lo)[..., None]
    c = flatten(c, 70, .85); g_ = c.mean(-1, keepdims=True); c = g_+(c-g_)*.78
    save('grass', c*.80, normal(hh*.016, px, 1.0, 1.0), .92-.10*blur(h, 1.5), f=2, qc=80, qn=74)

def dirt():
    r = rng('dirt'); N = 2048; sh = (N, N); px = 3/N
    lo = fbm(r, sh, 180, 6, .6); mid = fbm(r, sh, 30, 5, .62); fine = noise(r, sh, .9)
    h = mid*.0032+lo*.004+fine*.0003
    c = mix(lin([118, 98, 72])*np.ones((*sh, 3)), lin([86, 70, 51]), ss(-1.3, 1.5, lo*.6+mid*.6)); c *= (1+.09*fine+.10*mid)[..., None]
    for n, rad, ht in ((9000, 5, .0035), (1100, 11, .008), (90, 22, .013)):
        d, i = worley(r, sh, n, 1); d = d[..., 0]; i = i[..., 0]; sz = rad*(.35+.8*r.random(n)**1.5)[i]
        q = d*(1+.16*noise(r, sh, rad*.8)); m = 1-ss(sz*.82, sz, q); dome = np.sqrt(np.clip(1-(q/sz)**2, 0, 1))
        t = r.random(n)[i]; pc = mix(lin([128, 122, 112])*np.ones((*sh, 3)), lin([164, 148, 126]), t)*(.65+.5*r.random(n)[i])[..., None]
        sh_ = np.exp(-(np.maximum(q-sz, 0)/(rad*.25))); c *= (1-.42*sh_*(1-m))[..., None]
        c = mix(c, pc*(1+.10*fine)[..., None], m); h = h*(1-m)+m*(h+dome*ht*sz/rad)
    save('dirt', flatten(c, 70, .85)*.88, normal(h, px, 1.0, 1.4), .95-.02*mid, f=2, qc=84, qn=80)

# ---------- fasadai: 4 langu asys, 3.2 m x 3.0 m kiekviena
BW, FH = 3.2, 3.0
class Facade:
    def __init__(s, name, S=1024):
        s.name = name; s.r = rng(name); s.S = S; s.sh = (S, 4*S); s.kx = S/BW; s.ky = S/FH; s.px = FH/S
        s.X = (np.arange(4*S)+.5)/s.kx; s.Y = FH-(np.arange(S)+.5)/s.ky      # Y nuo grindu aukstyn
        s.c = np.ones((*s.sh, 3))*.5; s.h = np.zeros(s.sh); s.ro = np.full(s.sh, .85); s.e = np.zeros((*s.sh, 3)); s.fl = np.zeros(s.sh)
    def slc(s, x0, x1, y0, y1, pad=.05):
        a = max(0, int((x0-pad)*s.kx)); b = min(4*s.S, int((x1+pad)*s.kx)+1); t = max(0, int((FH-y1-pad)*s.ky)); u = min(s.S, int((FH-y0+pad)*s.ky)+1)
        return slice(t, u), slice(a, b)
    def rect(s, x0, x1, y0, y1, aa=.6):
        q = s.slc(x0, x1, y0, y1); X = s.X[q[1]][None]; Y = s.Y[q[0]][:, None]; w = aa*s.px
        fx = np.clip((np.minimum(X-x0, x1-X))/w*.5+.5, 0, 1); fy = np.clip((np.minimum(Y-y0, y1-Y))/w*.5+.5, 0, 1)
        return q, fx*fy, np.broadcast_to(X, (Y.shape[0], X.shape[1])), np.broadcast_to(Y, (Y.shape[0], X.shape[1]))
    def put(s, q, m, col=None, h=None, ro=None, e=None):
        if col is not None: s.c[q] = mix(s.c[q], col, m)
        if h is not None: s.h[q] = s.h[q]*(1-m)+h*m
        if ro is not None: s.ro[q] = s.ro[q]*(1-m)+ro*m
        s.e[q] = mix(s.e[q], np.zeros(3) if e is None else e, m)
    def box(s, x0, x1, y0, y1, col, h, ro=.6, bev=.012, shade=.0):
        """staciakampis su nuozulniais krastais"""
        q, m, X, Y = s.rect(x0, x1, y0, y1); d = np.minimum(np.minimum(X-x0, x1-X), np.minimum(Y-y0, y1-Y)); b = ss(0, bev, d)
        c = np.asarray(col, float)*(np.ones((*m.shape, 1))*(1-shade*(1-b))[..., None]); s.put(q, m, c, h-(1-b)*bev*.6, ro)
        return q, m, X, Y
    def glass(s, x0, x1, y0, y1, kind, depth, seed=0, warm=None):
        """stiklas: tamsus, lygus; uz jo - uzuolaidos, zaliuzes, geles, kambario uzuominos"""
        r = s.r; q, m, X, Y = s.rect(x0, x1, y0, y1); w = x1-x0; hh = y1-y0; u = (X-x0)/w; v = (Y-y0)/hh
        n1 = blur(r.standard_normal(m.shape), 90); n1 = np.clip((n1-n1.mean())/(n1.std()+1e-9), -1.6, 1.6)
        room = lin([30, 34, 38])*np.ones((*m.shape, 1))*(.75+.45*(1-v)+.10*n1)[..., None]
        # silpnas kambario gylis: sviesesne galine siena ir lubos
        room = mix(room, lin([62, 60, 56]), .35*ss(.72, .80, v)); lit = .55+.25*(v)+.05*n1
        ph = r.random(6)*7
        def folds(f, a=1.0):
            t = X*f*.8+.75*np.sin(X*7+ph[0])+.30*np.sin(X*19+ph[1])+(.16*np.sin(v*2.2+X*5+ph[2])+.10*np.sin(X*31+v*3+ph[5]))*(1.2-v)
            g = .5+.5*np.sin(t*2*np.pi); am = .55+.45*np.sin(X*11+ph[3]); return (.70+.30*(g**.8)*a*am+.10*np.sin(X*4+ph[4]))*(.86+.14*v)
        sheer = lin([196, 196, 190]); m2 = np.zeros_like(m); cc = room
        if 'sheer' in kind:
            f = folds(13+3*r.random()); low = .02+.05*r.random(); a = ss(low, low+.02, v)*.62; cc = mix(cc, sheer*(f*.42)[..., None], a); lit = lit*(1-a)+a*(.55+.45*f)
        if 'drape' in kind:
            dc = [lin([150, 118, 84]), lin([112, 62, 52]), lin([96, 112, 96]), lin([168, 156, 134]), lin([78, 88, 112])][int(r.integers(5))]
            f = folds(9); wd = .17+.14*r.random(); a = np.maximum(1-ss(wd-.015, wd+.01, u+.02*np.sin(v*3+ph[3])), ss(1-wd-.01, 1-wd+.015, u-.02*np.sin(v*3+ph[4]))) if kind.endswith('2') else (1-ss(wd-.015, wd+.01, u))
            cc = mix(cc, dc*(f*.62)[..., None], a); lit = lit*(1-a)+a*.38*f
        if 'blind' in kind:
            dr = .25+.6*r.random(); t = (Y*22) % 1; f = .55+.45*ss(0, .5, t)*(1-ss(.8, 1, t)); a = ss(1-dr-.004, 1-dr+.004, v)*.94
            cc = mix(cc, lin([190, 188, 178])*(f*.55)[..., None], a); lit = lit*(1-a)+a*.72*f
        if 'roller' in kind:
            dr = .2+.55*r.random(); a = ss(1-dr-.003, 1-dr+.003, v); rc = [lin([176, 166, 142]), lin([150, 156, 160]), lin([170, 140, 110])][int(r.integers(3))]
            cc = mix(cc, rc*.52*(1+.03*n1)[..., None], a*.97); lit = lit*(1-a)+a*.62
        if 'plant' in kind:
            for _ in range(int(r.integers(1, 3))):
                px_ = x0+w*(.15+.7*r.random()); ht = .16+.20*r.random(); br = r.random() < .5
                pm = (np.abs(X-px_) < .055-.02*(1-np.clip((Y-y0)/.1, 0, 1)))&(Y-y0 < .11); cc = np.where(pm[..., None], lin([[104, 70, 52], [150, 146, 138], [84, 84, 86]][int(ph[0]*9) % 3])*.42, cc); lit = np.where(pm, .12, lit)
                lf = np.zeros_like(m)
                for _ in range(26):
                    a_ = np.pi*(.12+.76*r.random()); L = ht*(.45+.55*r.random()); lx, ly = px_+np.cos(a_)*L*.55, y0+.11+np.sin(a_)*L*.6; dx, dy = X-lx, Y-ly
                    p_ = dx*np.cos(a_)+dy*np.sin(a_); t_ = -dx*np.sin(a_)+dy*np.cos(a_); lf = np.maximum(lf, 1-ss(.8, 1.1, (p_/(L*.45))**2+(t_/(.010 if br else .024))**2))
                cc = mix(cc, lin([52, 70, 42])*(.30+.30*n1*.4+.12*np.sin(X*160+Y*90))[..., None], lf*.94); lit = lit*(1-.8*lf)
        # dangaus atspindzio uzuomina (labai silpna, tikra atspindi env map)
        cc = cc*.8+lin([92, 108, 122])*.10*(ss(.1, 1.1, v*.8+u*.25+.12*n1))[..., None]
        dirt_ = np.exp(-np.minimum(np.minimum(X-x0, x1-X), np.minimum(Y-y0, y1-Y))/.02); cc = mix(cc, lin([120, 116, 104])*.4, dirt_*.28)
        shadow = 1-.38*np.exp(-(y1-Y)/.09); cc = cc*shadow[..., None]
        W = np.array([1.0, .80, .56]) if warm is None else np.asarray(warm)
        s.put(q, m, cc, depth+n1*.00012, .055+.12*dirt_, np.clip(lit, .05, 1)[..., None]*W)
    def window(s, x0, y0, w, h, layout, fc, kinds, depth=.13, fw=.055, sill=None, trim=None, reveal=None, open_=None):
        """layout: [(plotis, varstoma, orlaides aukstis|0)] santykiais. fc - remo spalva"""
        fc = lin(fc)*np.ones(3); x1, y1 = x0+w, y0+h
        if trim is not None:                                             # apvadas
            t, tc, th = trim; s.box(x0-t, x1+t, y0-t*.0, y1+t, lin(tc), th, .7, .01, .25)
        rc = s.c[s.slc(x0, x0, y0, y0, .02)].mean((0, 1)) if reveal is None else lin(reveal)
        q, m, X, Y = s.rect(x0, x1, y0, y1); s.put(q, m, rc*.62, -depth*.55, .85)
        rv = .022; s.put(*s.rect(x0+rv, x1-rv, y0+rv*.5, y1-rv*1.6)[:2], fc*.98, -depth*.8, .42)
        s.box(x0+rv, x1-rv, y0+rv*.5, y1-rv*1.6, fc, -depth*.78, .42, .008, .22)
        X0, X1, Y0, Y1 = x0+rv+fw*.55, x1-rv-fw*.55, y0+rv*.5+fw*.6, y1-rv*1.6-fw*.55
        tot = sum(l[0] for l in layout); mul = fw*.5; W = X1-X0-mul*(len(layout)-1); x = X0; k = 0
        for lw, op, vent in layout:
            pw = W*lw/tot; parts = [(Y0, Y1)] if not vent else [(Y0, Y1-vent*(Y1-Y0)-mul*.5), (Y1-vent*(Y1-Y0)+mul*.5, Y1)]
            for a, b in parts:
                xa, xb = x, x+pw
                if op:                                                   # varcia
                    s.box(xa, xb, a, b, fc*.99, -depth*.72, .40, .010, .30); g = fw*.72; xa += g; xb -= g; a += g; b -= g
                    if b-a > .5: s.box(xa-g*.65, xa-g*.35, (a+b)/2-.05, (a+b)/2+.05, fc*.8, -depth*.55, .3, .004)
                    gk = .012; s.put(*s.rect(xa, xb, a, b)[:2], lin([34, 34, 35]), -depth*.86, .6); xa += gk*.6; xb -= gk*.6; a += gk*.6; b -= gk*.6
                else:
                    s.put(*s.rect(xa, xb, a, b)[:2], lin([34, 34, 35]), -depth*.86, .6); xa += .007; xb -= .007; a += .007; b -= .007
                kd = kinds[k % len(kinds)]; s.glass(xa, xb, a, b, kd if b-a > .5 else (kd.replace(' plant', '') if kd != 'plant' else 'room'), -depth*.92)
            k += 1; x += pw+mul
        if sill is not None:                                              # skardine palange
            sc, so = sill; s.box(x0-.04, x1+.04, y0-.035, y0+.012, lin(sc), so, .38, .012, .15)
            s.drip(x0-.03, x1+.03, y0-.035)
    def drip(s, x0, x1, y, L=.9, a=.5):
        """nuotekio dryziai po palange"""
        r = s.r; n = blur(r.standard_normal((1, 4*s.S))*np.ones((8, 1)), 0, 3.2)[0]; n /= n.std()
        q, m, X, Y = s.rect(x0-.06, x1+.06, max(0, y-L), y); d = y-Y; nn = n[q[1]][None]
        ends = np.exp(-((X-x0)/.035)**2)+np.exp(-((X-x1)/.035)**2)
        k = np.clip(ss(.4, 2.2, nn)*np.exp(-d/(L*.28))+1.25*ends*np.exp(-d/(L*.40))*(.6+.4*np.tanh(nn+.5)), 0, 1)*m*ss(0, .02, d); s.fl[q] = np.maximum(s.fl[q], k*a)
        s.fl[q] = np.maximum(s.fl[q], .42*m*np.exp(-d/.035))              # seselis po palange
    def finish(s, streak=(70, 66, 58), ao=(14, 5.5), rl=1.6):
        s.c = mix(s.c, s.c*.30+lin(streak)*.22, s.fl*.72)
        a = cavity(s.h, 14, ao[1])*cavity(s.h, 4, ao[1]*1.2); a = np.clip(a, .30, 1); s.c *= a[..., None]
        save(s.name, s.c, normal(s.h, s.px, .9, rl), s.ro, s.e*np.clip(a*1.1, 0, 1)[..., None], f=s.S//512, qc=92, qn=90, qr=78)

KINDS = ['sheer', 'sheer drape', 'drape2', 'sheer', 'blind', 'roller', 'sheer plant', 'room', 'room', 'sheer drape2', 'sheer', 'blind']
def K(s, n=3): return [KINDS[int(i)] for i in s.r.integers(0, len(KINDS), n)]
WHITE, BROWN = [208, 208, 203], [86, 60, 43]

def facade_panel():
    s = Facade('facade_panel'); r = s.r; sh = s.sh; f = noise(r, sh, .8); m = fbm(r, sh, 14, 4); lo = fbm(r, sh, 150, 5, .6)
    # plautas skaldeles pavirsius
    d, i = worley(r, sh, 300000, 2); st = np.clip((d[..., 1]-d[..., 0])/2.6, 0, 1)**.6; v = r.random(300000)[i[..., 0]]
    s.h = st*.0032+m*.0006; g = .33*(.74+.26*st)*(1+.30*(v-.5))*(1+.045*lo+.03*m)
    tint = r.random(300000)[i[..., 0]]; s.c = g[..., None]*np.stack([1.03+.05*tint, .99+.01*tint, .90-.05*tint], -1)
    s.ro[:] = .93; X = s.X[None]; Y = s.Y[:, None]
    # kiekviena plokste - siek tiek kitoks atspalvis
    for b, k in enumerate((1.0, .955, 1.03, .975)): s.c[:, b*s.S:(b+1)*s.S] *= k
    # siules: kas asis ir ties perdanga
    jx = np.abs((X+BW/2) % BW-BW/2)+noise(r, sh, 6)*.0011; jy = np.minimum(np.abs(Y), np.abs(FH-Y))+noise(r, sh, 6)*.0011
    e = np.minimum(jx, jy); cham = ss(.012, .035, e); s.h += -.016*(1-cham); mort = 1-ss(.010, .014, e)
    s.c = mix(s.c*(.80+.20*cham)[..., None], lin([134, 131, 124])*np.ones((*sh, 3))*(1+.07*m+.05*f)[..., None], mort); s.h = s.h*(1-mort)+mort*(-.010+.0006*m)
    seal = mort*ss(.7, 1.3, fbm(r, sh, 90, 3)); s.c = mix(s.c, lin([52, 51, 50]), seal*.75)            # bituminis remontas
    run = blur(r.standard_normal((1, 4*s.S))*np.ones((8, 1)), 0, 5)[0]; run /= run.std()
    yy = FH-Y; s.fl = np.maximum(s.fl, .34*ss(.3, 2, run)[None]*np.exp(-yy/.55)); s.fl = np.maximum(s.fl, .16*ss(.2, 2, lo))
    G = [150, 152, 152]
    s.window(.55, .86, 2.1, 1.45, [(1, 0, 0), (.72, 1, 0), (1, 0, 0)], WHITE, K(s), sill=(G, .05))
    s.window(BW+.85, .86, 1.5, 1.45, [(1.25, 0, 0), (.8, 1, 0)], BROWN, K(s), sill=(G, .05), fw=.07)
    # lodzija: istiklinta, briaunota tvorele
    x0, x1 = 2*BW+.12, 3*BW-.12
    s.box(x0, x1, .0, 3.0, lin([120, 118, 112]), .02, .85, .02)
    q, mm, XX, YY = s.rect(x0+.05, x1-.05, .14, 1.06); rib = .5+.5*np.sign(np.sin((XX-x0)*2*np.pi/.11)); rib = blur(np.where(np.sin((XX-x0)*2*np.pi/.11) > 0, 1., 0.), 2)
    pc = lin([124, 148, 160]); s.put(q, mm, pc*(.72+.28*rib)[..., None]*(1+.05*lo[q])[..., None], .05+rib*.018, .5)
    s.box(x0+.02, x1-.02, 1.05, 1.13, lin([176, 176, 172]), .075, .45)
    s.window(x0+.03, 1.12, x1-x0-.06, 1.62, [(1, 1, 0), (1, 0, 0), (1, 1, 0), (1, 0, 0)], [214, 214, 210], ['room', 'sheer', 'plant', 'room'], depth=.06, fw=.05)
    s.box(x0-.02, x1+.02, 2.86, 3.0, lin([150, 147, 140]), .06, .9, .015); s.box(x0-.02, x1+.02, 0, .10, lin([150, 147, 140]), .06, .9, .015); s.drip(x0, x1, 2.86, .4, .3)
    s.window(3*BW+.55, .86, 2.1, 1.45, [(1, 1, .28), (1, 0, 0), (1, 0, 0)], [208, 204, 194], K(s), sill=(G, .05), fw=.065)
    s.finish()

def bricks(s, cols, mortar, bl=.25, bh=.0714285, j=.010, var=.13, bond=True, rough=.9):
    """12 (modulinis 250 mm) plytu eiliu/m; tinka 3.0 m = 42 eil., 12.8 m = ~51.2 -> 51 plyta"""
    r = s.r; sh = s.sh; nr = round(FH/bh); nb = round(4*BW/bl); bh = FH/nr; bl = 4*BW/nb
    X = np.broadcast_to(s.X[None], sh)+noise(r, sh, 9)*.0008; Y = np.broadcast_to(s.Y[:, None], sh)+noise(r, sh, 9)*.0008
    row = np.floor(Y/bh).astype(int) % nr; head = (row % 6 == 0) if bond else np.zeros(sh, bool)
    L = np.where(head, bl/2, bl); xo = X+np.where(head, bl*.25, (row % 2)*bl/2); ci = np.floor((xo % (4*BW))/L).astype(int); ident = row*(2*nb)+ci
    u = xo % L; v = Y % bh; e = np.minimum(np.minimum(u, L-u), np.minimum(v, bh-v))+noise(r, sh, 3)*.0006
    M = nr*2*nb+5; a = r.standard_normal((M, 4)); t = r.random(M)
    cols = [lin(c) for c in cols]; idx = r.integers(0, len(cols), M); base = np.stack(cols)[idx]
    f = noise(r, sh, .9); m = fbm(r, sh, 9, 4); lo = fbm(r, sh, 170, 5, .6)
    c = base[ident]*(1+var*a[ident, 0]*.6+.07*m+.05*f+.05*lo)[..., None]
    body = ss(j*.45, j*.45+.005, e); mj = 1-ss(j*.45, j*.45+.0022, e)
    s.h = body*.006+a[ident, 1]*.0007+m*.0004*body+f*.00012; pits = ss(1.8, 2.5, noise(r, sh, 1.6)); s.h -= pits*.0012*body; c *= (1-.25*pits)[..., None]
    s.c = mix(c, lin(mortar)*np.ones((*sh, 3))*(1+.08*m+.06*f+.08*lo)[..., None], mj); s.ro[:] = rough
    return lo, m, f

def facade_brick_white():
    s = Facade('facade_brick_white'); r = s.r
    lo, m, f = bricks(s, [[180, 175, 162], [171, 166, 152], [187, 183, 172], [160, 154, 141]], [136, 131, 121], var=.11)
    s.fl = .22*ss(.4, 2, fbm(r, s.sh, 70, 5)); eff = ss(1.2, 2.4, fbm(r, s.sh, 40, 4)); s.c = mix(s.c, lin([214, 212, 206]), eff*.35)
    for b, (x, w, lay, fc) in enumerate(((.75, 1.7, [(1, 0, 0), (.7, 1, 0)], WHITE), (.55, 2.1, [(1, 0, 0), (.7, 1, 0), (1, 0, 0)], WHITE), (.95, 1.3, [(1, 1, 0), (1, 1, 0)], BROWN), (.75, 1.7, [(.6, 1, .3), (1, 0, 0)], [214, 210, 200]))):
        X0 = b*BW+x
        s.box(X0-.16, X0+w+.16, 2.31, 2.47, lin([146, 143, 136])*(1.0), .006, .9, .006, .3)               # g/b sarama
        q = s.slc(X0-.16, X0+w+.16, 2.31, 2.47, 0); s.c[q] *= (1+.10*m[q]+.05*f[q])[..., None]
        s.window(X0, .86, w, 1.45, lay, fc, K(s), sill=([140, 143, 146], .05), reveal=[176, 172, 160])
    # dekoratyvine silikatiniu ir raudonu plytu juosta ties perdanga
    s.finish()

def facade_brick_red():
    s = Facade('facade_brick_red'); r = s.r
    lo, m, f = bricks(s, [[124, 74, 60], [112, 66, 54], [134, 84, 68], [98, 60, 52], [120, 78, 66], [128, 74, 58]], [138, 131, 121], var=.17)
    s.fl = .26*ss(.3, 2, fbm(r, s.sh, 80, 5)); eff = ss(.8, 2.8, fbm(r, s.sh, 60, 6, .7)); s.c = mix(s.c, lin([170, 156, 146]), eff*.22)
    for b, (w, lay, fc) in enumerate(((1.15, [(1, 1, .3), (1, 1, .3)], WHITE), (1.15, [(1, 1, .3), (1, 1, .3)], [208, 204, 192]), (1.15, [(1, 1, 0), (1, 1, 0)], WHITE), (1.15, [(1, 1, .3), (1, 1, .3)], BROWN))):
        X0 = b*BW+(BW-w)/2; y0, y1 = .82, 2.44; H = .25; n = 19
        # arkine sarama is pastatytu plytu
        q, mm, X, Y = s.rect(X0-.14, X0+w+.14, y1-.06, y1+H+.10); cx = X0+w/2; Rr = 2.6; cy = y1-Rr+.05; rad = np.hypot(X-cx, Y-cy); an = np.arctan2(X-cx, Y-cy); da = (w+.2)/n/Rr*1.0
        inb = ss(0, .003, np.minimum(rad-(Rr-.05), Rr+H-.05-rad))*(np.abs(an) < (w/2+.12)/Rr); k = np.floor(an/da+.5).astype(int); e = (.5-np.abs(an/da-k))*da*Rr
        body = ss(.004, .008, np.minimum(e, np.minimum(rad-(Rr-.05), Rr+H-.05-rad))); bc = lin([118, 66, 53])*(1+.16*r.standard_normal(200)[k+100]+.07*m[q])[..., None]
        s.put(q, mm*inb, mix(lin([150, 142, 130])*np.ones((*mm.shape, 3)), bc, body), .008+body*.008, .88)
        s.window(X0, y0, w, y1-y0, lay, fc, K(s, 2), depth=.17, fw=.06, sill=([126, 128, 130], .06), reveal=[128, 68, 50])
    # karnizo juosta ties perdanga
    for y, h, o in ((2.86, .14, .035), (0, .055, .02)):
        q, mm, X, Y = s.rect(-.1, 4*BW+.1, y, y+h, .01); d = np.minimum(Y-y, y+h-Y); s.h[q] += o*ss(0, .012, d) if y+h < 2.999 else o*ss(0, .012, Y-y)
    s.finish(rl=1.4)

def plaster(s, col, amp=.03, grain=.0007, sten=.18):
    r = s.r; sh = s.sh; f = noise(r, sh, 1.0); m = fbm(r, sh, 16, 5); lo = fbm(r, sh, 190, 5, .62); s.h = f*grain+m*.0007
    s.c = lin(col)*np.ones((*sh, 3))*(1+amp*lo+amp*.7*m+.035*f)[..., None]; s.ro[:] = .92; s.fl = sten*ss(.5, 2.2, fbm(r, sh, 80, 5)); return lo, m, f

def facade_plaster_yellow():
    s = Facade('facade_plaster_yellow'); r = s.r; lo, m, f = plaster(s, [196, 170, 118], .05, .0009, .34)
    # nutrupejes tinkas: matosi plytos
    s2 = Facade('ybrick'); bricks(s2, [[142, 76, 56], [128, 64, 48], [150, 84, 62]], [156, 148, 136], var=.16)
    q = fbm(r, s.sh, 60, 6, .6); lm = ss(3.6, 3.68, q); ed = np.exp(-((q-3.6)/.06)**2); s.c = mix(s.c, s2.c*.9, lm); s.h = s.h-lm*.018+(s2.h)*lm; s.c = mix(s.c, lin([196, 186, 166]), ed*(1-lm)*.6)
    fade = ss(.6, 1.9, fbm(r, s.sh, 50, 5)); s.c = mix(s.c, lin([200, 184, 148]), fade*.30)
    c = crack_field(r, s.sh, 70, 40, 34, 3.2)*ss(1.2, 1.9, fbm(r, s.sh, 170, 3)); s.c *= (1-.35*c)[..., None]; s.h -= c*.0015
    # baltas karnizas
    s.box(-.1, 4*BW+.1, 2.80, 2.90, lin([198, 192, 178]), .035, .85, .02, .15); s.box(-.1, 4*BW+.1, 2.90, 2.96, lin([198, 192, 178]), .055, .85, .02, .15); s.drip(0, 4*BW, 2.80, .35, .25)
    for b, (w, lay, fc) in enumerate(((1.2, [(1, 1, .3), (1, 1, .3)], WHITE), (1.2, [(1, 1, .3), (1, 1, .3)], WHITE), (1.7, [(.8, 1, 0), (1, 0, 0), (.8, 1, 0)], [216, 214, 208]), (1.2, [(1, 1, 0), (1, 1, 0)], [120, 80, 52]))):
        X0 = b*BW+(BW-w)/2; s.window(X0, .82, w, 1.60, lay, fc, K(s), depth=.15, sill=([150, 150, 148], .07), trim=(.13, [198, 192, 178], .025), reveal=[206, 198, 180])
        s.box(X0-.18, X0+w+.18, 2.52, 2.60, lin([198, 192, 178]), .055, .8, .02, .2)
    s.finish()

def facade_plaster_grey():
    s = Facade('facade_plaster_grey'); r = s.r; lo, m, f = plaster(s, [176, 178, 178], .014, .0011, .05)
    # renovacija: spalvines juostos, tamsus rusteliai
    X = np.broadcast_to(s.X[None], s.sh); Y = np.broadcast_to(s.Y[:, None], s.sh)
    for b in (1, 3):
        q, mm, XX, YY = s.rect(b*BW+.0, (b+1)*BW, 0, 3.0, .2); s.c[q] = mix(s.c[q], lin([112, 118, 122])*(s.c[q]/lin([176, 178, 178])), mm)
    jx = np.abs((X+BW/2) % BW-BW/2); jy = np.minimum(np.abs(Y), np.abs(FH-Y)); e = np.minimum(jx, jy); g = 1-ss(.006, .010, e); s.c *= (1-.45*g)[..., None]; s.h -= .008*g
    A = [92, 96, 100]
    s.window(.55, .84, 2.1, 1.5, [(1, 0, 0), (.72, 1, 0), (1, 0, 0)], [214, 214, 214], K(s), depth=.19, sill=(A, .055), reveal=[196, 197, 197])
    s.window(BW+.85, .84, 1.5, 1.5, [(1.25, 0, 0), (.85, 1, 0)], [214, 214, 214], K(s), depth=.19, sill=(A, .055), reveal=[196, 197, 197])
    # balkonas: stiklo tvorele, durys
    x0 = 2*BW+.35; s.window(x0, .16, .85, 2.18, [(1, 1, 0)], [214, 214, 214], ['sheer'], depth=.19, reveal=[196, 197, 197]); s.window(x0+.92, .84, 1.55, 1.5, [(1, 0, 0), (1, 1, 0)], [214, 214, 214], ['sheer drape', 'sheer'], depth=.19, sill=(A, .05), reveal=[196, 197, 197])
    X0, X1 = 2*BW+.14, 3*BW-.14; s.box(X0, X1, 0, .16, lin([128, 130, 131]), .09, .85, .02, .1)
    q, mm, XX, YY = s.rect(X0+.03, X1-.03, .22, 1.10); gl = lin([116, 132, 138]); s.c[q] = mix(s.c[q], s.c[q]*.35+gl*.33, mm*.93); s.ro[q] = s.ro[q]*(1-mm)+.12*mm; s.h[q] = s.h[q]*(1-mm)+.07*mm; s.e[q] = mix(s.e[q], s.e[q]*.55, mm)
    for x in np.linspace(X0+.03, X1-.03, 5): s.box(x-.018, x+.018, .16, 1.13, lin([84, 88, 92]), .095, .35, .008)
    s.box(X0, X1, 1.10, 1.15, lin([84, 88, 92]), .11, .35, .01)
    s.window(3*BW+.55, .84, 2.1, 1.5, [(1, 1, 0), (1, 0, 0), (1, 0, 0)], [214, 214, 214], K(s), depth=.19, sill=(A, .055), reveal=[196, 197, 197])
    s.finish()

def facade_wood():
    s = Facade('facade_wood'); r = s.r; sh = s.sh; nb = 20; bh = FH/nb; X = np.broadcast_to(s.X[None], sh); Y = np.broadcast_to(s.Y[:, None], sh)
    row = np.floor(Y/bh).astype(int) % nb; v = (Y % bh)/bh
    # lentos skirtingo ilgio
    off = r.random(nb)*4*BW; nJ = 3; L = 4*BW/nJ; bi = np.floor(((X+off[row]) % (4*BW))/L).astype(int); u = ((X+off[row]) % (4*BW)) % L; ident = row*nJ+bi; a = r.standard_normal((nb*nJ, 4))
    # rievelis: isilgai istemptas triuksmas su iskraipymu
    from scipy.ndimage import map_coordinates
    g0 = noise(r, sh, 1.1, 60)+.7*noise(r, sh, 2.6, 130)+.5*noise(r, sh, .6, 25); yy, xx = np.mgrid[:sh[0], :sh[1]].astype(float)
    g = map_coordinates(g0, [yy+noise(r, sh, 9, 60)*4+a[ident, 0]*60, xx+a[ident, 1]*400], order=1, mode='grid-wrap')
    # sakos
    kn = np.zeros(sh); 
    for _ in range(46):
        cy = (r.integers(nb)+.3+.4*r.random())*bh; cx = r.random()*4*BW; d = np.hypot(((X-cx+2*BW) % (4*BW)-2*BW)/1.5, Y-cy); kn = np.maximum(kn, 1-ss(.006, .013, d))
    paint = lin([126, 98, 46]); paint = lin([124, 98, 58])                                 # tradicine ochra/ruda
    fresh = fbm(r, sh, 60, 5); lo = fbm(r, sh, 170, 5)
    wood = lin([122, 112, 98])*np.ones((*sh, 3))*(1+.16*g)[..., None]
    p = paint*np.ones((*sh, 3))*(1+.07*a[ident, 2]+.055*g+.06*lo)[..., None]
    peel = ss(.95, 1.25, fresh*.62+g*.42+.55*ss(.55, 1, 1-v)*.6+.25*a[ident, 3]); s.c = mix(p, wood, peel*.9)
    s.c *= (1-.45*kn)[..., None]
    gap = np.minimum(v, 1-v)*bh; j = 1-ss(.002, .005, gap); s.h = -.010*j+.010*(1-v)*.6+g*.00035+ss(.004, .012, gap)*.004-peel*.0005
    ej = np.minimum(u, L-u); je = 1-ss(.0015, .0035, ej); s.h -= je*.005; s.c *= (1-.8*j)[..., None]*(1-.65*je)[..., None]*(1-.22*np.exp(-(1-v)*bh/.018))[..., None]
    nail = 1-ss(.003, .0045, np.hypot(np.minimum(np.abs(ej-.035), 9), (np.abs(v-.5)-.22)*bh)); s.c = mix(s.c, lin([70, 46, 34]), nail*.8)
    s.ro[:] = .72+.2*peel; s.fl = .28*ss(.3, 2, fbm(r, sh, 80, 5))
    T = [200, 194, 180]
    for b, fc in enumerate((WHITE, WHITE, [214, 208, 194], WHITE)):
        w, y0, h = 1.05, .80, 1.45; X0 = b*BW+(BW-w)/2
        if b != 2:                                                               # langines
            sc = lin([52, 86, 66]) if b != 1 else lin([98, 62, 40]); sw = .48
            for sx in (X0-.13-sw, X0+w+.13):
                s.box(sx, sx+sw, y0-.02, y0+h+.02, sc, .035, .6, .01, .2)
                for a0, b0 in ((.05, .66), (.72, 1.40)):
                    q, mm, XX, YY = s.rect(sx+.07, sx+sw-.07, y0+a0, y0+b0); s.put(q, mm, sc*.88, .022, .62); s.box(sx+.11, sx+sw-.11, y0+a0+.04, y0+b0-.04, sc*1.04, .034, .6, .016, .25)
        s.window(X0, y0, w, h, [(1, 1, .3), (1, 1, .3)], fc, K(s, 2), depth=.08, fw=.055, trim=(.12, T, .035), reveal=T, sill=(T, .07))
        # raizyta virslangine lentele
        s.box(X0-.17, X0+w+.17, y0+h+.12, y0+h+.19, lin(T), .07, .7, .015, .2)
        q, mm, XX, YY = s.rect(X0-.10, X0+w+.10, y0+h+.17, y0+h+.40); t = np.clip((XX-X0-w/2)/(w/2+.10), -1, 1); top = .05+.17*(1-np.abs(t))**.8+.018*np.cos(t*18); in_ = ss(0, .004, top-(YY-(y0+h+.19))); s.put(q, mm*in_, lin(T), .05, .7)
        s.box(X0-.12, X0+w+.12, y0-.16, y0-.04, lin(T), .035, .7, .012, .2)
        s.drip(X0-.12, X0+w+.12, y0-.16, .5, .35)
    s.finish()

PAL = [(1.7, .5, .4), (1.5, 1.2, .5), (.6, .8, 1.3), (1, 1, 1), (1.1, 1.05, .9), (.7, 1.1, .6), (1.4, .9, .6), (1, 1, 1.05), (1.2, 1.1, .8)]
def facade_retail():
    s = Facade('facade_retail'); r = s.r; lo, m, f = plaster(s, [120, 122, 124], .02, .0005, .08); D = [44, 47, 50]
    X = np.broadcast_to(s.X[None], s.sh)
    # kompozito plokstes virsuje
    s.box(-.1, 4*BW+.1, 2.46, 3.1, lin([92, 97, 102]), .10, .38, .02)
    jx = np.abs((X+.8) % 1.6-.8); q = s.slc(0, 4*BW, 2.48, 3, 0); g = 1-ss(.004, .008, jx); s.c[q] *= (1-.6*g[q])[..., None]; s.h[q] -= .01*g[q]
    s.box(-.1, 4*BW+.1, 0, .22, lin([84, 82, 80]), .03, .7, .015); q = s.slc(0, 4*BW, 0, .22, 0); s.c[q] *= (1+.10*m[q]+.06*f[q])[..., None]
    def shop(q, X, Y, m, seed):
        """vitrinos vidus: lentynos su prekemis, sviestuvai"""
        rr = np.random.default_rng(seed); c = np.ones((*m.shape, 3))*lin([64, 62, 58]); e = np.full(m.shape, .42)
        c = mix(c, lin([96, 92, 84]), ss(2.0, 2.3, Y)); 
        for yb in (.42, .82, 1.22, 1.60):
            x = X.min(); sm = np.abs(Y-yb) < .014; c = np.where(sm[..., None], lin([150, 148, 142])*.6, c)
            while x < X.max():
                w = .05+.10*rr.random(); h = .14+.17*rr.random(); g_ = .05+.30*rr.random()**1.6; pc = g_*(1+(np.array(PAL[rr.integers(len(PAL))])-1)*.75)
                p = (X > x)&(X < x+w-.008)&(Y > yb+.014)&(Y < yb+.014+h); c = np.where(p[..., None], pc, c); e = np.where(p, .60, e); 
                lb = p&(np.abs(Y-yb-h*.55) < h*.16); c = np.where(lb[..., None], pc*.6+.12, c); x += w
        for xl in np.arange(X.min()+.3, X.max(), .8):
            l = ss(0, .02, .22-np.abs(X-xl))*ss(0, .01, .03-np.abs(Y-2.16)); c = mix(c, [.85, .85, .8], l); e = np.maximum(e, l)
        return c, e
    for b in range(4):
        x0, x1 = b*BW+.10, (b+1)*BW-.10; y0, y1 = (.24, 2.42)
        s.box(x0-.02, x1+.02, y0-.02, y1+.02, lin(D), .02, .4, .01)
        cols = [(x0+.05, x1-.05)] if b == 0 else [(x0+.05, (x0+x1)/2-.03), ((x0+x1)/2+.03, x1-.05)] if b in (1, 3) else [(x0+.05, x0+.98), (x0+1.04, x0+1.97), (x0+2.03, x1-.05)]
        for k, (a, c_) in enumerate(cols):
            ya, yb = y0+.05, y1-.05; dr = b == 2 and k < 2
            if dr: s.box(a, c_, .05, yb, lin([58, 61, 64]), .03, .35, .012); a += .08; c_ -= .08; ya = .20; yb -= .08
            q, mm, XX, YY = s.rect(a, c_, ya, yb); c, e = shop(q, XX, YY, mm, 100+b*7+k) if not (b == 3 and k == 1) else (np.ones((*mm.shape, 3))*lin([206, 206, 200])*.55*(1+.04*np.sin(XX*7+YY*2))[..., None], np.full(mm.shape, .8))
            cq = c.copy(); u = (XX-a)/(c_-a); v = (YY-ya)/(yb-ya); c = c*.34+lin([110, 126, 138])*.055*ss(.2, 1.3, v+.3*u)[..., None]; c = c*(1-.4*np.exp(-(yb-YY)/.08))[..., None]
            s.put(q, mm, c, -.03, .05, np.clip(e*(.35+1.9*cq), 0, 1)*np.array([1, .95, .86]))
            if dr:
                hx = c_-.02 if k == 0 else a-.045; s.box(hx, hx+.03, .95, 1.45, lin([190, 192, 194]), .09, .25, .01)
            elif b == 1:                                                            # lipdukas: spalvota juosta
                q, mm, XX, YY = s.rect(a, c_, 1.02, 1.20); s.put(q, mm*.95, lin([128, 40, 40]), -.029, .3)
                q, mm, XX, YY = s.rect(a, c_, .98, 1.0); s.put(q, mm*.95, lin([190, 188, 180]), -.029, .3)
    s.finish(ao=(14, 4))

def facade_industrial():
    s = Facade('facade_industrial'); r = s.r; sh = s.sh; X = np.broadcast_to(s.X[None], sh); Y = np.broadcast_to(s.Y[:, None], sh); per = .2
    t = (X % per)/per; prof = ss(.08, .22, t)*(1-ss(.58, .72, t)); s.h = prof*.035
    lo = fbm(r, sh, 170, 5); m = fbm(r, sh, 24, 5); st = noise(r, sh, 90, 4); col = lin([150, 160, 166]); sheet = np.floor(X/1.0667).astype(int) % 12; a = r.standard_normal(12)
    s.c = col*np.ones((*sh, 3))*(1+.03*lo+.018*m+.022*a[sheet]+.03*st)[..., None]; s.c *= (.86+.14*prof)[..., None]; s.ro[:] = .46+.05*lo*.5+.03*m
    ov = 1-ss(.002, .005, np.abs(Y-.012)); s.c *= (1-.55*ov)[..., None]; s.h += .004*ss(0, .01, Y-.012)
    # varztai
    for yb in (.10, 1.55):
        d = np.hypot((X % per)-per*.86, Y-yb); k = 1-ss(.007, .010, d); s.c = mix(s.c, lin([116, 120, 122]), k); s.h += k*.005
        rs = np.exp(-np.abs((X % per)-per*.86)/.006)*np.exp(-np.maximum(yb-Y, 0)/.12)*(Y < yb)*ss(.2, 1.5, noise(r, sh, 40)); s.c = mix(s.c, lin([124, 74, 40]), rs*.55)
    rust = ss(2.35, 3.0, fbm(r, sh, 44, 6, .62)+.9*ss(.5, 0, Y)); s.c = mix(s.c, lin([122, 72, 42])*(1+.2*m)[..., None], rust*.85); s.ro += rust*.4
    s.fl = .26*ss(.3, 2, st)*ss(3.0, 1.2, 3-Y)
    s.fl = np.maximum(.22*ss(.2, 1.8, st), .30*np.exp(-Y/.25)*ss(-1, 1, m))
    # juostinis langas (2 asys), vartai, tuscias
    G = [104, 110, 114]
    s.window(.2, 1.55, 2.8, 1.05, [(1, 0, 0), (1, 1, 0), (1, 0, 0), (1, 0, 0)], G, ['room', 'room', 'blind', 'room'], depth=.05, fw=.05, sill=(G, .055), trim=(.05, G, .042))
    s.window(BW+.2, 1.55, 2.8, 1.05, [(1, 0, 0), (1, 0, 0), (1, 1, 0), (1, 0, 0)], G, ['room', 'roller', 'room', 'room'], depth=.05, fw=.05, sill=(G, .055), trim=(.05, G, .042))
    x0, x1 = 2*BW+.25, 3*BW-.25; s.box(x0-.09, x1+.09, 0, 2.72, lin(G), .045, .5, .012); q, mm, XX, YY = s.rect(x0, x1, .02, 2.62); sl = (YY % .52)/.52; pr = ss(0, .02, sl)*(1-ss(.98, 1, sl)); s.put(q, mm, lin([88, 108, 124])*(.7+.3*pr)[..., None]*(1+.04*m[q])[..., None], .0+pr*.012, .5)
    for i in range(4): s.box(x0+.12+i*.63, x0+.12+i*.63+.50, 1.68, 1.97, lin([40, 42, 44]), .014, .4, .01); s.glass(x0+.14+i*.63, x0+.10+i*.63+.50, 1.70, 1.95, 'room', .006)
    s.box(3*BW+.95, 3*BW+2.25, 1.75, 2.45, lin(G), .045, .5, .012)                     # ventiliacijos grotos
    q, mm, XX, YY = s.rect(3*BW+1.01, 3*BW+2.19, 1.81, 2.39); lv = (YY % .058)/.058; s.put(q, mm, lin([92, 97, 100])*(.25+.75*lv)[..., None], .045-lv*.03, .5)
    s.finish(rl=1.3)

# ---------- stogai, 3 m
def roof_tile():
    r = rng('rooft'); N = 1024; sh = (N, N); px = 3/N; y, x = np.mgrid[:N, :N]*px; y = 3-y-px/2; nx, ny = 10, 10; w, l = 3/nx, 3/ny
    row = np.floor(y/l).astype(int) % ny; col = np.floor(x/w).astype(int) % nx; u = (x % w)/w; v = (y % l)/l; ident = row*nx+col; a = r.standard_normal((100, 4))
    prof = .5+.5*np.cos((u-.30)*2*np.pi); prof = prof**1.25; step = 1-v                    # kiekvienos cerpes apacia aukstesne
    m = fbm(r, sh, 16, 5); lo = fbm(r, sh, 110, 4); f = noise(r, sh, .8)
    h = prof*.034+step*.024+a[ident, 1]*.0015+m*.0005+f*.00025; e = 1-ss(0, .018, v*l); je = 1-ss(.0, .02, np.minimum(u, 1-u)); h -= je*.006
    c = mix(lin([122, 68, 54]), lin([102, 56, 46]), ss(-1, 1, a[ident, 0]))*(1+.05*m+.05*lo+.05*f)[..., None]*(1+.05*a[ident, 2])[..., None]
    c *= (.62+.38*ss(0, .9, prof+.12))[..., None]; c *= (1-.55*np.exp(-(1-v)*l/.016))[..., None]; c *= (1-.35*je)[..., None]
    moss = ss(.9, 2.4, fbm(r, sh, 14, 5, .7)+.9*(1-prof)*.8); c = mix(c, lin([96, 98, 64])*.75, moss*.45)
    save('roof_tile', flatten(c, 120, .5), normal(h, px, 1.0, 1.5), f=1, qc=90, qn=88)
def roof_metal():
    r = rng('roofm'); N = 1024; sh = (N, N); px = 3/N; y, x = np.mgrid[:N, :N]*px; d = np.abs((x+.25) % .5-.25); seam = 1-ss(.010, .016, d); pan = np.floor((x+.25)/.5).astype(int) % 6; a = r.standard_normal(6)
    st = noise(r, sh, 70, 2.5); m = fbm(r, sh, 26, 5); lo = fbm(r, sh, 140, 4); h = seam*.024+.0012*lo+.0004*m; cy = np.abs((y-.8+1.5) % 3-1.5); js = 1-ss(.003, .008, cy); h -= js*.004
    c = lin([116, 122, 124])*np.ones((*sh, 3))*(1+.05*lo+.03*m+.03*st+.03*a[pan])[..., None]; c *= (1-.40*np.exp(-np.maximum(d-.014, 0)/.012)*(1-seam))[..., None]*(1-.35*js)[..., None]
    rust = ss(4.0, 5.0, fbm(r, sh, 34, 6, .6)+.9*np.exp(-d/.03)); c = mix(c, lin([122, 78, 50])*(1+.2*m)[..., None], rust*.7); save('roof_metal', flatten(c, 110, .7), normal(h, px, .9, 1.4), qc=90, qn=88)
def roof_bitumen():
    r = rng('roofb'); N = 1024; sh = (N, N); px = 3/N; y, x = np.mgrid[:N, :N]*px; wob = noise(r, sh, 40)*.006+noise(r, sh, 9)*.002; d = (x+wob) % 1.0; f = noise(r, sh, .7); m = fbm(r, sh, 20, 5); lo = fbm(r, sh, 150, 5)
    lap = np.exp(-np.minimum(d, 1-d)/.006); h = f*.0007+m*.0007+lo*.002+.004*(1-ss(0, .05, d)); bleed = 1-ss(.012, .02, np.abs(((d+.5) % 1)-.5+noise(r, sh, 14)*.004))
    c = lin([88, 89, 90])*np.ones((*sh, 3))*(1+.10*f+.06*m+.09*lo)[..., None]; c = mix(c, lin([34, 34, 35]), bleed*.8); pud = ss(1.0, 1.8, lo); c = mix(c, lin([122, 118, 108])*.8, .35*np.exp(-((lo-1.2)/.25)**2)+.12*pud)
    for cx, cy, w, l in ((1.45, 1.1, .3, .22), (2.4, 2.35, .22, .3)):
        sd = np.maximum(np.abs((x-cx+1.5) % 3-1.5)-w, np.abs((y-cy+1.5) % 3-1.5)-l)+wob*.6; k = 1-ss(-.004, .004, sd); c = mix(c, lin([78, 78, 80])*(1+.10*f+.06*m)[..., None], k*.8); c *= (1-.35*np.exp(-(sd/.008)**2))[..., None]; h += k*.003
    save('roof_bitumen', flatten(c, 110, .6), normal(h, px, 1.0, 1.2), qc=78, qn=72)

ALL = [asphalt, sidewalk, grass, dirt, facade_panel, facade_brick_white, facade_brick_red, facade_plaster_yellow, facade_plaster_grey, facade_wood, facade_retail, facade_industrial, roof_tile, roof_metal, roof_bitumen]
if __name__ == '__main__':
    for f in ALL:
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]:
            import time; t = time.time(); f(); print(f.__name__, round(time.time()-t, 1), 's', sum(os.path.getsize(f'{OUT}/{q}') for q in os.listdir(OUT) if q.startswith(f.__name__+'_'))//1024, 'KB', flush=True)
