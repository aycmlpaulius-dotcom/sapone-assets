"""Audi RS6 Avant 2020 (ChoochooLi Models, CC BY-NC-SA 4.0) -> game/assets/car_rs6.glb
Paleidimas: python convert_rs6.py [saltinis.glb] [isvestis.glb]      (bpy 5.x, max 2 gijos)

Visa geometrija issitraukiama i numpy trikampiu masyvus jau zaidimo rėme
(Blender: X desine, Y pirmyn, Z aukstyn -> glTF: X desine, Y aukstyn, -Z pirmyn),
suklasifikuojama pagal medziaga ir sukraunama atgal i kelis mazgus.
"""
import bpy, sys, os, re, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else '/home/user/arggusx/threejs/public/models/audi/audi.glb'
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', 'game', 'assets', 'car_rs6.glb')
EYE = (-0.38, -0.16, 1.185)
PLATE_TEXT = 'EGZ 001'
rng = np.random.default_rng(3)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
bpy.context.view_layer.update()

# ------------------------------------------------------------------ extract
SKIP = re.compile(r'TYRE_SET_[23]|GROUND_PLANE|GlassInside')
S = 10.0
ROT = np.array(Matrix.Rotation(math.pi, 3, 'Z')) * S
P, N, UV, MAT, OBJ = [], [], [], [], []
for o in bpy.data.objects:
    if o.type != 'MESH' or SKIP.search(o.name) or not o.data.polygons:
        continue
    me = o.data
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    L = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('loops', L)
    V = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', V)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    cn = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', cn); cn = cn.reshape(-1, 3)
    M = np.array(o.matrix_world); R = ROT @ M[:3, :3]
    p = co[V] @ R.T + ROT @ M[:3, 3]
    n = cn[L] @ np.linalg.inv(R); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    if me.uv_layers:
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)[L]
    else:
        uv = np.zeros((nt * 3, 2), np.float32)
    P.append(p.reshape(-1, 3, 3)); N.append(n.reshape(-1, 3, 3)); UV.append(uv.reshape(-1, 3, 2))
    MAT += [me.materials[0].name] * nt; OBJ += [o.name] * nt
P, N, UV = np.concatenate(P), np.concatenate(N), np.concatenate(UV)
MAT, OBJ = np.array(MAT), np.array(OBJ)
print('src tris', len(P))

isn = lambda s: np.array([bool(re.search(s, x)) for x in OBJ_U])[OBJ_I]
OBJ_U, OBJ_I = np.unique(OBJ, return_inverse=True)

# centre the body on the origin, tyres on the ground
lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
shift = np.array([0, -(lo[1] + hi[1]) / 2, -P[MAT == 'TYRE_TYPE_1'].reshape(-1, 3)[:, 2].min()])
P += shift
C = P.mean(1)
FN = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); AR = np.linalg.norm(FN, axis=1); FN /= np.maximum(AR, 1e-12)[:, None]; AR /= 2
print('shift', shift, 'length', hi[1] - lo[1])

