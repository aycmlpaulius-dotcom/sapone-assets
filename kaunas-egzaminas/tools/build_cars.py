"""Procedural cars for the Kaunas driving-exam simulator -> game/assets/cars.glb

  venv/bin/python tools/build_cars.py                 full build, export, re-import check
  venv/bin/python tools/build_cars.py --sheet         re-render docs/cars.png from the glb
needs: bpy numpy scipy shapely mapbox_earcut meshoptimizer pillow

Authoring space: x = right, d = metres behind the front bumper, z = up.
Blender space:   (x, L/2 - d, z), so the nose points to +Y, which is -Z in glTF.

How a body is made: one analytic "wrap" surface per car. Rows run from the sill to the
roof, columns run around the car in plan view (nose centre -> side -> tail centre):
  lower wrap (bumpers, doors) -> deck (bonnet, shoulder, boot) -> greenhouse -> roof.
Every feature (window, lamp, grille, shut line) is a 2D polygon in one of the surface's
own coordinate systems; it is cut exactly into the mesh, smooth normals interpolated,
then recessed, raised or recoloured.
"""
import sys, os, math, argparse
import numpy as np
from scipy.interpolate import PchipInterpolator
import shapely
from shapely.geometry import Polygon, LineString, Point, box, MultiPolygon
from shapely.ops import unary_union
import mapbox_earcut as earcut

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = np.array
rad = math.radians


# ------------------------------------------------------------------ small maths
def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n < 1e-12, 1, n)


def lerp(a, b, t):
    return a + (b - a) * t


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def curve(*pts):
    """smooth monotone function through (x, y) pairs, constant outside"""
    if len(pts) == 1:
        return lambda x: np.zeros_like(np.asarray(x, float)) + pts[0][1]
    X = A([p[0] for p in pts], float); Y = A([p[1] for p in pts], float)
    f = PchipInterpolator(X, Y)
    return lambda x: f(np.clip(x, X[0], X[-1]))


def fn(v):
    return v if callable(v) else (lambda x: np.zeros_like(np.asarray(x, float)) + v)


def rpoly(pts, r=0.01, n=5):
    """polygon with rounded corners; a point may carry its own radius as 3rd value"""
    out = []
    m = len(pts)
    for i in range(m):
        p = A(pts[i][:2], float); rr = pts[i][2] if len(pts[i]) > 2 else r
        a = A(pts[i - 1][:2], float) - p; b = A(pts[(i + 1) % m][:2], float) - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        k = min(rr, la * .48, lb * .48)
        if k < 1e-5:
            out.append(tuple(p)); continue
        p0, p1 = p + a / la * k, p + b / lb * k
        for t in np.linspace(0, 1, n):
            out.append(tuple((1 - t) ** 2 * p0 + 2 * t * (1 - t) * p + t * t * p1))
    g = Polygon(out)
    return g if g.is_valid else g.buffer(0)


def tri2d(poly):
    """(n,3,2) triangles of a shapely polygon / multipolygon, counter-clockwise"""
    out = []
    geoms = poly.geoms if hasattr(poly, 'geoms') else [poly]
    for g in geoms:
        if g.geom_type != 'Polygon' or g.area < 1e-10:
            continue
        rings = [np.asarray(g.exterior.coords)[:-1]] + [np.asarray(h.coords)[:-1] for h in g.interiors]
        V = np.vstack(rings); ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        idx = np.asarray(earcut.triangulate_float64(V, ends)).reshape(-1, 3)
        T = V[idx]
        a = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])
        T[a < 0] = T[a < 0][:, ::-1]
        out.append(T[np.abs(a) > 1e-11])
    return np.concatenate(out) if out else np.zeros((0, 3, 2))


def corner_normals(V, F, ang=40):
    """per-corner smooth normals of an indexed triangle mesh, split above ang degrees"""
    V = np.asarray(V, float); F = np.asarray(F, int)
    T = V[F]
    fn_ = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    fu = unit(fn_)
    e = T[:, [1, 2, 0]] - T; e = unit(e)
    ca = np.arccos(np.clip(-(e * e[:, [2, 0, 1]]).sum(-1), -1, 1))     # corner angles
    c_v = F.ravel(); c_f = np.repeat(np.arange(len(F)), 3); c_a = ca.ravel()
    o = np.argsort(c_v, kind='stable'); sv = c_v[o]
    acc = np.zeros((len(c_v), 3))
    n = len(o); cosm = math.cos(rad(ang))
    k = 0
    while True:
        i = np.arange(n - k); j = i + k
        same = sv[i] == sv[j]
        if not same.any():
            break
        i, j = i[same], j[same]
        a, b = o[i], o[j]
        ok = (fu[c_f[a]] * fu[c_f[b]]).sum(-1) >= cosm
        a, b = a[ok], b[ok]
        np.add.at(acc, a, fu[c_f[b]] * c_a[b][:, None])
        if k:
            np.add.at(acc, b, fu[c_f[a]] * c_a[a][:, None])
        k += 1
    N = unit(acc).reshape(-1, 3, 3)
    bad = np.linalg.norm(N, axis=-1) < .5
    N[bad] = np.repeat(fu[:, None], 3, 1)[bad]
    return N


# ------------------------------------------------------------------ output bins
class Bin:
    """triangle soup per material, with explicit normals, colours and uvs"""
    def __init__(self):
        self.d = {}

    def add(self, mat, P, N, col=(1, 1, 1), uv=None):
        P = np.asarray(P, float)
        if not len(P):
            return
        N = np.asarray(N, float)
        C = np.broadcast_to(np.asarray(col, float), P.shape).copy()
        U = np.zeros(P.shape[:2] + (2,)) if uv is None else np.asarray(uv, float)
        self.d.setdefault(mat, []).append((P, N, C, U))

    def mesh(self, mat, V, F, ang=40, col=(1, 1, 1), xf=None, uv=None, smooth_n=None):
        """indexed mesh; faces may be tris or quads"""
        V = np.asarray(V, float)
        if xf is not None:
            V = xf(V)
        T = []
        for f in F:
            for k in range(1, len(f) - 1):
                T.append((f[0], f[k], f[k + 1]))
        T = A(T, int).reshape(-1, 3)
        P = V[T]
        ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
        T = T[ar > 1e-10]
        if not len(T):
            return
        self.add(mat, V[T], corner_normals(V, T, ang), col, None if uv is None else np.asarray(uv)[T])

    def merge(self, o, xf=None, flip=False):
        for m, L in o.d.items():
            for P, N, C, U in L:
                if xf is not None:
                    P2 = xf(P.reshape(-1, 3)).reshape(P.shape)
                    z = xf(np.zeros((1, 3)))
                    N = unit((xf(N.reshape(-1, 3)) - z).reshape(N.shape)); P = P2
                if flip:
                    P, N, C, U = P[:, ::-1], N[:, ::-1], C[:, ::-1], U[:, ::-1]
                self.d.setdefault(m, []).append((P, N, C, U))

    def mirrored(self):
        b = Bin(); b.merge(self, lambda V: V * A([-1, 1, 1]), flip=True); return b

    def tris(self):
        return sum(len(p[0]) for L in self.d.values() for p in L)


def grid_faces(nr, nc, closed=False, flip=False):
    F = []
    for i in range(nr - 1):
        for j in range(nc if closed else nc - 1):
            a, b = i * nc + j, i * nc + (j + 1) % nc
            q = (a, b, b + nc, a + nc)
            F.append(q[::-1] if flip else q)
    return F


def lathe(prof, seg, axis='x'):
    """revolve [(axial, radius)], returns V, F. Profile listed so that faces point outwards
    when axial decreases while going round the outside."""
    V = []
    for a, r in prof:
        for k in range(seg):
            t = 2 * math.pi * k / seg
            V.append((a, r * math.cos(t), r * math.sin(t)))
    F = grid_faces(len(prof), seg, True)
    V = A(V)
    if axis == 'y':
        V = V[:, [2, 0, 1]]
    if axis == 'z':
        V = V[:, [1, 2, 0]]
    return V, F


def rbox(sx, sy, sz, b=0.01):
    """chamfered box centred on the origin"""
    b = min(b, sx * .49, sy * .49, sz * .49)
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    V, F = [], []
    ix = {}
    for X in (-1, 1):
        for Y in (-1, 1):
            for Z in (-1, 1):
                for ax in range(3):
                    p = [X * (hx - b), Y * (hy - b), Z * (hz - b)]
                    p[ax] = (X * hx, Y * hy, Z * hz)[ax]
                    ix[X, Y, Z, ax] = len(V); V.append(p)
    def q(*k):
        F.append([ix[a] for a in k])
    for s in (-1, 1):
        q((s, -1, -1, 0), (s, 1, -1, 0), (s, 1, 1, 0), (s, -1, 1, 0))
        q((-1, s, -1, 1), (1, s, -1, 1), (1, s, 1, 1), (-1, s, 1, 1))
        q((-1, -1, s, 2), (1, -1, s, 2), (1, 1, s, 2), (-1, 1, s, 2))
        for t in (-1, 1):
            q((s, t, -1, 0), (s, t, 1, 0), (s, t, 1, 1), (s, t, -1, 1))
            q((s, -1, t, 0), (s, 1, t, 0), (s, 1, t, 2), (s, -1, t, 2))
            q((-1, s, t, 1), (1, s, t, 1), (1, s, t, 2), (-1, s, t, 2))
            for u in (-1, 1):
                q((s, t, u, 0), (s, t, u, 1), (s, t, u, 2))
    V = A(V)
    F2 = []
    for f in F:
        c = V[f].mean(0); n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
        F2.append(f if n @ c > 0 else f[::-1])
    return V, F2


def sweep(path, ups, sec, closed_path=False, caps=True, scale=None):
    """sweep closed section [(side, up)] along path; returns V,F (outward if sec is ccw)"""
    P = np.asarray(path, float); n = len(P)
    if closed_path:
        T = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = unit(np.gradient(P, axis=0))
    U = np.broadcast_to(np.asarray(ups, float), P.shape)
    S = unit(np.cross(T, U)); U = unit(np.cross(S, T))
    sec = np.asarray(sec, float); m = len(sec)
    sc = np.ones(n) if scale is None else np.asarray(scale, float)
    V = (P[:, None] + S[:, None] * sec[None, :, :1] * sc[:, None, None] + U[:, None] * sec[None, :, 1:] * sc[:, None, None]).reshape(-1, 3)
    F = []
    rng = range(n if closed_path else n - 1)
    for i in rng:
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            i2 = (i + 1) % n
            c, d = i2 * m + (j + 1) % m, i2 * m + j
            F.append((a, d, c, b))
    if caps and not closed_path:
        F.append(tuple(range(m))); F.append(tuple((n - 1) * m + j for j in range(m))[::-1])
    # orient outwards
    V = np.asarray(V)
    f = F[0]; c = V[:m].mean(0)
    nn = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
    if nn @ (V[list(f)].mean(0) - (V[:m].mean(0) + V[m:2 * m].mean(0)) / 2) < 0:
        F = [q[::-1] for q in F]
    return V, F


def circ(r, n, r2=None):
    return [(r * math.cos(2 * math.pi * k / n), (r2 or r) * math.sin(2 * math.pi * k / n)) for k in range(n)]


def rect(w, h, y0=0):
    return [(-w / 2, y0), (w / 2, y0), (w / 2, y0 + h), (-w / 2, y0 + h)]


# ------------------------------------------------------------------ surface with exact cutting
#  Q columns
X_, D_, Z_, S_, SR_, TAU_, V_ = range(7)
PROJ = {'side': (D_, Z_), 'wrap': (S_, Z_), 'rwrap': (SR_, Z_), 'top': (X_, D_),
        'front': (X_, Z_), 'gside': (D_, V_), 'gf': (S_, V_), 'gr': (SR_, V_)}


class Skin:
    def __init__(self, P, N, Q, surf):
        self.P, self.N, self.Q = P, N, Q
        self.surf = np.asarray(surf)
        self.lab = np.array(['paint'] * len(P), dtype='U12')

    def cut(self, name, proj, poly, surf=None, on=('paint',), where=None):
        """relabel everything inside poly; splits triangles exactly on its outline"""
        if poly.is_empty:
            return
        i, j = PROJ[proj]
        uv = self.Q[:, :, [i, j]]
        x0, y0, x1, y1 = poly.bounds
        lo, hi = uv.min(1), uv.max(1)
        m = (hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 1] > y0) & (lo[:, 1] < y1) & np.isin(self.lab, on)
        if surf:
            m &= np.isin(self.surf, surf)
        if where is not None:
            m &= where(self.Q.mean(1), self.N.mean(1))
        idx = np.nonzero(m)[0]
        if not len(idx):
            print('   ! empty cut', name); return
        T = uv[idx]
        ar = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])
        ok = np.abs(ar) > 1e-9
        idx, T = idx[ok], T[ok]
        tp = shapely.polygons(T)
        shapely.prepare(poly)
        ins = shapely.covers(poly, tp); tou = shapely.intersects(poly, tp)
        self.lab[idx[ins]] = name
        kill = []; nP, nN, nQ, nS, nL = [], [], [], [], []
        for k in np.nonzero(tou & ~ins)[0]:
            t = idx[k]; tri = T[k]
            a = shapely.intersection(poly, tp[k])
            if a.area < 1e-9:
                continue
            b = shapely.difference(tp[k], poly)
            M = np.linalg.inv(A([[*tri[0], 1], [*tri[1], 1], [*tri[2], 1]]).T)
            flip = ((tri[1, 0] - tri[0, 0]) * (tri[2, 1] - tri[0, 1]) - (tri[1, 1] - tri[0, 1]) * (tri[2, 0] - tri[0, 0])) < 0
            kill.append(t)
            for g, lb in ((a, name), (b, self.lab[t])):
                tt = tri2d(g)
                if not len(tt):
                    continue
                if flip:
                    tt = tt[:, ::-1]
                w = np.einsum('ij,nkj->nki', M, np.concatenate([tt, np.ones(tt.shape[:2] + (1,))], -1))
                nP.append(w @ self.P[t]); nN.append(unit(w @ self.N[t])); nQ.append(w @ self.Q[t])
                nS += [self.surf[t]] * len(tt); nL += [lb] * len(tt)
        if kill:
            keep = np.ones(len(self.P), bool); keep[kill] = False
            self.P = np.concatenate([self.P[keep]] + nP); self.N = np.concatenate([self.N[keep]] + nN)
            self.Q = np.concatenate([self.Q[keep]] + nQ)
            self.surf = np.concatenate([self.surf[keep], A(nS)])
            self.lab = np.concatenate([self.lab[keep], A(nL, dtype='U12')])

    def sub(self, name):
        m = np.isin(self.lab, [name] if isinstance(name, str) else name)
        return self.P[m], self.N[m], m

    def border(self, m):
        """oriented edges between triangles in mask m and the rest: (Pa,Pb,Na,Nb)"""
        key = np.round(self.P * 5e4).astype(np.int64)
        kk = (key[..., 0] * 73856093) ^ (key[..., 1] * 19349663) ^ (key[..., 2] * 83492791)
        a, b = kk, np.roll(kk, -1, 1)
        inside = {}
        out = set()
        for t, side in ((np.nonzero(m)[0], 1), (np.nonzero(~m)[0], 0)):
            for i in t:
                for e in range(3):
                    ka, kb = a[i, e], b[i, e]
                    if side:
                        inside[(ka, kb)] = (i, e)
                    else:
                        out.add((kb, ka))
        r = [v for k, v in inside.items() if k in out]
        if not r:
            return None
        r = A(r)
        i, e = r[:, 0], r[:, 1]; e2 = (e + 1) % 3
        return self.P[i, e], self.P[i, e2], self.N[i, e], self.N[i, e2]


def quads(bin_, mat, a, b, c, d, want, col=(1, 1, 1), nrm=None):
    """batch quads a-b-c-d with normals facing 'want'"""
    n = unit(np.cross(b - a, c - a) + np.cross(c - a, d - a))
    f = (n * want).sum(-1) < 0
    n[f] *= -1
    T = np.stack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)], 1)
    T[f] = T[f][:, :, ::-1]
    T = T.reshape(-1, 3, 3)
    N = np.repeat(np.repeat(n[:, None], 2, 0), 3, 1)
    ar = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    bin_.add(mat, T[ar > 1e-11], N[ar > 1e-11], col)


# ------------------------------------------------------------------ parametric body
class Lv:
    """one feature line of the lower body: height and inset from the plan outline.
    side=[(d,z,inset)..], front/rear=(z, inset at centre, inset at corner)"""
    def __init__(s, side, front, rear, r=.3):
        s.z = curve(*[(p[0], p[1]) for p in side]); s.i = curve(*[(p[0], p[2]) for p in side])
        s.f = front if len(front) > 2 else (*front, None); s.b = rear if len(rear) > 2 else (*rear, None)
        s.r = r


def ring(wf, fr, re, nf, ns, nr):
    """plan outline, half: front cap (superellipse) + side + rear cap.
    fr/re = (d of the centre, cap depth, n, m). Returns x, d, tau(0..3)"""
    d0, D0, n0, m0 = fr; d1, D1, n1, m1 = re
    ph = np.linspace(0, math.pi / 2, 600)
    def cap(W, D, n, m, k):
        x = W * np.sin(ph) ** (2 / n); y = D * (1 - np.clip(np.cos(ph), 0, 1) ** (2 / m))
        s = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        t = np.linspace(0, s[-1], k + 1)
        return np.interp(t, s, x), np.interp(t, s, y)
    x0, y0 = cap(float(wf(d0 + D0)), D0, n0, m0, nf)
    x1, y1 = cap(float(wf(d1 - D1)), D1, n1, m1, nr)
    ds = np.linspace(d0 + D0, d1 - D1, ns + 1)
    x = np.r_[x0, wf(ds)[1:-1], x1[::-1]]; d = np.r_[d0 + y0, ds[1:-1], (d1 - y1)[::-1]]
    tau = np.r_[np.linspace(0, 1, nf + 1), 1 + np.linspace(0, 1, ns + 1)[1:-1], 2 + np.linspace(0, 1, nr + 1)]
    return x, d, tau


