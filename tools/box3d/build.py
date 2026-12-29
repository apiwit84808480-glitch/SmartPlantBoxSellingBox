import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
import kit
from kit import *
import parts as P
from parts import m, glass, HOMES, leds, rotor_pivots, H, Y0, W, D

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
lin = lambda c: tuple(((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92 for v in c)


def to_mesh(name, M):
    """One Blender mesh with everything placed where it sits in the finished box."""
    V = np.vstack(M.V); vp = np.zeros(len(V), int) - 1
    for q, p in zip(M.F, M.PART):
        for i in q: vp[i] = p
    X = np.zeros_like(V)
    for p in range(24):
        k = vp == p
        if k.any(): A = C @ HOMES[p]; X[k] = V[k] @ A[:3, :3].T + A[:3, 3]
    me = bpy.data.meshes.new(name); me.from_pydata(X.tolist(), [], [list(q) for q in M.F])
    nl = len(me.loops); assert nl == sum(map(len, M.F)), (nl, 'mesh lost faces')
    N = np.zeros((nl, 3)); i = 0
    for q, p in zip(M.N, M.PART):
        A = (C @ HOMES[p])[:3, :3]
        for n in q: N[i] = A @ n; i += 1
    a = me.attributes
    for nm, src in (('part', M.PART), ('unit', M.UNIT)): a.new(nm, 'INT', 'FACE').data.foreach_set('value', src)
    for nm, src in (('rough', M.R), ('metal', M.M)): a.new(nm, 'FLOAT', 'FACE').data.foreach_set('value', src)
    col = np.array([(*lin(c), 1) for q in M.COL for c in q], 'f'); a.new('Col', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', col.ravel())
    a.new('Nrm', 'FLOAT_VECTOR', 'CORNER').data.foreach_set('vector', N.ravel().astype('f'))
    loc = np.array([c for q in M.LUV for c in q], 'f'); u2 = me.uv_layers.new(name='Local'); u2.data.foreach_set('uv', loc.ravel())
    at = me.uv_layers.new(name='Atlas')
    at.data.foreach_set('uv', np.array([c for q, f in zip(M.UV, M.F) for c in (q or [(0, 0)] * len(f))], 'f').ravel())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.polygons.foreach_set('material_index', M.K)
    me.normals_split_custom_set(N.tolist())
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    return ob


def node_mat(kind):
    mt = bpy.data.materials.new('SPB ' + kind); mt.use_nodes = True; nt = mt.node_tree; n, l = nt.nodes, nt.links
    bs = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    at = lambda nm: (lambda q: (setattr(q, 'attribute_name', nm), q)[1])(n.new('ShaderNodeAttribute'))
    col, rough, metal = at('Col'), at('rough'), at('metal')
    co = n.new('ShaderNodeTexCoord').outputs['Object']
    uv = n.new('ShaderNodeUVMap'); uv.uv_map = 'Local'
    def noise(scale, detail=4, vec=co, stretch=None):
        t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = detail
        if stretch: mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch; l.new(vec, mp.inputs['Vector']); vec = mp.outputs[0]
        l.new(vec, t.inputs['Vector']); return t.outputs[0]
    def math_(op, a, b=0.0, c=None):
        t = n.new('ShaderNodeMath'); t.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): t.inputs[i].default_value = v
            else: l.new(v, t.inputs[i])
        return t.outputs[0]
    def rng(v, a, b, lo=.3, hi=.7):
        t = n.new('ShaderNodeMapRange'); l.new(v, t.inputs[0]); t.inputs[1].default_value = lo; t.inputs[2].default_value = hi; t.inputs[3].default_value = a; t.inputs[4].default_value = b; return t.outputs[0]
    one = n.new('ShaderNodeValue'); one.outputs[0].default_value = 1.0; f = one.outputs[0]
    if kind == 'board': f = math_('MULTIPLY', rng(noise(5, 6, stretch=(9, 9, .55)), .9, 1.06), rng(noise(60, 2, stretch=(4, 4, .3)), .97, 1.03))
    if kind == 'floor': f = rng(noise(2.2, 3), .96, 1.03)
    if kind == 'soil': f = math_('MULTIPLY', rng(noise(26, 8), .45, 1.6), rng(noise(8, 3), .75, 1.2))
    if kind == 'brushed': f = math_('MULTIPLY', rng(noise(18, 5, stretch=(1, 1, 16)), .84, 1.12), rng(noise(5, 3), .94, 1.05))
    if kind == 'pot': f = math_('MULTIPLY', rng(noise(7, 4), .93, 1.06), rng(noise(90, 2), .96, 1.04))
    if kind == 'stem': f = rng(noise(22, 5, stretch=(1, 1, .3)), .68, 1.25)
    if kind == 'pcb':
        a = rng(noise(46, 0, stretch=(1, 1, .12)), 0, 1, .56, .57); b = rng(noise(46, 0, stretch=(.12, 1, 1)), 0, 1, .56, .57)
        f = math_('ADD', 1.0, math_('MULTIPLY', math_('MAXIMUM', a, b), .55))
    if kind == 'perf':      # rows of round holes, only on the front of the cage
        sp = n.new('ShaderNodeSeparateXYZ'); l.new(co, sp.inputs[0]); Y, Z = sp.outputs[1], sp.outputs[2]
        P_ = .066; row = math_('FLOOR', math_('DIVIDE', Z, P_ * .866)); odd = math_('MULTIPLY', math_('MODULO', math_('ABSOLUTE', row), 2.0), .5)
        dz = math_('MULTIPLY', math_('SUBTRACT', math_('FRACT', math_('DIVIDE', Z, P_ * .866)), .5), P_ * .866)
        dy = math_('MULTIPLY', math_('SUBTRACT', math_('FRACT', math_('ADD', math_('DIVIDE', Y, P_), odd)), .5), P_)
        r = math_('SQRT', math_('ADD', math_('MULTIPLY', dz, dz), math_('MULTIPLY', dy, dy))); f = rng(r, .07, 1.0, .019, .024)
    if kind == 'leaf':
        sp = n.new('ShaderNodeSeparateXYZ'); l.new(uv.outputs[0], sp.inputs[0]); U, V = sp.outputs[0], sp.outputs[1]
        x = math_('ABSOLUTE', math_('SUBTRACT', math_('MULTIPLY', V, 2.0), 1.0))
        ph = math_('MULTIPLY', math_('SUBTRACT', U, math_('MULTIPLY', x, .2)), 13.0)
        vein = rng(math_('ABSOLUTE', math_('SUBTRACT', math_('FRACT', ph), .5)), 1.0, 0.0, 0.0, .1)
        rib = rng(x, 1.0, 0.0, .0, .05)
        f = math_('MULTIPLY', math_('ADD', 1.0, math_('ADD', math_('MULTIPLY', vein, .2), math_('MULTIPLY', rib, .55))), rng(noise(9, 4), .84, 1.14))
    mx = n.new('ShaderNodeVectorMath'); mx.operation = 'SCALE'; l.new(col.outputs['Color'], mx.inputs[0]); l.new(f, mx.inputs['Scale'])
    l.new(mx.outputs[0], bs.inputs['Base Color']); l.new(rough.outputs['Fac'], bs.inputs['Roughness']); l.new(metal.outputs['Fac'], bs.inputs['Metallic'])
    em = n.new('ShaderNodeEmission'); em.name = 'DETAIL'; l.new(math_('MULTIPLY', f, .5), em.inputs['Color'])
    img = n.new('ShaderNodeTexImage'); img.name = 'BAKE'; n.active = img
    return mt


t0 = time.time()
body = to_mesh('Box', m)
for k in KINDS: body.data.materials.append(node_mat(k))
tris = sum(len(f) - 2 for f in m.F); print('SOLID faces', len(m.F), 'tris', tris, 'verts', m.nv)
print('GLASS tris', sum(len(f) - 2 for f in glass.F))
for p in range(24):
    print('  part', p, sum(len(f) - 2 for f, q in zip(m.F, m.PART) if q == p))

g = to_mesh('Glass', glass)
gm = []
for nm, c, a in (('x', (1,1,1), 1), ('panel', (.9,.95,1), .06), ('edge', (.9,.97,1), .55), ('bottle', (.08,.16,.8), .5), ('hose', (.85,.9,1), .35), ('case', (.93,.96,1), .08), ('crystal', (1,1,1), .4), ('switch', (1,.05,.03), 1)):
    mt = bpy.data.materials.new('SPB glass ' + nm); mt.use_nodes = True; b = next(x for x in mt.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Alpha'].default_value = a; b.inputs['Roughness'].default_value = .04; g.data.materials.append(mt)
g.data.polygons.foreach_set('material_index', glass.UNIT)

# ---------- unwrap: one atlas for everything solid ----------
bpy.context.view_layer.objects.active = body; body.select_set(True); g.select_set(False)
body.data.uv_layers.active = body.data.uv_layers['Atlas']; body.data.uv_layers['Atlas'].active_render = True
need = [any(u is None for u in [q]) for q in m.UV]
body.data.polygons.foreach_set('select', need)
body.data.vertices.foreach_set('select', [False] * len(body.data.vertices)); body.data.edges.foreach_set('select', [False] * len(body.data.edges))
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE')
import bmesh
bm = bmesh.from_edit_mesh(body.data); bm.faces.ensure_lookup_table()
for f, s in zip(bm.faces, need): f.select_set(s)
bmesh.update_edit_mesh(body.data)
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, correct_aspect=False, scale_to_bounds=False)
bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.average_islands_scale()
# Tiny pieces (screws, chips, LED housings) take one light sample from their most visible face;
# faces nobody can see get a speck. Everything else keeps an even share of the atlas.
bpy.ops.object.mode_set(mode='OBJECT')
me = body.data; lay = me.uv_layers['Atlas'].data; nl = len(me.loops)
uv = np.zeros(nl * 2, 'f'); lay.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
co = np.zeros(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
polys = [(p.loop_start, p.loop_total, p.area, np.array(p.normal), list(p.vertices)) for p in me.polygons]
ua = sum(abs(np.dot(uv[a:a+n, 0], np.roll(uv[a:a+n, 1], -1)) - np.dot(uv[a:a+n, 1], np.roll(uv[a:a+n, 0], -1))) / 2 for a, n, *_ in polys)
kk = math.sqrt(ua / sum(p[2] for p in polys)); groups = {}
for i, q in enumerate(m.PRIM): groups.setdefault(q, []).append(i)
follow = {}; keep = np.ones(len(polys), bool); tiny = 0
def speck(i, size):
    a, n = polys[i][:2]; c = np.array([5 + (i % 97) * .1, 5 + (i // 97) * .01]) * 1.0
    for j in range(n): uv[a + j] = c + size * kk * np.array([math.cos(6.283 * j / n), math.sin(6.283 * j / n)])
eye = np.array([1.2, -2.2, 3.2])
for q, fs in groups.items():
    vs = co[[v for i in fs for v in polys[i][4]]]; ext = (vs.max(0) - vs.min(0)).max()
    if ext < .135:
        d = eye - vs.mean(0); d /= np.linalg.norm(d); best = max(fs, key=lambda i: (polys[i][3] @ d + .2) * math.sqrt(polys[i][2]))
        speck(best, .022); tiny += 1
        for i in fs:
            if i != best: keep[i] = False; follow[i] = best
# chamfers borrow the border texels of the flat face beside them
borrow = {}
for q, fs in groups.items():
    if len(fs) < 8 or not keep[fs[0]] and fs[0] in follow : continue
    wide = {}
    for i in fs:
        vs = polys[i][4]; L = max(np.linalg.norm(co[vs[k]] - co[vs[k - 1]]) for k in range(len(vs))); wide[i] = polys[i][2] / max(L, 1e-9)
    main = [i for i in fs if wide[i] > .03]
    if not main: continue
    for i in fs:
        if wide[i] > .03 or m.UV[i] is not None: continue
        c = co[polys[i][4]]
        def cost(j): return min(np.linalg.norm(co[polys[j][4]][:, None] - c[None], axis=2).min(0).mean(), 9) + .02 * (1 - polys[j][3] @ polys[i][3])
        j = min(main, key=cost); keep[i] = False; borrow[i] = j
print('chamfer faces borrowed', len(borrow))
for i, (a, n, ar, no, vs) in enumerate(polys):
    part = m.PART[i]
    if ar > .25 and ((part == 5 and no[1] > .9) or (part == 0 and no[2] < -.9) or (part == 20 and no[0] < -.9) or (part in (6, 7, 8) and n > 8)): speck(i, .02)
print('tiny pieces', tiny, 'of', len(groups))
lay.foreach_set('uv', uv.ravel())
# ---------- shelf packing: islands lie on their long side, tallest rows first ----------
par = {}
def find(x):
    while par.setdefault(x, x) != x: par[x] = par[par[x]]; x = par[x]
    return x
key = {}
for i, (a, n, ar, no, vs) in enumerate(polys):
    if not keep[i]: continue
    for j, v in enumerate(vs):
        k = (m.PRIM[i], v, round(float(uv[a + j, 0]), 5), round(float(uv[a + j, 1]), 5)); r0, r1 = find(('f', i)), find(k)
        if r0 != r1: par[r1] = r0
isl = {}
for i in range(len(polys)):
    if keep[i]: isl.setdefault(find(('f', i)), []).append(i)
rects = []
for fs in isl.values():
    ix = np.concatenate([np.arange(polys[i][0], polys[i][0] + polys[i][1]) for i in fs]); lo, hi = uv[ix].min(0), uv[ix].max(0); w_, h_ = (hi - lo) / kk
    q = (uv[ix] - lo) / kk
    if h_ > w_: q = np.stack([q[:, 1], w_ - q[:, 0]], 1); w_, h_ = h_, w_
    rects.append((h_, w_, ix, q))
rects.sort(key=lambda r: -r[0]); GAP = 5 / 2048
def pack(scale, write=False):
    shelves, top = [], GAP      # each shelf: [y, height, x]
    for h_, w_, ix, q in rects:
        w2, h2 = w_ * scale + GAP, h_ * scale + GAP
        if w2 + GAP > 1: return False
        best = None
        for sh in shelves:
            if sh[2] + w2 <= 1 and h2 <= sh[1] + 1e-9: best = sh; break
        if best is None:
            if top + h2 > 1: return False
            best = [top, h2, GAP]; shelves.append(best); top += h2
        if write: uv[ix] = q * scale + (best[2], best[0])
        best[2] += w2
    return True
lo_, hi_ = .01, .2
for _i in range(18):
    md = (lo_ + hi_) / 2
    if pack(md): lo_ = md
    else: hi_ = md
pack(lo_, True); lay.foreach_set('uv', uv.ravel()); print('islands', len(rects))
lay = me.uv_layers['Atlas'].data; uv = np.zeros(nl * 2, 'f'); lay.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
for i, b_ in follow.items():
    a, n = polys[i][:2]; c, k_ = polys[b_][:2]; uv[a:a + n] = uv[c:c + k_].mean(0) + 1     # +1 = same texel, skipped by the baker
for i, b_ in borrow.items():
    a, n = polys[i][:2]; c, k_ = polys[b_][:2]; src = co[polys[b_][4]]
    for j, v in enumerate(polys[i][4]): uv[a + j] = uv[c + int(np.linalg.norm(src - co[v], axis=1).argmin())] + 1
lay.foreach_set('uv', uv.ravel())
sel = np.concatenate([np.full(p[1], k_) for p, k_ in zip(polys, keep)]); print('UV range', uv[sel].min(0), uv[sel].max(0))
A = 0.0; A3 = 0.0; i = 0
for p in body.data.polygons:
    q = uv[p.loop_start:p.loop_start + p.loop_total]; x, y = q[:, 0], q[:, 1]
    if i in follow or i in borrow: i += 1; continue
    i += 1; A += abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2; A3 += p.area
print('atlas fill %.1f%%' % (A * 100), 'area', round(A3, 1), 'px/unit @2048', round(2048 * math.sqrt(A / A3)))
json.dump(dict(leds=leds, rotors=rotor_pivots), open(os.path.join(HERE, 'meta.json'), 'w'))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'box.blend'))
print('done in', round(time.time() - t0, 1), 's')