# ------------------------------------------------------------------ classify
MAP = {
    'CarPaint1': 'paint', 'FRONT_WINDOW_GLASS': 'glass', 'BACK_WINDOW_GLASS': 'glass_tint',
    'HEADLIGHT_GLASS': 'lens', 'BRAKE_LIGHT_GLASS': 'lens_red', 'MAINHEADLIGHT_FRONT_BACK': 'lamp_housing',
    'MAIN_HEADLIGHT': 'light_head', 'material': 'light_drl', 'BREAK_LIGHT': 'light_tail',
    'CAR_BLACK': 'black', 'Base1': 'black', 'CAR_SKIRT': 'black', 'BLABK_MATTE': 'interior_dark', 'CAR_RADIATER': 'black',
    'DASHBOARD_BLACK_GLOSS': 'black_gloss', 'INTERIOR_CARBON_FIBER': 'black_gloss', 'DISK_BRAKE': 'black',
    'CHROME': 'chrome', 'SEAT_BACK_GRILL': 'interior_dark', 'SPEAKER_GRILL': 'interior_dark', 'DISK_BRAKE_DISK': 'disc', 'DISK_BRAKE_DECAL': 'chrome',
    'CAR_MAIN_INTERIOR': 'interior', 'CARBUTTONS_1': 'interior', 'CAR_BUTTONS_2': 'interior',
    'ROOF_FABRIC': 'interior_dark', 'INERIOR_FABRIC_1': 'interior_dark', 'LEATHER_STITCH': 'stitch', 'SEAT_COVER_BUMP': 'interior_dark', 'FLOOR_MAT': 'interior_dark',
    'SEAT_COVER': 'seat', 'CARMAIN_GRILL': 'grille', 'Calliper_Color1': 'caliper',
    'ALLOY_WHEELS_TYPE_1': 'rim', 'TYRE_TYPE_1': 'tyre', 'MIRROR': 'mirror', 'INFOTAINMENT': 'screen',
}
G = np.array([MAP[m] for m in MAT], dtype=object)
x, y, z = C.T; ax = np.abs(x)
side = np.where(x < 0, 'L', 'R')
ind = np.array(['light_ind_' + s for s in side], dtype=object)
# dash strip on the left door/pillar etc. keeps "black"; the pano roof stays tinted
G[(G == 'mirror') & (z < .97)] = 'chrome'                               # door-handle bits that reuse MIRROR
# front: the two long outer DRL strokes sweep amber
s = (G == 'light_drl') & (ax > .797); G[s] = ind[s]
# mirror repeaters
s = isn(r'Door[LR]F_Light_MAINHEADLIGHT'); G[s] = ind[s]
# rear: outer arrow + thin line + third brake light = brake; teeth = tail; ribbed upper strip = indicator; inner wedge = reverse
mu, mv = UV[:, :, 0].mean(1), UV[:, :, 1].mean(1)
bl = G == 'light_tail'
outer = isn(r'^Light_BREAK_LIGHT') & (AR >= 0)
tooth = (z > .815) & (z < .862)
def islands(idx):
    """vertex-welded islands -> label per triangle"""
    q = np.round(P[idx].reshape(-1, 3), 4); _, inv = np.unique(q, axis=0, return_inverse=True); inv = inv.reshape(-1, 3)
    par = np.arange(inv.max() + 1)
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for t in inv:
        a, b, c = f(t[0]), f(t[1]), f(t[2]); par[b] = a; par[f(c)] = a
    return np.array([f(t[0]) for t in inv])
idx = np.where(bl)[0]; lab = islands(idx)
for l in np.unique(lab):
    t = idx[lab == l]; w = np.ptp(P[t].reshape(-1, 3), axis=0)
    if w[0] > .05: G[t] = 'light_brake'
s = isn('^Trunk_Light_MAINHEADLIGHT') & (z > 1.3); G[s] = 'light_brake'
rear = (G == 'lamp_housing') & (y < -1.9)
s = rear & (mu > .84) & (mv > .35) & (mv < .66) & isn('^Trunk'); G[s] = 'light_rev'

# black frit bonded to the windows is glossy, otherwise it glares grey in the sun
gl = np.isin(G, ['glass', 'glass_tint']); gt = BVHTree.FromPolygons(P[gl].reshape(-1, 3).tolist(), np.arange(gl.sum() * 3).reshape(-1, 3).tolist())
for t in np.where((G == 'black') & (z > .95))[0]:
    h = gt.find_nearest(Vector(C[t]), .03)
    if h[0] is not None and abs(h[1].dot(Vector(FN[t]))) > .97 and abs((h[0] - Vector(C[t])).dot(h[1])) < .006: G[t] = 'black_gloss'

# number the owner node of every triangle
OWN = np.full(len(P), 'body', dtype=object)
OWN[isn('^SteeringWheel')] = 'steering'
for a, b in (('FL', 'FL'), ('FR', 'FR'), ('RL', 'RL'), ('RR', 'RR')):
    OWN[isn('TYRE_SET_1_' + a)] = 'wheel_' + b