class Car:
    def __init__(c, id, q=1.0, lod=False, **k):
        c.id = id; c.lod = lod; c.q = q
        c.__dict__.update(k)
        c.ax = (c.fo, c.fo + c.wb)
        ox, od, _ = ring(lambda t: c.W / 2 * c.wm(t), c.capf, c.capr, 200, 200, 200)
        c.outline = lambda d: np.interp(d, od, ox, left=0, right=0)
        c.xe = lambda d: np.maximum(np.interp(d, od, ox) - .085, .3)
        c.bins = {}
        c.build_surface()

    def bin(c, n='body'):
        return c.bins.setdefault(n, Bin())

    # --- heights of the bonnet / shoulder / boot plane, and of the roof
    def deck(c, x, d):
        e = np.clip(np.abs(x) / c.xe(d), 0, 1.2)
        z = c.ze(d) + (c.zc(d) - c.ze(d)) * (1 - e ** c.dp)
        return z + (c.bump(np.abs(x), d) if c.bump else 0)

    def roof(c, x, d):
        e = np.clip(np.abs(x) / c.rx(d), 0, 1.3)
        return c.rz(d) - c.rcrown(d) * e ** 2.3

    def build_surface(c):
        q = c.q
        nf, ns, nr = [max(4, int(round(k * q))) for k in (c.nf, c.ns, c.nr)]
        x, d, tau = ring(lambda t: c.W / 2 * c.wm(t), c.capf, c.capr, nf, ns, nr)
        nc = len(x)
        # outward plan normals
        tx, td = np.gradient(x), np.gradient(d)
        tx[0], td[0], tx[-1], td[-1] = 1, 0, -1, 0
        nx, nd = unit(np.stack([td, -tx], -1)).T
        s = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(d)))]
        c.rs, c.rx_, c.rd_ = s, x, d
        wf = np.where(tau < 1.5, np.clip(-nd, 0, 1), 0) ** 1.6; wr = np.where(tau > 1.5, np.clip(nd, 0, 1), 0) ** 1.6
        ws = 1 - wf - wr
        def at(l):
            ins = ws * l.i(d) + wf * l.f[1] + wr * l.b[1]
            for w, k in ((wf, l.f[2]), (wr, l.b[2])):
                if k is not None:
                    ins = ins + 4 * w * (1 - w) * k
            return ins
        ctr = []
        for k, l in enumerate(c.levels):
            ins = at(l); px, pd = x - nx * ins, d - nd * ins
            px = np.maximum(px, 0); px[0] = px[-1] = 0
            if k == len(c.levels) - 1:
                z = c.deck(px, pd)
            else:
                z = ws * l.z(d) + wf * l.f[0] + wr * l.b[0]
            ctr.append(np.stack([px, pd, z], -1))
        ins = at(c.levels[-1]) + .022
        px, pd = np.maximum(x - nx * ins, 0), d - nd * ins; px[0] = px[-1] = 0
        ctr.append(np.stack([px, pd, c.deck(px, pd)], -1))
        C = A(ctr); K = len(C)
        m = 1 if c.lod else (5 if q >= .9 else 3)
        rows = [C[0]]
        prev = C[0]
        def seg(a, b):
            ln = np.linalg.norm(b - a, axis=-1).mean(); n = 0 if c.lod else int(ln / (.09 / q))
            for i in range(n):
                rows.append(lerp(a, b, (i + 1) / (n + 1)))
        for k in range(1, K - 1):
            f = min(.5, c.levels[k].r)
            p0, p1 = lerp(C[k], C[k - 1], f), lerp(C[k], C[k + 1], f)
            if m == 1:
                rows.append(C[k]); continue
            seg(prev, p0)
            for t in np.linspace(0, 1, m):
                if t == 0 and np.abs(p0 - rows[-1]).max() < 1e-6:
                    continue
                rows.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * C[k] + t * t * p1)
            prev = p1
        rows.append(C[-1])
        R = A(rows)
        # arch flares
        for a in c.ax:
            r = np.hypot(R[..., 1] - a, R[..., 2] - c.rw)
            R[..., 0] += np.where(r < c.ra * 1.02, 1, np.exp(-((r - c.ra) / .075) ** 2)) * c.flare * ws * (R[..., 2] < c.rw + c.ra + .2)
        nlow = len(R)
        c.G = R
        c.GN = c._gridn(R)
        # deck rows down to the glasshouse base ring
        gx, gd, _ = ring(c.gbx, c.gbf, c.gbr, nf, ns, nr)
        gb = np.stack([gx, gd, c.deck(gx, gd)], -1)
        ndk = max(2, int(round(c.ndeck * (q if not c.lod else .6 * q))))
        dk = [R[-1]]
        for i in range(1, ndk + 1):
            p = lerp(R[-1], gb, i / ndk); p[:, 2] = c.deck(p[:, 0], p[:, 1]); dk.append(p)
        dk = A(dk)
        # glasshouse
        rx, rd, _ = ring(c.rx, c.rrf, c.rrr, nf, ns, nr)
        rt = np.stack([rx, rd, c.roof(rx, rd)], -1)
        ndir = np.stack([nx, nd, 0 * nx], -1)
        gm = (gb + rt) / 2
        gt = np.gradient(gm[:, :2], axis=0); gt[0] = (1, 0); gt[-1] = (-1, 0)
        gn = unit(np.stack([gt[:, 1], -gt[:, 0]], -1)); gn3 = np.concatenate([gn, 0 * gn[:, :1]], -1)
        cen = A([0, c.rrf[0] + .5, 0]); cen2 = A([0, c.rrr[0] - .5, 0])
        # roof centre targets
        sp = np.interp(tau, [0, 1, 2, 3], [cen[1], cen[1], cen2[1], cen2[1]])
        tgt = np.stack([0 * sp, sp, sp], -1)
        ngl = 3 if c.lod else max(6, int(round(12 * q)))
        e = 0.045
        inn = rt + unit(tgt - rt) * A([1, 1, 0]) * e; inn[:, 2] = c.roof(inn[:, 0], inn[:, 1])
        glass = []
        blg = c.bulge
        wfront = np.clip(-gn[:, 1], 0, 1)[:, None] * (tau < 1.5)[:, None]
        wrear = np.clip(gn[:, 1], 0, 1)[:, None] * (tau > 1.5)[:, None]
        B = blg[0] * wfront + blg[2] * wrear + blg[1] * (1 - wfront - wrear)
        vv = list(np.linspace(0, .92, ngl)) if not c.lod else [0, .5, .93]
        vals = []
        def gp(v):
            return lerp(gb, rt, v) + gn3 * B * 4 * v * (1 - v)
        for v in vv:
            glass.append(gp(v)); vals.append(v)
        p0 = glass[-1]
        for t in ([.5, 1] if c.lod else np.linspace(0, 1, m + 1)[1:]):
            glass.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * rt + t * t * inn); vals.append(.92 + .08 * t)
        glass = A(glass); vals = A(vals)
        c.gb, c.rt = gb, rt; c.tau = tau
        c.GG = glass; c.gvals = vals; c.GGN = c._gridn(glass)
        gs = np.r_[0, np.cumsum(np.linalg.norm(np.diff(gm, axis=0), axis=1))]
        c.gs = gs
        nrf = 2 if c.lod else max(4, int(round(8 * q)))
        rf = [glass[-1]]
        for i in range(1, nrf + 1):
            p = lerp(glass[-1], tgt, i / nrf); p[:, 2] = c.roof(p[:, 0], p[:, 1]); rf.append(p)
        rf = A(rf)
        # assemble: vertices with parameters
        def pack(Rw, surf, S, SR, Vv):
            nr_, nc_ = Rw.shape[:2]
            Q = np.zeros((nr_, nc_, 7)); Q[..., 0:3] = Rw
            Q[..., 3] = S; Q[..., 4] = SR; Q[..., 5] = tau; Q[..., 6] = Vv[:, None]
            return Rw.reshape(-1, 3), Q.reshape(-1, 7), grid_faces(nr_, nc_), surf
        zero = lambda n: np.zeros(n)
        parts = [pack(R, 'low', s, s[-1] - s, zero(nlow)), pack(dk, 'deck', s, s[-1] - s, zero(len(dk))),
                 pack(glass, 'green', gs, gs[-1] - gs, vals * c.gh), pack(rf, 'roof', gs, gs[-1] - gs, zero(len(rf)) + 9)]
        V, Q, T, S = [], [], [], []
        off = 0
        for v, qq, f, nm in parts:
            for a in f:
                T += [(a[0] + off, a[1] + off, a[2] + off), (a[0] + off, a[2] + off, a[3] + off)]
                S += [nm, nm]
            V.append(v); Q.append(qq); off += len(v)
        V = np.concatenate(V); Q = np.concatenate(Q); T = A(T); S = A(S)
        P = V[T]
        ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
        T, S = T[ar > 1e-9], S[ar > 1e-9]
        # weld for normals
        key = np.round(V * 1e5).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
        first = np.zeros(inv.max() + 1, int); first[inv] = np.arange(len(V))
        N = corner_normals(V[first], inv[T], 50 if not c.lod else 60)
        mid = np.abs(V[T][..., 0]) < 1e-6
        N[mid] = unit(N[mid] * A([0, 1, 1]))
        c.skin = Skin(V[T], N, Q[T], S)

    @staticmethod
    def _gridn(R):
        a = np.gradient(R, axis=1); b = np.gradient(R, axis=0)
        return unit(np.cross(a, b))

    # --- points on the finished surface
    def _bil(c, G, i, j):
        i0 = int(min(max(math.floor(i), 0), G.shape[0] - 2)); j0 = int(min(max(math.floor(j), 0), G.shape[1] - 2))
        a, b = i - i0, j - j0
        return (G[i0, j0] * (1 - a) * (1 - b) + G[i0 + 1, j0] * a * (1 - b) + G[i0, j0 + 1] * (1 - a) * b + G[i0 + 1, j0 + 1] * a * b)

    def low(c, s, z, off=0., rear=False, bych='s'):
        """point, normal on the lower body at arc length s (from the nose, or the tail) and height z"""
        sg = 1
        if s < 0:
            s, sg = -s, -1
        if bych == 'd':
            m = c.tau >= 1; m &= c.tau <= 2
            j = np.interp(s, c.rd_[m], np.nonzero(m)[0])
        else:
            if rear:
                s = c.rs[-1] - s
            j = np.interp(s, c.rs, np.arange(len(c.rs)))
        j0 = int(min(j, len(c.rs) - 2)); b = j - j0
        zs = c.G[:, j0, 2] * (1 - b) + c.G[:, j0 + 1, 2] * b
        zs = np.maximum.accumulate(zs)
        i = np.interp(z, zs + np.arange(len(zs)) * 1e-9, np.arange(len(zs)))
        p, n = c._bil(c.G, i, j), unit(c._bil(c.GN, i, j))
        p = p + n * off
        return p * A([sg, 1, 1]), n * A([sg, 1, 1])

    def green(c, j, v, off=0.):
        i = np.interp(v, c.gvals, np.arange(len(c.gvals)))
        return c._bil(c.GG, i, j) + unit(c._bil(c.GGN, i, j)) * off, unit(c._bil(c.GGN, i, j))

    def gd(c, tau, v):
        """d on the glasshouse at ring parameter tau and height fraction v"""
        j = np.interp(tau, c.tau, np.arange(len(c.tau)))
        return float(c.green(j, v)[0][1])

    def gj(c, d, v):
        """column on the glasshouse side for a given d"""
        m = np.nonzero((c.tau >= .5) & (c.tau <= 2.5))[0]
        i = np.interp(v, c.gvals, np.arange(len(c.gvals)))
        ds = [c._bil(c.GG, i, j)[1] for j in m]
        return float(np.interp(d, ds, m))


# ------------------------------------------------------------------ features on the body
def _car(f):
    setattr(Car, f.__name__, f); return f


@_car
def cut(c, name, proj, poly, op=('flush', 'black'), lod=None, surf=None, on=('paint',), where=None):
    """op: ('flush',mat) | ('recess',depth,floor_mat,wall_mat[,dir]) | ('raise',h,mat) | ('none',)
    lod: material used on the low-detail model (None = feature is skipped there)"""
    if c.lod:
        if lod is None:
            return
        op = ('flush', lod) if lod != 'none' else ('none',)
    c.ops = getattr(c, 'ops', {})
    c.ops[name] = op
    c.skin.cut(name, proj, poly, surf, on, where)


LOW = ('low',); GREEN = ('green',)
is_side = lambda Q, N: (np.abs(N[:, 0]) > .5)
is_front = lambda Q, N: Q[:, TAU_] < 1.35
is_rear = lambda Q, N: Q[:, TAU_] > 1.65


@_car
def gap(c, pts, proj='side', w=.0021, surf=LOW, where=None, on=('paint',), depth=.006):
    if c.lod:
        return
    ln = pts if hasattr(pts, 'buffer') else LineString(pts)
    g = ln.buffer(w, cap_style='flat', join_style='mitre')
    if where is None:
        where = {'side': is_side, 'wrap': is_front, 'rwrap': is_rear}.get(proj)
    op = ('flush', 'black')
    c.gapn = getattr(c, 'gapn', 0) + 1
    c.cut('gap', proj, g, op, surf=surf, where=where, on=on)


def smooth_path(pts, r=.05, n=5):
    """open polyline with rounded corners"""
    out = [tuple(pts[0][:2])]
    for i in range(1, len(pts) - 1):
        p = A(pts[i][:2], float); a = A(pts[i - 1][:2], float) - p; b = A(pts[i + 1][:2], float) - p
        rr = pts[i][2] if len(pts[i]) > 2 else r
        la, lb = np.linalg.norm(a), np.linalg.norm(b); k = min(rr, la * .49, lb * .49)
        p0, p1 = p + a / la * k, p + b / lb * k
        for t in np.linspace(0, 1, n):
            out.append(tuple((1 - t) ** 2 * p0 + 2 * t * (1 - t) * p + t * t * p1))
    out.append(tuple(pts[-1][:2]))
    return out


@_car
def arches(c, clad=None):
    for k, a in enumerate(c.ax):
        circ_ = Point(a, c.rw).buffer(c.ra, 12 if c.lod else (28 if c.q > .6 else 18))
        low = box(a - c.ra * .985, -1, a + c.ra * .985, c.rw)
        g = circ_.union(low)
        if clad:
            c.cut('clad%d' % k, 'side', Point(a, c.rw).buffer(c.ra + clad, 24).union(box(a - c.ra - clad, -1, a + c.ra + clad, c.rw)),
                  ('raise', .006, 'black'), lod='black', surf=LOW, where=is_side)
        c.cut('arch%d' % k, 'side', g, ('none',), lod='none', surf=LOW, where=is_side, on=('paint', 'clad%d' % k, 'sill'))


@_car
def windows(c, side, v0=.06, v1=.87, trim=.013, ws=(.905, .05, .94), rw=(.86, .10, .92), pillars=(), trim_mat='black', rear_glass=True, frit=.035, r=.03):
    """side: polygon [(d or ('A'|'C', offset), v[, radius])] of the daylight opening; pillars: [(d_bottom, d_top, width)]"""
    h = c.gh
    def D(p):
        if isinstance(p[0], tuple):
            return c.gd({'A': 1.0, 'C': 2.0}[p[0][0]], p[1]) + p[0][1]
        return p[0]
    pts = [(D(p), p[1] * h) + tuple(p[2:]) for p in side]
    g = rpoly(pts, r)
    ok = lambda Q, N: (Q[:, TAU_] > .55) & (Q[:, TAU_] < 2.45)
    outer = g.buffer(trim, join_style='mitre')
    c.dlo = g
    c.cut('trim', 'gside', outer, ('raise', .0035, trim_mat), lod='black', surf=GREEN, where=ok)
    panes = g
    for db, dt, w in pillars:
        q = Polygon([(db - w / 2, -.1), (db + w / 2, -.1), (dt + w / 2, h), (dt - w / 2, h)])
        c.cut('pillar', 'gside', q.intersection(g), ('flush', 'black'), lod=None, surf=GREEN, on=('trim',), where=ok)
        panes = panes.difference(q)
    c.cut('glass', 'gside', panes, ('recess', .005, 'glass', 'black'), lod='glass', surf=GREEN, on=('trim', 'pillar'), where=ok)
    mm = lambda t: float(np.interp(t, c.tau, c.gs))
    for nm, (tw, a, b), pr, wh in (('front', ws, 'gf', is_front), ('rear', rw, 'gr', is_rear)):
        if nm == 'rear' and not rear_glass:
            continue
        s0 = mm(tw) if nm == 'front' else c.gs[-1] - mm(3 - tw)
        q = rpoly([(-1, a * h), (s0, a * h), (s0 * .985, b * h), (-1, b * h)], .07, 7)
        c.cut('frit', pr, q, ('recess', .002, 'black', 'black'), lod='black', surf=GREEN, where=wh)
        c.cut('glass', pr, q.buffer(-frit).union(box(-1, a * h + frit, .02, b * h - frit)), ('recess', .005, 'glass', 'black'), lod='glass', surf=GREEN, on=('frit',), where=wh)
    c.trimsnap = (c.skin.P.copy(), c.skin.N.copy(), c.skin.lab.copy(), c.skin.surf.copy(), c.skin)


@_car
def finish(c, b=None):
    """apply the registered operations; everything for x >= 0"""
    b = b or c.bin('half')
    sk = c.skin
    P, N, m = sk.sub('paint'); b.add('paint', P, N)
    for name, op in c.ops.items():
        P, N, m = sk.sub(name)
        if not len(P):
            continue
        if op[0] == 'none':
            if name.startswith('arch'):
                c._arch(b, name, m)
            continue
        if op[0] == 'flush':
            b.add(op[1], P, N); continue
        h, floor, wall = (op[1], op[2], op[3]) if op[0] == 'recess' else (-op[1], op[2], op[2])
        dr = A(op[4], float) if len(op) > 4 else None
        off = -N * h if dr is None else dr * h
        e = sk.border(m)
        N2 = N
        if op[0] == 'raise' and e is not None:       # fake a rounded edge: tilt border normals
            Pa, Pb, Na, Nb = e
            o = -unit(np.cross(Na, Pb - Pa))
            dd = {}
            for p, q in zip(np.concatenate([Pa, Pb]), np.concatenate([o, o])):
                k = tuple(np.round(p * 2e4).astype(int)); dd[k] = dd.get(k, 0) + q
            N2 = N.copy()
            for i in range(len(P)):
                for j in range(3):
                    q = dd.get(tuple(np.round(P[i, j] * 2e4).astype(int)))
                    if q is not None:
                        N2[i, j] = unit(N[i, j] + .8 * unit(q))
        b.add(floor, P + off, N2)
        if e is not None:
            Pa, Pb, Na, Nb = e
            oa, ob = (-Na * h, -Nb * h) if dr is None else (np.tile(dr * h, (len(Pa), 1)),) * 2
            inn = np.cross(Na, Pb - Pa)
            quads(b, wall, Pa, Pb, Pb + ob, Pa + oa, inn if h > 0 else -inn)
    # floor pan
    if True:
        g0 = c.G[0]
        poly = Polygon([tuple(p[:2]) for p in g0] + [(0, g0[-1, 1]), (0, g0[0, 1])]).buffer(0)
        if not c.lod:
            for a in c.ax:
                poly = poly.difference(box(c.wellx, a - c.ra, 2, a + c.ra))
        t = tri2d(poly); z = np.interp(t[..., 1], g0[::-1, 1] if g0[0, 1] > g0[-1, 1] else g0[:, 1], g0[:, 2]) if False else np.full(t.shape[:2], g0[:, 2].min() + .001)
        # the pan follows the lowest rim, a short skirt closes the difference
        T = np.stack([t[..., 0], t[..., 1], z], -1)[:, ::-1]
        b.add('black', T, np.tile(A([0, 0, -1.]), T.shape[:2] + (1,)))
        a_, b_ = g0[:-1], g0[1:]
        a2, b2 = a_.copy(), b_.copy(); a2[:, 2] = b2[:, 2] = g0[:, 2].min() + .001
        keep = np.ones(len(a_), bool)
        for a in c.ax:
            keep &= ~((np.abs(a_[:, 1] - a) < c.ra) & (np.abs(b_[:, 1] - a) < c.ra) & (a_[:, 0] > .5))
        if keep.any() and not c.lod:
            quads(b, 'black', a_[keep], b_[keep], b2[keep], a2[keep], a_[keep] - A([0, c.L / 2, 0]))


@_car
def _arch(c, b, name, m):
    e = c.skin.border(m)
    if e is None:
        return
    Pa, Pb, Na, Nb = e
    k = int(name[-1]); cen = A([0, c.ax[k], c.rw])
    lip = .022
    inn = cen - (Pa + Pb) / 2; inn[:, 0] = 0
    lipm = 'black' if getattr(c, 'clad', None) else 'paint'
    a1, b1 = Pa - A([lip, 0, 0]), Pb - A([lip, 0, 0])
    if not c.lod:
        quads(b, lipm, Pa, Pb, b1, a1, inn)
    else:
        a1, b1 = Pa, Pb
    wx = c.wellx if not c.lod else .62
    a2, b2 = a1.copy(), b1.copy(); a2[:, 0] = b2[:, 0] = wx
    quads(b, 'black', a1, b1, b2, a2, inn)
    a = c.ax[k]
    g = Point(a, c.rw).buffer(c.ra * 1.01, 8).union(box(a - c.ra, 0, a + c.ra, c.rw)).intersection(box(-9, .16, 99, 9))
    t = tri2d(g); T = np.stack([np.full(t.shape[:2], wx), t[..., 0], t[..., 1]], -1)
    b.add('black', T, np.tile(A([1., 0, 0]), T.shape[:2] + (1,)))


# --- things sitting on the lower body, all given in (s, z) or (d, z)
@_car
def bar(c, b, mat, pts, w, h, off=0., rear=False, bych='s', n=None, ang=30, round_=False, col=(1, 1, 1), step=.05):
    """rib of width w standing h proud of the surface (+off) along pts"""
    if c.lod:
        return
    pts = A([p[:2] for p in pts], float)
    ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    k = n or max(2, int(ln[-1] / step) + 1)
    t = np.unique(np.r_[np.linspace(0, ln[-1], k), ln])
    q = np.stack([np.interp(t, ln, pts[:, i]) for i in (0, 1)], -1)
    pn = [c.low(s, z, off, rear, bych) for s, z in q]
    P = A([p for p, _ in pn]); N = A([n_ for _, n_ in pn])
    sec = [(-w / 2, 0), (w / 2, 0), (w / 2, h * .6), (w * .28, h), (-w * .28, h), (-w / 2, h * .6)] if round_ else rect(w, h)
    V, F = sweep(P, N, sec)
    b.mesh(mat, V, F, 50 if round_ else ang, col)


@_car
def slats(c, b, poly, mat, vertical=True, n=8, w=.006, h=.02, off=-.028, rear=False, lines=None):
    """grille bars clipped to poly"""
    if c.lod:
        return
    x0, y0, x1, y1 = poly.bounds
    for i in range(n):
        t = (i + .5) / n
        ln = LineString([(lerp(x0, x1, t), y0 - 1), (lerp(x0, x1, t), y1 + 1)]) if vertical else LineString([(x0 - 1, lerp(y0, y1, t)), (x1 + 1, lerp(y0, y1, t))])
        g = ln.intersection(poly)
        for s in (g.geoms if hasattr(g, 'geoms') else [g]):
            if s.is_empty or s.length < .01:
                continue
            q = list(s.coords)
            if q[0][0] < 0 and not vertical:
                q = [(0, q[0][1]), q[1]]
            c.bar(b, mat, q, w, h, off, rear, step=.09)


@_car
def lamp(c, b, s, z, r, off, mat='light_head', ring_='black', rear=False, aim=(0, -1, 0), seg=20, dome=.16):
    """round lens looking along aim"""
    if c.lod:
        return
    p, n = c.low(s, z, off, rear)
    a = unit(A(aim, float)); u = unit(np.cross(a, [0, 0, 1])); w = np.cross(u, a)
    def pl(prof, m, ang=35):
        V, F = lathe(prof, seg)
        V = p + V[:, :1] * a + V[:, 1:2] * u + V[:, 2:] * w
        # make sure it faces aim
        f = F[len(F) // 2]; nn = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
        V2, F2 = V, F
        cn = sum(np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]]) @ a for q in F)
        b.mesh(m, V2, F2 if cn > 0 else [q[::-1] for q in F2], ang)
    pl([(-.004, r), (r * dome * .6, r * .8), (r * dome, r * .45), (r * dome * 1.1, .0005)], mat, 60)
    if ring_:
        pl([(-.03, r * 1.55), (.010, r * 1.50), (.010, r * 1.22), (-.006, r)], ring_, 30)
        pl([(.010, r * 1.24), (.013, r * 1.20), (.010, r * 1.12), (.002, r * 1.02)], 'chrome', 30)


@_car
def badge(c, z, r, kind='', rear=False, off=.006, back='black'):
    """plain round emblem on the centre line"""
    if c.lod:
        return
    b = c.bin(); p, n = c.low(1e-4, z, off, rear)
    n = unit(n * A([0, 1, 1])); y = -1 if not rear else 1
    up = unit(A([0, 0, 1.]) - n * n[2]); X = A([1., 0, 0])
    def put(prof, m, seg=28):
        V, F = lathe(prof, seg); V = p + V[:, :1] * n + V[:, 1:2] * X + V[:, 2:] * up
        _orient(b, m, V, F, 35, lambda q: n)
    put([(-.02, r), (.003, r), (.006, r * .95), (.003, r * .88)], 'chrome'); put([(.002, r * .9), (.004, .0005)], back)
    def poly(pts, m='chrome', h=.0055):
        V = A([p + X * a + up * b_ + n * h for a, b_ in pts]); f = tuple(range(len(pts)))
        if np.cross(V[1] - V[0], V[2] - V[0]) @ n < 0:
            f = f[::-1]
        b.mesh(m, V, [f], 10)
    if kind == 'quad':
        for a in (0, 180):
            poly([(0, 0)] + [(r * .62 * math.cos(rad(a + t)), r * .62 * math.sin(rad(a + t))) for t in range(0, 91, 15)])
    if kind == 'tri':
        for a in (90, 210, 330):
            u, w = A([math.cos(rad(a)), math.sin(rad(a))]), A([-math.sin(rad(a)), math.cos(rad(a))])
            poly([tuple(w * r * .13), tuple(-w * r * .13), tuple(u * r * .9)])
            poly([(0, 0), tuple(w * r * .13), tuple(-w * r * .13)])
    if kind == 'vee':
        for sg in (-1, 1):
            poly([(sg * .02 * r, -.02 * r), (sg * .2 * r, -.02 * r), (sg * .48 * r, .76 * r), (sg * .30 * r, .84 * r)])
            poly([(sg * .02 * r, -.10 * r), (sg * .22 * r, -.10 * r), (sg * .42 * r, -.80 * r), (sg * .26 * r, -.85 * r)])
            poly([(sg * .26 * r, -.85 * r), (sg * .42 * r, -.80 * r), (sg * .84 * r, .28 * r), (sg * .70 * r, .48 * r)])


@_car
def studs(c, b, poly, mat, dx, dz, r, off, star=True):
    """star-pattern grille: small three-pointed pins on black"""
    if c.lod:
        return
    x0, y0, x1, y1 = poly.bounds; P, i = [], 0
    pp = poly.buffer(-r * .6)
    z = y0 + dz / 2
    while z < y1:
        x = (dx / 2 if i % 2 else 0) + 1e-3
        while x < x1:
            if pp.contains(Point(x, z)):
                p, n = c.low(x, z, off)
                t = [p + A([r * math.cos(rad(a)), 0, r * math.sin(rad(a))]) for a in range(-30, 330, 60)]
                q = [p + (v - p) * (1 if k % 2 else .32) for k, v in enumerate(t)]; m = p + A([0, -.006, 0])
                for k in range(6):
                    P.append((q[k], q[(k + 1) % 6], m))
            x += dx
        z += dz; i += 1
    P = A(P); N = unit(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]))
    f = N[:, 1] > 0; P[f] = P[f][:, ::-1]; N[f] *= -1
    b.add(mat, P, np.repeat(N[:, None], 3, 1))


