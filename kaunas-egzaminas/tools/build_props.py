"""Rekvizitas -> game/assets/props.glb. Paleidimas (bpy venv): python build_props.py [--quick]
Asys glTF: Y aukstyn, priekis -Z, pradzia ant zemes pagrindo centre. Vardai - docs/ZEMELAPIS.md"""
import os, sys, math, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proplib import *
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '../game/assets/props.glb'); TMP = os.environ.get('PROPS_TMP', tempfile.gettempdir())

# ================= medziai
def bez(a, b, c, n): t = np.linspace(0, 1, n)[:, None]; return (1-t)**2*a+2*t*(1-t)*b+t*t*c
def card(g, p, up, nrmv, w, h, cn, col, r, uvx=(0, 1), both=False):
    """lapu korta: kotas p, auga kryptimi up, pavirsius ziuri i nrmv; cn(P) -> apvalintos normales"""
    up = nrm(up); n = nrm(nrmv-up*(nrmv@up)); x = np.cross(up, n); q = np.array([p-x*w/2, p+x*w/2, p+x*w/2+up*h, p-x*w/2+up*h]); u0, u1 = uvx
    if r.random() < .5: u0, u1 = u1, u0
    # medziaga vienpuse: priekis ziuri is lajos i isore, todel normales niekada neapverciamos; daliai kortu pridedama ir nugarele
    I = [[0, 1, 2], [0, 2, 3]]; g.add(q, cn(q, n), [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], I+[[0, 2, 1], [0, 3, 2]] if both else I, col)