s = G == 'disc'; OWN[s] = np.array(['wheel_' + ('F' if yy > 0 else 'R') + ss for yy, ss in zip(y[s], side[s])], dtype=object)
G[s] = 'chrome'
s = (G == 'mirror'); OWN[s] = np.where(ax[s] < .3, 'mirror_in', np.where(x[s] < 0, 'mirror_L', 'mirror_R'))
s = (G == 'screen'); OWN[s] = np.where(z[s] > .92, 'cluster', np.where(z[s] > .79, 'nav', np.where(z[s] < .76, 'body', 'nav')))
s = (G == 'screen') & (x < -.15); OWN[s] = 'cluster'
s = (G == 'screen') & (OWN == 'body'); G[s] = 'screen_climate'

# ------------------------------------------------------------------ hidden-face removal
CLEAR = np.isin(G, ['glass', 'glass_tint', 'lens', 'lens_red'])
occ = P[~CLEAR]
bvh = BVHTree.FromPolygons(occ.reshape(-1, 3).tolist(), np.arange(len(occ) * 3).reshape(-1, 3).tolist())
i = np.arange(96) + .5; ph = i * math.pi * (1 + 5 ** .5)
dz = 1 - 1.18 * i / 96                                                  # down to about -10 deg
DIRS = [Vector((math.cos(a) * math.sqrt(1 - c * c), math.sin(a) * math.sqrt(1 - c * c), c)) for a, c in zip(ph, dz)]
EYES = [Vector(EYE) + Vector(d) for d in ((0, 0, 0), (.1, .1, 0), (-.12, .05, .05), (.2, 0, .05), (0, .15, -.1))]
def visible(t, dirs=DIRS, eyes=EYES, tree=None):
    tree = tree or bvh
    p = P[t]; n = Vector(FN[t])
    for w in ((1/3, 1/3, 1/3), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8)):
        c = Vector((p[0] * w[0] + p[1] * w[1] + p[2] * w[2]).tolist())
        for e in eyes:
            d = e - c; l = d.length; d /= l
            if tree.ray_cast(c + d * .0008, d, l)[0] is None: return True
        for d in dirs:
            if abs(d.dot(n)) > .03 and tree.ray_cast(c + d * .0008, d)[0] is None: return True
    return False
test = np.where((OWN == 'body') & np.isin(G, ['black', 'paint', 'interior', 'interior_dark', 'lamp_housing', 'seat', 'chrome', 'stitch', 'caliper']))[0]
keep = np.ones(len(P), bool)
for t in test: keep[t] = visible(t)
print('hidden removed', (~keep).sum(), {g: int((~keep & (G == g)).sum()) for g in set(G[~keep])})

# ------------------------------------------------------------------ materials
def img_from(name, crop=None, new=None):
    im = bpy.data.images[name]
    if not crop: return im
    w, h = im.size; a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)
    u0, u1, v0, v1 = crop; a = a[int(v0 * h):int(v1 * h), int(u0 * w):int(u1 * w)]
    o = bpy.data.images.new(new, a.shape[1], a.shape[0]); o.pixels[:] = a.ravel(); o.pack(); return o
def plate_image():
    f = os.path.join(bpy.app.tempdir, 'plate.png')
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (1024, 224), '#f4f4f0'); d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, 1019, 219), 22, outline='#111', width=7); d.rectangle((12, 12, 100, 211), fill='#0b3a9b')
    def font(s):
        for q in ('/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'):
            if os.path.exists(q): return ImageFont.truetype(q, s)
        return ImageFont.load_default(s)
    for k in range(12):
        a = k * math.pi / 6; X, Y = 56 + 27 * math.cos(a), 66 + 27 * math.sin(a); d.ellipse((X - 4, Y - 4, X + 4, Y + 4), fill='#ffd500')
    d.text((56, 162), 'LT', font=font(54), fill='white', anchor='mm'); d.text((560, 114), PLATE_TEXT, font=font(178), fill='#111', anchor='mm')
    im.save(f); o = bpy.data.images.load(f); o.pack(); return o

