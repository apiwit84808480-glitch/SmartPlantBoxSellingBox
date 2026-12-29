import numpy as np, sys, os, json
from PIL import Image
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
def load(n): return np.load(n + '.npy').astype('f4')
def save(a, name, q, sizes):
    im = Image.fromarray(np.flipud(np.round(np.clip(a, 0, 1) * 255).astype('u1')))
    for s, suf in sizes:
        i = im if im.width == s else im.resize((s, s), Image.BOX); p = f'{out}/{name}{suf}.webp'; i.save(p, quality=q, method=6); print(p.split('/')[-1], os.path.getsize(p) // 1024, 'KB')
if os.path.exists('ao.npy'):
    a = load('ao').mean(2); print('ao pct', np.percentile(a[a > 0], [1, 5, 50, 95, 99]).round(3)); save(np.clip(a, 0, 1) ** (1 / 2), 'box-ao', 82, ((2048, ''), (1024, '-s')))
if os.path.exists('led.npy'):
    l = load('led'); hi = float(np.percentile(l[l.max(2) > 0].max(1), 99.7)); print('led max', hi); save((l / hi) ** (1 / 2.2), 'box-led', 88, ((1024, ''),)); json.dump(hi, open('ledmax.json', 'w'))
d = load('detail').mean(2); save(d, 'box-detail', 84, ((2048, ''), (1024, '-s')))