def broadleaf(kind, seed):
    r = np.random.default_rng(seed); wood, leaf = Geo(), Geo()
    pr = dict(linden=dict(H=12.2, base=2.5, rad=3.7, tr=.23, nb=20, ncl=84, cards=924, cw=1.22, top=.62), maple=dict(H=11.0, base=2.3, rad=4.3, tr=.22, nb=18, ncl=74, cards=962, cw=1.32, top=.50), birch=dict(H=13.6, base=2.9, rad=2.55, tr=.155, nb=22, ncl=92, cards=920, cw=1.10, top=.42))[kind]
    H, B, RR = pr['H'], pr['base'], pr['rad']; ph = r.random(8)*7
    env = lambda t: RR*np.clip(t/pr['top'], 0, 1)**.55*np.clip((1-t)/(1-pr['top']), 0, 1)**(.62 if kind != 'birch' else .80)
    def envR(y, a): t = np.clip((y-B)/(H-B), 0, 1); return env(t)*(1+.13*np.sin(2*a+ph[0]+3*t)+.10*np.sin(3*a+ph[1]-5*t)+.08*np.sin(9*t+ph[2]))+.05
    # kamienas
    n = 13; y = np.array([0, .12, .35, .9, 1.8, 2.8, 4, 5.3, 6.6, 7.9, 9.1, 10.2, 11.2])*(H*.93/11.2); wob = lambda y: np.array([.10*np.sin(y*.55+ph[3])+.05*np.sin(y*1.3+ph[4]), 0, .10*np.sin(y*.5+ph[5])+.05*np.sin(y*1.4+ph[6])])*min(1, y/2.5)*(1.2 if kind == 'birch' else 1.5)
    tp = np.array([wob(v)+[0, v, 0] for v in y]); tr = pr['tr']*(1-.93*(y/y[-1])**.9)+pr['tr']*.55*np.exp(-y/.16); wood.tube(tp, tr, 9, cap=False, us=1, vs=.5); trunk = lambda v: np.array([np.interp(v, y, tp[:, i]) for i in range(3)]); trr = lambda v: np.interp(v, y, tr)
    # puoksciu centrai: vienodai pasiskirste lajos apvalkale + dalis viduje
    cand = []; 
    while len(cand) < 5000:
        t = r.random(); a = r.random()*2*np.pi; yy = B+t*(H-B); q = envR(yy, a)*np.sqrt(r.random())*.86
        if yy < B+1.3 and q < 1.1: continue
        cand.append([q*np.cos(a), yy, q*np.sin(a)])
    cand = np.array(cand); w = np.array([np.hypot(c[0], c[2])/envR(c[1], np.arctan2(c[2], c[0])) for c in cand]); cl = [cand[0]]; dmin = np.full(len(cand), 1e9)
    for _ in range(pr['ncl']-1): dmin = np.minimum(dmin, np.linalg.norm(cand-cl[-1], axis=1)); cl.append(cand[np.argmax(dmin*(.55+.6*w))])
    cl = np.array(cl); crad = (1.05 if kind != 'birch' else .80)*(.72+.62*r.random(len(cl)))
    # pagrindines sakos
    mains = []; gold = 2.39996
    for i in range(pr['nb']):
        t = (i+.4)/pr['nb']; h0 = B*(.90 if kind != 'birch' else 1.12)+(H*.86-B)*t**1.05; a = i*gold+r.normal()*.25; up = (.75 if kind == 'linden' else .62 if kind == 'maple' else 1.25); R_ = envR(min(H*.97, h0+RR*.35*up*(1-t*.6)), a)*.84; p0 = trunk(h0); d = np.array([np.cos(a), 0, np.sin(a)]); rise = R_*up*(.55+.5*t); p2 = p0*[1, 0, 1]*.4+d*R_+[0, h0+rise, 0]; p2[1] = min(p2[1], H*.95); p1 = p0+d*R_*.42+[0, rise*(.62 if kind != 'birch' else .80), 0]
        if kind == 'birch': p2[1] -= R_*.35
        pts = bez(p0, p1, p2, 5); pts[1:-1] += r.normal(size=(3, 3))*.05*R_*.5; rb = trr(h0)*(.52 if kind != 'birch' else .38); rad = np.linspace(rb, .012, 5); wood.tube(pts[::1], rad, 5, cap=False, us=1, vs=.7); mains.append((pts, rad))
    allp = np.concatenate([m[0][1:] for m in mains]+[tp[8:]]); allr = np.concatenate([m[1][1:] for m in mains]+[tr[8:]])
    for c in cl:
        k = np.linalg.norm(allp-c, axis=1)+.8*np.maximum(0, allp[:, 1]-c[1]); j = int(np.argmin(k)); p = allp[j]; m = (p+c)/2+[0, .12*np.linalg.norm(c-p), 0]+r.normal(size=3)*.06; wood.tube(bez(p, m, c, 3), np.linspace(min(allr[j]*.75, .04), .007, 3), 3, cap=False, us=.5, vs=.7)
    # lapai
    cc = np.array([0, B+(H-B)*.42, 0]); per = pr['cards']//len(cl); hue = r.normal(size=(len(cl), 2))
    for i, c in enumerate(cl):
        for k in range(per):
            v = nrm(r.normal(size=3)); v[1] = v[1]*.8+.10; q = crad[i]*(.25+.62*r.random()**.6); p = c+v*q*[1, .80 if kind != 'birch' else 1.15, 1]
            out = nrm((p-cc)*[1/RR, 1/(H-B)*1.7, 1/RR]); cd = nrm(p-c)
            if kind == 'birch': tv = r.normal(size=3); tv -= out*(tv@out); up = nrm(nrm(tv)*.45+out*.12+[0, -1.0, 0]); sz = pr['cw']*(.75+.5*r.random()); wdt = sz*.80
            else: tv = r.normal(size=3); tv -= out*(tv@out); up = nrm(nrm(tv)*.95+out*.22+[0, -.12, 0]); sz = pr['cw']*(.75+.45*r.random()); wdt = sz
            face = nrm(out*.35+cd*.25+[0, .15, 0]+r.normal(size=3)*.62); pb = p-up*sz*.45
            tip = pb+up*sz*.5; a = np.arctan2(tip[2], tip[0]); dep = np.clip(np.hypot(tip[0], tip[2])/envR(tip[1], a), 0, 1.15); hgt = np.clip((tip[1]-B)/(H-B), 0, 1); dep = max(dep, ss(.72, .98, hgt)); ao = (.50+.50*ss(.15, 1.0, dep))*(.78+.22*ss(0, .55, hgt))*(.80+.20*np.clip(cd[1]*.5+.5+.2, 0, 1)); col = ao*(1+.05*r.normal())*np.array([1+.045*hue[i, 0], 1+.02*hue[i, 1], 1-.05*hue[i, 0]]); col = np.clip(col, 0, 1)
            def cn(P, n, c=c, out=out): return nrm(nrm(P-c)*.55+nrm((P-cc)*[1/RR, 1.5/(H-B), 1/RR])*.9+n*(.22 if n@out > 0 else -.22)+[0, .42, 0])
            card(leaf, pb, up, face, wdt, sz, cn, col, r, both=True)
    return wood, leaf, H

