"""Kietas rekvizitas: sviesoforai, stulpai, stotele, suolas, siuksliadeze, gyvatvore, tvora, kugis."""
from proplib import *
from PIL import ImageDraw, ImageFont

def wood_tex():
    r = rng('pwood'); H, W = 256, 512; sh = (H, W); g = noise(r, sh, 1.0, 50)+.7*noise(r, sh, 2.4, 110)+.3*noise(r, sh, .7, 8); m = fbm(r, sh, 30, 5); return np.clip(lin([176, 158, 132])*np.ones((*sh, 3))*(1+.15*g+.08*m)[..., None], 0, 1), normal(g*.0004, 1/W, 1, 1)
def metal_n():
    r = rng('galv'); sh = (256, 256); d, i = worley(r, sh, 160); a = r.random((160, 3))[i[..., 0]]; f = noise(r, sh, 1); c = lin([158, 162, 164])*(.86+.2*a[..., :1]+.02*f[..., None]); return c
def lens_tex(base):
    """sviesoforo leciu rastas: LED taskai / fresnelio rautas"""
    N = 256; y, x = (np.mgrid[:N, :N]+.5)/N*2-1; r = np.hypot(x, y); gx = np.abs((x*13) % 1-.5); gy = np.abs((y*13+.5*np.floor(x*13)) % 1-.5); cell = 1-ss(.20, .5, np.hypot(gx, gy)); return np.clip(lin(base)*(.55+.55*cell)[..., None]*(1-.35*ss(.75, 1, r))[..., None], 0, 1), np.clip((.55+.45*cell)*(1-.25*r*r), 0, 1)
def man_tex(walk):
    """pesciuju sviesoforo zmogelis (balta kauke ant juodo)"""
    N = 512; im = Image.new('L', (N, N)); d = ImageDraw.Draw(im); P = lambda *a: [(x*N, y*N) for x, y in a]
    def ln(p, w): 
        for a, b in zip(p, p[1:]): d.line(P(a, b), fill=255, width=int(w*N))
        for a in p: d.ellipse([(a[0]-w/2)*N, (a[1]-w/2)*N, (a[0]+w/2)*N, (a[1]+w/2)*N], fill=255)
    if walk: d.ellipse(P((.45, .07), (.59, .21)), fill=255); ln([(.51, .29), (.50, .50)], .15); ln([(.51, .52), (.62, .68), (.70, .90)], .085); ln([(.49, .52), (.45, .70), (.30, .89)], .085); ln([(.54, .28), (.66, .42), (.75, .47)], .06); ln([(.47, .28), (.36, .40), (.33, .53)], .06)
    else: d.ellipse(P((.43, .07), (.57, .21)), fill=255); ln([(.46, .30), (.46, .52)], .10); ln([(.54, .30), (.54, .52)], .10); ln([(.46, .50), (.46, .91)], .085); ln([(.545, .50), (.545, .91)], .085); ln([(.41, .29), (.35, .42), (.36, .56)], .06); ln([(.59, .29), (.65, .42), (.64, .56)], .06)
    return np.asarray(im.resize((256, 256), Image.LANCZOS)).astype(float)/255

