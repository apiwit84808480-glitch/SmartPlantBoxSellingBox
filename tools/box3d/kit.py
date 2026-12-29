"""Small modelling kit. Everything is modelled in the web scene's axes (Y up), then turned to Blender's (Z up)."""
import math, random
import numpy as np
import bpy, bmesh

R = random.Random(7)
KINDS = ['plain', 'board', 'soil', 'leaf', 'brushed', 'perf', 'pcb', 'floor', 'pot', 'stem']


# ---------- transforms ----------
def T(x=0, y=0, z=0):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m
def S(x, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z
    return np.diag([x, y, z, 1.0])
def RX(a): c, s = math.cos(a), math.sin(a); return np.array([[1,0,0,0],[0,c,-s,0],[0,s,c,0],[0,0,0,1.0]])
def RY(a): c, s = math.cos(a), math.sin(a); return np.array([[c,0,s,0],[0,1,0,0],[-s,0,c,0],[0,0,0,1.0]])
def RZ(a): c, s = math.cos(a), math.sin(a); return np.array([[c,-s,0,0],[s,c,0,0],[0,0,1,0],[0,0,0,1.0]])
def quat_m(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 0], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 0],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y), 0], [0, 0, 0, 1.0]])
C = np.array([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1.0]])   # web axes -> Blender axes
PI = math.pi


def hexc(h):
    return ((h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255)


class Mat:
    def __init__(s, color, rough=0.5, metal=0.0, kind='plain'):
        s.c = hexc(color) if isinstance(color, int) else color
        s.r, s.m, s.k = rough, metal, KINDS.index(kind)
    def tint(s, f):
        return Mat(tuple(min(1, max(0, v * f)) for v in s.c), s.r, s.m, KINDS[s.k])


# A shape is a dict: v (n,3), f list of index tuples, n per-face-corner normals, uv/luv/col per corner or None
def shape(v, f, n=None, uv=None, luv=None, col=None):
    return dict(v=np.asarray(v, float), f=f, n=n, uv=uv, luv=luv, col=col)


def face_normals(v, f):
    out, ar = [], []
    for q in f:
        p = v[list(q)]
        c = np.zeros(3)
        for i in range(1, len(q) - 1):
            c += np.cross(p[i] - p[0], p[i + 1] - p[0])
        l = np.linalg.norm(c)
        out.append(c / l if l > 1e-14 else np.array([0, 1.0, 0])); ar.append(l / 2)
    return np.array(out), np.array(ar)


def hard_normals(v, f, power=2.0):
    """Corner normals led by the biggest neighbouring face: flat faces stay flat, chamfers catch the light."""
    fn, ar = face_normals(v, f)
    vn = np.zeros((len(v), 3))
    for q, n, a in zip(f, fn, ar):
        for i in q: vn[i] += n * (a ** power)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-20)
    return [[vn[i] for i in q] for q in f]


def flat_normals(v, f):
    fn, _ = face_normals(v, f)
    return [[n] * len(q) for q, n in zip(f, fn)]


def from_bm(bm, flat=False):
    bm.verts.ensure_lookup_table(); bm.verts.index_update()
    v = np.array([p.co[:] for p in bm.verts]); f = [tuple(x.index for x in q.verts) for q in bm.faces]
    bm.free()
    return shape(v, f, flat_normals(v, f) if flat else hard_normals(v, f))


def rbox(w, h, d, r=0.012, seg=1):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for p in bm.verts: p.co.x *= w; p.co.y *= h; p.co.z *= d
    r = min(r, min(w, h, d) * 0.45)
    if r > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    return from_bm(bm)


def box(w, h, d):
    return rbox(w, h, d, 0)if False else _box(w, h, d)
def _box(w, h, d):
    x, y, z = w / 2, h / 2, d / 2
    v = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),(-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
    f = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(0,4,7,3)]
    v = np.array(v, float); return shape(v, f, flat_normals(v, f))