def spruce(seed):
    r = np.random.default_rng(seed); wood, leaf = Geo(), Geo(); H = 14.0; y = np.array([0, .15, .5, 1.5, 3, 5, 7, 9, 11, 12.6, 13.6]); tp = np.stack([.04*np.sin(y*.5), y, .04*np.cos(y*.6)], -1); tr = .20*(1-.95*y/13.6)+.09*np.exp(-y/.18); wood.tube(tp, tr, 9, cap=False, us=1, vs=.5)
    ys = [.75]; 
    while ys[-1] < 13.2: ys.append(ys[-1]+.52*(1-.48*ys[-1]/H))
    for k, h in enumerate(ys):
        t = (h-.75)/(H-.75); L = 3.05*(1-t)**.86*(.80 if k == 0 else 1)+.16; nb = 7 if t < .5 else 6 if t < .75 else 5; a0 = r.random()*7
        for i in range(nb):
            a = a0+i*2*np.pi/nb+r.normal()*.13; l = L*(.80+.32*r.random()); d = np.array([np.cos(a), 0, np.sin(a)]); s_ = np.array([-np.sin(a), 0, np.cos(a)]); droop = .34*(1-t)-.55*t**2+r.normal()*.05; n = 3; pts = []
            for j in range(n):
                q = j/(n-1); pts.append(np.array([0, h, 0])+d*l*(q*.97+.03)+[0, -l*(droop*np.sin(q*np.pi*.62)-.16*q**3), 0])
            pts = np.array(pts); w = np.full(n, .86*l*.62+.10); sag = .34; shade = (.42+.58*np.array([.05, .68, 1.]))*(.80+.20*t)*(1+.06*r.normal())
            # stogelis: dvi pusese nuo asies + kabanti eile
            for sd in (-1, 1):
                P, N, U, C, I = [], [], [], [], []
                for j in range(n):
                    e = pts[j]+s_*sd*w[j]/2*math.cos(sag)-[0, w[j]/2*math.sin(sag), 0]; P += [pts[j], e]; nn_ = nrm(d*.55+[0, .85, 0]); N += [nn_, nrm(nn_+s_*sd*.45)]; U += [(.5, j/(n-1)), (.5+sd*.5, j/(n-1))]; C += [[shade[j]]*3, [shade[j]*.96]*3]
                for j in range(n-1): q = 2*j; I += [[q, q+1, q+3], [q, q+3, q+2]] if sd > 0 else [[q, q+3, q+1], [q, q+2, q+3]]
                P = np.array(P); 
                if np.cross(P[I[0][1]]-P[I[0][0]], P[I[0][2]]-P[I[0][0]])[1] < 0: I = [x[::-1] for x in I]
                leaf.add(P, N, U, I+[x[::-1] for x in I], np.array(C)*(1 if h < 2 else .9))
            if l > .45:                                                     # svyrancios sakutes po saka
                P, N, U, C, I = [], [], [], [], []
                for j in range(0, n): dr = .40*l+.12; P += [pts[j], pts[j]+[0, -dr, 0]+s_*r.normal()*.08]; N += [nrm(d+[0, .4, 0])]*2; U += [(.5, j/(n-1)), (.93, j/(n-1))]; C += [[shade[j]*.80]*3, [shade[j]*.62]*3]
                for j in range(n-1): q = 2*j; I += [[q, q+1, q+3], [q, q+3, q+2]]
                leaf.add(P, N, U, I+[x[::-1] for x in I], C)
    for a in (0, np.pi/3, 2*np.pi/3):                                          # virsune
        for f in (0, np.pi): card(leaf, np.array([0, 12.75, 0]), np.array([0, 1., 0]), np.array([np.cos(a+f), 0, np.sin(a+f)]), .75, 1.35, lambda P, n: np.tile(nrm(n+[0, .6, 0]), (4, 1)), [1, 1, 1], r)
    return wood, leaf, H