@_car
def handle(c, b, d, z, l=.21, w=.030, mat='paint', slope=.0):
    """bar door handle with a scooped cup behind it"""
    if c.lod:
        return
    zz = lambda x: z + slope * (x - d)
    cup = rpoly([(d + l * .10, zz(d) - .03), (d + l * .78, zz(d + l) - .03), (d + l * .78, zz(d + l) + .026), (d + l * .10, zz(d) + .026)], .027, 6)
    c.cut('cup', 'side', cup, ('recess', .016, mat, mat), surf=LOW, where=is_side)
    n = 9
    P, Nn = [], []
    for i in range(n):
        t = i / (n - 1); dd = d + l * t
        p, nn = c.low(dd, zz(dd), .010 + .016 * math.sin(math.pi * min(1, max(0, t))) ** .45, bych='d')
        P.append(p); Nn.append(nn)
    sec = [(-w / 2, -.004), (w / 2, -.004), (w / 2, .004), (w * .3, .010), (-w * .3, .010), (-w / 2, .004)]
    V, F = sweep(P, A(Nn), sec, scale=[.55, .9, 1, 1, 1, 1, 1, .95, .6])
    b.mesh(mat, V, F, 50)
    # foot plates closing the ends onto the door
    for t in (.03, .97):
        p, nn = c.low(d + l * t, zz(d + l * t), .004, bych='d')
        V, F = rbox(.016, .03, w * .8, .004); b.mesh(mat, V + p, F, 40)


@_car
def door_mirror(c, b, d, z, x=None, w=.20, h=.135, dep=.125, cap='paint', yaw=20, arm_z=None, hero=False, ind=True):
    """housing on the +x side. glass quad is stored in c.mirror_quad"""
    x0 = x if x is not None else float(np.interp(z, [.9, 1.1], [c.W / 2 - .02, c.W / 2 - .04]))
    cx = x0 + w / 2 + .02
    n = 8 if c.lod else (24 if c.q > .6 else 14)
    def sec(k, f, zoff=0, xoff=0):
        t = 2 * math.pi * (k + .5) / n
        e = .55
        X = math.copysign(abs(math.cos(t)) ** e, math.cos(t)) * w / 2 * f; Z = math.copysign(abs(math.sin(t)) ** e, math.sin(t)) * h / 2 * f
        X *= 1 + .10 * (Z / h); Z *= 1 - .22 * (X / w)
        return X + xoff, Z + zoff
    prof = [(1, 1), (.72, 1.0), (.40, .93), (.16, .74), (.03, .42), (0, .02)] if not c.lod else [(1, 1), (.3, .9), (0, .4)]
    V = []
    for t, f in prof:
        for k in range(n):
            X, Z = sec(k, f, -.006 * (1 - t), -.012 * (1 - t))
            V.append((cx + X, d + dep * t + .30 * X, z + Z))
    V = A(V)
    F = grid_faces(len(prof), n, True)
    f = F[0]
    if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]) @ (V[list(f)].mean(0) - A([cx, d + dep * .8, z])) < 0:
        F = [q[::-1] for q in F]
    top, bot = [], []
    for q in F:
        (bot if math.sin(2 * math.pi * ((min(a % n for a in q) if max(a % n for a in q) - min(a % n for a in q) < n - 1 else n - 1) + 1) / n) < -.55 else top).append(q)
    b.mesh(cap, V, top, 60); b.mesh('black', V, bot, 60)
    # bezel and recessed glass
    back = V[:n]; cen = back.mean(0)
    inner = cen + (back - cen) * .93
    deep = inner - A([0, .012, 0])
    want = np.tile(A([0, 1., 0]), (n, 1)); r1 = lambda a: np.roll(a, -1, 0)
    quads(b, 'black', back, r1(back), r1(inner), inner, want)
    quads(b, 'black', inner, r1(inner), r1(deep), deep, cen - inner)
    V2 = np.vstack([deep, deep.mean(0)]); fan = [(k, (k + 1) % n, n) for k in range(n)]
    if np.cross(V2[1] - V2[0], V2[n] - V2[0])[1] < 0:
        fan = [q[::-1] for q in fan]
    b.mesh('black' if hero else 'mirror', V2, fan, 60)
    gw, gh_ = w * .84, h * .80
    c.mirror_quad = (A([cx, d + dep - .004, z]), gw, gh_, unit(A([-.30, 1, .02])))
    # arm
    ax = float(c.outline(d + .05)) - .10
    az = arm_z or z - h * .42
    P = [(ax, d + dep * .62, az - .035), (x0 - .01, d + dep * .58, az - .02), (cx - w * .18, d + dep * .52, z - h * .36)]
    V, F = sweep(P, (0, 0, 1), [(-.042, -.012), (.042, -.012), (.036, .012), (-.036, .012)])
    b.mesh('black', V, F, 40)
    if ind and not c.lod:
        pts = [(cx + w * (-.1 + .55 * t), d + .012 + dep * (.10 + .5 * t ** 3) + .30 * w * (-.1 + .55 * t), z + h * .02) for t in np.linspace(0, 1, 7)]
        V, F = sweep(pts, (0, 0, 1), rect(.012, .007)); b.mesh('light_ind_R', V, F, 30)


@_car
def plate(c, b, z, rear=False, off=.012, tilt=None, w=.52, h=.112):
    """number plate in its holder, own uv"""
    p, n = c.low(0.0001, z, 0, rear)
    # stand clear of the curved bumper
    dd = max(0, (c.low(w * .5, z, 0, rear)[0][1] - p[1]) * (-1 if not rear else 1)) if False else 0
    y = -1 if not rear else 1
    ny = n if tilt is None else unit(A([0, y * math.cos(rad(tilt)), math.sin(rad(tilt))]))
    ny = unit(ny * A([0, 1, 1])); up = unit(A([0, 0, 1]) - ny * ny[2])
    ctr = p + ny * off
    X = A([1., 0, 0])
    V, F = rbox(w + .02, .014, h + .02, .004)
    V = ctr + V[:, :1] * X + V[:, 1:2] * ny + V[:, 2:] * up
    f = F[0]
    if np.linalg.det(np.stack([X, ny, up])) < 0:
        F = [q[::-1] for q in F]
    b.mesh('black', V, F, 30)
    o = ctr + ny * .0085
    q = A([o - X * w / 2 - up * h / 2, o + X * w / 2 - up * h / 2, o + X * w / 2 + up * h / 2, o - X * w / 2 + up * h / 2])
    uv = A([[1, 0], [0, 0], [0, 1], [1, 1]]) if not rear else A([[0, 0], [1, 0], [1, 1], [0, 1]])
    T = [(0, 1, 2), (0, 2, 3)]
    if np.cross(q[1] - q[0], q[2] - q[0]) @ ny < 0:
        T = [t[::-1] for t in T]
    T = A(T)
    c.bin('plate').add('plate', q[T], np.tile(ny, (2, 3, 1)), uv=uv[T])


@_car
def wipers(c, b, n=2, l=.58, v=.045):
    if c.lod:
        return
    J = np.arange(len(c.tau)); s_of = c.gs
    def gp(s, v, off):
        sg = 1 if s >= 0 else -1
        p, nn = c.green(np.interp(abs(s), s_of, J), v, off); return p * A([sg, 1, 1]), nn * A([sg, 1, 1])
    for s0, L in ((-.62, l), (-.02, l * .9)):
        P, Nn = zip(*[gp(s0 + L * t, v + .045 * t, .010) for t in np.linspace(0, 1, 9)])
        V, F = sweep(P, A(Nn), rect(.010, .014, -.006)); c.bin().mesh('black', V, F, 40)
        P, Nn = zip(*[gp(s0 + L * (.02 + .5 * t), -.0 + v * .9 * t + .012, .022 - .003 * t) for t in np.linspace(0, 1, 5)])
        V, F = sweep(P, A(Nn), rect(.016, .008, -.004), scale=[1.3, 1.1, 1, .8, .6]); c.bin().mesh('black', V, F, 40)


@_car
def pipe(c, b, x, d, z, r=.042, l=.14, mat='chrome', flat=1.0):
    if c.lod:
        return
    for prof, m in (([(0, r * .86), (.0, r), (-l, r)], mat), ([(-l, .001), (-l * .7, r * .82), (0, r * .86)], 'black')):
        V, F = lathe(prof, 20, 'y')
        V = V * A([1, 1, flat]) if flat != 1 else V
        V = V + A([x, d, z])
        mid = A([x, 0, z]); f = F[len(F) // 3]
        out = (V[list(f)].mean(0) - mid) * A([1, 0, 1]); nn = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])
        want = 1 if m == mat else -1
        b.mesh(m, V, F if (nn @ out) * want > 0 else [q[::-1] for q in F], 40)


@_car
def fin(c, d):
    if c.lod:
        return
    z = float(c.roof(0, d)); V = []
    for t, h, w in ((0, .003, .012), (.35, .028, .022), (.7, .052, .024), (.92, .058, .016), (1, .012, .014)):
        dd = d + .16 * t; zz = float(c.roof(0, dd))
        V += [(-w, dd, zz - .004), (-w * .35, dd, zz + h * .8), (0, dd, zz + h), (w * .35, dd, zz + h * .8), (w, dd, zz - .004)]
    V = A(V); F = [q[::-1] for q in grid_faces(5, 5)]
    f = F[5]
    if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]) @ (V[list(f)].mean(0) - A([0, d + .08, z])) < 0:
        F = [q[::-1] for q in F]
    c.bin().mesh('paint', V, F, 60)


@_car
def assemble(c):
    """mirror the half and merge into the body bin"""
    h = c.bins.pop('half')
    b = c.bin()
    b.merge(h)
    m = (getattr(c, 'left', None) or h).mirrored()
    for a, z in (('light_ind_R', 'light_ind_L'),):
        if a in m.d:
            m.d[z] = m.d.pop(a)
    b.merge(m)


# ------------------------------------------------------------------ wheels
def wheel(r, w, rr, style, q=1., caps='rim', disc=.165):
    """right-hand wheel around the origin, outside = +x"""
    b = Bin()
    seg = {2: 52, 1: 28, 0: 12}[q]
    h = w / 2
    # tyre
    if q == 0:
        V, F = lathe([(-h * .8, rr * .9), (-h, r * .94), (-h * .8, r), (h * .8, r), (h, r * .94), (h * .82, rr)], seg)
        _out(b, 'tyre', V, F, 60)
        V, F = lathe([(h * .80, rr), (h * .62, rr * .90), (h * .45, rr * .55), (h * .62, .001)], seg)
        _face(b, 'rim', V, F, 50)
        n = style.get('n', 5)
        for k in range(n):      # dark windows between the spokes
            a0 = 2 * math.pi * (k + .28) / n; a1 = 2 * math.pi * (k + .72) / n
            P = [(h * .68, rr * f * math.cos(a), rr * f * math.sin(a)) for f, a in ((.40, (a0 + a1) / 2), (.88, a0), (.88, a1))]
            V = A(P); F = [(0, 1, 2)]
            _face(b, 'black', V, F, 30)
        return b
    pr = [(-h * .74, rr * .985), (-h * .90, rr * 1.05), (-h * 1.0, lerp(rr, r, .45)), (-h * .97, lerp(rr, r, .72)), (-h * .88, r * .972), (-h * .76, r * .993)]
    if q == 2:
        gr = []
        for g in (-.46, -.16, .16, .46):
            gr += [(h * (g - .055), r), (h * (g - .045), r - .007), (h * (g + .045), r - .007), (h * (g + .055), r)]
        mid = gr
    else:
        mid = [(-h * .35, r), (h * .35, r)]
    pr = pr + mid + [(-a, x) for a, x in pr[::-1]]
    V, F = lathe(pr, seg)
    if q == 2:      # lateral sipes: shoulder blocks step down on alternate segments
        V = V.reshape(len(pr), seg, 3)
        rows = [i for i, (a, x) in enumerate(pr) if abs(a) > h * .5 and x > r * .965]
        k = np.arange(seg) % 4 == 0
        for i in rows:
            V[i, k, 1:] *= 1 - .0055 / r
        V = V.reshape(-1, 3)
    _out(b, 'tyre', V, F, 32)
    # barrel + lip
    lip = [(h * .76, rr * .985), (h * .84, rr * 1.0), (h * .83, rr * .965), (h * .70, rr * .945), (h * .40, rr * .91), (-h * .72, rr * .93)]
    V, F = lathe(lip, seg)
    _in(b, 'rim', V, F, 40)
    # brake disc, hub, caliper
    dx = -h * .02
    V, F = lathe([(dx - .012, disc), (dx + .012, disc), (dx + .012, disc * .58), (dx + .035, disc * .55), (dx + .035, .001)], seg // 2)
    _face(b, 'chrome', V, F, 30)
    if q == 2:
        V, F = lathe([(dx - .02, disc * 1.05), (dx - .021, .02)], seg // 2); _face(b, 'black', V, F, 30)
        pts = [(dx, disc * .86 * math.cos(t), disc * .86 * math.sin(t)) for t in np.linspace(rad(-28), rad(28), 7)]
        V, F = sweep(pts, (1, 0, 0), [(-.036, -.03), (.036, -.03), (.036, .024), (.024, .034), (-.024, .034), (-.036, .024)])
        b.mesh('black', V, F, 40)
    # spokes
    face = h * style.get('face', .60); dish = style.get('dish', .018); n = style['n']
    R1 = rr * .955; R0 = style.get('hub', .055)
    rows = 7 if q == 2 else 4
    for k in range(n):
        for sp in style['spokes']:
            a0, a1, w0, w1 = sp[:4]; dep = sp[4] if len(sp) > 4 else .032; m = sp[5] if len(sp) > 5 else 'rim'
            V = []
            for t in np.linspace(0, 1, rows):
                rrad = lerp(R0 * .7, R1, t); a = 2 * math.pi * k / n + rad(lerp(a0, a1, t ** style.get('bend', 1.0)))
                ww = lerp(w0, w1, t) / 2
                xf = face - dish * math.sin(math.pi * min(1, t * 1.02)) ** 1.0 + (h * .76 - face) * t ** 5 - .012 * (1 - t) ** 3
                cd, sd = math.cos(a), math.sin(a)
                sec = [(-ww, -dep), (-ww * 1.0, -.007), (-ww * .72, 0), (ww * .72, 0), (ww, -.007), (ww, -dep)]
                for u, x in sec:
                    V.append((xf + x, rrad * cd - u * sd, rrad * sd + u * cd))
            V = A(V); F = grid_faces(rows, 6)
            f = F[2]
            if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])[0] < 0:
                F = [z[::-1] for z in F]
            b.mesh(m, V, F, 35)
    # hub
    hx = face - .012
    V, F = lathe([(hx - .03, R0 * 1.12), (hx - .004, R0 * 1.02), (hx + .001, R0 * .86), (hx - .006, R0 * .6), (hx + .004, R0 * .56), (hx + .007, R0 * .42), (hx + .008, .001)], 24 if q == 2 else 12)
    _face(b, 'rim', V, F, 35)
    if q == 2:
        for k in range(5):
            a = 2 * math.pi * (k + .5) / 5
            V, F = lathe([(hx - .012, .008), (hx + .001, .008), (hx + .001, .001)], 6)
            V = V + A([0, R0 * .8 * math.cos(a), R0 * .8 * math.sin(a)]); _face(b, 'chrome', V, F, 30)
    return b


def _orient(b, mat, V, F, ang, f):
    s = 0
    for q in F:
        n = np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]]); s += n @ f(V[list(q)].mean(0))
    b.mesh(mat, V, F if s > 0 else [q[::-1] for q in F], ang)


def _out(b, m, V, F, ang): _orient(b, m, V, F, ang, lambda p: p * A([0, 1, 1]))
def _in(b, m, V, F, ang): _orient(b, m, V, F, ang, lambda p: -p * A([0, 1, 1]))
def _face(b, m, V, F, ang): _orient(b, m, V, F, ang, lambda p: A([1., 0, 0]))


# ------------------------------------------------------------------ the cars
WHEELS = {
    'bmw3': dict(n=5, hub=.050, face=.62, dish=.012, spokes=[(-9, -17, .036, .024), (9, 17, .036, .024)]),
    'cclass': dict(n=5, hub=.052, face=.60, dish=.016, spokes=[(-6, -13, .040, .030), (7, 14, .040, .030), (36, 36, .018, .016, .028)]),
    'golf': dict(n=5, hub=.050, face=.58, dish=.010, spokes=[(-3, -19, .052, .026), (3, 19, .052, .026)]),
    'octavia': dict(n=5, hub=.050, face=.60, dish=.012, spokes=[(0, 0, .060, .072), (30, 42, .020, .022, .03)]),
    'suv': dict(n=5, hub=.055, face=.64, dish=.012, spokes=[(-11, -16, .038, .030), (11, 16, .038, .030)]),
    'van': dict(n=8, hub=.085, face=.30, dish=.02, spokes=[(0, 0, .055, .070, .02)]),
    'bus': dict(n=10, hub=.150, face=.10, dish=.03, spokes=[(0, 0, .085, .130, .02)]),
}