def add_hard(G):
    wc, wn = wood_tex(); tw, twn = G.tex(pil(wc), 78), G.tex(piln(wn), 70)
    G.mat('galv', rough=.42, metal=.75, map=G.tex(pil(metal_n()), 80)); G.mat('steel_dark', lin([52, 56, 60]), .42, .55); G.mat('black_plastic', lin([24, 25, 27]), .48); G.mat('visor', lin([20, 21, 22]), .55, double=True); G.mat('wood_paint', lin([176, 142, 96]), .62, map=tw, nmap=twn, nscale=.8); G.mat('wood_fence', lin([150, 112, 78]), .80, map=tw, nmap=twn, nscale=1.); G.mat('concrete', lin([146, 143, 136]), .92)
    Z = lambda a: Rx(-math.pi/2)                                                       # Y -> -Z
    front = Rx(-math.pi/2)
    def visor(g, x, y, z, rad, L):
        """skydelis: atviras is apacios, islenktas"""
        a = np.linspace(math.radians(-35), math.radians(215), 17); P, N, U = [], [], []
        for t in a:
            cut = ss(-.75, .35, math.sin(t)); l = L*(.35+.65*cut)
            for q, rr in ((0, rad), (1, rad*1.02)): P.append([x+rr*math.cos(t), y+rr*math.sin(t), z-q*l]); N.append([math.cos(t), math.sin(t), 0]); U.append([0, 0])
        I = []
        for i in range(16): q = 2*i; I += [[q, q+2, q+3], [q, q+3, q+1]]
        g.add(P, N, U, I)
    def lens(rad, x, y, z, dome=.022):
        """isgaubta lesio detale, uv 0..1"""
        g = Geo(); n = 24; P, N, U, I = [[x, y, z-dome]], [[0, 0, -1]], [[.5, .5]], []
        for k, q in enumerate((.5, .85, 1.0)):
            for j in range(n):
                t = 2*math.pi*j/n; c, s = math.cos(t), math.sin(t); P.append([x+rad*q*c, y+rad*q*s, z-dome*(1-q*q)]); N.append([c*q*.45, s*q*.45, -1]); U.append([.5-c*q*.49, .5+s*q*.49])
        for j in range(n):
            a, b = 1+j, 1+(j+1) % n; I.append([0, b, a])
            for k in range(2): o = 1+k*n; e = 1+(k+1)*n; I += [[o+j, o+(j+1) % n, e+(j+1) % n], [o+j, e+(j+1) % n, e+j]]
        g.add(P, N, U, I); return g
    def pole(g, h, r0, r1, base=True):
        g['galv'].lathe([(r0, 0), (r1, h), (r1*.6, h+.012), (0, h+.016)], 16, us=1, vs=2)
        if base:
            g['galv'].lathe([(r0*2.1, 0), (r0*2.1, .014), (r0*1.05, .016), (r0*1.04, .06)], 20)
            for i in range(4): a = math.pi/4+i*math.pi/2; g['galv'].lathe([(.013, .014), (.013, .036), (0, .038)], 6, o=(r0*1.7*math.cos(a), 0, r0*1.7*math.sin(a)))
    def head(g, y0, n, w, h, z, d, vis):
        """n sekciju galva, priekis -Z; grazina leciu centrus is virsaus"""
        c = []
        for i in range(n):
            y = y0+h*(n-1-i)+h/2; g['black_plastic'].box((0, y, z), (w, h-.006, d), .018); g['black_plastic'].box((0, y, z+d/2+.006), (w*.86, h*.86, .02), .008); ring = [(vis*1.16, 0), (vis*1.16, .016), (vis*1.0, .020), (vis*1.0, .004)]; g['black_plastic'].lathe(ring, 24, o=(0, y, z-d/2), R=front); visor(g['visor'], 0, y, z-d/2-.012, vis*1.06, .20 if vis > .08 else .15); c.append((0, y, z-d/2-.006))
        for y in (y0+.10*n*h, y0+.90*n*h): g['steel_dark'].box((0, y, z+d/2+.035), (.05, .035, .07), .004)
        return c
    # --- transporto sviesoforas
    g = {k: Geo() for k in ('galv', 'black_plastic', 'visor', 'steel_dark')}; pole(g, 3.2, .054, .051); c = head(g, 2.18, 3, .30, .315, -.165, .16, .10)
    for y in (2.27, 3.03): g['steel_dark'].lathe([(.058, y), (.058, y+.035)], 16)
    n = G.node('signal_pole', g)
    for nm, col, p in zip(('red', 'yellow', 'green'), ([150, 26, 22], [170, 120, 20], [22, 120, 78]), c): b, e = lens_tex(col); t = G.tex(pil(b), 85); G.mat(f'lamp_{nm}', rough=.22, map=t, emap=G.tex(pil(np.repeat(e[..., None], 3, -1)), 80), emis=(0, 0, 0)); G.node(f'signal_pole_{nm}', {f'lamp_{nm}': lens(.098, *p)}, n)
    # --- pesciuju
    g = {k: Geo() for k in ('galv', 'black_plastic', 'visor', 'steel_dark')}; pole(g, 2.75, .048, .046); c = head(g, 2.06, 2, .27, .285, -.15, .15, .10)
    for y in (2.12, 2.56): g['steel_dark'].lathe([(.052, y), (.052, y+.03)], 16)
    G.mat('ped_button', lin([232, 176, 16]), .45); b = Geo(); b.box((0, 1.05, -.075), (.10, .17, .055), .012); b.lathe([(.020, 0), (.020, .010), (.012, .014), (0, .015)], 14, o=(0, 1.02, -.102), R=front); g['ped_button'] = b; n = G.node('ped_signal', g)
    for nm, w, col, p in (('ped_red', 0, [200, 30, 26], c[0]), ('ped_green', 1, [30, 180, 110], c[1])):
        m = man_tex(w); base = lin([14, 14, 15])+m[..., None]*lin(col)*.55; G.mat(nm, rough=.25, map=G.tex(pil(np.clip(base, 0, 1)), 85), emap=G.tex(pil(np.repeat(m[..., None], 3, -1)), 85), emis=(0, 0, 0)); G.node(f'ped_signal_{nm[4:]}', {nm: lens(.098, *p, .006)}, n)
    # --- gatves zibintas 9 m, gembe 2 m i -Z
    g = {k: Geo() for k in ('galv', 'steel_dark', 'concrete')}; s = g['galv']; s.lathe([(.092, 0), (.090, 1.3), (.080, 1.34), (.044, 8.55)], 16, us=1, vs=1.4); s.lathe([(.17, .0), (.17, .018), (.10, .020)], 20); g['steel_dark'].box((0, .85, -.086), (.10, .36, .022), .006)
    t = np.linspace(0, 1, 9)[:, None]; arm = (1-t)**2*np.array([0, 8.5, 0])+2*t*(1-t)*np.array([0, 9.02, -.10])+t*t*np.array([0, 9.0, -1.45]); s.tube(arm, np.linspace(.040, .030, 9), 10, us=1, vs=1.4)
    k = g['steel_dark']; k.box((0, 8.995, -1.62), (.20, .075, .30), .022); k.box((0, 9.0, -1.92), (.30, .055, .56), .024); [k.box((0, 9.034, -1.70-.07*i), (.22, .022, .012), .004) for i in range(6)]
    n = G.node('street_lamp', g); L = Geo(); L.box((0, 8.968, -1.95), (.24, .012, .42), .004); G.mat('lamp_street', lin([236, 232, 214]), .3, emis=(0, 0, 0)); G.node('street_lamp_light', {'lamp_street': L}, n)
    # --- kelio zenklo stulpelis
    g = {k: Geo() for k in ('galv', 'steel_dark')}; g['galv'].lathe([(.030, 0), (.030, 2.6), (.026, 2.608), (0, 2.612)], 14, us=.5, vs=2); g['galv'].lathe([(.045, 0), (.045, .012), (.031, .03)], 14)
    for y in (1.98, 2.42): g['galv'].box((0, y, -.006), (.078, .032, .072), .006); g['galv'].box((0, y, -.040), (.20, .034, .008), .002)
    G.node('sign_post', g)
    # --- stotele 4.0 x 1.55 x 2.5, atvira i -Z
    g = {k: Geo() for k in ('steel_dark', 'wood_paint', 'galv', 'concrete')}; k = g['steel_dark']; Wd = 4.0; zb, zf = .70, -.72
    for x in (-1.95, -.65, .65, 1.95): k.box((x, 1.27, zb), (.07, 2.54, .07), .006); g['galv'].box((x, .008, zb), (.16, .016, .16), .003)
    for x in (-1.95, 1.95): k.box((x, 1.28, zf+.35), (.07, 2.56, .07), .006); k.box((x, 2.40, (zb+zf)/2+.17), (.06, .08, 1.10), .006); k.box((x, .28, (zb+zf+.35)/2), (.045, .045, 1.02), .005)
    for y in (.28, 2.14): k.box((0, y, zb), (3.9, .045, .045), .005)
    # islenktas stogas
    n = 9; zz = np.linspace(zb+.14, zf-.14, n); yy = 2.52+.14*np.cos((zz-.05)/.95*1.15)-.05
    for a, b, th in ((-2.12, 2.12, .05),):
        P, N, U, I = [], [], [], []
        for i in range(n):
            d = np.array([0, np.gradient(yy)[i], np.gradient(zz)[i]]); nn = nrm(np.cross([1, 0, 0], d)); nn = nn if nn[1] > 0 else -nn
            for sg in (1, -1): [(P.append([x, yy[i]+(th/2)*sg, zz[i]]), N.append(nn*sg), U.append([0, 0])) for x in (a, b)]
        for i in range(n-1): q = 4*i; I += [[q, q+1, q+5], [q, q+5, q+4], [q+2, q+7, q+3], [q+2, q+6, q+7]]
        k.add(P, N, U, I)
        for i, z in ((0, zz[0]), (n-1, zz[-1])): k.box((0, yy[i], z), (b-a, .085, .05), .012)
        for x in (a, b):
            for i in range(n-1): c0 = np.array([x, (yy[i]+yy[i+1])/2, (zz[i]+zz[i+1])/2]); dz, dy = zz[i+1]-zz[i], yy[i+1]-yy[i]; k.box(c0, (.05, .085, math.hypot(dz, dy)+.012), .010, R=Rx(math.atan2(-dy, dz)))
    for i in range(5): g['wood_paint'].box((-.62, .47, .30+.082*i), (2.3, .032, .068), .008, uv=.9)
    for i in range(3): g['wood_paint'].box((-.62, .66+.10*i, .655), (2.3, .075, .028), .008, uv=.9)
    for x in (-1.6, .36): k.box((x, .23, .46), (.05, .44, .36), .006)
    # tvarkarastis
    im = Image.new('RGB', (384, 512), (240, 240, 236)); d = ImageDraw.Draw(im); F = lambda s_: ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf', s_); d.rectangle([0, 0, 384, 74], fill=(0, 82, 160)); d.text((22, 18), 'Vilijampolė', font=F(36), fill=(255, 255, 255)); rr = np.random.default_rng(3); d.text((22, 86), 'Tvarkaraštis', font=F(22), fill=(40, 40, 44))
    for i in range(17):
        d.text((22, 122+i*22), f'{5+i:02d}', font=F(15), fill=(0, 82, 160)); mins = sorted(rr.choice(60, int(rr.integers(4, 9)), replace=False)); d.text((60, 122+i*22), '   '.join(f'{m:02d}' for m in mins), font=F(14), fill=(50, 50, 54)); d.line([(18, 141+i*22), (366, 141+i*22)], fill=(205, 208, 210))
    G.mat('timetable', rough=.3, map=G.tex(im, 85)); tt = Geo(); tt.quad([(1.62, 1.02, .640), (1.02, 1.02, .640), (1.02, 1.82, .640), (1.62, 1.82, .640)], n=(0, 0, -1)); g['timetable'] = tt; k.box((1.32, 1.42, .662), (.68, .88, .036), .008)
    sn = G.node('bus_shelter', g); G.mat('glass_shelter', lin([176, 198, 200]), .06, 0., alpha=.24); gl = Geo()
    for x in (-1.30, 0, 1.30): gl.box((x, 1.21, zb), (1.20, 1.78, .010), .002)
    for x in (-1.95, 1.95): gl.box((x, 1.24, (zb+zf+.35)/2), (.010, 1.86, .98), .002)
    # matines juostos (matomumui)
    G.node('bus_shelter_glass', {'glass_shelter': gl}, sn); G.mat('glass_dots', lin([232, 236, 236]), .7); ds = Geo()
    for x in np.linspace(-1.84, 1.84, 26): ds.quad([(x+.022, 1.50, zb-.008), (x-.022, 1.50, zb-.008), (x-.022, 1.545, zb-.008), (x+.022, 1.545, zb-.008)], n=(0, 0, -1)); ds.quad([(x-.022, 1.50, zb+.008), (x+.022, 1.50, zb+.008), (x+.022, 1.545, zb+.008), (x-.022, 1.545, zb+.008)], n=(0, 0, 1))
    G.node('bus_shelter_dots', {'glass_dots': ds}, sn)
    # --- suolas 1.8 m, sedima veidu i -Z
    g = {k: Geo() for k in ('wood_paint', 'steel_dark')}
    for i in range(5): g['wood_paint'].box((0, .45-.004*abs(i-2), -.20+.09*i), (1.8, .038, .076), .010, uv=.9)
    for i in range(3): g['wood_paint'].box((0, .56+.105*i, .235+.028*i), (1.8, .086, .032), .010, R=Rx(.26), uv=.9)
    for x in (-.68, .68):
        k = g['steel_dark']; k.box((x, .415, 0), (.05, .035, .48), .008); k.tube([(x, .0, -.24), (x, .20, -.20), (x, .40, -.19)], .022, 8); k.tube([(x, 0, .27), (x, .22, .20), (x, .42, .20), (x, .62, .265), (x, .82, .325)], .022, 8); k.box((x, .008, -.24), (.09, .016, .09), .003); k.box((x, .008, .27), (.09, .016, .09), .003); k.tube([(x, .42, -.20), (x, .60, -.21), (x, .645, -.12), (x, .64, .26)], .016, 8)
    G.node('bench', g)
    # --- siuksliadeze
    g = {k: Geo() for k in ('steel_dark', 'wood_paint', 'black_plastic')}
    for i in range(18): a = 2*math.pi*i/18; g['wood_paint'].box((.205*math.cos(a), .44, -.205*math.sin(a)), (.022, .68, .060), .006, R=Ry(a), uv=.9)
    g['steel_dark'].lathe([(.0, .02), (.19, .02), (.19, .06), (.22, .07), (.22, .10), (.19, .11)], 24); g['steel_dark'].lathe([(.222, .76), (.226, .80), (.226, .83), (.180, .845), (.150, .835), (.150, .70)], 24); g['black_plastic'].lathe([(.150, .70), (0, .70)], 20); g['steel_dark'].lathe([(.07, 0), (.07, .02)], 12)
    k = g['steel_dark']; [k.tube([(sx*.215, .80, 0), (sx*.20, 1.02, 0), (sx*.15, 1.06, 0)], .009, 6) for sx in (-1, 1)]; k.lathe([(.235, 1.05), (.235, 1.062), (.15, 1.095), (0, 1.11)], 24); k.lathe([(0, 1.049), (.235, 1.05)], 24); G.node('bin', g)
    # --- tvora: 2.5 m sekcija palei X, metaliniai stulpai, mediniai statiniai
    g = {k: Geo() for k in ('wood_fence', 'steel_dark')}; r = np.random.default_rng(8); g['steel_dark'].box((-1.25+.03, .80, .02), (.06, 1.6, .06), .006)
    for y in (.38, 1.18): g['wood_fence'].box((.03, y, .03), (2.44, .075, .035), .006, uv=.8)
    for i in range(20):
        x = -1.25+.0625+.125*i+(.03 if i == 0 else 0); h = 1.42+r.normal()*.006; w = .088; o = len(g['wood_fence'].P); q = Geo(); P = []; t = .010; z0 = -.012; pts = [(-w/2, .06), (w/2, .06), (w/2, h-.05), (0, h), (-w/2, h-.05)]; tone = np.clip(.82+.16*r.random(), 0, 1)
        off = r.random()*3
        for sg in (-1, 1): V = [(x+px, py, z0+sg*t) for px, py in pts]; q.add(V, [(0, 0, sg)]*5, [((py)*.8+off, px*1.6+off) for px, py in pts], [[0, 1, 2], [0, 2, 3], [0, 3, 4]] if sg > 0 else [[0, 2, 1], [0, 3, 2], [0, 4, 3]], [tone]*3)
        for a in range(5):
            b = (a+1) % 5; pa, pb = pts[a], pts[b]; nx = nrm(np.array([pb[1]-pa[1], pa[0]-pb[0], 0])); q.add([(x+pa[0], pa[1], z0+t), (x+pa[0], pa[1], z0-t), (x+pb[0], pb[1], z0-t), (x+pb[0], pb[1], z0+t)], [nx]*4, [(pa[1], 0), (pa[1], .03), (pb[1], .03), (pb[1], 0)], [[0, 1, 2], [0, 2, 3]], [tone*.9]*3)
        g['wood_fence'].merge(q)
    G.node('fence', g)
    # --- kugis .75 m
    G.mat('cone_orange', lin([232, 78, 22]), .55); G.mat('cone_white', lin([232, 232, 228]), .35); g = {k: Geo() for k in ('cone_orange', 'cone_white', 'black_plastic')}; g['black_plastic'].box((0, .018, 0), (.42, .036, .42), .010); rr_ = lambda y: .150-(y-.036)*(.150-.030)/(.75-.036)
    o = g['cone_orange']; o.lathe([(.175, .036), (.165, .052), (rr_(.06), .06)], 28)
    for a, b, m in ((.06, .22, 'cone_orange'), (.22, .37, 'cone_white'), (.37, .47, 'cone_orange'), (.47, .59, 'cone_white'), (.59, .735, 'cone_orange')): g[m].lathe([(rr_(a)+(.002 if 'white' in m else 0), a), (rr_(b)+(.002 if 'white' in m else 0), b)], 28)
    o.lathe([(rr_(.735), .735), (.026, .75), (.018, .75), (.016, .70)], 28); G.node('cone', g)
    # --- gyvatvore: 2 m sekcija palei X, .7 storio, 1.2 aukscio
    c, a, nn = sprig('birch', 1024, 77); g_ = c.mean(-1, keepdims=True); c = np.clip((g_+(c-g_)*.85)*[.72, .86, .80], 0, 1); G.mat('leaf_hedge', rough=1., map=G.tex(pil(c, a, (512, 512)), 80), nmap=G.tex(piln(nn, (256, 256)), 72), nscale=.5, cutoff=.42); G.mat('hedge_core', lin([26, 34, 18]), 1.); r = np.random.default_rng(12); g = {k: Geo() for k in ('leaf_hedge', 'hedge_core')}; g['hedge_core'].box((0, .56, 0), (1.90, .96, .44), .08)
    from build_props import card
    for _ in range(620):
        f = r.random(); x = -1+2*r.random(); 
        if f < .38: p = np.array([x, .08+1.05*r.random(), -.30-.07*r.random()]); n = np.array([0, .25, -1.])
        elif f < .76: p = np.array([x, .08+1.05*r.random(), .30+.07*r.random()]); n = np.array([0, .25, 1.])
        else: p = np.array([x, 1.08+.10*r.random(), -.30+.6*r.random()]); n = np.array([0, 1., 0])
        fc = nrm(n+r.normal(size=3)*.38); t = r.normal(size=3)+[0, .7, 0]; t -= n*(t@n); up = nrm(t+n*.25); sz = .30+.12*r.random(); col = (.55+.45*ss(.0, 1.0, p[1]))*(.85+.2*r.random()); card(g['leaf_hedge'], p-up*sz*.5, up, fc, sz, sz, lambda P, m, n=n: nrm(n+m*.35+np.stack([0*P[:, 0], (P[:, 1]-.6)*.7, P[:, 2]*1.2], -1)), np.clip([col]*3, 0, 1), r)
    G.node('hedge', g)