TREES = dict(tree_linden=('linden', 11), tree_birch=('birch', 22), tree_maple=('maple', 33), tree_spruce=('spruce', 44))
def add_trees(G, only=None):
    info = {}; q = '--quick' in sys.argv
    for name, (k, seed) in TREES.items():
        if only and name not in only: continue
        c, a, n = (spruce_bough(1024) if k == 'spruce' else sprig(k, 1024, seed)); sz = (512, 512) if q else (1024, 1024)
        G.mat(f'leaf_{k}', rough=1.0, map=G.tex(pil(c, a, sz), 82), nmap=G.tex(piln(n, (768, 768)), 78), nscale=.6, cutoff=.45 if k == 'spruce' else .42)
        bc, bn = bark(k); bc = bc*dict(birch=.85, spruce=.30).get(k, .55); G.mat(f'bark_{k}', rough=.92, map=G.tex(pil(bc), 78), nmap=G.tex(piln(bn, (512, 1024)), 74))
        w, l, H = spruce(seed) if k == 'spruce' else broadleaf(k, seed); G.node(name, {f'bark_{k}': w, f'leaf_{k}': l}); P = l.get()[0]; info[name] = (H, max(np.hypot(P[:, 0], P[:, 2]).max(), 1), P[:, 1].max()); print(name, 'tris', w.tris, '+', l.tris, 'R', round(info[name][1], 2), 'H', round(info[name][2], 2), flush=True)
    return info

def add_lods(G, info, imgs):
    """3 kryzminos plokstumos, abi puses atskirai (12 trikampiu); imgs - tikro medzio nuotraukos"""
    for name, (H, R, top) in info.items():
        at = Image.new('RGBA', (1536, 512)); [at.paste(im, (512*i, 0)) for i, im in enumerate(imgs[name])]; k = name[5:]; a = np.asarray(at).astype(float)/255; a = a.copy(); a[:4] = 0; a[:, [j for i in range(3) for j in (*range(512*i, 512*i+4), *range(512*i+508, 512*i+512))]] = 0; c, al, _ = finish_leaf(lin(a[..., :3]*255), a[..., 3], np.zeros((*a.shape[:2], 3)))
        G.mat(f'lod_{k}', rough=.95, map=G.tex(pil(c, al), 80), cutoff=.45); g = Geo(); S = max(2*R, top)*1.02
        for i in range(3):
            th = i*np.pi/3; x = np.array([np.cos(th), 0, -np.sin(th)]); nn_ = np.array([np.sin(th), 0, np.cos(th)]); u0, u1 = i/3+.002, (i+1)/3-.002
            for sg in (1, -1):
                q = np.array([-x*S/2, x*S/2, x*S/2+[0, S, 0], -x*S/2+[0, S, 0]]); N = np.array([nrm(np.array([0, .75, 0])+nrm([v[0], 0, v[2]])*.62+nn_*sg*.10) for v in q]); uv = [(u0, 0), (u1, 0), (u1, .997), (u0, .997)]; g.add(q, N, uv, [[0, 1, 2], [0, 2, 3]] if sg > 0 else [[0, 2, 1], [0, 3, 2]])
        G.node(name+'_lod', {f'lod_{k}': g})