def prism(pts, depth, r=0.01, seg=1):
    """2D outline (counter-clockwise, x/y) pushed along z, with chamfered edges."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, -depth / 2)) for x, y in pts]
    face = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[face])
    for g in ex['geom']:
        if isinstance(g, bmesh.types.BMVert): g.co.z += depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if r > 0:
        rims = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
        bmesh.ops.bevel(bm, geom=rims, offset=r, segments=seg, profile=0.5, affect='EDGES', clamp_overlap=True)
    bm.faces.ensure_lookup_table()
    bmesh.ops.triangulate(bm, faces=[q for q in bm.faces if len(q.verts) > 4])
    s = from_bm(bm); return s


def lathe(profile, seg=32, closed=False, wobble=None, sharp=50):
    """Spin (radius, y) points around Y. Small steps between long ones read as chamfers."""
    P = np.array(profile, float); n = len(P)
    m = n if closed else n - 1
    segs = []
    for i in range(m):
        a, b = P[i], P[(i + 1) % n]; d = b - a; l = np.hypot(*d)
        segs.append((np.array([d[1], -d[0]]) / max(l, 1e-9), l))
    def pn(i, side):   # normal at profile point i as seen from segment `side`
        prv = segs[(i - 1) % m] if (closed or i > 0) else None
        nxt = segs[i % m] if (closed or i < n - 1) else None
        me = prv if side == 'prev' else nxt; ot = nxt if side == 'prev' else prv
        if ot is None: return me[0]
        ang = math.degrees(math.acos(max(-1, min(1, float(me[0] @ ot[0])))))
        if ang > sharp: return me[0]
        q = me[0] * me[1] ** 3 + ot[0] * ot[1] ** 3
        return q / max(np.hypot(*q), 1e-12)
    v, f, ns, uv = [], [], [], []
    for i in range(n):
        for k in range(seg):
            a = 2 * PI * k / seg; r, y = P[i]
            if wobble: r, y = wobble(a, r, y, i)
            v.append((r * math.sin(a), y, r * math.cos(a)))
    ylen = np.concatenate([[0], np.cumsum([s[1] for s in segs])])
    rmax = max(P[:, 0])
    for i in range(m):
        j = (i + 1) % n
        na, nb = pn(i, 'next'), pn(j, 'prev')
        for k in range(seg):
            k2 = (k + 1) % seg; a0, a1 = 2 * PI * k / seg, 2 * PI * (k + 1) / seg
            q = [(i, k, a0, na), (i, k2, a1, na), (j, k2, a1, nb), (j, k, a0, nb)]
            u = [(a0 * rmax, ylen[i]), (a1 * rmax, ylen[i]), (a1 * rmax, ylen[i + 1]), (a0 * rmax, ylen[i + 1])]
            if P[i][0] < 1e-6: q.pop(1); u.pop(1)
            elif P[j][0] < 1e-6: q.pop(3); u.pop(3)
            f.append(tuple(ii * seg + kk for ii, kk, _, _ in q))
            ns.append([np.array([nn[0] * math.sin(aa), nn[1], nn[0] * math.cos(aa)]) for _, _, aa, nn in q])
            uv.append(u)
    s = shape(v, f, ns, uv)
    # flat caps unwrap badly as strips: let the auto unwrap handle anything that isn't a simple wall
    wall = [P[i][0] > 1e-6 and P[(i + 1) % n][0] > 1e-6 for i in range(m) for _ in range(seg)]
    s['uv'] = [u if w else None for u, w in zip(uv, wall)]
    if wobble: s['n'] = hard_normals(s['v'], f, 1.0)
    return s


def cyl(r0, r1, h, seg=24, ch=0.01):
    """Chamfered cylinder along Y, centred. r0 = top radius, r1 = bottom."""
    ch = min(ch, h * 0.4, min(r0, r1) * 0.5)
    return lathe([(0, -h/2), (r1 - ch, -h/2), (r1, -h/2 + ch), (r0, h/2 - ch), (r0 - ch, h/2), (0, h/2)], seg)


def torus(R0, r, seg=32, ring=8):
    return lathe([(R0 + r * math.cos(2*PI*k/ring), r * math.sin(2*PI*k/ring)) for k in range(ring)], seg, closed=True, sharp=181)


def simplify(pts, tol):
    P = np.array(pts, float)
    keep = np.zeros(len(P), bool); keep[0] = keep[-1] = True
    st = [(0, len(P) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2: continue
        d = P[b] - P[a]; l = np.linalg.norm(d)
        q = P[a + 1:b] - P[a]
        dist = np.linalg.norm(np.cross(q, d / l), axis=1) if l > 1e-9 else np.linalg.norm(q, axis=1)
        i = int(dist.argmax())
        if dist[i] > tol: i += a + 1; keep[i] = True; st += [(a, i), (i, b)]
    return P[keep]


def tube(pts, r, seg=8, tol=0.0015, cap=True, col=None):
    P = simplify(pts, tol) if tol else np.array(pts, float)
    n = len(P); rad = np.array([r(i / (n - 1)) for i in range(n)]) if callable(r) else np.full(n, r)
    d = np.diff(P, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]]); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    u = np.cross(t[0], [0, 1, 0] if abs(t[0][1]) < 0.9 else [1, 0, 0]); u /= np.linalg.norm(u)
    v, f, ns, uv, cols = [], [], [], [], []
    fr = []
    for i in range(n):
        u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u); w = np.cross(t[i], u)
        fr.append((u.copy(), w.copy()))
        # keep the wall thickness right through a mitred bend
        k = 1.0
        if 0 < i < n - 1: k = 1 / max(0.6, float(t[i] @ d[i]))
        for j in range(seg):
            a = 2 * PI * j / seg
            v.append(P[i] + (u * math.cos(a) + w * math.sin(a)) * rad[i] * (k if k < 1.3 else 1.3))
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    circ = 2 * PI * float(rad.max())
    for i in range(n - 1):
        for j in range(seg):
            j2 = (j + 1) % seg
            f.append((i*seg + j, i*seg + j2, (i+1)*seg + j2, (i+1)*seg + j))
            ns.append([fr[a][0] * math.cos(2*PI*b/seg) + fr[a][1] * math.sin(2*PI*b/seg) for a, b in ((i,j),(i,j2),(i+1,j2),(i+1,j))])
            c_ = int((L[i] + L[i+1]) / 2 / 2.4); o_, y_ = c_ * circ * 1.7, c_ * 2.4      # long wires unwrap in lengths
            uv.append([(o_ + j/seg*circ, L[i] - y_), (o_ + (j+1)/seg*circ, L[i] - y_), (o_ + (j+1)/seg*circ, L[i+1] - y_), (o_ + j/seg*circ, L[i+1] - y_)])
            if col: cols.append([col(L[i]/L[-1])] * 2 + [col(L[i+1]/L[-1])] * 2)
    if cap:
        for i, sgn in ((0, -1), (n - 1, 1)):
            q = [i*seg + j for j in range(seg)]
            if sgn < 0: q = q[::-1]
            f.append(tuple(q)); ns.append([t[i] * sgn] * seg); uv.append(None)
            if col: cols.append([col(0 if i == 0 else 1)] * seg)
    return shape(v, f, ns, uv, col=cols or None)


def grid(nu, nv, fn, col=None, two=0.0):
    """Sheet from fn(u, v) -> xyz with u, v in 0..1. `two` > 0 gives it a thickness."""
    V = np.array([[fn(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)], float)
    v = V.reshape(-1, 3); idx = lambda i, j: i * (nv + 1) + j
    f = [(idx(i, j), idx(i+1, j), idx(i+1, j+1), idx(i, j+1)) for i in range(nu) for j in range(nv)]
    luv = [[(a / nu, b / nv) for a, b in ((i, j), (i+1, j), (i+1, j+1), (i, j+1))] for i in range(nu) for j in range(nv)]
    lu = np.linalg.norm(V[1:, nv//2] - V[:-1, nv//2], axis=1).sum(); lv = max(np.linalg.norm(V[i, 1:] - V[i, :-1], axis=1).sum() for i in range(nu + 1))
    n = hard_normals(v, f, 1.0)
    uv = [[(a * lu, b * lv) for a, b in q] for q in luv]
    cols = [[col(a, b) for a, b in q] for q in luv] if col else None
    s = shape(v, f, n, uv, luv, cols)
    if two:
        fn_, ar = face_normals(v, f); vn = np.zeros_like(v)
        for q, nn, a in zip(f, fn_, ar):
            for i in q: vn[i] += nn * a
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
        m = len(v); s['v'] = np.vstack([v + vn * two / 2, v - vn * two / 2])
        back = [tuple(i + m for i in q[::-1]) for q in f]
        rim = []
        edge = [idx(i, 0) for i in range(nu)] + [idx(nu, j) for j in range(nv)] + [idx(i, nv) for i in range(nu, 0, -1)] + [idx(0, j) for j in range(nv, 0, -1)]
        for a, b in zip(edge, edge[1:] + edge[:1]): rim.append((b, a, a + m, b + m))
        F = f + back + rim
        s['f'] = F
        s['n'] = n + [[-x for x in q[::-1]] for q in n] + flat_normals(s['v'], rim)
        s['uv'] = uv + [q[::-1] for q in uv] + [None] * len(rim)
        s['luv'] = luv + [q[::-1] for q in luv] + [[(0, 0)] * 4] * len(rim)
        if cols: s['col'] = cols + [q[::-1] for q in cols] + [[cols[0][0]] * 4] * len(rim)
    return s


def dome(r, h, seg=24, rings=6):
    return lathe([(r, 0)] + [(r * math.cos(k / rings * PI / 2), h * math.sin(k / rings * PI / 2)) for k in range(1, rings)] + [(0, h)], seg, sharp=181)


def ico(r, sub=0):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=max(1, sub), radius=r)
    return from_bm(bm, flat=True)


def rounded_rect(w, h, r, n=4):
    out = []
    for cx, cy, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, PI/2), (-w/2+r, -h/2+r, PI), (w/2-r, -h/2+r, 1.5*PI)):
        out += [(cx + r*math.cos(a0 + PI/2*k/n), cy + r*math.sin(a0 + PI/2*k/n)) for k in range(n + 1)]
    return out


def plate_with_hole(s, r_in, depth, corner=0.06, seg=48):
    """Square fan frame: rounded square outside, round duct inside, along z."""
    out = []
    for k in range(seg):
        a = 2 * PI * k / seg; c, sn = math.cos(a), math.sin(a)
        h = s / 2; t = h / max(abs(c), abs(sn)); x, y = c * t, sn * t
        q = h - corner
        if abs(x) > q and abs(y) > q:       # on the rounded corner
            px, py = math.copysign(q, x), math.copysign(q, y)
            b = c * px + sn * py; disc = b * b - (px * px + py * py - corner * corner); t = b + math.sqrt(max(disc, 0)); x, y = c * t, sn * t
        out.append((x, y))
    ch = 0.012; z = depth / 2
    rings = []
    def ring(fn, zz): rings.append([(*fn(k), zz) for k in range(seg)])
    o = lambda e: (lambda k: (out[k][0] * (1 - e / (s / 2)), out[k][1] * (1 - e / (s / 2))))
    i = lambda r: (lambda k: (r * math.cos(2*PI*k/seg), r * math.sin(2*PI*k/seg)))
    ring(o(0), -z + ch); ring(o(0), z - ch); ring(o(ch), z); ring(i(r_in + ch), z); ring(i(r_in), z - ch); ring(i(r_in), -z)
    v = np.array(rings).reshape(-1, 3); f = []
    for a in range(len(rings) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg; f.append((a*seg + k, a*seg + k2, (a+1)*seg + k2, (a+1)*seg + k))
    # back plate
    f.append(tuple(k for k in range(seg - 1, -1, -1)))
    return shape(v, f, hard_normals(v, f))


# ---------- collector ----------
class Model:
    def __init__(s):
        s.V, s.F, s.N, s.UV, s.LUV, s.COL, s.R, s.M, s.K, s.PART, s.UNIT, s.PRIM, s.np = [], [], [], [], [], [], [], [], [], [], [], [], 0
        s.nv = 0; s.part = 0; s.unit = 0; s.stack = [np.eye(4)]
    def add(s, sh, mat, M=None):
        M = s.stack[-1] @ (np.eye(4) if M is None else M)
        A = M[:3, :3]; Ni = np.linalg.inv(A).T; flip = np.linalg.det(A) < 0
        v = sh['v'] @ A.T + M[:3, 3]
        for i, q in enumerate(sh['f']):
            ns = [Ni @ n for n in sh['n'][i]]; ns = [n / max(np.linalg.norm(n), 1e-12) for n in ns]
            uv = sh['uv'][i] if sh['uv'] else None; luv = sh['luv'][i] if sh['luv'] else None; col = sh['col'][i] if sh['col'] else [mat.c] * len(q)
            q = [a + s.nv for a in q]
            if flip: q, ns, uv, luv, col = q[::-1], ns[::-1], uv and uv[::-1], luv and luv[::-1], col[::-1]
            s.F.append(q); s.N.append(ns); s.UV.append(uv); s.LUV.append(luv or [(0, 0)] * len(q)); s.COL.append(col)
            s.R.append(mat.r); s.M.append(mat.m); s.K.append(mat.k); s.PART.append(s.part); s.UNIT.append(s.unit); s.PRIM.append(s.np)
        s.V.append(v); s.nv += len(v); s.np += 1
    class _P:
        def __init__(p, m, M): p.m, p.M = m, M
        def __enter__(p): p.m.stack.append(p.m.stack[-1] @ p.M)
        def __exit__(p, *a): p.m.stack.pop()
    def at(s, M): return Model._P(s, M)
