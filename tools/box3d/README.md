# 3D box on the home page

The model is built by Python scripts in Blender 4.5 (no window needed) and shipped to the site as
`models/box.bin` plus the light maps `models/box-*.webp`, which `js/scene.js` loads.

Run these inside this folder, with `blender` meaning the path to blender.exe:

1. `blender -b --python build.py` builds the model and saves `box.blend`
2. `blender -b --python bake.py -- detail 2048 4` surface detail
3. `blender -b --python bake.py -- ao 2048 192` soft shadows
4. `blender -b --python bake.py -- led 1024 768` light from the LEDs
5. `blender -b --python export.py` writes `box.bin`
6. `python textures.py out` writes the `.webp` maps and `ledmax.json` (needs numpy and Pillow)

Then copy `box.bin` and `out/*.webp` to `models/`, put the number in `ledmax.json` into
`LED_MAX` in `js/scene.js`, and change the `?v=` tag everywhere.

- `parts.py` has the shape of every part; change sizes and colours there.
- `layout.json` holds where each part sits in the finished box, and the wire paths.
- The part order in `parts.py` must match the `addPart` order in `js/scene.js`.