# ================= Blender atvaizdavimas
def bl_reset(path, w=512, h=512, spp=24, world=(1, 1, 1), hdri=None):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = spp; s.cycles.use_denoising = False; s.render.threads_mode = 'FIXED'; s.render.threads = 2; s.render.resolution_x, s.render.resolution_y = w, h; s.render.film_transparent = True; s.view_settings.view_transform = 'Standard'; s.cycles.max_bounces = 4; s.cycles.transparent_max_bounces = 32
    wd = bpy.data.worlds.new('w'); s.world = wd; wd.use_nodes = True; bg = next(n for n in wd.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (*world, 1)
    if hdri: e = wd.node_tree.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(hdri); wd.node_tree.links.new(e.outputs[0], bg.inputs[0])
    return bpy, s
def impostors(path, info):
    bpy, s = bl_reset(path, 512, 512, 40); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(cam); s.camera = cam; cam.data.type = 'ORTHO'; from mathutils import Matrix; res = {}
    s.world.node_tree.nodes[0].inputs; bg = next(n for n in s.world.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[1].default_value = 0
    for m in bpy.data.materials:
        # grynas albedas x virsuniu spalva (AO) kaip emisija: apsviecia jau pats zaidimas, kaip ir tikra medi
        nt = m.node_tree; bs = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not bs or not bs.inputs['Base Color'].links: continue
        src = next(n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.colorspace_settings.name == 'sRGB').outputs[0]; mx = nt.nodes.new('ShaderNodeVectorMath'); mx.operation = 'MULTIPLY'; ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Color'; nt.links.new(src, mx.inputs[0]); nt.links.new(ca.outputs[0], mx.inputs[1]); [nt.links.remove(l) for l in list(bs.inputs['Base Color'].links)]; bs.inputs['Base Color'].default_value = (0, 0, 0, 1); bs.inputs['Specular IOR Level'].default_value = 0; nt.links.new(mx.outputs[0], bs.inputs['Emission Color']); bs.inputs['Emission Strength'].default_value = 1
    for name, (H, R, top) in info.items():
        S = max(2*R, top)*1.02; cam.data.ortho_scale = S; res[name] = []
        for o in s.objects: o.hide_render = o.type == 'MESH' and o.name != name
        for i in range(3):
            th = i*np.pi/3; n = np.array([np.sin(th), 0, np.cos(th)]); x = np.array([np.cos(th), 0, -np.sin(th)]); b = lambda v: (v[0], -v[2], v[1]); p = b(n*40+np.array([0, S/2, 0])); X, Y, Z = b(x), (0, 0, 1), b(n); cam.matrix_world = Matrix(((X[0], Y[0], Z[0], p[0]), (X[1], Y[1], Z[1], p[1]), (X[2], Y[2], Z[2], p[2]), (0, 0, 0, 1))); f = f'{TMP}/imp.png'; s.render.filepath = f; bpy.ops.render.render(write_still=True); res[name].append(Image.open(f).convert('RGBA').copy())
    return res

from props_hard import add_hard
from props_people import add_people
if __name__ == '__main__':
    G = Glb(); part = [a for a in sys.argv[1:] if not a.startswith('-')]; out = os.environ.get('PROPS_OUT', OUT)
    if not part or 'trees' in part:
        t = Glb(); info = add_trees(t); f = f'{TMP}/trees_tmp.glb'; t.write(f); imgs = impostors(f, info); add_trees(G); add_lods(G, info, imgs)
    if not part or 'hard' in part: add_hard(G)
    if not part or 'people' in part: add_people(G)
    G.write(out); print('props.glb', os.path.getsize(out)//1024, 'KB')