MATS = {}
def mat(name, col=(.8, .8, .8), metal=0., rough=.5, alpha=1., tex=None, emi=None, es=0., coat=0.):
    m = bpy.data.materials.new('~' + name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); I = b.inputs
    I['Base Color'].default_value = (*col, 1); I['Metallic'].default_value = metal; I['Roughness'].default_value = rough; I['Alpha'].default_value = alpha
    if tex:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = tex; m.node_tree.links.new(t.outputs[0], I['Base Color'])
        if emi == 'tex': m.node_tree.links.new(t.outputs[0], I['Emission Color']); I['Emission Strength'].default_value = es
    if emi and emi != 'tex': I['Emission Color'].default_value = (*emi, 1); I['Emission Strength'].default_value = es
    if coat: I['Coat Weight'].default_value = coat; I['Coat Roughness'].default_value = .03
    if alpha < 1: m.surface_render_method = 'BLENDED'
    m.use_backface_culling = False
    MATS[name] = m
mat('paint', (.105, .125, .15), .35, .32, coat=1)
mat('glass', (.02, .025, .025), 0, .02, .10)
mat('glass_tint', (.008, .009, .01), 0, .03, .42)
mat('lens', (.02, .022, .025), 0, .03, .12)
mat('lens_red', (.16, .003, .003), 0, .05, .62)
mat('black', (.013, .013, .014), 0, .5)
mat('black_gloss', (.008, .008, .009), 0, .12)
mat('tyre', (.012, .012, .012), 0, .85)
mat('rim', (.035, .037, .042), .85, .3)
mat('chrome', (.62, .63, .64), .95, .24)
mat('caliper', (.5, .008, .008), 0, .35)
mat('interior', tex=img_from('Image_5'), rough=.62)
mat('interior_dark', (.04, .04, .042), 0, .85)
mat('stitch', (.07, .07, .075), 0, .8)
mat('seat', tex=img_from('Image_6'), rough=.68)
mat('grille', tex=img_from('Image_7'), rough=.35)
mat('lamp_housing', tex=img_from('Image_3'), metal=.2, rough=.3)
mat('light_head', (.85, .87, .9), 0, .15, emi=(1, .95, .86), es=1)
mat('light_drl', (.85, .87, .9), 0, .2, emi=(.9, .95, 1), es=1)
mat('light_tail', (.28, .01, .008), 0, .3, emi=(1, .03, .015), es=.6)
mat('light_brake', (.28, .01, .008), 0, .3)
mat('light_ind_L', (.42, .36, .3), 0, .3); mat('light_ind_R', (.42, .36, .3), 0, .3)
mat('light_rev', (.75, .75, .75), 0, .3)
mat('plate', tex=plate_image(), rough=.45)
mat('screen', (.004, .004, .005), 0, .18)
CL = (.03, .55, .70, .98)
mat('screen_climate', tex=img_from('Image_8', CL, 'climate'), rough=.2, emi='tex', es=1)
mat('mirror', (.75, .78, .8), 1, .04)
TEXTURED = {'interior', 'seat', 'grille', 'lamp_housing', 'plate', 'screen', 'screen_climate', 'mirror'}
s = G == 'screen_climate'; UV[s] = (UV[s] - [CL[0], CL[2]]) / [CL[1] - CL[0], CL[3] - CL[2]]
UV[~np.isin(G, list(TEXTURED))] = 0

