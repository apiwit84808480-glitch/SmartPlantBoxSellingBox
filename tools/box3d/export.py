"""box.blend -> one compact binary the page reads (gzip). Vertices are written part-local, in the page's axes."""
import bpy, os, sys, json, gzip, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from kit import C, T, quat_m
D_ = json.load(open(os.path.join(HERE, 'layout.json'))); meta = json.load(open(os.path.join(HERE, 'meta.json')))
HOMES = [T(*p['home']) @ quat_m(p['q']) for p in D_['parts']]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, 'box.blend'))
chunks, items, off = [], [], 0
def put(arr):
    global off
    b = arr.tobytes(); pad = (-len(b)) % 4; chunks.append(b + b'\0' * pad); o = off; off += len(b) + pad; return o
def planes(arr):            # byte planes of the deltas: compresses about a third better
    d = np.diff(arr.astype('i4'), axis=0, prepend=0).astype('u2'); return np.stack([(d & 255).astype('u1'), (d >> 8).astype('u1')]).transpose(0, 2, 1).ravel()
def attr(me, name, n, key, typ): a = np.zeros(n, typ); me.attributes[name].data.foreach_get(key, a); return a
tot_v = tot_t = 0
for ob in ('Box', 'Glass'):
    me = bpy.data.objects[ob].data; nf, nl = len(me.polygons), len(me.loops); solid = ob == 'Box'
    part, unit = attr(me, 'part', nf, 'value', 'i'), attr(me, 'unit', nf, 'value', 'i')
    rough, metal = attr(me, 'rough', nf, 'value', 'f'), attr(me, 'metal', nf, 'value', 'f')
    col = attr(me, 'Col', nl * 4, 'color', 'f').reshape(-1, 4)[:, :3]; nrm = attr(me, 'Nrm', nl * 3, 'vector', 'f').reshape(-1, 3)
    uv = np.zeros(nl * 2, 'f'); me.uv_layers['Atlas'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2) % 1.0
    lv = np.zeros(nl, 'i'); me.loops.foreach_get('vertex_index', lv); co = np.zeros(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    st, ln = np.zeros(nf, 'i'), np.zeros(nf, 'i'); me.polygons.foreach_get('loop_start', st); me.polygons.foreach_get('loop_total', ln)
    srgb = np.where(col <= .0031308, col * 12.92, 1.055 * np.maximum(col, 1e-9) ** (1 / 2.4) - .055)
    fl = np.repeat(np.arange(nf), ln)
    for p in range(24):
        for u in sorted(set(unit[part == p].tolist())):
            fs = np.nonzero((part == p) & (unit == u))[0]
            tri = np.concatenate([np.stack([np.full(ln[f] - 2, st[f]), st[f] + np.arange(1, ln[f] - 1), st[f] + np.arange(2, ln[f])], 1) for f in fs])
            Minv = np.linalg.inv(C @ HOMES[p]); piv = np.zeros(3)
            if solid and u: piv = np.array(meta['rotors'][str(u)][1])
            L = tri.ravel(); P = co[lv[L]] @ Minv[:3, :3].T + Minv[:3, 3] - piv; N = nrm[L] @ Minv[:3, :3].T
            lo, hi = P.min(0), P.max(0); ext = np.maximum(hi - lo, 1e-6)
            qp = np.round((P - lo) / ext * 65535).astype('u2'); qn = np.round(np.clip(N, -1, 1) * 127).astype('i1')
            rows = [qp.astype('i4'), qn.astype('i4')]
            if solid:
                qc = np.round(np.clip(srgb[L], 0, 1) * 255).astype('i4'); qr = np.stack([rough[fl[L]], metal[fl[L]]], 1); qr = np.round(qr * 255).astype('i4')
                rows += [qc, qr, np.round(uv[L] * 65535).astype('i4')]
            K = np.hstack(rows); uq, first, inv = np.unique(K, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
            # number vertices in the order triangles use them
            order = np.full(len(uq), -1); seen = np.unique(inv, return_index=True); rank = np.argsort(np.argsort(seen[1])); idx = rank[inv]; perm = np.argsort(rank); V = uq[perm]
            t3 = idx.reshape(-1, 3); bad = (t3[:, 0] == t3[:, 1]) | (t3[:, 1] == t3[:, 2]) | (t3[:, 0] == t3[:, 2]); idx = t3[~bad].ravel()
            it = dict(part=p, unit=int(u), solid=solid, n=len(V), t=len(idx) // 3, min=[round(float(x), 5) for x in lo], ext=[round(float(x), 5) for x in ext], piv=[round(float(x), 5) for x in piv])
            assert len(V) < 65536
            it['p'] = put(planes(V[:, :3])); it['nrm'] = put(V[:, 3:6].astype('i1').T.ravel())
            if solid: it['c'] = put(V[:, 6:11].astype('u1').T.ravel()); it['uv'] = put(planes(V[:, 11:13]))
            it['i'] = put(planes(idx.reshape(-1, 1))); items.append(it); tot_v += len(V); tot_t += len(idx) // 3
head = json.dumps(dict(items=items, leds=[[round(v, 4) for v in q[:3]] + q[3:] for q in meta['leds']]), separators=(',', ':')).encode(); head += b' ' * ((-len(head)) % 4)
raw = b'SPB1' + np.uint32(len(head)).tobytes() + head + b''.join(chunks); z = gzip.compress(raw, 9, mtime=0)
open(os.path.join(HERE, 'box.bin'), 'wb').write(z); print('EXPORT verts', tot_v, 'tris', tot_t, 'raw', len(raw), 'gz', len(z), 'draws', len(items))