def bmw3(q, lod):
    c = Car('bmw3', q, lod, L=4.709, W=1.823, H=1.442, wb=2.851, fo=.80, rw=.332, rr=.243, tw=.228, tx=.796, ra=.362, flare=.007, wellx=.50,
            nf=26, ns=70, nr=22, ndeck=14, gh=.5,
            wm=curve((.6, .985), (2.4, 1.0), (3.6, 1.0), (4.3, .975)),
            capf=(0, .72, 3.2, 2.0), capr=(4.709, .60, 3.4, 2.0),
            levels=[Lv([(1, .19, .11)], (.18, .08), (.25, .13)),
                    Lv([(1, .265, .040)], (.235, .012), (.34, .055), .25),
                    Lv([(.8, .37, .008), (2.2, .40, .012), (3.65, .44, .006)], (.40, .0), (.455, .012), .16),
                    Lv([(.8, .56, .018), (2.2, .57, .040), (3.65, .60, .016)], (.52, .006), (.62, .004), .45),
                    Lv([(.8, .77, .010), (2.2, .815, .020), (3.65, .855, .014), (4.6, .86, .01)], (.66, .008), (.78, .026), .3),
                    Lv([(.8, .815, .003), (2.2, .862, .000), (3.65, .905, .0), (4.6, .925, .0)], (.715, .016), (.90, .004), .12),
                    Lv([(.8, .858, .022), (1.5, .915, .021), (3.65, .970, .021), (4.5, .990, .02)], (.755, .034), (1.025, .008), .35),
                    Lv([(1, 1, .068)], (1, .070), (1, .03), .42)],
            zc=curve((.07, .805), (.3, .872), (.8, .940), (1.3, 1.005), (4.0, 1.09), (4.4, 1.085), (4.66, 1.082)),
            ze=curve((.07, .772), (.35, .818), (.8, .888), (1.5, .942), (2.5, .962), (3.65, 1.005), (4.3, 1.035), (4.6, 1.052)), dp=2.4,
            bump=lambda x, d: .013 * np.exp(-((x - lerp(.40, .66, np.clip(d / 1.3, 0, 1))) / .05) ** 2) * sstep(.12, .4, d) * (1 - sstep(1.1, 1.35, d))
            + .010 * np.exp(-((d - 4.66) / .06) ** 2),
            gbx=curve((1.5, .762), (2.4, .805), (3.5, .775), (4.0, .69)), gbf=(1.28, .27, 4, 1.7), gbr=(4.05, .25, 3.6, 1.7),
            rx=curve((2.2, .555), (2.8, .595), (3.4, .53)), rrf=(2.05, .18, 4, 1.7), rrr=(3.48, .16, 3.6, 1.7),
            rz=curve((2.05, 1.392), (2.3, 1.428), (2.65, 1.442), (3.0, 1.430), (3.48, 1.362)), rcrown=lambda d: .045 + 0 * d, bulge=(.03, .022, .025))
    b = c.bin('half')
    c.windows([(('A', -.045), .045), (('A', -.050), .82, .10), (2.62, .905, .3), (('C', -.12), .83, .13), (('C', -.17), .34, .07), (('C', -.23), .085, .04)],
              pillars=[(2.60, 2.655, .085)])
    c.arches()
    # nose
    kid = rpoly([(.018, .735), (.10, .752), (.33, .748), (.405, .690), (.365, .560), (.29, .528), (.055, .528), (.018, .56)], .03)
    c.cut('kidf', 'wrap', kid, ('raise', .010, 'chrome'), lod='rim', surf=LOW, where=is_front)
    ki = kid.buffer(-.010)
    c.cut('kid', 'wrap', ki, ('recess', .045, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front, on=('kidf',))
    c.slats(b, ki, 'chrome', True, 9, .006, .022, -.024)
    hl = rpoly([(.432, .628, .02), (.440, .735, .02), (.62, .762, .2), (.88, .788, .1), (1.07, .805, .012), (1.03, .735, .05), (.88, .668, .08), (.70, .632, .05), (.655, .618, .02), (.625, .634, .02)], .03)
    headlamp(c, b, hl, [(.560, .690), (.745, .706)], .019)
    c.bar(b, 'light_head', smooth_path([(.462, .642), (.474, .722), (.615, .744)], .02), .008, .012, -.016)
    c.bar(b, 'light_head', smooth_path([(.640, .645), (.660, .742), (.86, .770)], .02), .008, .012, -.016)
    c.bar(b, 'chrome', [(.50, .650), (.62, .656)], .006, .006, -.02); c.bar(b, 'chrome', [(.68, .655), (.84, .680)], .006, .006, -.02)
    c.bar(b, 'light_ind_R', [(.90, .725), (.99, .765)], .009, .008, -.014)
    low = rpoly([(-.5, .225), (.56, .225), (.610, .265), (.520, .365), (.44, .380), (-.5, .380)], .03)
    c.cut('intake', 'wrap', low, ('recess', .05, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front)
    c.slats(b, low, 'black', False, 4, .012, .03, -.040)
    c.cut('curtain', 'wrap', rpoly([(.74, .245), (.90, .275), (.975, .475), (.925, .500), (.83, .40), (.70, .345)], .03), ('recess', .04, 'black', 'black'), lod='black', surf=LOW, where=is_front)
    c.gap(smooth_path([(1.072, .803), (1.12, .74), (1.15, .60), (1.15, .40)], .05), 'wrap', surf=LOW, where=lambda Q, N: Q[:, TAU_] < 1.5)
    # tail
    tl = rpoly([(.335, .872, .02), (.325, .950, .02), (.60, .980, .1), (.90, .998, .05), (1.16, .975, .03), (1.12, .900, .05), (.90, .845, .03), (.80, .812, .04), (.665, .805, .04), (.60, .862, .03)], .03)
    taillamp(c, tl)
    c.cut('tl_l', 'rwrap', rpoly([(.365, .902), (.365, .914), (.60, .940), (.88, .957), (1.09, .944), (1.085, .928), (.88, .938), (.70, .920), (.697, .835), (.678, .835), (.680, .918), (.60, .922)], .005), ('raise', .004, 'light_brake'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_i', 'rwrap', rpoly([(.73, .850), (.73, .866), (.90, .884), (.89, .864)], .006), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_r', 'rwrap', rpoly([(.42, .882), (.42, .893), (.585, .903), (.585, .882)], .004), ('raise', .003, 'light_rev'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('dif', 'rwrap', rpoly([(-1, .10), (.74, .10), (.72, .33), (.60, .39), (-1, .39)], .03), ('recess', .018, 'black', 'black'), lod='black', surf=LOW, where=is_rear)
    c.cut('refl', 'rwrap', rpoly([(.80, .40), (.815, .53), (.835, .53), (.832, .415), (.93, .425), (.92, .405)], .005), ('raise', .003, 'light_tail'), lod=None, surf=LOW, where=is_rear)
    c.pipe(b, .56, 4.60, .305, .045, .14)
    c.cut('ppock', 'rwrap', rpoly([(-1, .665), (.30, .665), (.325, .80), (-1, .80)], .03), ('recess', .012, 'paint', 'paint'), lod=None, surf=LOW, where=is_rear)
    c.gap(smooth_path([(0, .590), (.52, .595), (.605, .65), (.622, 1.0), (.622, 1.07)], .05), 'rwrap', on=('paint', 'tail'))
    c.gap(smooth_path([(1.05, .87), (1.10, .72), (1.12, .60)], .05), 'rwrap', where=lambda Q, N: Q[:, TAU_] > 1.5)
    doors(c, 1.52, 2.63, 3.46, sill=.30, q=[(3.24, .56), (3.24, .70), (3.40, .88)])
    c.handle(b, 2.36, .850, slope=.03); c.handle(b, 3.30, .880, slope=.03)
    hood(c, x0=.62, x1=.79, d0=.10, d1=1.27)
    bootlid(c, .66, 3.99, 4.66)
    skirt(c)
    c.door_mirror(b, 1.70, 1.045, hero=not lod)
    c.plate(b, .448, off=.012); c.plate(b, .735, True, off=.002, tilt=4)
    c.badge(.782, .036, 'quad'); c.badge(.955, .038, 'quad', True)
    c.wipers(b); c.fin(3.02)
    return c


def cclass(q, lod):
    c = Car('cclass', q, lod, L=4.751, W=1.816, H=1.438, wb=2.865, fo=.835, rw=.335, rr=.248, tw=.228, tx=.792, ra=.364, flare=.007, wellx=.50,
            nf=26, ns=70, nr=22, ndeck=14, gh=.5,
            wm=curve((.6, .985), (2.4, 1.0), (3.6, 1.0), (4.3, .970)),
            capf=(0, .78, 2.9, 2.0), capr=(4.751, .66, 3.0, 2.0),
            levels=[Lv([(1, .19, .11)], (.18, .08), (.25, .13)),
                    Lv([(1, .265, .040)], (.235, .010), (.33, .055), .25),
                    Lv([(.8, .36, .010), (2.2, .385, .010), (3.65, .44, .008)], (.37, .0), (.44, .006), .3),
                    Lv([(.8, .55, .014), (2.2, .56, .034), (3.65, .60, .014)], (.52, .002), (.62, .004), .5),
                    Lv([(.8, .76, .004), (2.2, .78, .010), (3.65, .80, .004), (4.6, .82, .01)], (.66, .012), (.78, .018), .5),
                    Lv([(.8, .845, .004), (2.2, .885, .002), (3.65, .915, .0), (4.6, .90, .0)], (.72, .028), (.895, .010), .16),
                    Lv([(.8, .872, .024), (1.5, .915, .022), (3.65, .962, .026), (4.5, .955, .03)], (.755, .052), (1.000, .012), .35),
                    Lv([(1, 1, .072)], (1, .095), (1, .038), .42)],
            zc=curve((.07, .800), (.3, .872), (.8, .945), (1.4, 1.010), (4.0, 1.085), (4.4, 1.065), (4.70, 1.050)),
            ze=curve((.07, .765), (.35, .815), (.8, .892), (1.5, .942), (2.5, .965), (3.65, .995), (4.3, 1.000), (4.65, 1.018)), dp=2.3,
            bump=lambda x, d: .015 * np.exp(-((x - lerp(.22, .36, np.clip(d / 1.3, 0, 1))) / .05) ** 2) * sstep(.12, .4, d) * (1 - sstep(1.1, 1.38, d))
            + .008 * np.exp(-((d - 4.70) / .06) ** 2),
            gbx=curve((1.5, .755), (2.4, .800), (3.5, .765), (4.1, .68)), gbf=(1.36, .27, 4, 1.7), gbr=(4.12, .27, 3.4, 1.7),
            rx=curve((2.2, .55), (2.8, .590), (3.5, .52)), rrf=(2.12, .18, 4, 1.7), rrr=(3.52, .17, 3.4, 1.7),
            rz=curve((2.12, 1.392), (2.35, 1.424), (2.70, 1.438), (3.05, 1.424), (3.52, 1.345)), rcrown=lambda d: .045 + 0 * d, bulge=(.03, .022, .028))
    b = c.bin('half')
    c.windows([(('A', -.045), .045), (('A', -.050), .82, .12), (2.70, .915, .35), (('C', -.10), .80, .22), (('C', -.13), .42, .10), (('C', -.22), .085, .05)],
              pillars=[(2.67, 2.72, .085)], trim_mat='chrome')
    c.arches()
    gr = rpoly([(-1, .735), (.315, .728), (.365, .700), (.445, .525), (.415, .480), (-1, .470)], .035)
    c.cut('grf', 'wrap', gr, ('raise', .010, 'chrome'), lod='rim', surf=LOW, where=is_front)
    gi = gr.buffer(-.011)
    c.cut('gri', 'wrap', gi, ('recess', .035, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front, on=('grf',))
    c.studs(b, gi, 'chrome', .046, .026, .0115, -.026)
    c.bar(b, 'chrome', [(.10, .604), (.395, .604)], .020, .016, -.014, round_=True)
    hl = rpoly([(.475, .640, .02), (.440, .728, .03), (.66, .764, .2), (.90, .806, .1), (1.12, .845, .012), (1.09, .760, .05), (.96, .690, .08), (.80, .672, .08), (.64, .640, .06)], .03)
    headlamp(c, b, hl, [(.665, .694), (.835, .722)], .020)
    c.bar(b, 'light_head', smooth_path([(.482, .690), (.485, .722), (.68, .750), (.88, .786), (1.05, .822)], .02), .010, .012, -.014)
    c.bar(b, 'chrome', [(.55, .665), (.75, .672), (.95, .716)], .006, .008, -.02)
    c.bar(b, 'light_ind_R', [(.93, .755), (1.05, .795)], .008, .008, -.016)
    low = rpoly([(-.5, .220), (.62, .220), (.66, .265), (.56, .335), (-.5, .335)], .025)
    c.cut('intake', 'wrap', low, ('recess', .05, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front)
    c.slats(b, low, 'black', False, 3, .012, .03, -.040)
    c.cut('lipb', 'wrap', rpoly([(-1, .202), (.95, .205), (.95, .214), (-1, .211)], .002), ('raise', .006, 'chrome'), lod=None, surf=LOW, where=is_front)
    c.cut('curtain', 'wrap', rpoly([(.73, .250), (.93, .265), (1.02, .30), (1.01, .505), (.95, .530), (.86, .435), (.70, .365)], .035), ('recess', .045, 'black', 'black'), lod='black', surf=LOW, where=is_front)
    c.bar(b, 'black', [(.76, .335), (1.0, .375)], .010, .035, -.040); c.bar(b, 'black', [(.80, .29), (1.0, .32)], .010, .035, -.040)
    c.gap(smooth_path([(1.125, .843), (1.16, .74), (1.18, .60), (1.18, .40)], .05), 'wrap', surf=LOW, where=lambda Q, N: Q[:, TAU_] < 1.5)
    # tail: two-piece, pointed towards the badge
    tl = rpoly([(.335, .885, .03), (.40, .940, .04), (.70, .958, .1), (.98, .962, .05), (1.24, .930, .02), (1.18, .865, .05), (.98, .800, .06), (.74, .790, .06), (.60, .830, .05)], .03)
    taillamp(c, tl)
    for z0, z1 in ((.915, .928), (.868, .880)):
        c.cut('tl_l', 'rwrap', rpoly([(.40, z0), (.42, z1), (.70, z1 + .010), (.98, z1 + .008), (1.13, z1 - .004), (1.12, z0 - .004), (.98, z0 + .006), (.70, z0 + .008)], .004), ('raise', .004, 'light_brake'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_i', 'rwrap', rpoly([(.72, .812), (.72, .834), (.98, .842), (.97, .820)], .006), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_r', 'rwrap', rpoly([(.50, .888), (.50, .902), (.605, .906), (.605, .888)], .004), ('raise', .003, 'light_rev'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('dif', 'rwrap', rpoly([(-1, .10), (.85, .10), (.83, .32), (.72, .385), (-1, .385)], .03), ('recess', .018, 'black', 'black'), lod='black', surf=LOW, where=is_rear)
    c.cut('ex', 'rwrap', rpoly([(.44, .285), (.45, .355), (.70, .355), (.74, .285)], .02), ('raise', .012, 'chrome'), lod='rim', surf=LOW, where=is_rear, on=('dif',))
    c.cut('exi', 'rwrap', rpoly([(.44, .285), (.45, .355), (.70, .355), (.74, .285)], .02).buffer(-.010), ('recess', .05, 'black', 'black', (0, -1, 0)), lod=None, surf=LOW, where=is_rear, on=('ex',))
    c.cut('exb', 'rwrap', rpoly([(-1, .315), (.43, .315), (.43, .328), (-1, .328)], .002), ('raise', .008, 'chrome'), lod=None, surf=LOW, where=is_rear, on=('dif',))
    c.cut('refl', 'rwrap', rpoly([(.78, .455), (.78, .470), (1.0, .490), (1.0, .475)], .005), ('raise', .003, 'light_tail'), lod=None, surf=LOW, where=is_rear)
    c.cut('ppock', 'rwrap', rpoly([(-1, .655), (.30, .655), (.33, .79), (-1, .79)], .03), ('recess', .012, 'paint', 'paint'), lod=None, surf=LOW, where=is_rear)
    c.gap(smooth_path([(0, .580), (.50, .585), (.60, .64), (.632, 1.0), (.632, 1.05)], .06), 'rwrap', on=('paint', 'tail'))
    c.gap(smooth_path([(1.10, .82), (1.15, .72), (1.17, .60)], .05), 'rwrap', where=lambda Q, N: Q[:, TAU_] > 1.5)
    doors(c, 1.58, 2.69, 3.50, sill=.30, q=[(3.30, .56), (3.30, .70), (3.46, .88)])
    c.handle(b, 2.43, .832, slope=.02, l=.20); c.handle(b, 3.34, .850, slope=.02, l=.20)
    hood(c, x0=.60, x1=.785, d0=.10, d1=1.35)
    bootlid(c, .65, 4.06, 4.70)
    skirt(c)
    c.door_mirror(b, 1.77, 1.040, hero=not lod, w=.20, h=.125)
    c.plate(b, .405, off=.012); c.plate(b, .725, True, off=.002, tilt=4)
    c.badge(.604, .088, 'tri', off=-.004); c.badge(.925, .042, 'tri', True)
    c.wipers(b); c.fin(3.10)
    return c


def golf(q, lod):
    c = Car('golf', q, lod, L=4.284, W=1.785, H=1.456, wb=2.636, fo=.865, rw=.327, rr=.232, tw=.220, tx=.780, ra=.356, flare=.007, wellx=.49,
            nf=26, ns=64, nr=22, ndeck=14, gh=.5,
            wm=curve((.6, .985), (2.2, 1.0), (3.3, 1.0), (3.9, .985)),
            capf=(0, .72, 3.0, 2.0), capr=(4.284, .52, 3.6, 2.0),
            levels=[Lv([(1, .19, .11)], (.19, .08), (.24, .12)),
                    Lv([(1, .265, .035)], (.235, .010), (.33, .050), .25),
                    Lv([(.8, .36, .006), (2.1, .375, .008), (3.4, .40, .006)], (.38, .0), (.46, .0), .2),
                    Lv([(.8, .54, .016), (2.1, .55, .032), (3.4, .56, .016)], (.53, .004), (.60, .004), .45),
                    Lv([(.8, .775, .008), (2.1, .805, .016), (3.4, .830, .012), (4.1, .84, .012)], (.63, .010), (.79, .022), .3),
                    Lv([(.8, .815, .002), (2.1, .848, .000), (3.4, .872, .0), (4.1, .885, .0)], (.685, .022), (.87, .014), .08),
                    Lv([(.8, .845, .022), (1.4, .895, .021), (3.4, .945, .026), (4.1, .960, .03)], (.715, .040), (.965, .030), .35),
                    Lv([(1, 1, .070)], (1, .075), (1, .045), .42)],
            zc=curve((.07, .768), (.3, .845), (.8, .930), (1.1, .975), (2.5, .98), (4.2, 1.005)),
            ze=curve((.07, .735), (.35, .790), (.8, .872), (1.3, .920), (2.5, .950), (3.4, .975), (4.2, 1.000)), dp=2.4,
            bump=lambda x, d: .010 * np.exp(-((x - lerp(.44, .62, np.clip(d / 1.1, 0, 1))) / .045) ** 2) * sstep(.12, .35, d) * (1 - sstep(.9, 1.15, d)),
            gbx=curve((1.35, .745), (2.2, .785), (3.3, .765), (3.9, .72)), gbf=(1.06, .28, 4, 1.7), gbr=(4.205, .30, 4.0, 1.8),
            rx=curve((2.0, .55), (2.6, .590), (3.6, .545)), rrf=(1.78, .18, 4, 1.7), rrr=(3.76, .20, 4.0, 1.7),
            rz=curve((1.78, 1.392), (2.05, 1.434), (2.45, 1.456), (2.95, 1.444), (3.4, 1.410), (3.76, 1.368)), rcrown=lambda d: .045 + 0 * d, bulge=(.03, .020, .030))
    b = c.bin('half')
    c.windows([(('A', -.045), .045), (('A', -.050), .83, .10), (2.45, .91, .3), (3.12, .865, .10), (3.30, .50, .15), (3.40, .20, .035), (3.05, .075, .1)],
              pillars=[(2.41, 2.45, .080)], rw=(.78, .22, .90))
    c.arches()
    # slim lamps joined by the light bar
    slot = rpoly([(-1, .632), (.40, .632), (.47, .660), (.455, .690), (-1, .690)], .012)
    c.cut('slot', 'wrap', slot, ('recess', .02, 'black', 'black'), lod='black', surf=LOW, where=is_front)
    c.bar(b, 'light_head', [(.085, .690), (.47, .690)], .009, .010, -.006, round_=True)
    c.bar(b, 'chrome', [(.085, .660), (.44, .662)], .010, .012, -.014, round_=True)
    hl = rpoly([(.462, .606, .03), (.476, .702, .015), (.66, .718, .2), (.88, .755, .1), (1.03, .790, .012), (1.02, .720, .05), (.93, .640, .08), (.78, .598, .06), (.60, .585, .06)], .03)
    headlamp(c, b, hl, [(.590, .658), (.755, .672)], .019)
    c.bar(b, 'light_head', smooth_path([(.485, .690), (.66, .706), (.86, .738), (1.0, .772)], .02), .007, .012, -.012)
    c.bar(b, 'light_head', smooth_path([(.492, .655), (.505, .618), (.62, .605), (.78, .618), (.90, .655)], .03), .008, .012, -.014)
    c.bar(b, 'light_ind_R', [(.88, .700), (.98, .735)], .009, .008, -.016)
    low = rpoly([(-.5, .225), (.70, .225), (.735, .265), (.60, .470), (.54, .500), (-.5, .500)], .03)
    c.cut('intake', 'wrap', low, ('recess', .045, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front)
    c.slats(b, low, 'black', False, 7, .013, .034, -.040)
    c.cut('curtain', 'wrap', rpoly([(.80, .250), (.94, .275), (.985, .475), (.955, .490), (.915, .345), (.785, .290)], .02), ('recess', .03, 'black', 'black'), lod='black', surf=LOW, where=is_front)
    c.gap(smooth_path([(1.034, .786), (1.10, .72), (1.13, .60), (1.13, .40)], .05), 'wrap', surf=LOW, where=lambda Q, N: Q[:, TAU_] < 1.5)
    # tail lamps
    tl = rpoly([(.300, .868, .02), (.315, .930, .02), (.60, .945, .1), (.85, .952, .05), (1.06, .940, .02), (1.02, .850, .05), (.90, .800, .05), (.70, .792, .05), (.60, .830, .03)], .03)
    taillamp(c, tl)
    c.cut('tl_l', 'rwrap', rpoly([(.330, .902), (.335, .914), (.60, .928), (.85, .935), (.98, .928), (.955, .845), (.88, .818), (.70, .810), (.70, .824), (.87, .831), (.938, .855), (.955, .914), (.85, .921), (.60, .914)], .004), ('raise', .004, 'light_brake'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_i', 'rwrap', rpoly([(.66, .872), (.66, .886), (.90, .893), (.89, .878)], .005), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_r', 'rwrap', rpoly([(.40, .880), (.40, .893), (.575, .900), (.575, .880)], .004), ('raise', .003, 'light_rev'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('dif', 'rwrap', rpoly([(-1, .10), (.82, .10), (.80, .31), (.68, .37), (-1, .37)], .03), ('recess', .015, 'black', 'black'), lod='black', surf=LOW, where=is_rear)
    c.cut('exb', 'rwrap', rpoly([(-1, .335), (.62, .335), (.70, .318), (.70, .330), (.63, .350), (-1, .350)], .003), ('raise', .010, 'chrome'), lod=None, surf=LOW, where=is_rear, on=('dif',))
    c.cut('refl', 'rwrap', rpoly([(.58, .425), (.58, .440), (.86, .450), (.86, .435)], .005), ('raise', .003, 'light_tail'), lod=None, surf=LOW, where=is_rear)
    c.cut('ppock', 'rwrap', rpoly([(-1, .635), (.29, .635), (.33, .775), (-1, .775)], .03), ('recess', .012, 'paint', 'paint'), lod=None, surf=LOW, where=is_rear)
    c.gap(smooth_path([(0, .560), (.50, .560), (.58, .62), (.615, .95), (.615, 1.02)], .06), 'rwrap', on=('paint', 'tail'))
    doors(c, 1.34, 2.43, 3.22, sill=.30, q=[(2.99, .56), (2.99, .70), (3.14, .86)])
    c.handle(b, 2.17, .838, slope=.02); c.handle(b, 2.98, .858, slope=.02)
    hood(c, x0=.60, x1=.775, d0=.10, d1=1.06)
    skirt(c)
    spoiler(c, 3.72, .12, .56)
    c.door_mirror(b, 1.50, 1.020, hero=not lod, w=.20, h=.130)
    c.plate(b, .455, off=.014); c.plate(b, .705, True, off=.002, tilt=6)
    c.badge(.690, .062, 'vee', off=.002); c.badge(.875, .058, 'vee', True)
    c.wipers(b); c.fin(3.35)
    return c


def octavia(q, lod):
    c = Car('octavia', q, lod, L=4.689, W=1.825, H=1.468, wb=2.686, fo=.90, rw=.330, rr=.238, tw=.215, tx=.792, ra=.358, flare=.007, wellx=.49,
            nf=26, ns=70, nr=22, ndeck=14, gh=.5,
            wm=curve((.6, .985), (2.2, 1.0), (3.6, 1.0), (4.3, .98)),
            capf=(0, .72, 3.2, 2.0), capr=(4.689, .52, 3.6, 2.0),
            levels=[Lv([(1, .19, .11)], (.19, .08), (.24, .12)),
                    Lv([(1, .265, .035)], (.235, .010), (.33, .050), .25),
                    Lv([(.8, .36, .006), (2.1, .375, .010), (3.4, .42, .006)], (.38, .0), (.46, .0), .16),
                    Lv([(.8, .54, .016), (2.1, .55, .034), (3.4, .58, .016)], (.53, .004), (.60, .004), .45),
                    Lv([(.8, .785, .008), (2.1, .810, .018), (3.6, .840, .012), (4.5, .85, .012)], (.67, .008), (.79, .022), .3),
                    Lv([(.8, .825, .002), (2.1, .855, .000), (3.6, .885, .0), (4.5, .90, .0)], (.735, .018), (.89, .014), .08),
                    Lv([(.8, .858, .022), (1.4, .905, .021), (3.6, .955, .026), (4.5, .970, .03)], (.770, .036), (.985, .030), .35),
                    Lv([(1, 1, .070)], (1, .072), (1, .045), .42)],
            zc=curve((.07, .820), (.3, .878), (.8, .945), (1.15, .990), (2.5, .99), (4.6, 1.015)),
            ze=curve((.07, .787), (.35, .825), (.8, .885), (1.3, .930), (2.5, .958), (3.6, .985), (4.6, 1.008)), dp=2.6,
            bump=lambda x, d: .014 * np.exp(-((x - lerp(.40, .60, np.clip(d / 1.1, 0, 1))) / .04) ** 2) * sstep(.10, .3, d) * (1 - sstep(.95, 1.2, d)),
            gbx=curve((1.35, .755), (2.2, .795), (3.6, .775), (4.3, .73)), gbf=(1.12, .28, 4, 1.7), gbr=(4.61, .30, 4.0, 1.8),
            rx=curve((2.0, .555), (2.6, .60), (4.0, .565)), rrf=(1.84, .18, 4, 1.7), rrr=(4.22, .20, 4.0, 1.7),
            rz=curve((1.84, 1.392), (2.1, 1.432), (2.5, 1.450), (3.2, 1.442), (3.9, 1.412), (4.22, 1.385)), rcrown=lambda d: .045 + 0 * d, bulge=(.03, .020, .030))
    b = c.bin('half')
    c.windows([(('A', -.045), .045), (('A', -.050), .83, .10), (2.6, .91, .3), (('C', -.13), .84, .06), (('C', -.13), .60, .06), (('C', -.18), .16, .05), (3.4, .06, .1)],
              pillars=[(2.47, 2.51, .080), (3.42, 3.36, .06)], rw=(.78, .20, .90), trim_mat='chrome')
    c.arches()
    gr = rpoly([(-1, .757), (.33, .752), (.405, .722), (.395, .660), (.31, .525), (-1, .515)], .02)
    c.cut('grf', 'wrap', gr, ('raise', .010, 'chrome'), lod='rim', surf=LOW, where=is_front)
    c.cut('gri', 'wrap', gr.buffer(-.014), ('recess', .035, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front, on=('grf',))
    c.slats(b, gr.buffer(-.014).intersection(box(0, 0, 1, 1)), 'black', True, 11, .012, .030, -.034)
    hl = rpoly([(.425, .640, .02), (.432, .742, .02), (.66, .765, .2), (.88, .792, .1), (1.05, .812, .012), (1.02, .735, .05), (.90, .665, .05), (.72, .630, .04), (.55, .628, .03)], .03)
    headlamp(c, b, hl, [(.560, .690), (.735, .705)], .019)
    c.bar(b, 'light_head', smooth_path([(.450, .652), (.600, .648), (.66, .672)], .02), .008, .012, -.014); c.bar(b, 'light_head', smooth_path([(.690, .655), (.80, .665), (.94, .725)], .02), .008, .012, -.014)
    c.bar(b, 'light_ind_R', [(.60, .750), (.95, .788)], .008, .008, -.014)
    low = rpoly([(-.5, .225), (.60, .225), (.66, .265), (.58, .375), (-.5, .385)], .03)
    c.cut('intake', 'wrap', low, ('recess', .045, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front)
    c.slats(b, low, 'black', False, 4, .013, .034, -.040)
    c.cut('curtain', 'wrap', rpoly([(.74, .260), (.94, .275), (.98, .44), (.80, .385)], .025), ('recess', .03, 'black', 'black'), lod='black', surf=LOW, where=is_front)
    tl = rpoly([(.330, .850, .02), (.350, .945, .02), (.60, .962, .1), (.85, .970, .05), (1.12, .945, .02), (1.00, .890, .03), (.95, .800, .05), (.70, .770, .05), (.60, .820, .03)], .03)
    taillamp(c, tl)
    c.cut('tl_l', 'rwrap', rpoly([(.37, .925), (.60, .944), (.85, .952), (1.02, .938), (.95, .925), (.90, .82), (.70, .788), (.70, .803), (.885, .832), (.925, .928), (.85, .936), (.60, .929), (.37, .910)], .004), ('raise', .004, 'light_brake'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_i', 'rwrap', rpoly([(.66, .865), (.66, .882), (.88, .895), (.87, .876)], .005), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_r', 'rwrap', rpoly([(.40, .872), (.40, .888), (.575, .897), (.575, .878)], .004), ('raise', .003, 'light_rev'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('dif', 'rwrap', rpoly([(-1, .10), (.82, .10), (.80, .31), (.68, .37), (-1, .37)], .03), ('recess', .015, 'black', 'black'), lod='black', surf=LOW, where=is_rear)
    c.cut('ppock', 'rwrap', rpoly([(-1, .625), (.30, .625), (.34, .775), (-1, .775)], .03), ('recess', .012, 'paint', 'paint'), lod=None, surf=LOW, where=is_rear)
    c.gap(smooth_path([(0, .545), (.52, .545), (.60, .61), (.625, .95), (.625, 1.03)], .06), 'rwrap', on=('paint', 'tail'))
    doors(c, 1.40, 2.49, 3.36, sill=.30, q=[(3.08, .56), (3.08, .70), (3.24, .87)])
    c.handle(b, 2.22, .845, slope=.02); c.handle(b, 3.06, .868, slope=.02)
    hood(c, x0=.60, x1=.785, d0=.10, d1=1.12); skirt(c); spoiler(c, 4.19, .10, .57)
    rails(c, b, 2.15, 4.05, .565)
    c.door_mirror(b, 1.56, 1.030, w=.20, h=.130)
    c.plate(b, .450, off=.014); c.plate(b, .705, True, off=.002, tilt=6)
    c.badge(.800, .036); c.badge(.875, .030, '', True)
    c.wipers(b); c.fin(3.75)
    return c


def suv(q, lod):
    c = Car('suv', q, lod, L=4.72, W=1.885, H=1.64, wb=2.864, fo=.86, rw=.372, rr=.255, tw=.245, tx=.808, ra=.405, flare=.010, wellx=.50,
            nf=26, ns=70, nr=22, ndeck=14, gh=.55, clad=True,
            wm=curve((.6, .985), (2.2, 1.0), (3.6, 1.0), (4.3, .98)),
            capf=(0, .70, 3.3, 2.0), capr=(4.72, .52, 3.6, 2.0),
            levels=[Lv([(1, .25, .11)], (.23, .08), (.30, .12)),
                    Lv([(1, .335, .035)], (.29, .010), (.40, .050), .25),
                    Lv([(.8, .45, .006), (2.1, .47, .012), (3.6, .52, .006)], (.48, .0), (.55, .0), .16),
                    Lv([(.8, .66, .016), (2.1, .67, .038), (3.6, .70, .016)], (.64, .004), (.70, .004), .45),
                    Lv([(.8, .910, .008), (2.1, .930, .018), (3.6, .960, .012), (4.5, .97, .012)], (.80, .008), (.92, .022), .3),
                    Lv([(.8, .950, .002), (2.1, .985, .000), (3.6, 1.015, .0), (4.5, 1.03, .0)], (.870, .018), (1.02, .014), .08),
                    Lv([(.8, .985, .022), (1.4, 1.035, .021), (3.6, 1.085, .026), (4.5, 1.10, .03)], (.910, .036), (1.10, .030), .35),
                    Lv([(1, 1, .070)], (1, .072), (1, .045), .42)],
            zc=curve((.07, .965), (.3, 1.020), (.8, 1.080), (1.2, 1.115), (2.5, 1.12), (4.6, 1.14)),
            ze=curve((.07, .930), (.35, .965), (.8, 1.015), (1.3, 1.060), (2.5, 1.090), (3.6, 1.115), (4.6, 1.135)), dp=2.6,
            bump=lambda x, d: .014 * np.exp(-((x - lerp(.42, .64, np.clip(d / 1.1, 0, 1))) / .05) ** 2) * sstep(.10, .3, d) * (1 - sstep(.95, 1.2, d)),
            gbx=curve((1.4, .775), (2.3, .820), (3.6, .800), (4.3, .75)), gbf=(1.18, .28, 4, 1.7), gbr=(4.62, .30, 4.0, 1.8),
            rx=curve((2.1, .585), (2.7, .63), (4.0, .595)), rrf=(1.86, .18, 4, 1.7), rrr=(4.22, .20, 4.0, 1.7),
            rz=curve((1.86, 1.560), (2.15, 1.605), (2.6, 1.635), (3.2, 1.622), (3.9, 1.575), (4.22, 1.545)), rcrown=lambda d: .045 + 0 * d, bulge=(.03, .020, .030))
    b = c.bin('half')
    c.windows([(('A', -.045), .045), (('A', -.050), .83, .10), (2.6, .91, .3), (('C', -.16), .84, .08), (('C', -.20), .45, .10), (('C', -.32), .12, .05), (3.4, .06, .1)],
              pillars=[(2.55, 2.59, .085), (3.50, 3.46, .06)], rw=(.78, .20, .90))
    c.arches(clad=.045)
    c.cut('sill', 'side', box(c.ax[0], -1, c.ax[1], .40), ('raise', .006, 'black'), lod='black', surf=LOW, where=is_side)
    kid = rpoly([(.016, .875), (.10, .895), (.32, .890), (.400, .835), (.375, .660), (.31, .615), (.050, .615), (.016, .65)], .04)
    c.cut('kidf', 'wrap', kid, ('raise', .012, 'chrome'), lod='rim', surf=LOW, where=is_front)
    c.cut('kid', 'wrap', kid.buffer(-.012), ('recess', .045, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front, on=('kidf',))
    c.slats(b, kid.buffer(-.012), 'chrome', True, 7, .008, .022, -.024)
    hl = rpoly([(.440, .770, .02), (.450, .880, .02), (.66, .900, .2), (.88, .920, .1), (1.05, .945, .012), (1.01, .860, .05), (.88, .800, .05), (.62, .765, .04)], .03)
    headlamp(c, b, hl, [(.570, .826), (.750, .842)], .028)
    c.bar(b, 'light_head', smooth_path([(.480, .800), (.488, .865), (.63, .884)], .02), .010, .012, -.014); c.bar(b, 'light_head', smooth_path([(.660, .800), (.675, .884), (.86, .906)], .02), .010, .012, -.014)
    c.bar(b, 'light_ind_R', [(.88, .865), (.98, .905)], .009, .008, -.014)
    c.cut('intake', 'wrap', rpoly([(-.5, .27), (.60, .27), (.70, .31), (.80, .47), (.70, .50), (.55, .42), (-.5, .42)], .03), ('recess', .03, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front)
    c.cut('skid', 'wrap', rpoly([(-1, .245), (.55, .245), (.62, .275), (-1, .285)], .01), ('raise', .008, 'chrome'), lod=None, surf=LOW, where=is_front, on=('paint', 'intake'))
    tl = rpoly([(.330, 1.010, .02), (.340, 1.075, .02), (.60, 1.090, .1), (.85, 1.095, .05), (1.10, 1.075, .02), (1.02, .990, .05), (.90, .930, .05), (.70, .930, .05), (.60, .985, .03)], .03)
    taillamp(c, tl)
    c.cut('tl_l', 'rwrap', rpoly([(.36, 1.040), (.60, 1.056), (.85, 1.063), (1.02, 1.050), (1.0, 1.035), (.85, 1.047), (.72, 1.043), (.715, .955), (.695, .955), (.698, 1.042), (.60, 1.040), (.36, 1.025)], .004), ('raise', .004, 'light_brake'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_i', 'rwrap', rpoly([(.75, .965), (.75, .982), (.92, .995), (.91, .976)], .005), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('tl_r', 'rwrap', rpoly([(.40, 1.000), (.40, 1.012), (.575, 1.024), (.575, 1.003)], .004), ('raise', .003, 'light_rev'), lod=None, surf=LOW, where=is_rear, on=('tail',))
    c.cut('dif', 'rwrap', rpoly([(-1, .10), (1.05, .10), (1.05, .46), (.68, .50), (-1, .50)], .03), ('raise', .006, 'black'), lod='black', surf=LOW, where=is_rear)
    c.pipe(b, .58, 4.68, .36, .045, .14)
    c.cut('ppock', 'rwrap', rpoly([(-1, .785), (.30, .785), (.34, .925), (-1, .925)], .03), ('recess', .012, 'paint', 'paint'), lod=None, surf=LOW, where=is_rear)
    c.gap(smooth_path([(0, .66), (.52, .66), (.60, .73), (.625, 1.10), (.625, 1.16)], .06), 'rwrap', on=('paint', 'tail'))
    doors(c, 1.46, 2.57, 3.44, sill=.41, q=[(3.18, .66), (3.18, .80), (3.34, 1.0)])
    c.handle(b, 2.30, .972, slope=.02); c.handle(b, 3.14, .996, slope=.02)
    hood(c, x0=.62, x1=.805, d0=.10, d1=1.18); spoiler(c, 4.19, .10, .60)
    rails(c, b, 2.2, 4.05, .595)
    c.door_mirror(b, 1.62, 1.175, w=.21, h=.150)
    c.plate(b, .525, off=.014); c.plate(b, .855, True, off=.002, tilt=6)
    c.badge(.935, .036, 'quad'); c.badge(1.05, .036, 'quad', True)
    c.wipers(b); c.fin(3.75)
    return c


def van(q, lod):
    c = Car('van', q, lod, L=5.93, W=2.016, H=2.6, wb=3.665, fo=1.01, rw=.345, rr=.215, tw=.225, tx=.862, ra=.385, flare=.012, wellx=.58,
            nf=24, ns=70, nr=16, ndeck=10, gh=1.3, clad=True,
            wm=curve((.6, .975), (1.6, 1.0), (5.0, 1.0), (5.6, .985)),
            capf=(0, .75, 2.9, 2.0), capr=(5.93, .20, 4.5, 2.0),
            levels=[Lv([(1, .26, .08)], (.25, .08), (.34, .06)),
                    Lv([(1, .36, .02)], (.32, .010), (.42, .015), .3),
                    Lv([(1, .52, .006)], (.52, .0), (.55, .0), .3),
                    Lv([(.8, .68, .014), (2.5, .68, .022), (5, .68, .018)], (.70, .008), (.75, .010), .3),
                    Lv([(.8, .84, .010), (2.5, .86, .020), (5, .86, .018)], (.86, .030), (.88, .010), .3),
                    Lv([(.8, .98, .008), (2.5, 1.04, .008), (5, 1.04, .006)], (.98, .070), (1.05, .010), .2),
                    Lv([(1, 1, .040)], (1, .14), (1, .018), .42)],
            zc=curve((.1, 1.075), (.4, 1.185), (.75, 1.290), (1.2, 1.33), (5.8, 1.33)),
            ze=curve((.1, 1.030), (.4, 1.095), (.8, 1.170), (1.4, 1.200), (5.8, 1.200)), dp=3,
            bump=None,
            gbx=curve((1.0, .900), (1.8, .955), (5.7, .955)), gbf=(.72, .34, 3.6, 1.8), gbr=(5.905, .10, 6, 2.0),
            rx=curve((1.6, .74), (2.2, .82), (5.7, .82)), rrf=(1.52, .26, 3.6, 1.8), rrr=(5.80, .10, 6, 2.0),
            rz=curve((1.52, 2.395), (1.9, 2.53), (2.4, 2.59), (4.0, 2.60), (5.8, 2.565)), rcrown=lambda d: .10 + 0 * d, bulge=(.05, .055, .02))
    b = c.bin('half')
    c.windows([(('A', .03), .02), (('A', -.02), .55, .12), (1.75, .60, .10), (2.05, .60, .06), (2.05, .0, .05)], trim_mat='black', ws=(.84, .06, .74), rw=(.80, .06, .50), r=.05)
    if not lod:
        c.gap(rpoly([(2.35, .04), (2.35, .60 * 1.3), (3.55, .60 * 1.3), (3.55, .04)], .06).exterior, 'gside', surf=GREEN, where=lambda Q, N: (Q[:, TAU_] > 1) & (Q[:, TAU_] < 2))
        c.gap(rpoly([(3.85, .04), (3.85, .60 * 1.3), (5.35, .60 * 1.3), (5.35, .04)], .06).exterior, 'gside', surf=GREEN, where=lambda Q, N: (Q[:, TAU_] > 1) & (Q[:, TAU_] < 2))
    c.arches(clad=.03)
    c.cut('rub', 'side', box(1.45, .52, 4.2, .66), ('raise', .010, 'black'), lod=None, surf=LOW, where=is_side)
    c.cut('rub', 'side', box(5.12, .52, 5.6, .66), ('raise', .010, 'black'), lod=None, surf=LOW, where=is_side)
    c.cut('bump', 'wrap', box(-1, .10, 1.32, .60), ('raise', .010, 'black'), lod='black', surf=LOW, where=is_front, on=('paint',))
    gr = rpoly([(-1, .985), (.42, .975), (.47, .93), (.36, .70), (.31, .67), (-1, .665)], .03)
    c.cut('grf', 'wrap', gr, ('raise', .010, 'chrome'), lod='rim', surf=LOW, where=is_front)
    c.cut('gri', 'wrap', gr.buffer(-.014), ('recess', .035, 'black', 'black', (0, 1, 0)), lod='black', surf=LOW, where=is_front, on=('grf',))
    c.slats(b, gr.buffer(-.014).intersection(box(.10, 0, 1, 2)), 'chrome', False, 3, .030, .020, -.028)
    hl = rpoly([(.470, .740, .03), (.545, .965, .04), (.72, 1.030, .1), (1.00, 1.055, .06), (1.05, .960, .06), (.92, .800, .08), (.66, .725, .06)], .04)
    headlamp(c, b, hl, [(.640, .850), (.800, .900)], .040)
    c.bar(b, 'light_head', smooth_path([(.52, .79), (.575, .945), (.74, 1.000), (.96, 1.025)], .03), .012, .012, -.014)
    c.bar(b, 'light_ind_R', [(.90, .90), (.98, .97)], .02, .008, -.016)
    tl = rpoly([(.905, .78), (.905, 1.14), (.99, 1.14), (.99, .78)], .02)
    taillamp(c, tl)
    c.cut('tl_l', 'rwrap', box(.92, 1.03, .975, 1.12), ('raise', .003, 'light_brake'), lod=None, surf=LOW, on=('tail',))
    c.cut('tl_i', 'rwrap', box(.92, .93, .975, 1.01), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, on=('tail',))
    c.cut('tl_r', 'rwrap', box(.92, .84, .975, .91), ('raise', .003, 'light_rev'), lod=None, surf=LOW, on=('tail',))
    c.cut('dif', 'rwrap', box(-1, .2, 1.3, .55), ('raise', .012, 'black'), lod='black', surf=LOW, where=is_rear)
    c.gap([(.0, .56), (.0, 1.3)], 'rwrap', w=.004); c.gap([(0, -.1), (0, .78 * 1.3)], 'gr', w=.004, surf=GREEN, where=is_rear, on=('paint', 'frit', 'glass'))
    c.gap([(.88, .56), (.88, 1.3)], 'rwrap'); c.gap(smooth_path([(-1, .76 * 1.3), (.80, .76 * 1.3), (.88, .70 * 1.3), (.88, -.1)], .06), 'gr', surf=GREEN, where=is_rear)
    for d in (1.22, 2.14, 3.62):
        c.gap([(d, .40), (d, 1.3)], where=is_side)
        if d > 2:
            c.gap([(d, 0), (d, (.62 if d < 3 else .80) * 1.3)], 'gside', surf=GREEN, where=lambda Q, N: (Q[:, TAU_] > 1) & (Q[:, TAU_] < 2))
    c.gap([(2.14, .80 * 1.3), (3.62, .80 * 1.3)], 'gside', surf=GREEN, where=lambda Q, N: (Q[:, TAU_] > 1) & (Q[:, TAU_] < 2))
    c.bar(b, 'black', [(3.62, 1.02), (5.35, 1.02)], .03, .012, 0, bych='d')
    c.handle(b, 1.86, .96, l=.20); c.handle(b, 2.24, .96, l=.20)
    hood(c, x0=.55, x1=.86, d0=.16, d1=.66)
    c.door_mirror(b, 1.22, 1.52, w=.24, h=.36, dep=.14, cap='black', x=.93, arm_z=1.35)
    c.plate(b, .455, off=.02); c.plate(b, .70, True, off=.006)
    c.badge(.825, .10, 'tri', off=.0); c.wipers(b, l=.68)
    return c


def bus(q, lod, side=1):
    c = Car('bus', q, lod, L=12.0, W=2.55, H=3.05, wb=5.9, fo=2.70, rw=.48, rr=.290, tw=.29, tx=1.115, ra=.545, flare=.0, wellx=.86,
            nf=22, ns=90, nr=16, ndeck=2, gh=1.9,
            wm=curve((.6, 1.0), (11, 1.0)),
            capf=(0, .42, 3.8, 2.0), capr=(12.0, .26, 4.5, 2.0),
            levels=[Lv([(1, .29, .03)], (.29, .06), (.33, .05)),
                    Lv([(1, .36, .004)], (.40, .015), (.45, .010), .3),
                    Lv([(1, .65, .0)], (.65, .0), (.70, .0), .4),
                    Lv([(1, .88, .0)], (.88, .008), (.95, .0), .3),
                    Lv([(1, 1, .010)], (1, .018), (1, .008), .4)],
            zc=curve((0, 1.00), (12, 1.00)), ze=curve((0, 1.00), (12, 1.00)), dp=3, bump=None,
            gbx=curve((1.0, 1.236), (11.8, 1.236)), gbf=(.045, .40, 3.8, 2.0), gbr=(11.97, .26, 4.5, 2.0),
            rx=curve((1.0, 1.15), (11.5, 1.15)), rrf=(.30, .38, 3.8, 2.0), rrr=(11.86, .26, 4.5, 2.0),
            rz=curve((.3, 2.93), (1.0, 3.0), (11.5, 3.0), (11.86, 2.95)), rcrown=lambda d: .07 + 0 * d, bulge=(.06, .030, .02))
    b = c.bin('half')
    h = c.gh
    ok = lambda Q, N: (Q[:, TAU_] > .8) & (Q[:, TAU_] < 2.2)
    drs = [(.62, 1.92), (5.35, 6.65), (9.35, 10.55)] if side > 0 else []
    c.windows([(.62 if side < 0 else 2.02, .035), (.62 if side < 0 else 2.02, .80), (11.5, .80), (11.5, .22), (10.0, .22, .02), (9.8, .035)], trim=.03,
              pillars=[(x, x, .035) for x in ((1.9, 3.5, 5.2, 6.8, 8.3, 9.9) if side < 0 else (3.6, 5.25, 6.75, 8.0, 9.25, 10.65))],
              ws=(.92, .0, .83), rw=(.80, .30, .80), frit=.05, r=.05)
    c.arches()
    for d0, d1 in drs:
        g = Polygon([(d0, -1), (d1, -1), (d1, .83 * h), (d0, .83 * h)])
        c.cut('dfr', 'gside', g, ('flush', 'black'), lod='black', surf=GREEN, where=ok, on=('paint', 'glass', 'trim', 'pillar'))
        c.cut('dfr', 'side', box(d0, .34, d1, 9), ('flush', 'black'), lod='black', surf=LOW + ('deck',), where=lambda Q, N: (Q[:, TAU_] > .8) & (Q[:, TAU_] < 2.2), on=('paint',))
        m = (d0 + d1) / 2
        for a, e in ((d0 + .05, m - .025), (m + .025, d1 - .05)):
            c.cut('dgl', 'gside', rpoly([(a, .02), (e, .02), (e, .78 * h), (a, .78 * h)], .04), ('recess', .006, 'glass', 'black'), lod='glass', surf=GREEN, where=ok, on=('dfr',))
            c.cut('dgl', 'side', rpoly([(a, .43), (e, .43), (e, .97), (a, .97)], .04), ('recess', .006, 'glass', 'black'), lod='glass', surf=LOW, where=ok, on=('dfr',))
    # destination display
    dsp = box(-1, .84 * h, .80, .965 * h)
    c.cut('disp', 'gf', rpoly([(-1, .835 * h), (.98, .835 * h), (.94, .915 * h), (-1, .915 * h)], .03), ('flush', 'black'), lod='black', surf=GREEN, where=is_front)
    c.cut('led', 'gf', rpoly([(-1, .848 * h), (.72, .848 * h), (.72, .905 * h), (-1, .905 * h)], .01), ('flush', 'screen'), lod=None, surf=GREEN, where=is_front, on=('disp',))
    hl = rpoly([(.68, .58), (.66, .70), (.90, .76), (1.22, .76), (1.24, .62), (1.0, .57)], .05)
    headlamp(c, b, hl, [(.80, .665), (.95, .675)], .045)
    c.bar(b, 'light_head', [(.72, .725), (.92, .74), (1.12, .735)], .014, .012, -.014); c.bar(b, 'light_ind_R', [(1.08, .67), (1.16, .675)], .04, .012, -.02)
    c.cut('intake', 'wrap', rpoly([(-1, .34), (.85, .34), (.90, .42), (-1, .47)], .02), ('recess', .02, 'black', 'black'), lod='black', surf=LOW, where=is_front)
    c.cut('mask', 'wrap', rpoly([(-1, .80), (1.30, .86), (1.30, 1.3), (-1, 1.3)], .03), ('flush', 'black'), lod='black', surf=LOW, where=is_front)
    c.cut('mask', 'wrap', box(-1, .8, 1.3, 9), ('flush', 'black'), lod='black', surf=('deck',), where=is_front)
    tl = rpoly([(1.06, .80), (1.06, 1.0), (1.20, 1.0), (1.20, .80)], .02); taillamp(c, tl)
    c.cut('tl_l', 'rwrap', box(1.075, .925, 1.185, .985), ('raise', .003, 'light_brake'), lod=None, surf=LOW, on=('tail',))
    c.cut('tl_i', 'rwrap', box(1.075, .87, 1.185, .915), ('raise', .003, 'light_ind_R'), lod=None, surf=LOW, on=('tail',))
    c.cut('tl_r', 'rwrap', box(1.075, .815, 1.185, .86), ('raise', .003, 'light_rev'), lod=None, surf=LOW, on=('tail',))
    c.cut('eng', 'rwrap', rpoly([(-1, .55), (.75, .55), (.75, .93), (-1, .93)], .03), ('recess', .012, 'black', 'black'), lod='black', surf=LOW, where=is_rear)
    c.slats(b, box(.02, .56, .74, .92), 'black', False, 7, .02, .014, -.012, rear=True)
    c.gap([(0, .52), (.98, .52), (.98, 1.1)], 'rwrap'); c.gap([(.98, -.1), (.98, .28 * h), (-1, .28 * h)], 'gr', surf=GREEN, where=is_rear)
    for d in (2.0, 3.45, 4.3, 5.2, 6.8, 7.9, 9.25, 10.7, 11.5):
        if not any(a < d < e for a, e in drs):
            c.gap([(d, .36), (d, 1.1)], where=is_side)
    c.gap([(2.0, .40), (11.6, .40)], where=is_side)
    c.plate(b, .52, off=.012); c.plate(b, .48, True, off=.012)
    if not lod:      # arm mirrors hanging from the front corners
        pts = [(1.10, .42, 2.62), (1.26, .16, 2.68), (1.33, .02, 2.55), (1.33, .0, 2.35)]
        V, F = sweep(A([p for p in pts]), (0, 1, 0), circ(.022, 8)); b.mesh('black', V, F, 60)
        V, F = rbox(.22, .10, .40, .04); V = V + A([1.32, .0, 2.16]); b.mesh('black', V, F, 60)
        q_ = A([(1.23, .052, 1.98), (1.41, .052, 1.98), (1.41, .052, 2.34), (1.23, .052, 2.34)]); b.mesh('mirror', q_, [(0, 1, 2, 3) if np.cross(q_[1] - q_[0], q_[2] - q_[0])[1] > 0 else (3, 2, 1, 0)], 30)
        for d0, w_, l_ in ((3.2, .9, 2.2), (7.6, .9, 1.6)):      # roof units
            V, F = rbox(w_ * 2, l_, .16, .06); V = V + A([0, d0 + l_ / 2, 3.03]); b.mesh('paint', V[:], F, 50) if side > 0 else None
    c.wipers(b, l=.95, v=.02)
    return c


def spoiler(c, d, l, x):
    """roof-edge spoiler over the tailgate glass"""
    if c.lod:
        return
    n = 13; V = []
    for t in np.linspace(-1, 1, n):
        X = x * t; k = l * (1 - .25 * abs(t) ** 3); y = d - .07 * abs(t) ** 4
        z = float(c.roof(X, y - .05)); z2 = float(c.roof(X, y + .0))
        V += [(X, y - .06, z + .001), (X, y + k * .5, lerp(z, z2, 1.0) + .000), (X, y + k, z2 - .022), (X, y + k + .004, z2 - .032), (X, y + k * .4, z2 - .045), (X, y - .03, z2 - .05)]
    V = A(V); F = [(i * 6 + j, i * 6 + (j + 1) % 6, (i + 1) * 6 + (j + 1) % 6, (i + 1) * 6 + j) for i in range(n - 1) for j in range(6)]
    F += [tuple(range(6)), tuple((n - 1) * 6 + j for j in range(6))[::-1]]
    f = F[6]; m = V[36:48].mean(0)
    if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]) @ (V[list(f)].mean(0) - m) < 0:
        F = [q[::-1] for q in F]
    P = [F[i] for i in range(len(F)) if not (i < (n - 1) * 6 and i % 6 in (3, 4))]; B = [F[i] for i in range((n - 1) * 6) if i % 6 in (3, 4)]
    c.bin().mesh('paint', V, P, 45); c.bin().mesh('black', V, B, 45)
    pts = [(t * .16, d + l * .97 - .0, float(c.roof(0, d)) - .037) for t in np.linspace(-1, 1, 5)]
    V, F = sweep(pts, (0, 1, 0), rect(.012, .006)); c.bin().mesh('light_brake', V, F, 30)


def rails(c, b, d0, d1, x):
    if c.lod:
        return
    P = []
    for t in np.linspace(0, 1, 15):
        d = lerp(d0, d1, t); X = float(c.rx(d)) * .97
        P.append((X, d, float(c.roof(X, d)) + .030 * min(1, 12 * min(t, 1 - t)) + .004))
    V, F = sweep(P, (0, 0, 1), [(-.013, -.008), (.013, -.008), (.011, .010), (-.011, .010)]); b.mesh('chrome', V, F, 40)
    for t in (.03, .5, .97):
        p = P[int(t * 14)]; V, F = rbox(.022, .08, .034, .004); b.mesh('black', V + A(p) - A([0, 0, .016]), F, 40)


def headlamp(c, b, poly, lamps, r, depth=.055, ring_='chrome'):
    c.cut('head', 'wrap', poly, ('recess', depth, 'black', 'black'), lod='light_head', surf=LOW, where=lambda Q, N: Q[:, TAU_] < 1.6)
    if c.lod:
        return
    for s, z in lamps:
        c.lamp(b, s, z, r, -.034, ring_=ring_)
    # clear cover
    P, N, m = c.skin.sub('head')
    b.add('lens', P - N * .0015, N)


def taillamp(c, poly, name='tail'):
    c.cut(name, 'rwrap', poly, ('raise', .003, 'light_tail'), lod='light_tail', surf=LOW, where=lambda Q, N: Q[:, TAU_] > 1.4)


def doors(c, d0, d1, d2, sill, q, front_low=None, hatch=False):
    """front door d0..d1, rear door d1..d2; q = path of the rear edge round the arch"""
    if c.lod:
        return
    dk = lambda d: float(c.low(d, 9, bych='d')[0][2])
    c.gap(smooth_path([(d0 + .015, sill), (d0 - .02, .55), (d0, dk(d0) + .02)], .2), where=is_side)
    c.gap([(d1, sill), (d1 + .012, dk(d1) + .02)], where=is_side)
    if q:
        c.gap(smooth_path([(q[0][0] - .05, sill)] + [p for p in q] + [(d2 + .03, dk(d2) + .02)], .06), where=is_side)
        c.gap([(d0 + .015, sill), (q[0][0] - .05, sill)], where=is_side)
    for d in (d0, d1 + .012, d2 + .03):
        c.gap([(-2, d), (2, d)], 'top', surf=('deck',), where=lambda Q, N: (Q[:, TAU_] > 1) & (Q[:, TAU_] < 2.2) & (Q[:, D_] > d0 - .1))


def hood(c, x0, x1, d0, d1, front=True):
    """bonnet shut lines on the deck, and the black cowl in front of the windscreen"""
    y = c.gbf[0]
    J = c.tau <= 1.02
    gx, gd = c.gb[J, 0], c.gb[J, 1]
    ring_ = [(-1, gd[0] + .1)] + [(-1, gd[0] - .085)] + [(x, d - .085 + .05 * (x / gx.max()) ** 6) for x, d in zip(gx, gd)] + [(gx[-1] + .0, gd[-1] + .1)]
    g = Polygon(ring_).buffer(0)
    c.cut('cowl', 'top', g, ('recess', .010, 'black', 'black'), lod='black', surf=('deck',), where=lambda Q, N: Q[:, TAU_] <= 1.05)
    ln = smooth_path([(0, d0), (x0 * .8, d0 + .012), (x0, d0 + .12), (x1, d1 - .15), (x1 - .02, d1 + .12)], .12, 8) if front else [(x0, d0), (x1, d1 - .15), (x1 - .02, d1 + .12)]
    c.gap(ln, 'top', surf=('deck',), where=is_front)


def bootlid(c, x, d0, d1):
    c.gap(smooth_path([(x - .03, d0 - .10), (x, d0 + .10), (x - .02, d1 + .1)], .08), 'top', surf=('deck',), where=is_rear)


def skirt(c, z=.262):
    """dark lower sill"""
    c.cut('sill', 'side', box(c.ax[0], -1, c.ax[1], z), ('flush', 'black'), lod='black', surf=LOW, where=is_side)


# ------------------------------------------------------------------ interiors
I = 'interior'
DARK, MID, SOFT, LIGHT = (.030, .030, .032), (.060, .060, .064), (.10, .10, .105), (.52, .51, .48)


def put(b, mat, vf, at=(0, 0, 0), rx=0., rz=0., ry=0., ang=40, col=(1, 1, 1)):
    """place a V,F primitive: rotate (deg) about x, then y, then z"""
    V, F = vf; V = A(V, float)
    for a, i, j in ((rx, 1, 2), (ry, 2, 0), (rz, 0, 1)):
        if a:
            c_, s_ = math.cos(rad(a)), math.sin(rad(a)); u, w = V[:, i].copy(), V[:, j].copy()
            V[:, i], V[:, j] = c_ * u - s_ * w, s_ * u + c_ * w
    b.mesh(mat, V + A(at, float), F, ang, col)


def quad_node(c, name, mat, ctr, n, w, h):
    """uv 0-1 quad facing n; u runs left to right for somebody looking at it"""
    n = unit(A(n, float)); up = unit(A([0, 0, 1.]) - n * n[2]); r = unit(np.cross(n, up)); ctr = A(ctr, float)
    q = A([ctr - r * w / 2 - up * h / 2, ctr + r * w / 2 - up * h / 2, ctr + r * w / 2 + up * h / 2, ctr - r * w / 2 + up * h / 2])
    uv = A([[0, 0], [1, 0], [1, 1], [0, 1]], float); T = A([(0, 1, 2), (0, 2, 3)])
    if np.cross(q[1] - q[0], q[2] - q[0]) @ n < 0:
        T = T[:, ::-1]
    b = Bin(); b.add(mat, q[T], np.tile(n, (2, 3, 1)), uv=uv[T])
    c.quads = getattr(c, 'quads', []) + [(name, b, tuple(ctr))]
    return q


def pad(sx, sy, sz, e=.45, n=16, m=9):
    """superellipsoid cushion"""
    V = []
    f = lambda v, p: math.copysign(abs(v) ** p, v)
    for i in range(m):
        t = -math.pi / 2 + math.pi * i / (m - 1)
        for k in range(n):
            a = 2 * math.pi * k / n; q = max(abs(math.cos(t)), 1e-4) ** e
            V.append((sx / 2 * q * f(math.cos(a), e), sy / 2 * q * f(math.sin(a), e), sz / 2 * f(math.sin(t), e)))
    return A(V), grid_faces(m, n, True)


def seat(b, x, d, z, w=.52, back=.66, lean=23, col=DARK, col2=MID, bench=False, head=True, n=11, m=9):
    """d,z = front edge of the cushion / its top. bolstered cushion + backrest as one swept pad"""
    L1 = .50 if not bench else .46
    e = rad(lean)
    hip = A([d + L1, z - .055]); topp = hip + A([math.sin(e), math.cos(e)]) * back
    ctr = smooth_path([(d - .035, z - .13), (d, z - .005, .05), (d + L1, z - .055, .10), tuple(topp)], .06, 5)
    ctr = A(ctr); ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ctr, axis=0), axis=1))]
    t = np.linspace(0, ln[-1], n + 4)
    P = np.stack([np.interp(t, ln, ctr[:, k]) for k in (0, 1)], -1)
    T = unit(np.gradient(P, axis=0)); Nn = np.stack([-T[:, 1], T[:, 0]], -1)       # towards the occupant
    if Nn[1, 1] < 0:
        Nn = -Nn
    V, C = [], []
    us = np.linspace(-1, 1, m)
    k = len(P); thick = .10
    for i in range(k):
        fb = t[i] / ln[-1]
        isb = fb > .47
        ww = w / 2 * (1 if not isb else (1 - .10 * max(0, (fb - .75) / .25) if not bench else 1))
        for u in us:
            a = abs(u)
            bol = (.045 if not bench else .012) * sstep(.55, .92, a) * (1 if fb < .9 else .4) - .035 * sstep(.90, 1.0, a) * 1.2
            p = P[i] + Nn[i] * (bol + (-.02 if i in (0, k - 1) else 0))
            V.append((x + u * ww, p[0], p[1]))
    nf = len(V)
    for i in range(k):
        for u in us:
            p = P[i] - Nn[i] * (thick if i not in (0, k - 1) else thick * .7)
            V.append((x + u * w / 2 * .94, p[0], max(p[1], .20)))
    F1 = grid_faces(k, m); F2 = [q[::-1] for q in F1]
    V = A(V)
    f = F1[m * 1]
    if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])[2] < 0:
        F1, F2 = F2, F1
    F2 = [tuple(j + nf for j in q) for q in F2]
    inner = [q for q in F1 if abs(np.mean([us[j % m] for j in q])) < .52]; outer = [q for q in F1 if q not in inner]
    side = []
    for i in range(k - 1):
        for j, s in ((0, 1), (m - 1, -1)):
            a, c_ = i * m + j, (i + 1) * m + j
            side.append((a, c_, c_ + nf, a + nf))
    for j in range(m - 1):
        side.append((j, j + 1, j + 1 + nf, j + nf)); side.append(((k - 1) * m + j, (k - 1) * m + j + 1, (k - 1) * m + j + 1 + nf, (k - 1) * m + j + nf))
    mid = V.mean(0)
    fix = []
    for q in side:
        cc = V[list(q)].mean(0); i = q[0] // m
        ref = A([x, *((P[min(i, k - 1)] - Nn[min(i, k - 1)] * thick / 2))]); o = cc - ref
        fix.append(q if np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]]) @ o > 0 else q[::-1])
    b.mesh(I, V, inner, 60, col2); b.mesh(I, V, outer + fix, 60, col); b.mesh(I, V, F2, 60, col)
    if head:
        for hx in ((0,) if not bench else (-w * .30, w * .30)):
            hc = topp + A([math.sin(e), math.cos(e)]) * .13 + A([-.03, 0])
            put(b, I, pad(.27, .11, .20), (x + hx, hc[0], hc[1]), rx=-lean * .7, ang=60, col=col)
            for sx in (-.06, .06):
                V, F = sweep([(x + hx + sx, topp[0] - .03, topp[1] - .04), (x + hx + sx, hc[0], hc[1])], (0, 1, 0), circ(.006, 6)); b.mesh('chrome', V, F, 60)
    return topp


def inner_skin(c, b, t=.032, col=LIGHT, low=None, tone=None):
    """headliner and pillar trims: the glasshouse again, offset inwards and turned round"""
    P, N, lab, surf, _ = c.trimsnap
    sk = Skin(P, N, np.zeros(P.shape[:2] + (7,)), surf); sk.lab = lab
    m = np.isin(surf, ['green', 'roof']) & (lab != 'glass')
    P1, N1 = P[m], N[m]
    b_ = Bin()
    Q = (P1 - N1 * t)[:, ::-1]
    z = Q[..., 2]; zt = c.H - .30
    k = sstep(zt - .08, zt, z)[..., None]
    C = A(low if low is not None else col) * (1 - k) + A(col) * k
    if tone is not None:
        k = sstep(.02, .05, z - float(c.gb[len(c.gb) // 2, 2]))[..., None]; C = A(tone) * (1 - k) + C * k
    b_.d.setdefault(I, []).append((Q, -N1[:, ::-1], C, np.zeros(Q.shape[:2] + (2,))))
    g = sk.border(m)
    if g:
        Pa, Pb, Na, Nb = g
        ok = (np.abs(Pa[:, 0]) > 1e-5) | (np.abs(Pb[:, 0]) > 1e-5)
        Pa, Pb, Na, Nb = Pa[ok], Pb[ok], Na[ok], Nb[ok]
        quads(b_, I, Pa - Na * .006, Pb - Nb * .006, Pb - Nb * t, Pa - Na * t, np.cross(Pb - Pa, Na), DARK)
    b.merge(b_); b.merge(b_.mirrored())


def door_card(c, b, d0, d1, col=DARK, ins=MID, n=26, trim='chrome', splits=()):
    zs = [.255, .40, .52, .60, .635, .655, .665, .70, .78, .86, .92, 9]
    th = [.07, .085, .085, .095, .150, .155, .135, .085, .080, .080, .085, .10]
    R, D = [], np.linspace(d0, d1, n)
    for z, t in zip(zs, th):
        row = []
        for d in D:
            if z == 9:
                p = c.green(c.gj(d, 0), 0)[0]; row.append((p[0] - .030, d, p[2] + .004))
            else:
                top = c.low(d, 9, bych='d')[0][2]; zz = min(z, top - .02) if z > .9 else z
                arm = sstep(.10, .25, (d - d0) % 1.09) * (1 - sstep(.80, .95, (d - d0) % 1.09)) if t > .1 and z < 9 else 0
                row.append((c.low(d, zz, bych='d')[0][0] - (lerp(.09, t, arm) if t > .1 else t), d, zz))
        R.append(row)
    V = A(R).reshape(-1, 3)
    F = grid_faces(len(zs), n)
    f = F[0]
    if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])[0] > 0:
        F = [q[::-1] for q in F]
    up = [q for q in F if q[0] // n >= 7]; mid = [q for q in F if 1 <= q[0] // n < 7]; lo = [q for q in F if q[0] // n < 1]
    b.mesh(I, V, up, 50, col); b.mesh(I, V, mid, 50, ins); b.mesh(I, V, lo, 50, col)
    # trim strip, pull handle, switches
    for a, e in ((d0 + .16, d0 + .98),) + tuple((q + .12, q + .75) for q in splits):
        P = [c.low(d, .775, -.076, bych='d')[0] for d in np.linspace(a, e, 9)]
        V, F = sweep(P, (-1, 0, 0), rect(.016, .006)); b.mesh(trim, V, F, 40)
        p = c.low(a + .10, .72, -.080, bych='d')[0]; put(b, 'chrome', rbox(.018, .10, .022, .006), p)
        p = c.low(a + .22, .66, -.140, bych='d')[0]; put(b, 'black', rbox(.055, .16, .012, .004), p + A([0, 0, .002]))
        for k in range(2):
            put(b, 'chrome', rbox(.018, .030, .008, .002), p + A([(-1) ** k * .013, -.03, .011]))


def dash(c, b, X, top, face, prof, col=DARK, col2=MID, n=25):
    """prof = [(d,z)] from the windscreen root over the top and down the face, given on the centre line"""
    pr = A(prof, float); V = []; m = len(pr)
    for u in np.linspace(-1, 1, n):
        x = u * X
        for i, (d, z) in enumerate(pr):
            k = i / (m - 1)
            bow = .16 * abs(u) ** 2.6 * max(0, 1 - k * 2.0) - .02 * abs(u) ** 3 * (k > .4)
            V.append((x, d + bow, z - .010 * abs(u) ** 4 * (k < .5)))
    V = A(V); F = []
    for i in range(n - 1):
        for j in range(m - 1):
            F.append((i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1))
    f = F[1]
    if np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]])[2] < 0:
        F = [q[::-1] for q in F]
    b.mesh(I, V, [q for q in F if q[0] % m < top], 38, col)
    b.mesh(I, V, [q for q in F if top <= q[0] % m < face], 38, col2)
    b.mesh(I, V, [q for q in F if q[0] % m >= face], 38, col)


def vent(b, x, d, z, w, h, rz=0, n=3, frame='chrome', rx=8):
    put(b, frame, rbox(w + .012, .016, h + .012, .005), (x, d, z), rx=rx, rz=rz)
    put(b, 'black', rbox(w, .010, h, .002), (x, d + .007, z), rx=rx, rz=rz)
    for i in range(n):
        put(b, I, rbox(w * .96, .012, h * .10, .002), (x, d + .013, z + h * ((i + .5) / n - .5)), rx=rx, rz=rz, col=SOFT)
    put(b, 'chrome', rbox(.010, .012, h * .30, .003), (x + w * .12, d + .016, z), rx=rx, rz=rz)


def round_vent(b, x, d, z, r, frame='chrome'):
    for pr, m in (([(-.015, r * 1.12), (.010, r * 1.10), (.012, r * .98), (.0, r * .92)], frame), ([(.002, r * .93), (-.006, .001)], 'black')):
        V, F = lathe(pr, 20, 'y'); _orient(b, m, V + A([x, d, z]), F, 40, lambda p: A([0, 1., 0]))
    for k in range(6):
        put(b, frame, rbox(r * 1.8, .006, .0035, .001), (x, d + .004, z), ry=k * 30, ang=30)
    V, F = lathe([(.0, r * .22), (.012, r * .20), (.014, .001)], 12, 'y'); _orient(b, frame, V + A([x, d, z]), F, 40, lambda p: A([0, 1., 0]))


def steering(c, style):
    """wheel around the origin, axis = d, driver on the +d side"""
    b = Bin(); R = .183; n = 44
    flat = style in ('golf', 'bmw3')
    P = []
    for k in range(n):
        a = 2 * math.pi * k / n; x, z = R * math.cos(a), R * math.sin(a)
        if flat and z < -.150:
            z = -.150 - (z + .150) * -.18
        P.append((x, 0, z))
    V, F = sweep(P, (0, 1, 0), circ(.0155, 10, .0135), closed_path=True); b.mesh(I, V, F, 60, DARK)
    # hub pad: rounded shield, domed
    hw, hh = (.082, .066) if style != 'cclass' else (.072, .070)
    pts = rpoly([(-hw, hh * .75), (hw, hh * .75), (hw * .92, -hh * .55), (hw * .45, -hh * 1.05), (-hw * .45, -hh * 1.05), (-hw * .92, -hh * .55)], .035, 5)
    ring_ = A(pts.exterior.coords)[:-1]; m = len(ring_)
    V = []
    for s, d in ((1.0, -.035), (1.0, .000), (.93, .012), (.60, .020), (.02, .023)):
        V += [(x * s, d, z * s) for x, z in ring_]
    V = A(V); F = grid_faces(5, m, True)
    _orient(b, I, V, F, 50, lambda p: p * A([1, 0, 1]) + A([0, .05, 0])); b.d[I][-1] = (*b.d[I][-1][:2], np.broadcast_to(A(MID), b.d[I][-1][0].shape).copy(), b.d[I][-1][3])
    # spokes
    for sg in (-1, 1):
        sp = [((sg * hw * .8, .000, .012), 1.25), ((sg * (hw + .025), -.002, .010), 1.1), ((sg * (R - .035), -.003, .012), .95), ((sg * (R - .004), 0, .010), 1.1)]
        V, F = sweep([p for p, _ in sp], (0, 1, 0), [(-.022, -.008), (.022, -.008), (.018, .008), (-.018, .008)], scale=[k for _, k in sp]); b.mesh(I, V, F, 40, DARK)
        put(b, 'black', rbox(.058, .006, .036, .003), (sg * (hw + .032), .008, .011))
        for i in range(3):
            put(b, 'chrome' if i == 1 else I, rbox(.013, .004, .010, .0015), (sg * (hw + .014 + .018 * i), .012, .014 if i != 1 else .010), col=SOFT)
        V, F = sweep([(sg * (hw - .01), .004, -.014), (sg * (hw + .04), .005, -.012), (sg * (R - .016), .003, -.010)], (0, 1, 0), rect(.005, .006)); b.mesh('chrome', V, F, 40)
        if style == 'cclass':
            V, F = sweep([(sg * hw * .7, 0, -.035), (sg * (hw + .03), 0, -.034), (sg * (R - .010), 0, -.050)], (0, 1, 0), [(-.010, -.006), (.010, -.006), (.008, .006), (-.008, .006)]); b.mesh('black', V, F, 40)
    if style == 'cclass':
        for sg in (-1, 1):
            V, F = sweep([(sg * .030, 0, -.06), (sg * .048, -.001, -.12), (sg * .062, 0, -.168)], (0, 1, 0), [(-.010, -.006), (.010, -.006), (.008, .006), (-.008, .006)]); b.mesh('chrome', V, F, 40)
    else:
        V, F = sweep([(0, 0, -.055), (0, -.002, -.10), (0, 0, -.150)], (0, 1, 0), [(-.026, -.007), (.026, -.007), (.020, .007), (-.020, .007)]); b.mesh(I, V, F, 40, DARK)
        for sg in (-1, 1):
            V, F = sweep([(sg * .022, .004, -.062), (sg * .017, .004, -.145)], (0, 1, 0), rect(.004, .005)); b.mesh('chrome', V, F, 40)
    # round emblem
    V, F = lathe([(.018, .023), (.026, .022), (.0265, .019), (.024, .018), (.025, .0005)], 24, 'y'); _orient(b, 'chrome', V, F, 30, lambda p: A([0, 1., 0]))
    V, F = lathe([(.0262, .0165), (.0265, .0005)], 24, 'y'); _orient(b, 'black', V, F, 30, lambda p: A([0, 1., 0]))
    return b


INT = {   # eye = driver's eye point (x, d, z)
    'bmw3': dict(eye=(-.365, 2.30, 1.185), wz=.878, headl=(.50, .49, .47), tone=DARK, tone2=MID, seat=(.028, .028, .030), seat2=(.055, .055, .06)),
    'cclass': dict(eye=(-.360, 2.38, 1.180), wz=.875, headl=(.55, .53, .49), tone=DARK, tone2=(.050, .042, .036), seat=(.20, .13, .085), seat2=(.24, .16, .105)),
    'golf': dict(eye=(-.355, 2.09, 1.215), wz=.900, headl=(.56, .56, .54), tone=DARK, tone2=(.075, .075, .08), seat=(.034, .035, .038), seat2=(.085, .088, .095)),
}


def interior(c):
    s = INT[c.id]; b = c.bin('interior'); ex, ed, ez = s['eye']; c.eye = s['eye']
    dw = ed - .50; df = dw - .175                       # wheel centre, dash face
    c.steer = (ex, dw, s['wz'])
    d0 = c.gbf[0]; zc = float(c.deck(0, d0))
    X = float(c.low(df, .80, bych='d')[0][0]) - .075
    zt = min(zc - .012, ez - .205)
    inner_skin(c, b, col=s['headl'], low=s['headl'], tone=s['tone'])
    # floor, firewall, tunnel, parcel shelf
    rear = c.gb[-1, 1]; hatch = c.L - rear < .3
    bd = ed + 1.10
    W_ = c.W / 2 - .13
    put(b, I, rbox(2 * W_, bd + .3 - d0, .04, .01), (0, (bd + .3 + d0) / 2, .27), col=(.02, .02, .021))
    put(b, I, rbox(2 * W_, .03, .60, .01), (0, d0 - .02 + .05, .56), col=(.012, .012, .012))
    put(b, I, rbox(.26, bd - df, .30, .05), (0, (bd + df) / 2, .38), col=DARK)
    zs = float(c.gb[-1, 2]) - .02
    j2 = np.searchsorted(c.tau, 2.0)
    sh = Polygon([(-c.gb[j2, 0] + .02, bd - .10), (c.gb[j2, 0] - .02, bd - .10)] + [(x - .01, d) for x, d, _ in c.gb[j2:]] + [(-x + .01, d) for x, d, _ in c.gb[j2:][::-1]]).buffer(0)
    t = tri2d(sh); T = np.stack([t[..., 0], t[..., 1], np.full(t.shape[:2], zs)], -1)
    b.add(I, T, np.tile(A([0, 0, 1.]), T.shape[:2] + (1,)), DARK)
    put(b, I, rbox(1.36, .04, zs - .25, .01), (0, bd - .06, (zs + .25) / 2), col=DARK)
    half = Bin(); door_card(c, half, d0 + .20, bd + .05, s['tone'], s['tone2'], splits=(d0 + .20 + 1.09,)); b.merge(half); b.merge(half.mirrored())
    for sx in (-1, 1):
        seat(b, sx * abs(ex), ed - .60, .56, col=s['seat'], col2=s['seat2'], n=12)
        put(b, I, rbox(.44, .40, .22, .03), (sx * abs(ex), ed - .30, .38), col=DARK)
        # belt buckle and visor
        put(b, 'black', rbox(.02, .03, .10, .005), (sx * (abs(ex) - .27), ed + .02, .58), rx=20)
        zz = float(c.roof(abs(ex), c.rrf[0] + .10)) - .055
        put(b, I, rbox(.40, .16, .016, .006), (sx * .36, c.rrf[0] + .135, zz), rx=8, col=s['headl'])
        zz = float(c.roof(.50, ed + .02)) - .075
        P = smooth_path([(-.10, .035), (-.07, 0), (.07, 0), (.10, .035)], .03)
        V, F = sweep([(sx * .535, ed + .15 + a, zz + z_) for a, z_ in P], (1, 0, 0), circ(.009, 6)); b.mesh(I, V, F, 60, s['headl'])
    seat(b, 0, ed + .30, .55, w=1.22, back=.60, lean=25, col=s['seat'], col2=s['seat2'], bench=True, n=9)
    # dome light + controls
    put(b, I, rbox(.17, .13, .02, .006), (0, c.rrf[0] + .20, float(c.roof(0, c.rrf[0] + .2)) - .042), col=(.30, .30, .29))
    # dashboard body
    prof = smooth_path([(d0 - .02, zc - .035), (d0 + .12, zt - .012, .05), (df - .045, zt, .03), (df + .004, zt - .030, .02), (df - .012, zt - .115, .02), (df + .022, zt - .16, .03), (df + .035, .66, .06), (df - .06, .50, .06), (df - .16, .32)], .03, 4)
    dash(c, b, X, 12, 19, prof, s['tone'], s['tone2'])
    # column shroud and stalks
    put(b, I, rbox(.10, .17, .075, .02), (ex, df + .065, s['wz'] - .052), rx=24, ang=50, col=DARK)
    tl = rad(24)
    for sx in (-1, 1):
        for dz, l in ((.018, .165),) + (((-.022, .12),) if sx < 0 and c.id != 'golf' else ()):
            p0 = A([ex + sx * .045, df + .095, s['wz'] - .035 + dz]); p1 = p0 + A([sx * l, .028, .018])
            V, F = sweep([p0, lerp(p0, p1, .6), p1], (0, 0, 1), [(-.011, -.005), (.011, -.005), (.009, .006), (-.009, .006)], scale=[.8, 1, 1.15]); b.mesh('black', V, F, 50)
    # pedals
    for x, w in ((ex + .16, .055), (ex + .02, .075), (ex - .12, .070)):
        put(b, 'chrome', rbox(w, .012, .085 if x < ex + .1 else .16, .004), (x, df - .20, .42), rx=-32)
        V, F = sweep([(x, df - .215, .45), (x, df - .27, .62)], (0, 1, 0), rect(.02, .012)); b.mesh('black', V, F, 40)
    # interior mirror
    mc = A([.0, c.rrf[0] + .045, float(c.roof(0, c.rrf[0])) - .098]); eye = A(s['eye'])
    nm = unit(unit(eye - mc) + unit(A([0, c.rrr[0] + .3, zs + .16]) - mc))
    yaw = math.degrees(math.atan2(-nm[0], nm[1])); pit = math.degrees(math.asin(nm[2]))
    put(b, 'black', rbox(.235, .026, .070, .012), mc - nm * .0135, rx=pit, rz=yaw, ang=50)
    quad_node(c, 'mirror_in', 'mirror', mc + nm * .0012, nm, .222, .058)
    v = .90; foot, fnn = c.green(0, v, -.022)
    V, F = sweep([mc - nm * .02, lerp(mc - nm * .02, foot, .5) + A([0, 0, .004]), foot], (1, 0, 0), circ(.010, 8), scale=[1, 1, 1.6]); b.mesh('black', V, F, 60)
    fa = math.degrees(math.atan2(-fnn[1], fnn[2]))
    put(b, 'black', rbox(.10, .11, .026, .010), foot - fnn * .012 + A([0, .0, 0]), rx=fa, ang=50)
    {'bmw3': int_bmw, 'cclass': int_cclass, 'golf': int_golf}[c.id](c, b, ex, ed, ez, dw, df, zt, X)
    # exterior mirror glass
    ctr, w, h, nn = c.mirror_quad
    for nme, sx in (('mirror_L', -1), ('mirror_R', 1)):
        quad_node(c, nme, 'mirror', (ctr + nn * .004) * A([sx, 1, 1]), nn * A([sx, 1, 1]), w * .98, h * .98)


def console(b, d0, d1, z, w, col, top='black'):
    put(b, I, rbox(w, d1 - d0, .22, .025), (0, (d0 + d1) / 2, z - .11), ang=45, col=col)
    put(b, top, rbox(w - .05, (d1 - d0) * .62, .010, .004), (0, d0 + (d1 - d0) * .31 + .01, z + .002))


def cups(b, d, z):
    for sx in (-1, 1):
        V, F = lathe([(.004, .042), (.007, .040), (.004, .036), (-.004, .034)], 18, 'z'); _orient(b, 'chrome', V + A([sx * .046, d, z]), F, 30, lambda p: A([0, 0, 1.]))
        V, F = lathe([(.0045, .035), (.004, .0005)], 18, 'z'); _orient(b, I, V + A([sx * .046, d, z]), F, 30, lambda p: A([0, 0, 1.])); b.d[I][-1][2][:] = .008


def armrest(b, d, z, col, w=.19, l=.34):
    put(b, I, pad(w, l, .11, .35), (0, d, z), ang=60, col=col)


def int_bmw(c, b, ex, ed, ez, dw, df, zt, X):
    # curved display: two panes on one glass slab
    zc = zt + .010; h = .118
    for x0, w, rz, d, nm in ((ex + .005, .300, 0, df + .012, 'cluster'), (ex + .352, .385, 15, df + .004, 'center')):
        a = rad(rz); d_ = d + .036 * (nm == 'center')
        put(b, 'black', rbox(w + .022, .012, h + .022, .005), (x0, d_, zc), rx=7, rz=rz)
        n = A([-math.sin(a), math.cos(a), math.sin(rad(7))])
        quad_node(c, nm, 'screen', A([x0, d_, zc]) + unit(n) * .0072, n, w - .006, h - .004)
    put(b, 'black', rbox(.62, .05, .05, .01), (ex + .17, df - .03, zc - .02), rz=5)
    # trim blade with vents
    zv = zt - .115
    for sx, x, w in ((-1, -X + .085, .12), (1, X - .085, .12)):
        vent(b, x, df + .004, zv + .010, w, .040, rz=-sx * 6)
    vent(b, .075, df + .012, zv + .000, .28, .036, rz=0)
    put(b, 'chrome', rbox(.44, .008, .007, .002), (.46, df + .012, zv - .025)); put(b, 'chrome', rbox(.22, .008, .007, .002), (ex - .20, df + .012, zv - .025))
    put(b, 'black', rbox(.50, .008, .036, .003), (.46, df + .006, zv + .002), rz=0)
    # climate strip
    put(b, 'black', rbox(.29, .014, .034, .004), (.075, df + .030, zv - .065), rx=10)
    for k in range(7):
        put(b, 'chrome' if k == 3 else I, rbox(.030 if k != 3 else .024, .006, .010, .002), (.075 + (k - 3) * .038, df + .038, zv - .065), rx=10, col=SOFT)
    # glovebox line, console
    put(b, 'black', rbox(.40, .004, .004, .001), (.46, df + .036, .70))
    console(b, df - .02, ed + .10, .625, .27, DARK)
    put(b, 'chrome', rbox(.232, .50, .004, .002), (0, df + .29, .626))
    put(b, 'black', rbox(.222, .49, .006, .002), (0, df + .29, .628))
    cups(b, df + .12, .632)
    # selector lever, start button, rotary controller
    P = [(-.03, df + .30, .630), (-.03, df + .295, .665), (-.03, df + .275, .700)]
    V, F = sweep(P, (1, 0, 0), [(-.020, -.017), (.020, -.017), (.022, 0), (.016, .017), (-.016, .017), (-.022, 0)], scale=[1.0, .85, 1.1]); b.mesh('black', V, F, 60)
    put(b, 'chrome', rbox(.040, .006, .030, .003), (-.03, df + .298, .690), rx=30)
    V, F = lathe([(.0, .030), (.016, .028), (.020, .024), (.021, .0005)], 24, 'z'); _orient(b, 'black', V + A([.045, df + .37, .632]), F, 40, lambda p: A([0, 0, 1.]))
    V, F = lathe([(.0, .033), (.006, .033), (.006, .029)], 24, 'z'); _orient(b, 'chrome', V + A([.045, df + .37, .632]), F, 40, lambda p: A([0, 0, 1.]))
    for k in range(4):
        put(b, 'chrome', rbox(.016, .022, .006, .002), (-.075 + k * .001, df + .33 + k * .030, .634))
    V, F = lathe([(.0, .014), (.004, .013), (.004, .0005)], 16, 'z'); _orient(b, 'chrome', V + A([-.03, df + .40, .632]), F, 40, lambda p: A([0, 0, 1.]))
    armrest(b, ed - .06, .665, DARK)


def int_cclass(c, b, ex, ed, ez, dw, df, zt, X):
    zc = zt + .012
    # free-standing driver display
    put(b, 'black', rbox(.310, .014, .130, .006), (ex, df + .020, zc), rx=10)
    n = A([0, math.cos(rad(10)), math.sin(rad(10))]); quad_node(c, 'cluster', 'screen', A([ex, df + .020, zc]) + n * .0082, n, .292, .112)
    put(b, 'black', rbox(.12, .05, .05, .01), (ex, df - .01, zc - .06))
    # portrait centre screen flowing into the console
    a = 26; n = unit(A([-.12, math.cos(rad(a)), math.sin(rad(a))])); cs = A([.02, df + .085, .745])
    put(b, 'black', rbox(.235, .016, .305, .008), cs, rx=a, rz=7)
    quad_node(c, 'center', 'screen', cs + n * .0095, n, .212, .272)
    # three round turbine vents over the screen, one at each end
    for x in (-.075, .020, .115):
        round_vent(b, x, df - .001, zt - .052, .034)
    for sx in (-1, 1):
        round_vent(b, sx * (X - .075), df + .004, zt - .055, .040)
    # wing trim with ambient line
    put(b, I, rbox(.42, .010, .075, .004), (.43, df + .008, zt - .115), rx=4, col=(.045, .030, .020))
    put(b, 'chrome', rbox(.44, .010, .006, .002), (.43, df + .014, zt - .072)); put(b, 'chrome', rbox(.17, .010, .006, .002), (ex - .22, df + .014, zt - .072))
    put(b, 'black', rbox(.40, .004, .004, .001), (.46, df + .036, .70))
    console(b, df + .06, ed + .10, .625, .27, DARK)
    put(b, 'black', rbox(.225, .42, .008, .003), (0, df + .37, .628), ang=30)
    put(b, 'chrome', rbox(.236, .43, .004, .002), (0, df + .37, .626))
    cups(b, df + .30, .634)
    put(b, 'black', rbox(.10, .14, .016, .006), (0, df + .47, .636)); put(b, 'chrome', rbox(.012, .13, .018, .003), (0, df + .47, .637))
    # column selector stalk (right)
    V, F = sweep([(ex + .05, df + .10, c.steer[2] + .015), (ex + .15, df + .13, c.steer[2] + .002), (ex + .20, df + .14, c.steer[2] - .004)], (0, 0, 1), [(-.013, -.005), (.013, -.005), (.010, .007), (-.010, .007)], scale=[.7, 1, 1.2]); b.mesh('chrome', V, F, 50)
    armrest(b, ed - .05, .668, (.20, .13, .085))


def int_golf(c, b, ex, ed, ez, dw, df, zt, X):
    # one gloss-black band from the driver display to the centre screen
    zc = zt - .002
    put(b, 'black', rbox(.300, .030, .128, .008), (ex, df + .008, zc), rx=8)
    n = A([0, math.cos(rad(8)), math.sin(rad(8))]); quad_node(c, 'cluster', 'screen', A([ex, df + .008, zc]) + n * .0162, n, .268, .108)
    b_ = Bin()                                      # hooded brow
    P = [(ex - .172, df + .02, zc - .02), (ex - .155, df + .035, zc + .064), (ex, df + .040, zc + .076), (ex + .155, df + .035, zc + .064), (ex + .172, df + .02, zc - .02)]
    V, F = sweep(smooth_path3(P), (0, 1, 0), [(-.006, -.10), (.006, -.10), (.006, .012), (-.006, .012)]); b.mesh(I, V, F, 50, DARK)
    a = rad(8); d_ = df + .030
    put(b, 'black', rbox(.285, .016, .170, .006), (.030, d_, zc - .018), rx=10, rz=8)
    n = unit(A([-math.sin(a), math.cos(a), math.sin(rad(10))])); quad_node(c, 'center', 'screen', A([.030, d_, zc - .018]) + n * .0092, n, .262, .148)
    put(b, 'black', rbox(.44, .010, .060, .004), (.44, df + .006, zc - .085)); put(b, 'chrome', rbox(.45, .008, .005, .002), (.44, df + .012, zc - .052))
    put(b, 'black', rbox(.12, .010, .060, .004), (-X + .10, df + .006, zc - .060)); put(b, 'chrome', rbox(.13, .008, .005, .002), (-X + .10, df + .012, zc - .028))
    vent(b, .030, df + .026, zt - .148, .26, .038, n=3); vent(b, X - .085, df + .006, zt - .085, .12, .046, rz=-5, n=3); vent(b, -X + .085, df + .006, zt - .085, .12, .046, rz=5, n=3)
    put(b, 'black', rbox(.40, .004, .004, .001), (.46, df + .036, .70))
    put(b, 'black', rbox(.20, .012, .022, .003), (.030, df + .036, zt - .195))
    for k in range(5):
        put(b, I, rbox(.024, .005, .009, .002), (.030 + (k - 2) * .036, df + .044, zt - .195), col=SOFT)
    console(b, df - .02, ed + .08, .600, .25, DARK)
    # manual gear lever: gaiter, stick, knob
    gd = df + .235; z = .604
    put(b, 'chrome', rbox(.125, .15, .006, .003), (0, gd, z)); V = []
    for r, dz in ((.056, .003), (.044, .024), (.034, .030), (.026, .052), (.016, .066), (.009, .085)):
        V += [(r * math.copysign(abs(math.cos(t)) ** .7, math.cos(t)), gd - .010 * dz / .085 + r * 1.15 * math.copysign(abs(math.sin(t)) ** .7, math.sin(t)), z + dz) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    V = A(V); _orient(b, I, V, grid_faces(6, 16, True), 40, lambda p: A([p[0], p[1] - gd, .02])); b.d[I][-1][2][:] = .022
    V, F = lathe([(.080, .009), (.115, .009), (.122, .018), (.135, .025), (.155, .026), (.172, .020), (.178, .010), (.179, .0005)], 18, 'z'); _orient(b, 'black', V + A([0, gd - .012, z]), F, 60, lambda p: A([p[0], p[1] - gd, .01]))
    V, F = lathe([(.118, .0165), (.123, .0200), (.128, .0195)], 18, 'z'); _orient(b, 'chrome', V + A([0, gd - .012, z]), F, 60, lambda p: A([p[0], p[1] - gd, .01]))
    cups(b, gd + .16, z + .002)
    put(b, 'black', rbox(.022, .035, .012, .004), (-.075, gd + .10, z + .006)); put(b, 'chrome', rbox(.028, .022, .008, .003), (.075, gd - .05, z + .004))
    armrest(b, ed - .06, .665, (.05, .05, .055))


def smooth_path3(P, n=4):
    P = A(P, float); out = []
    for i in range(len(P) - 1):
        a, b, c_, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(.5 * (2 * b + (c_ - a) * t + (2 * a - 5 * b + 4 * c_ - d) * t * t + (3 * b - a - 3 * c_ + d) * t ** 3))
    return A(out + [P[-1]])


def interior_light(c):
    """dark, cheap cabin for traffic cars"""
    b = c.bin('interior'); col = (.05, .05, .053)
    if c.id == 'bus':
        inner_skin(c, b, .04, (.45, .45, .44), (.10, .10, .11))
        put(b, I, rbox(2.40, 11.6, .04, .01), (0, 6, .36), col=(.05, .055, .06))
        for sx in (-1, 1):
            for d in list(np.arange(2.5, 11.2, .85)):
                if sx > 0 and any(a - .5 < d < e + .2 for a, e in ((5.35, 6.65), (9.35, 10.55))):
                    continue
                zf = .75 if any(abs(d - a) < .75 for a in c.ax) else .42
                put(b, I, rbox(.84, .44, .10, .02), (sx * .74, d, zf + .40), col=(.03, .06, .20)); put(b, I, rbox(.84, .07, .62, .02), (sx * .74, d + .24, zf + .72), rx=-8, col=(.03, .06, .20))
            for d in (2.2, 5.2, 6.8, 9.2, 10.7):
                V, F = sweep([(sx * .42, d, .38), (sx * .42, d, 2.85)], (0, 1, 0), circ(.018, 5)); b.mesh(I, V, F, 60, (.70, .45, .02))
        put(b, I, rbox(2.2, .5, .75, .06), (0, .62, .75), col=DARK); put(b, I, rbox(.5, .5, 1.1, .08), (-.62, 1.55, .95), col=DARK); put(b, I, rbox(1.2, .05, 1.5, .02), (-.62, 1.98, 1.15), col=MID)
        return
    ed = {'octavia': 2.18, 'suv': 2.24, 'van': 1.95}[c.id]; k = {'octavia': 0, 'suv': .16, 'van': .42}[c.id]
    d0 = c.gbf[0]; W_ = c.W / 2 - .12; zb = float(c.gb[len(c.gb) // 2, 2])
    bd = min(ed + 1.1, c.L - .5) if c.id != 'van' else ed + .55
    inner_skin(c, b, .03, (.30, .30, .29), (.10, .10, .10))
    put(b, I, rbox(2 * W_, bd + .5 - d0, .04, .01), (0, (bd + .5 + d0) / 2, .30 + k), col=(.02, .02, .02))
    put(b, I, rbox(2 * W_ - .20, .36, .30, .06), (0, d0 + .36, zb - .16), col=DARK)
    for sx in (-1, 1):
        put(b, I, rbox(.50, .50, .16, .05), (sx * .37, ed - .33, .50 + k), col=col); put(b, I, rbox(.50, .13, .66, .05), (sx * .37, ed + .06, .80 + k), rx=-20, col=col)
        put(b, I, rbox(.26, .10, .19, .04), (sx * .37, ed + .20, 1.20 + k), rx=-14, col=col)
        put(b, I, rbox(.03, bd - d0 - .40, zb - .33 - k, .01), (sx * (W_ + .01), (bd + d0 + .40) / 2, (zb + .30 + k) / 2), col=DARK)
    V, F = sweep([(-.37 + .18 * math.cos(t), ed - .52 - .075 * math.sin(t), .90 + k + .165 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)], (0, .9, .4), circ(.015, 5), closed_path=True); b.mesh(I, V, F, 60, DARK)
    if c.id == 'van':
        put(b, I, rbox(1.60, .04, 1.90, .01), (0, bd, 1.33), col=(.14, .14, .14)); return
    put(b, I, rbox(1.24, .46, .16, .05), (0, ed + .52, .50 + k), col=col); put(b, I, rbox(1.24, .13, .60, .05), (0, ed + .88, .80 + k), rx=-22, col=col)
    put(b, I, rbox(1.24, c.gb[-1, 1] - ed - 1.05, .02, .005), (0, (c.gb[-1, 1] + ed + 1.0) / 2, zb - .03), col=DARK)


def bake_ao(c, name='interior', rays=28, dist=.55, floor=.22):
    """multiply vertex colours with ray-cast ambient occlusion"""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    P = [p[0] for n in ('interior', 'body') for m, L in c.bins[n].d.items() if m not in ('glass', 'lens') for p in L]
    P = np.concatenate(P); V = P.reshape(-1, 3)
    bv = BVHTree.FromPolygons(V.tolist(), np.arange(len(V)).reshape(-1, 3).tolist())
    rng = np.random.default_rng(3); g = (1 + 5 ** .5) / 2; i = np.arange(rays) + .5
    z = 1 - i / rays; r = np.sqrt(1 - z * z); th = 2 * math.pi * i / g
    H = np.stack([r * np.cos(th), r * np.sin(th), z], -1); w = z / z.sum()
    memo = {}
    for m in (I,):
        for P, N, C, U in c.bins[name].d.get(m, []):
            for a in range(len(P)):
                for k in range(3):
                    p, n = P[a, k], N[a, k]; key = (*np.round(p, 3), *np.round(n, 1))
                    v = memo.get(key)
                    if v is None:
                        t = np.array([1., 0, 0]) if abs(n[0]) < .8 else np.array([0, 1., 0])
                        t = unit(np.cross(n, t)); q = np.cross(n, t)
                        D = H[:, :1] * t + H[:, 1:2] * q + H[:, 2:] * n
                        o = Vector(p + n * .004); v = 0
                        for dv, ww in zip(D, w):
                            h = bv.ray_cast(o, Vector(dv), dist)[3]
                            v += ww * (1 if h is None else min(1, h / dist) ** .7 * .9)
                        memo[key] = v
                    C[a, k] *= floor + (1 - floor) * min(1, v * 1.25)


CARS = {'bmw3': bmw3, 'cclass': cclass, 'golf': golf, 'octavia': octavia, 'suv': suv, 'van': van, 'bus': bus}
HERO = ('bmw3', 'cclass', 'golf')


def build(id, level='full'):
    """returns the Car with bins body / wheel / plate ..."""
    lod = level == 'lod'
    q = .24 if lod else (.90 if id in HERO else .42)
    c = CARS[id](q, lod)
    c.finish(c.bins['half'])
    if id == 'bus':
        l = bus(q, lod, -1); l.finish(l.bins['half']); c.left = l.bins['half']
    c.assemble()
    if not lod:
        if id in HERO:
            interior(c)
        else:
            interior_light(c)
        bake_ao(c, rays=28 if id in HERO else 12)
    c.wh = wheel(c.rw, c.tw, c.rr, WHEELS[id], 0 if lod else (2 if id in HERO else 1))
    return c


def export_nodes(c, parent=None):
    """Blender objects for one full model"""
    top = empty(c.id)
    e = (.0004, .006) if c.id in HERO else ((.0018 if c.id == "suv" else .0015), .007)
    for m in [m for m in c.bins['interior'].d if m not in COLOURED]:      # keep one vertex-coloured primitive in the cabin node
        c.bins['body'].d.setdefault(m, []).extend(c.bins['interior'].d.pop(m))
    for k in ('body', 'interior'):
        c.bins[k] = slim(c.bins[k], *e)
    c.wh = slim(c.wh, *e)
    obs = [make_object(c.id + '_body', c.bins['body'], c.L, (0, c.L / 2, 0), top)]
    R = c.wh; Lw = R.mirrored(); me = {}
    for nm, sx, d in (('FL', -1, c.ax[0]), ('FR', 1, c.ax[0]), ('RL', -1, c.ax[1]), ('RR', 1, c.ax[1])):
        k = 'L' if sx < 0 else 'R'
        o = make_object('%s_wheel_%s' % (c.id, nm), Lw if sx < 0 else R, None, (0, 0, 0), top) if k not in me else None
        if o is None:
            import bpy
            o = bpy.data.objects.new('%s_wheel_%s' % (c.id, nm), me[k]); bpy.context.scene.collection.objects.link(o); o.parent = top
        me[k] = o.data
        o.location = (sx * c.tx, c.L / 2 - d, c.rw)
        obs.append(o)
    if 'interior' in c.bins:
        obs.append(make_object(c.id + '_interior', c.bins['interior'], c.L, (0, c.L / 2, 0), top))
    for nm, b, o in getattr(c, 'quads', []):
        obs.append(make_object('%s_%s' % (c.id, nm), b, c.L, o, top, uv=True))
    if hasattr(c, 'steer'):
        o = make_object(c.id + '_steering', steering(c, c.id), None, (0, 0, 0), top)
        x, d, z = c.steer; o.location = (x, c.L / 2 - d, z); o.rotation_euler = (rad(-24), 0, 0); obs.append(o)
        x, d, z = c.eye; empty(c.id + '_eye', (x, c.L / 2 - d, z), top)
    if 'plate' in c.bins:
        obs.append(make_object(c.id + '_plate', c.bins['plate'], c.L, (0, c.L / 2, 0), top, uv=True))
    return top, obs


def export_lod(c):
    """single joined mesh with the wheels in"""
    b = Bin(); b.merge(c.bins['body'])
    for P, N, C, U in c.bins['body'].d.get('glass', []):       # something dark behind the panes
        b.add('black', P - N * .02, N)
    for sx in (-1, 1):
        w = c.wh if sx > 0 else c.wh.mirrored()
        for d in c.ax:
            b.merge(w, lambda V, d=d, sx=sx: V + A([sx * c.tx, d, c.rw]))
    if 'plate' in c.bins:
        b.merge(c.bins['plate'])
    err = .002
    while True:
        r = slim(b, err, .5 * err, ('plate',))
        if r.tris() <= 2950:
            break
        err *= 1.2
    b = r
    o = make_object(c.id + '_lod', b, c.L, (0, c.L / 2, 0), None, uv=True)
    return o, [o]


def merge_materials(path):
    """the exporter writes a second copy of a material for vertex-coloured meshes; keep one per name"""
    import json, struct
    raw = open(path, 'rb').read(); n = struct.unpack('<I', raw[12:16])[0]
    j = json.loads(raw[20:20 + n]); rest = raw[20 + n:]
    first, new, remap = {}, [], {}
    for k, m in enumerate(j['materials']):
        if m['name'] not in first:
            first[m['name']] = len(new); new.append(m)
        remap[k] = first[m['name']]
    j['materials'] = new
    for me in j['meshes']:
        for p in me['primitives']:
            if 'material' in p:
                p['material'] = remap[p['material']]
    t = json.dumps(j, separators=(',', ':')).encode(); t += b' ' * (-len(t) % 4)
    open(path, 'wb').write(struct.pack('<4sII', b'glTF', 2, 20 + len(t) + len(rest)) + struct.pack('<I4s', len(t), b'JSON') + t + rest)


def export_glb(path, ids):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear(); materials(); plate_texture()
    for i in ids:
        c = build(i); _, obs = export_nodes(c); t = tri_count(obs)
        l = build(i, 'lod'); _, lo = export_lod(l)
        print('%-8s full %6d  lod %5d' % (i, sum(t.values()), sum(tri_count(lo).values())), {k.split('_', 1)[1]: v for k, v in t.items() if v > 100}, flush=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', export_yup=True, export_apply=False, export_animations=False, export_skins=False,
                              export_morph=False, export_cameras=False, export_lights=False, export_vertex_color='ACTIVE', export_all_vertex_colors=False)
    merge_materials(path)
    print(path, round(os.path.getsize(path) / 1e6, 2), 'MB')


def tri_count(obs):
    return {o.name: len(o.data.polygons) for o in obs if o.data}


# ------------------------------------------------------------------ Blender side
def to_blender(L):
    return lambda V: np.stack([V[..., 0], L / 2 - V[..., 1], V[..., 2]], -1)


MATS = {}


def materials():
    import bpy
    def m(name, col, rough=.5, metal=0., alpha=1., emit=None, coat=0., es=1.):
        if name in MATS:
            return
        mt = bpy.data.materials.new(name)
        try:
            mt.use_nodes = True
        except Exception:
            pass
        mt.use_backface_culling = True
        b = mt.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*col, 1)
        b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
        b.inputs['Alpha'].default_value = alpha
        b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .04
        if emit:
            b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = es
        if alpha < 1:
            mt.surface_render_method = 'BLENDED'
        MATS[name] = mt
    m('paint', (.42, .45, .49), .32, .55, coat=1)
    m('glass', (.012, .016, .018), .03, 0, .38)
    m('lens', (.16, .18, .20), .02, 0, .09)
    m('chrome', (.72, .73, .75), .16, 1)
    m('black', (.014, .014, .016), .42)
    m('tyre', (.017, .017, .018), .85)
    m('rim', (.40, .41, .43), .28, .9)
    m('interior', (1, 1, 1), .72)
    m('screen', (.004, .005, .008), .12, emit=(.03, .06, .10))
    m('mirror', (.85, .87, .9), .03, 1)
    m('plate', (.92, .92, .92), .4)
    m('light_head', (.9, .93, 1), .15, emit=(.55, .6, .7), es=.6)
    m('light_tail', (.17, .002, .004), .15, emit=(.05, .0, .0005), coat=1)
    m('light_brake', (.50, .006, .008), .2, emit=(.18, .001, .002), coat=1)
    m('light_ind_L', (.55, .17, .02), .2, emit=(.04, .012, 0), coat=1)
    m('light_ind_R', (.55, .17, .02), .2, emit=(.04, .012, 0), coat=1)
    m('light_rev', (.8, .8, .82), .2, emit=(.06, .06, .06), coat=1)


def plate_texture():
    """generic Lithuanian plate, embedded in the glb"""
    import bpy, tempfile
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (520, 112), (236, 236, 232)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 44, 112), fill=(10, 50, 150))
    for k in range(12):
        a = math.pi * k / 6; x, y = 22 + 13 * math.cos(a), 32 + 13 * math.sin(a); d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(250, 210, 30))
    d.text((22, 84), 'LT', font=ImageFont.load_default(28), fill='white', anchor='mm')
    d.text((282, 56), 'KNS 204', font=ImageFont.load_default(98), fill=(16, 16, 18), anchor='mm', stroke_width=2, stroke_fill=(16, 16, 18))
    d.rectangle((0, 0, 519, 111), outline=(30, 30, 30), width=3)
    p = os.path.join(tempfile.gettempdir(), 'plate_lt.png'); im.save(p)
    img = bpy.data.images.load(p); img.pack()
    nt = MATS['plate'].node_tree; t = nt.nodes.new('ShaderNodeTexImage'); t.image = img
    nt.links.new(t.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])


COLOURED = {'interior'}


def simplify(P, N, C, err, wn, wc=.02):
    """collapse redundant triangles of one material to within err metres; hard edges and outline are kept"""
    import meshoptimizer as mo
    key = np.concatenate([np.round(P.reshape(-1, 3) * 2e4), np.round(N.reshape(-1, 3) * 40), np.round(C.reshape(-1, 3) * 60)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    # identical positions must be bit-identical so that seams stay closed
    pk = np.round(P.reshape(-1, 3)[first] * 2e4)
    V = np.ascontiguousarray((pk / 2e4).astype(np.float32)); At = np.ascontiguousarray(np.concatenate([N.reshape(-1, 3), C.reshape(-1, 3)], 1)[first].astype(np.float32))
    I_ = inv.ravel().astype(np.uint32); t = I_.reshape(-1, 3)
    I_ = np.ascontiguousarray(t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])].ravel())
    out = np.zeros(len(I_), np.uint32)
    import ctypes as ct
    from meshoptimizer._loader import lib       # the wrapper's own argtypes are wrong, so call the C function directly
    f = lib.meshopt_simplifyWithAttributes; f.restype = ct.c_size_t
    vp, sz = ct.c_void_p, ct.c_size_t
    f.argtypes = [vp, vp, sz, vp, sz, sz, vp, sz, vp, sz, vp, sz, ct.c_float, ct.c_uint, vp]
    W = np.array([wn] * 3 + [wc] * 3, np.float32)
    k = f(out.ctypes.data, I_.ctypes.data, len(I_), V.ctypes.data, len(V), 12, At.ctypes.data, 24, W.ctypes.data, 6, None, 0, err, mo.SIMPLIFY_ERROR_ABSOLUTE, None)
    t = out[:k].reshape(-1, 3)
    return V[t].astype(float), unit(At[t, :3]), At[t, 3:].astype(float)


def slim(b, err, wn, skip=('plate', 'mirror', 'screen')):
    r = Bin()
    for m, L in b.d.items():
        P, N, C, U = [np.concatenate([p[i] for p in L]) for i in range(4)]
        if m in skip:
            r.add(m, P, N, C, U)
        else:
            r.add(m, *simplify(P, N, C, err, wn))
    return r


def make_object(name, bin_, L=None, origin=(0, 0, 0), parent=None, uv=False, conv=True, colours=None):
    """Bin -> Blender mesh object. origin in authoring space."""
    import bpy
    mats = [m for m in bin_.d if sum(len(p[0]) for p in bin_.d[m])]
    P, N, C, U, I = [], [], [], [], []
    for k, m in enumerate(mats):
        for p, n, cc, u in bin_.d[m]:
            P.append(p); N.append(n); C.append(cc); U.append(u); I.append(np.full(len(p), k))
    P = np.concatenate(P); N = np.concatenate(N); C = np.concatenate(C); U = np.concatenate(U); I = np.concatenate(I)
    if conv:
        P = P - A(origin)
        P = np.stack([P[..., 0], -P[..., 1], P[..., 2]], -1)[:, ::-1]
        N = np.stack([N[..., 0], -N[..., 1], N[..., 2]], -1)[:, ::-1]
        C = C[:, ::-1]; U = U[:, ::-1]
    V = P.reshape(-1, 3)
    key = np.round(V * 2e4).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    F = inv.reshape(-1, 3)
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])
    F, N, C, U, I = F[ok], N[ok], C[ok], U[ok], I[ok]
    # drop exact duplicate faces (Blender refuses them)
    _, u = np.unique(np.sort(F, 1), axis=0, return_index=True)
    if len(u) < len(F):
        u.sort(); F, N, C, U, I = F[u], N[u], C[u], U[u], I[u]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V[first].tolist(), [], F.tolist())
    for m in mats:
        me.materials.append(MATS[m])
    me.polygons.foreach_set('material_index', I.astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    if uv:
        l = me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', U.reshape(-1).astype(np.float32))
    if colours if colours is not None else any(m in COLOURED for m in mats):
        a = me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
        cc = np.concatenate([C.reshape(-1, 3), np.ones((len(F) * 3, 1))], 1)
        a.data.foreach_set('color', cc.reshape(-1).astype(np.float32))
    me.normals_split_custom_set(N.reshape(-1, 3).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if L is not None:
        ob.location = (origin[0], L / 2 - origin[1], origin[2])
    if parent:
        ob.parent = parent
    return ob


def empty(name, loc=(0, 0, 0), parent=None):
    import bpy
    o = bpy.data.objects.new(name, None); o.empty_display_size = .2
    bpy.context.scene.collection.objects.link(o); o.location = loc
    if parent:
        o.parent = parent
    return o


# ------------------------------------------------------------------ previews
def studio(samples=24, res=640):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 16
    sc.render.resolution_x = res; sc.render.resolution_y = int(res * .6)
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    w = bpy.data.worlds.new('w'); sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree; bg = nt.nodes['Background']
    tc = nt.nodes.new('ShaderNodeTexCoord'); sx = nt.nodes.new('ShaderNodeSeparateXYZ'); cr = nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(tc.outputs['Generated'], sx.inputs[0]); nt.links.new(sx.outputs['Z'], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])
    e = cr.color_ramp.elements
    e[0].position = 0; e[0].color = (.05, .052, .055, 1); e[1].position = 1; e[1].color = (.30, .45, .75, 1)
    for p, c in ((.02, (.10, .10, .10, 1)), (.035, (.75, .8, .85, 1)), (.25, (.65, .75, .9, 1))):
        n = e.new(p); n.color = c
    bg.inputs[1].default_value = .9
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = 3.2; l.angle = .03; l.color = (1, .93, .82)
    o = bpy.data.objects.new('sun', l); sc.collection.objects.link(o); o.rotation_euler = (rad(50), 0, rad(-98))
    bpy.ops.mesh.primitive_plane_add(size=200); g = bpy.context.object; g.name = '_ground'
    mt = bpy.data.materials.new('_g')
    try:
        mt.use_nodes = True
    except Exception:
        pass
    mt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.10, .10, .105, 1)
    mt.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .8
    g.data.materials.append(mt)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    # emulate back-face culling in Cycles
    for m in MATS.values():
        nt = m.node_tree; out = nt.nodes['Material Output']; src = out.inputs[0].links[0].from_socket
        if m.name == 'interior':
            at = nt.nodes.new('ShaderNodeVertexColor'); at.layer_name = 'Color'
            nt.links.new(at.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color'])
        ge = nt.nodes.new('ShaderNodeNewGeometry'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(ge.outputs['Backfacing'], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])


def shot(path, loc, target, lens=50, res=None):
    import bpy
    from mathutils import Vector
    sc = bpy.context.scene; cam = sc.camera
    cam.location = loc; cam.data.lens = lens; cam.data.clip_start = .02
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def views(L, H):
    r = max(L, 4.5) / 4.6
    m = H / 2 * .92
    return {'front': ((-3.1 * r, 5.3 * r, 1.45 * r), (0, .25, m), 50), 'side': ((-9.5 * r, 0, 1.0), (0, 0, m), 62),
            'rear': ((-3.1 * r, -5.3 * r, 1.55 * r), (0, -.25, m), 50), 'nose': ((0, 8.5 * r, .9), (0, 0, m), 75),
            'tail': ((0, -8.5 * r, .95), (0, 0, m), 75), 'top': ((-.01, 1.5, 9 * r), (0, 0, 0), 50),
            'q': ((-1.9 * r, 3.6 * r, 1.0), (-.45, 1.4 * r, .6), 50), 'qr': ((-1.9 * r, -3.6 * r, 1.1), (-.45, -1.4 * r, .7), 50)}


def verify(path):
    """re-import the glb and compare it with the contract"""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    ok = True; O = bpy.data.objects
    def bad(*a):
        nonlocal ok; ok = False; print('  FAIL', *a)
    def box_(obs):
        P = np.concatenate([np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) for o in obs]); return P.min(0), P.max(0)
    known = {'paint', 'glass', 'chrome', 'black', 'tyre', 'rim', 'interior', 'screen', 'plate', 'mirror', 'lens', 'light_head', 'light_tail', 'light_brake', 'light_ind_L', 'light_ind_R', 'light_rev'}
    ms = {m.name.split('.')[0] for m in bpy.data.materials if m.users}; print('materials', sorted(ms))
    if ms - known:
        bad('materials', ms - known)
    dims = {}
    for i, f in CARS.items():
        c = f(.24, True)
        need = [i, i + '_body', i + '_lod'] + [i + '_wheel_' + w for w in ('FL', 'FR', 'RL', 'RR')] + ([i + n for n in ('_steering', '_cluster', '_eye', '_mirror_in', '_mirror_L', '_mirror_R')] if i in HERO else [])
        for n in need:
            if n not in O:
                bad('missing', n)
        lo, hi = box_([o for o in O if o.data and (o.parent and o.parent.name == i)])
        P = np.array([v.co[:] for v in O[i + '_body'].data.vertices])
        skin = [p for p in O[i + '_body'].data.polygons if O[i + '_body'].data.materials[p.material_index].name == 'paint']
        ix = np.unique([k for p in skin for k in p.vertices]); w = 2 * c.G[..., 0].max(); ln = np.ptp(P[ix][:, 1])
        t = sum(len(o.data.polygons) for o in O if o.data and o.parent and o.parent.name == i); tl = len(O[i + '_lod'].data.polygons)
        for w_, sx, sy in (('FL', -1, 1), ('FR', 1, 1), ('RL', -1, -1), ('RR', 1, -1)):
            l = O[i + '_wheel_' + w_].matrix_world.translation
            e = (sx * c.tx, c.L / 2 - c.ax[0 if sy > 0 else 1], c.rw)
            if max(abs(a - b) for a, b in zip(l, e)) > .002:
                bad(i, w_, tuple(l), e)
        # the windscreen side must be +Y in Blender = -Z in glTF: the head lamps are there
        h = [O[i + '_body'].matrix_world @ p.center for p in O[i + '_body'].data.polygons if O[i + '_body'].data.materials[p.material_index].name == 'light_head']
        if min(p.y for p in h) < 0:
            bad(i, 'front')
        if t > (70000 if i in HERO else 25000) or tl > 3000:
            bad(i, 'triangles', t, tl)
        print('%-8s body L %.3f  W %.3f (mirrors %.3f)  H %.3f  ground %.3f  tris %d / lod %d' % (i, ln, w, hi[0] - lo[0], hi[2], lo[2], t, tl))
    print('VERIFY', 'ok' if ok else 'FAILED', round(os.path.getsize(path) / 1e6, 2), 'MB')


PAINTS = {'bmw3': (.02, .06, .17), 'cclass': (.36, .37, .38), 'golf': (.62, .62, .61), 'octavia': (.05, .07, .06), 'suv': (.015, .015, .017), 'van': (.65, .65, .64), 'bus': (.45, .02, .03)}


def sheet(path, glb):
    """contact sheet rendered from the exported file"""
    import bpy, tempfile
    from PIL import Image, ImageDraw, ImageFont
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); MATS.clear()
    for m in bpy.data.materials:
        MATS[m.name] = m
    studio(20, 480); O = bpy.data.objects; R = []; T = tempfile.gettempdir()
    pb = MATS['paint'].node_tree.nodes['Principled BSDF'].inputs['Base Color']; ga = MATS['glass'].node_tree.nodes['Principled BSDF'].inputs['Alpha']
    fnt = ImageFont.load_default(16)
    for i, f in CARS.items():
        c = f(.24, True); pb.default_value = (*PAINTS[i], 1); V = views(c.L, c.H); row = []
        for k in ('front', 'side', 'rear', 'x'):
            lod = k == 'x' and i not in HERO; eye = k == 'x' and not lod
            for o in O:
                if o.type == 'MESH' and o.name != '_ground':
                    o.hide_render = not (o.name == i + '_lod' if lod else (o.parent and o.parent.name == i))
            ga.default_value = .05 if eye else .38; bpy.context.scene.view_settings.exposure = 1.6 if eye else 0
            v = V['front'] if lod else V.get(k)
            if eye:
                e = O[i + '_eye'].matrix_world.translation; v = (tuple(e), (e.x + .14, e.y + 2, e.z - .28), 17)
            q = os.path.join(T, 'sheet.png'); shot(q, *v); im = Image.open(q).convert('RGB')
            ImageDraw.Draw(im).text((8, 6), i + {'x': '_lod' if lod else ' driver eye'}.get(k, ' ' + k), font=fnt, fill=(20, 20, 20)); row.append(im)
        R.append(row)
    w, h = R[0][0].size; S = Image.new('RGB', (w * 4, h * len(R)))
    for y, r in enumerate(R):
        for x, im in enumerate(r):
            S.paste(im, (x * w, y * h))
    S.save(path)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--only'); ap.add_argument('--out', default=os.path.join(ROOT, 'game', 'assets', 'cars.glb'))
    ap.add_argument('--sheet', action='store_true', help='only re-render docs/cars.png from the existing glb')
    a = ap.parse_args()
    if not a.sheet:
        export_glb(a.out, a.only.split(',') if a.only else list(CARS))
        if not a.only:
            verify(a.out)
    else:
        sheet(os.path.join(ROOT, 'docs', 'cars.png'), a.out)