# ------------------------------------------------------------------ mesh building
coll = bpy.context.scene.collection
def smooth_by_angle(me, deg):
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.set_sharp_from_angle(angle=math.radians(deg))
def tri_mesh(name, p, n=None, uv=None, g=None, order=None):
    """p (T,3,3); welds positions, keeps the authored corner normals"""
    q = np.round(p.reshape(-1, 3), 5); u, inv = np.unique(q, axis=0, return_inverse=True); f = inv.reshape(-1, 3)
    ok = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    first = np.zeros(len(f), bool); first[np.unique(np.sort(f, axis=1), axis=0, return_index=True)[1]] = True
    ok &= first; f = f[ok]                                               # no degenerate / duplicate faces
    me = bpy.data.meshes.new(name); me.from_pydata(u.tolist(), [], f.tolist())
    order = order or list(dict.fromkeys(g[ok])) if g is not None else []
    for k in order: me.materials.append(MATS[k])
    if g is not None: me.polygons.foreach_set('material_index', np.array([order.index(k) for k in g[ok]], np.int32))
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv[ok].reshape(-1).astype(np.float32))
    if n is not None:
        me.polygons.foreach_set('use_smooth', np.ones(len(f), bool)); me.normals_split_custom_set(n[ok].reshape(-1, 3).tolist())
    me.update(); return me
def read(me):
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    a = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', a); l = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('loops', l)
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
    cn = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', cn)
    return co.reshape(-1, 3)[a].reshape(-1, 3, 3), cn.reshape(-1, 3)[l].reshape(-1, 3, 3)
def decimate(p, target, deg=32, sym=False):
    me = tri_mesh('d', p); o = bpy.data.objects.new('d', me); coll.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, target / len(p)); m.use_symmetry = sym; m.symmetry_axis = 'X'
    e = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
    smooth_by_angle(e, deg); return read(e)
def cat(parts):
    return [np.concatenate([q[k] for q in parts]) for k in range(4)]
def grab(sel): return [P[sel], N[sel], UV[sel], G[sel]]
def obj(name, me, parent=None, loc=(0, 0, 0), rot=None):
    o = bpy.data.objects.new(name, me); coll.objects.link(o); o.parent = parent
    o.matrix_local = Matrix.Translation(loc) @ (rot.to_4x4() if rot else Matrix()); return o
