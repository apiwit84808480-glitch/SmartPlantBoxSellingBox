"""Bake one map per run:  detail | ao | led"""
import bpy, os, sys, json, time, math, numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[sys.argv.index('--') + 1:]; what, size, spp = a[0], int(a[1]), int(a[2]); t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, 'box.blend')); sc = bpy.context.scene
ob = bpy.data.objects['Box']; bpy.data.objects['Glass'].hide_render = True
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
ob.data.uv_layers.active = ob.data.uv_layers['Atlas']
img = bpy.data.images.new(what, size, size, float_buffer=True, alpha=False); img.colorspace_settings.name = 'Non-Color'
for mt in ob.data.materials:
    n = mt.node_tree.nodes; n['BAKE'].image = img; n.active = n['BAKE']
    if what == 'detail':
        o = next(x for x in n if x.type == 'OUTPUT_MATERIAL'); mt.node_tree.links.new(n['DETAIL'].outputs[0], o.inputs['Surface'])
sc.render.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices()
for d in p.devices: d.use = d.type == 'OPTIX'
sc.cycles.device = 'GPU'; sc.cycles.samples = spp; sc.cycles.use_adaptive_sampling = False; sc.cycles.max_bounces = 5; sc.cycles.diffuse_bounces = 5; sc.cycles.glossy_bounces = 1; sc.cycles.sample_clamp_indirect = 6
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; bg = next(n for n in wd.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (1, 1, 1, 1); bg.inputs[1].default_value = 1 if what == 'ao' else 0
if what == 'led':
    for x, y, z, r, b in json.load(open(os.path.join(HERE, 'meta.json')))['leds']:
        l = bpy.data.lights.new('l', 'AREA'); l.size = .07; l.energy = 1.0; l.color = (.22, .32, 1) if b else (1, .12, .30)
        o = bpy.data.objects.new('l', l); o.location = Vector((x, -z, 5.515 + y - .014)); sc.collection.objects.link(o)
bk = sc.render.bake; bk.margin = 6; bk.margin_type = 'EXTEND'; bk.use_clear = True
if what == 'detail': bpy.ops.object.bake(type='EMIT')
else: bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'})
px = np.zeros(size * size * 4, 'f'); img.pixels.foreach_get(px); px = px.reshape(size, size, 4)[..., :3]
np.save(os.path.join(HERE, what + '.npy'), px.astype('f2'))
q = px[px.max(2) > 0]; print('BAKED', what, 'percentiles', [np.round(np.percentile(q[:, c], [5, 50, 95, 99.5]), 3).tolist() for c in range(3)], round(time.time() - t0, 1), 's')