def quad(cs, g, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
    """cs: BL, BR, TR, TL as seen by the viewer"""
    c = np.array(cs, float); n = np.cross(c[1] - c[0], c[3] - c[0]); n /= np.linalg.norm(n); t = [[0, 1, 2], [0, 2, 3]]
    return [c[t], np.tile(n, (2, 3, 1)), np.array(uvs, float)[t], np.array([g] * 2, dtype=object)]

root = obj('rs6', None)
B = (OWN == 'body') & keep
parts = [grab(B & ~np.isin(G, ['lamp_housing']))]
s = B & (G == 'lamp_housing'); parts.append(grab(s))

# number plates: rear in the tailgate, front on the grille (520 x 112 mm)
full = BVHTree.FromPolygons(P[~CLEAR].reshape(-1, 3).tolist(), np.arange((~CLEAR).sum() * 3).reshape(-1, 3).tolist())
def plate(zc, sgn):
    hw, hh = .26, .056
    def off(xx, zz):
        h = full.ray_cast(Vector((xx, sgn * 4, zz)), Vector((0, -sgn, 0)))[0]; return h.y * sgn
    top, bot = (max(off(xx, zc + e) for xx in np.linspace(-hw, hw, 9)) for e in (hh, -hh))
    mid = max(off(xx, zc) for xx in np.linspace(-hw, hw, 9)); top += max(0, mid - (top + bot) / 2) ; bot += max(0, mid - (top + bot) / 2)
    out = []
    for ex, d, g in ((.008, .004, 'black'), (0, .0065, 'plate')):
        r = -sgn                                   # viewer's right in x: seen from the front it is -x, from behind +x
        t, b = (top + d) * sgn, (bot + d) * sgn; X, Zh = (hw + ex) * r, hh + ex
        c = [(-X, b, zc - Zh), (X, b, zc - Zh), (X, t, zc + Zh), (-X, t, zc + Zh)]
        out.append(quad(c, g))
        if g == 'black':                           # rim of the holder
            bk = [(a, e - sgn * .02, f) for a, e, f in c]
            for k in range(4): out.append(quad([bk[k], bk[(k + 1) % 4], c[(k + 1) % 4], c[k]], g))
    print('plate', sgn, zc, 'y top/bot', top, bot); return out
parts += plate(.735, -1) + plate(.36, 1)

# rear indicators: a ribbon on the clear ribbed strip above the light bar, 1.5 mm proud of the lens
rl = isn('BRAKE_LIGHT_GLASS') & (y < -1.9); lens = BVHTree.FromPolygons(P[rl].reshape(-1, 3).tolist(), np.arange(rl.sum() * 3).reshape(-1, 3).tolist())
for sg, g in ((-1, 'light_ind_L'), (1, 'light_ind_R')):
    for x0, x1 in ((.40, .598), (.632, .752)):                          # tailgate part, body part
        cs = []
        for xx in np.linspace(x0, x1, 9):
            f_ = (xx - .40) / .352; z0 = .911 + .004 * f_; z1 = z0 + .006 + .012 * f_; col = []
            for zz in (z0, z1):
                h = lens.ray_cast(Vector((sg * xx, -4, zz)), Vector((0, 1, 0)))[0]
                if h is None: break
                col.append((sg * xx, h.y - .0015, zz))
            if len(col) == 2: cs.append(col)
        print('ind ribbon', g, x0, len(cs))
        cs = cs if sg > 0 else cs[::-1]
        for a_, b_ in zip(cs, cs[1:]): parts.append(quad([a_[0], b_[0], b_[1], a_[1]], g))
# black backing where the instrument panel runs under its bezel
s = OWN == 'cluster'; q = grab(s); q[3] = np.array(['black_gloss'] * s.sum(), dtype=object); parts.append(q)

body = cat(parts)
bm = tri_mesh('rs6_body', *body, order=sorted(set(body[3])))
obj('rs6_body', bm, root)

# wheels
WC = {}
for w in ('FL', 'FR', 'RL', 'RR'):
    ow = OWN == 'wheel_' + w; ty = P[ow & (G == 'tyre')].reshape(-1, 3); c = (ty.min(0) + ty.max(0)) / 2; WC[w] = c
    r = P[ow & (G == 'rim')]; dp, dn = r - c, N[ow & (G == 'rim')]
    a = grab(ow & (G != 'rim')); a[0] = a[0] - c
    q = cat([a, [dp, dn, np.zeros((len(dp), 3, 2)), np.array(['rim'] * len(dp), dtype=object)]])
    obj('rs6_wheel_' + w, tri_mesh('rs6_wheel_' + w, *q[:2], None, q[3], ['tyre', 'rim', 'chrome']), root, c.tolist())
    print('wheel', w, c, 'r', np.ptp(ty[:, 2]) / 2)

# steering wheel: column axis from the rim plane, hub from a circle fit on its upper half
st = OWN == 'steering'; rim = P[isn('SteeringWheel_InteriorTilling')].reshape(-1, 3); m0 = rim.mean(0)
_, _, vt = np.linalg.svd(rim - m0, full_matrices=False); f = vt[2] * np.sign(vt[2][1]); f[0] = 0; f /= np.linalg.norm(f)     # forward
r_ = np.array([1., 0, 0]); u_ = np.cross(r_, f)
a, b = (rim - m0) @ r_, (rim - m0) @ u_; rmid = (a.min() + a.max()) / 2
up = b > np.percentile(b, 45); best = min(((lambda R: (R[np.argsort(R)[-200:]].std(), h))(np.hypot(a[up] - rmid, b[up] - h)) for h in np.linspace(-.1, .1, 201)))
hub = m0 + r_ * rmid + u_ * best[1]
R3 = Matrix((r_, f, u_)).transposed()
q = grab(st); q[0] = (q[0] - hub) @ np.array(R3); q[1] = q[1] @ np.array(R3)
obj('rs6_steering', tri_mesh('rs6_steering', *q), root, hub.tolist(), R3)
print('hub', hub, 'tilt deg', math.degrees(math.asin(-f[2])))

# screens: one clean quad each, corners taken from the source panels
for nm in ('cluster', 'nav'):
    v = np.unique(np.round(P[OWN == nm].reshape(-1, 3), 4), axis=0); cx, cz = v[:, 0].mean(), v[:, 2].mean()
    pick = lambda sx, sz: v[np.argmax(sx * (v[:, 0] - cx) / np.ptp(v[:, 0]) + sz * (v[:, 2] - cz) / np.ptp(v[:, 2]))]
    cs = np.array([pick(-1, -1), pick(1, -1), pick(1, 1), pick(-1, 1)]); 
    if nm == 'cluster': cs = np.array([cs[0] + (cs[1] - cs[0]) * .07, cs[1] - (cs[1] - cs[0]) * .07, cs[2] - (cs[2] - cs[3]) * .07, cs[3] + (cs[2] - cs[3]) * .07])   # part the bezel leaves visible
    qd = quad(cs, 'screen'); n = qd[1][0, 0]
    c = cs.mean(0); qd[0] = qd[0] + n * .001 - c
    obj('rs6_' + nm, tri_mesh('rs6_' + nm, *qd), root, c.tolist()); print(nm, cs.round(3).tolist(), 'n', n.round(2))

# mirrors: the glass outline itself, planar-projected to UV 0..1, 1 mm in front
for nm in ('mirror_in', 'mirror_L', 'mirror_R'):
    t = OWN == nm; p = P[t]; c = (p.reshape(-1, 3).min(0) + p.reshape(-1, 3).max(0)) / 2
    n = (FN[t] * AR[t][:, None]).sum(0); n /= np.linalg.norm(n); n *= -np.sign(n[1])                      # faces back (-Y)
    r = np.cross(n * -1, (0, 0, 1)); r /= np.linalg.norm(r); r *= np.sign(r[0]); u = np.cross(r, -n); u *= np.sign(u[2])
    d = p - c; U = np.stack([d @ r, d @ u], -1); a0, a1 = U.reshape(-1, 2).min(0), U.reshape(-1, 2).max(0)
    fl = FN[t] @ n < 0; p = p.copy(); p[fl] = p[fl][:, ::-1]; U[fl] = U[fl][:, ::-1]
    obj('rs6_' + nm, tri_mesh('rs6_' + nm, p - c + n * .001, np.tile(n, (len(p), 3, 1)), (U - a0) / (a1 - a0), G[t]), root, c.tolist())
    print(nm, 'size', (a1 - a0).round(3), 'normal', n.round(2))

e = bpy.data.objects.new('rs6_eye', None); coll.objects.link(e); e.parent = root; e.location = EYE

# ------------------------------------------------------------------ LOD
FAR = [d for d in DIRS if d.z > -.05]
LS = P[~np.isin(G, ['lens', 'lens_red'])]
solid = BVHTree.FromPolygons(LS.reshape(-1, 3).tolist(), np.arange(len(LS) * 3).reshape(-1, 3).tolist())
ext = lambda t: visible(t, FAR[::2], [], solid)
def lodpart(sel, target, g, deg=40, amin=0):
    t = np.where(sel & keep)[0]; t = t[[ext(k) for k in t]]
    if amin:
        lb = islands(t); big = np.bincount(lb, AR[t]); t = t[big[lb] > amin]          # drop small loose bits
    dp, dn = decimate(P[t], target, deg) if len(t) > target else (P[t], N[t])
    print('lod', g, len(t), '->', len(dp)); return [dp, dn, np.zeros((len(dp), 3, 2)), np.array([g] * len(dp), dtype=object)]
bd = OWN == 'body'
L = [lodpart(bd & (G == 'paint'), 1850, 'paint'),
     lodpart(bd & np.isin(G, ['glass', 'glass_tint']), 330, 'glass_lod'),
     lodpart(bd & np.isin(G, ['black', 'grille', 'lamp_housing']) & ((z < .97) | (ax > .5) | (y < -1.2)) , 900, 'black', amin=.012),
     lodpart(bd & (G == 'light_drl'), 60, 'light_head'), lodpart(bd & np.isin(G, ['light_tail', 'light_brake']), 110, 'light_tail')]
MATS['glass_lod'] = MATS['black_gloss']
L += [quad([(.62, 2.3, .22), (-.62, 2.3, .22), (-.62, 2.3, .66), (.62, 2.3, .66)], 'black'), quad([(-.8, -2.2, .2), (.8, -2.2, .2), (.8, -2.25, .5), (-.8, -2.25, .5)], 'black')]
bx = [[(sx * w, yy, zz) for sx, w, yy, zz in r_] for r_ in (                 # dark core so nothing shows through the glass
    ((-1, .66, -1.95, .9), (1, .66, -1.95, .9), (1, .5, -1.6, 1.33), (-1, .5, -1.6, 1.33)), ((1, .66, .85, .9), (-1, .66, .85, .9), (-1, .5, .15, 1.33), (1, .5, .15, 1.33)),
    ((1, .66, -1.95, .9), (1, .66, .85, .9), (1, .5, .15, 1.33), (1, .5, -1.6, 1.33)), ((-1, .66, .85, .9), (-1, .66, -1.95, .9), (-1, .5, -1.6, 1.33), (-1, .5, .15, 1.33)))]
L += [quad(q_, 'glass_lod') for q_ in bx]
for w, c in WC.items():
    k = 16; sx = -1 if w[1] == 'L' else 1; ty = P[(OWN == 'wheel_' + w) & (G == 'tyre')].reshape(-1, 3) - c
    R, hw = np.ptp(ty[:, 2]) / 2, np.ptp(ty[:, 0]) / 2; an = np.arange(k + 1) * 2 * math.pi / k
    ring = lambda xx, rr: np.stack([np.full(k + 1, xx), rr * np.cos(an), rr * np.sin(an)], -1) + c
    def band(A, B_, g):
        return [quad([A[j], A[j + 1], B_[j + 1], B_[j]] if sx > 0 else [A[j + 1], A[j], B_[j], B_[j + 1]], g) for j in range(k)]
    o_, i_, m_ = ring(sx * hw, R), ring(-sx * hw, R), ring(sx * hw, R * .84)
    L += band(i_, o_, 'tyre') + band(o_, m_, 'tyre')
    hubc = c + np.array([sx * (hw - .03), 0, 0]); cap = []
    for j in range(k):
        tri = np.array([m_[j], m_[j + 1], hubc]); tri = tri if sx > 0 else tri[::-1]; n = np.array([sx, 0, 0.])
        cap.append([tri[None], np.tile(n, (1, 3, 1)), np.zeros((1, 3, 2)), np.array(['rim' if j % 3 else 'black'], dtype=object)])
    L += cap
lq = cat(L)
obj('rs6_lod', tri_mesh('rs6_lod', *lq[:2], None, lq[3]), None)

# ------------------------------------------------------------------ export
for o in list(bpy.data.objects):
    if not o.name.startswith('rs6'): bpy.data.objects.remove(o)
for m in list(bpy.data.materials):
    if m not in MATS.values(): bpy.data.materials.remove(m)
for k, m in MATS.items():
    if k != 'glass_lod': m.name = k
tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'}
print(tris, 'TOTAL', sum(tris.values()))
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format='GLB', export_yup=True, export_apply=False, export_animations=False,
    export_image_format='WEBP', export_image_quality=88, export_draco_mesh_compression_enable=False, export_cameras=False, export_lights=False,
    export_copyright='Audi RS6 Avant 2020 by ChoochooLi Models, CC BY-NC-SA 4.0 (modified)')
print('bytes', os.path.getsize(OUT))
