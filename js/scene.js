// ============== Smart Plant Box — scroll-assembled 3D hero ==============
// The box starts as floating parts. Scrolling the hero assembles it,
// then switches the grow lights on.
//
// The model is made in Blender (tools/box3d) and shipped as models/box.bin plus three
// light maps: soft shadows (ao), the LED light bouncing around inside (led) and fine
// surface detail such as leaf veins and brushed metal (detail).

import * as THREE from 'three';

const VERSION = new URL(import.meta.url).search;            // same cache tag as this script
const asset = name => new URL(`../models/${name}${VERSION}`, import.meta.url).href;

const root = document.documentElement;
const track = document.getElementById('home');
const stage = track ? track.querySelector('.hero-stage') : null;
const canvas = document.getElementById('box-canvas');
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function hasWebGL() {
    try { return !!document.createElement('canvas').getContext('webgl2'); } catch (e) { return false; }
}

async function start() {
    if (!canvas || !stage || !hasWebGL() || !window.DecompressionStream) { root.classList.add('no-webgl'); return; }
    try {
        const small = stage.clientWidth < 760;
        const [model, ao, led, detail] = await Promise.all([
            loadModel(), loadMap(small ? 'box-ao-s.webp' : 'box-ao.webp'), loadMap('box-led.webp', true), loadMap(small ? 'box-detail-s.webp' : 'box-detail.webp'),
        ]);
        // Too slow: the photo version is already on screen, so leave it there.
        if (root.classList.contains('no-webgl')) return;
        init(model, { ao, led, detail });
        root.classList.add('webgl-ready');
        window.__boxSceneReady = true;
    } catch (err) {
        console.error('3D scene failed to start', err);
        root.classList.add('no-webgl');
    }
}

function loadMap(name, colour) {
    return new THREE.TextureLoader().loadAsync(asset(name)).then(t => {
        t.colorSpace = colour ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        t.anisotropy = 8;
        return t;
    });
}

// box.bin = gzip( 'SPB1', header length, JSON header, number arrays ). Positions, light-map
// coordinates and triangle lists are stored as differences, split into low and high bytes.
async function loadModel() {
    const res = await fetch(asset('box.bin'));
    if (!res.ok) throw new Error(`box.bin: ${res.status}`);
    const buf = await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    if (new TextDecoder().decode(new Uint8Array(buf, 0, 4)) !== 'SPB1') throw new Error('box.bin: wrong format');
    const headLen = new DataView(buf).getUint32(4, true);
    const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, headLen)));
    const base = 8 + headLen;

    const undelta = (off, count, comps) => {
        const src = new Uint8Array(buf, base + off, count * comps * 2), out = new Uint16Array(count * comps), n = count * comps;
        for (let c = 0; c < comps; c++) {
            let v = 0;
            for (let i = 0; i < count; i++) { const k = c * count + i; v = (v + src[k] + (src[n + k] << 8)) & 65535; out[i * comps + c] = v; }
        }
        return out;
    };
    const weave = (Type, off, count, comps, from, to) => {
        const src = new Type(buf, base + off, count * comps), w = to - from, out = new Type(count * w);
        for (let c = 0; c < w; c++) for (let i = 0; i < count; i++) out[i * w + c] = src[(from + c) * count + i];
        return out;
    };
    head.items.forEach(it => {
        const q = undelta(it.p, it.n, 3), pos = new Float32Array(it.n * 3);
        for (let i = 0; i < pos.length; i++) pos[i] = it.min[i % 3] + (q[i] / 65535) * it.ext[i % 3];
        const g = it.geo = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
        g.setAttribute('normal', new THREE.BufferAttribute(weave(Int8Array, it.nrm, it.n, 3, 0, 3), 3, true));
        if (it.solid) {
            g.setAttribute('aCol', new THREE.BufferAttribute(weave(Uint8Array, it.c, it.n, 5, 0, 3), 3, true));
            g.setAttribute('aRM', new THREE.BufferAttribute(weave(Uint8Array, it.c, it.n, 5, 3, 5), 2, true));
            g.setAttribute('aAtlas', new THREE.BufferAttribute(undelta(it.uv, it.n, 2), 2, true));
        }
        g.setIndex(new THREE.BufferAttribute(undelta(it.i, it.t * 3, 1), 1));
    });
    return head;
}

// ---------- small helpers ----------
const clamp01 = v => Math.min(1, Math.max(0, v));
const range = (v, a, b) => clamp01((v - a) / (b - a));
const lerp = (a, b, t) => a + (b - a) * t;
const easeInOut = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const smoother = t => t * t * t * (t * (t * 6 - 15) + 10); // smootherstep: no jolt at start or end
let seed = 11;
const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const rnd = (a, b) => a + (b - a) * rand();

// Kinds of see-through / glowing pieces in the model file (`unit` of items that aren't solid)
const PANEL = 1, EDGE = 2, BOTTLE = 3, HOSE = 4, CASE = 5, CRYSTAL = 6, SWITCH = 7;
const LED_MAX = 1.7549; // brightness that white in box-led.webp stands for

function init(modelData, maps) {
    // Box dimensions in scene units (≈ 1 unit = 10 cm)
    const W = 4.0, D = 3.2, H = 5.4, Y0 = 0.08;

    // ---------- renderer / scene / camera ----------
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 0.95;
    renderer.setClearColor(0x000000, 0);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    const scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(studio(), 0.012).texture;
    const glassRoom = pmrem.fromScene(studio(true), 0).texture;
    pmrem.dispose();

    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 160);

    const HEMI_OFF = new THREE.Color(0xe9e6f0), HEMI_ON = new THREE.Color(0xff9ccb);
    const hemi = new THREE.HemisphereLight(HEMI_OFF.clone(), 0x2a2430, 0.3);
    const KEY_OFF = 1.9, KEY_ON = 0.3;
    const key = new THREE.DirectionalLight(0xfff3e8, KEY_OFF);
    key.position.set(6.5, 9.5, 9);
    key.castShadow = true;
    key.shadow.mapSize.setScalar(stage.clientWidth < 760 ? 1024 : 2048);
    Object.assign(key.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 1, far: 34 });
    key.shadow.bias = -0.0006;
    key.shadow.normalBias = 0.022;
    key.shadow.radius = 3;
    key.shadow.autoUpdate = false;             // redrawn only when something moved (see frame)
    const rim = new THREE.DirectionalLight(0x9fb6ff, 1.5);
    rim.position.set(-8, 4, -7);
    scene.add(hemi, key, rim);

    // ---------- materials ----------
    const ENV_OFF = 0.5, ENV_ON = 0.26;        // studio reflections, before / after the grow lights take over
    const solids = [];
    const lit = { value: 0 };                  // 0 = LEDs off, 1 = on (shared by every shader)
    const glowTex = radialTexture([[0, 'rgba(255,255,255,1)'], [0.22, 'rgba(255,255,255,0.55)'], [1, 'rgba(255,255,255,0)']]);
    const shadowTex = radialTexture([[0, 'rgba(0,0,0,0.75)'], [0.55, 'rgba(0,0,0,0.35)'], [1, 'rgba(0,0,0,0)']]);

    // One material for everything solid: colour, roughness and metalness ride on the vertices,
    // light and fine detail come from the baked maps.
    function solidMaterial(ao, isPlant) {
        const m = new THREE.MeshStandardMaterial({ side: isPlant ? THREE.DoubleSide : THREE.FrontSide, envMapIntensity: ENV_OFF });
        m.onBeforeCompile = s => {
            Object.assign(s.uniforms, { tAO: { value: maps.ao }, tLed: { value: maps.led }, tDetail: { value: maps.detail }, uAO: ao, uLit: lit, uWhiten: { value: isPlant ? 0.6 : 0.04 } }); // pure red + blue light would turn the leaves black
            s.vertexShader = s.vertexShader
                .replace('#include <common>', '#include <common>\nattribute vec3 aCol; attribute vec2 aRM; attribute vec2 aAtlas; varying vec3 vCol; varying vec2 vRM; varying vec2 vAtlas;')
                .replace('#include <begin_vertex>', '#include <begin_vertex>\nvCol = pow(aCol, vec3(2.2)); vRM = aRM; vAtlas = aAtlas;');
            s.fragmentShader = s.fragmentShader
                .replace('#include <common>', '#include <common>\nuniform sampler2D tAO, tLed, tDetail; uniform float uAO, uLit, uWhiten; varying vec3 vCol; varying vec2 vRM; varying vec2 vAtlas;')
                .replace('#include <map_fragment>', 'float detail = texture2D(tDetail, vAtlas).r * 2.0;\ndiffuseColor.rgb *= vCol * detail;')
                .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = clamp(vRM.x + (1.0 - detail) * 0.3, 0.05, 1.0);')
                .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = vRM.y;')
                .replace('#include <aomap_fragment>', `
                    float aoRaw = texture2D(tAO, vAtlas).r;
                    float aoV = mix(1.0, aoRaw * aoRaw, uAO);
                    float nv = saturate(dot(geometryNormal, geometryViewDir));
                    reflectedLight.indirectDiffuse *= aoV;
                    reflectedLight.directDiffuse *= mix(1.0, aoV, 0.35);
                    reflectedLight.indirectSpecular *= saturate(pow(nv + aoV, exp2(-16.0 * material.roughness - 1.0)) - 1.0 + aoV);
                    vec3 led = texture2D(tLed, vAtlas).rgb * (${LED_MAX.toFixed(4)} * uLit * LED_GAIN);
                    reflectedLight.indirectDiffuse += mix(led, vec3(dot(led, vec3(0.5))), uWhiten) * material.diffuseColor;
                    reflectedLight.indirectSpecular += led * material.specularColor * (0.12 + 0.5 * metalnessFactor) * (1.1 - nv);`)
                .replace('void main() {', '#define LED_GAIN 1.15\nvoid main() {');
        };
        m.customProgramCacheKey = () => 'spb-solid';
        solids.push(m);
        return m;
    }

    // Acrylic and glass: reflections stay at full strength however clear the piece is.
    function clearMaterial({ color = 0x000000, alpha = 0, rough = 0.03, shine = 1, metal = 0, side = THREE.FrontSide, order = 2 }) {
        const m = new THREE.MeshStandardMaterial({ color, opacity: alpha, transparent: true, roughness: rough, metalness: metal, envMap: glassRoom, envMapIntensity: shine, side, depthWrite: false, premultipliedAlpha: true });
        m.onBeforeCompile = s => {
            s.fragmentShader = s.fragmentShader
                .replace('#include <opaque_fragment>', 'gl_FragColor = vec4(totalDiffuse * diffuseColor.a + totalSpecular + totalEmissiveRadiance, diffuseColor.a);')
                .replace('#include <premultiplied_alpha_fragment>', 'gl_FragColor.a = saturate(gl_FragColor.a + 0.3 * max(gl_FragColor.r, max(gl_FragColor.g, gl_FragColor.b)));');
        };
        m.customProgramCacheKey = () => 'spb-clear';
        m.userData.order = order;
        return m;
    }
    const clear = {
        [PANEL]: clearMaterial({ color: 0xdfe8ff, alpha: 0.025, rough: 0.02, shine: 1.5 }),
        [EDGE]: clearMaterial({ color: 0xeaf3ff, alpha: 0.5, rough: 0.15, shine: 1.2, order: 3 }),
        [BOTTLE]: clearMaterial({ color: 0x2f49d8, alpha: 0.62, rough: 0.05, shine: 1.6, side: THREE.DoubleSide }),
        [HOSE]: clearMaterial({ color: 0xe6edff, alpha: 0.28, rough: 0.12, shine: 1.4 }),
        [CASE]: clearMaterial({ color: 0xe6edff, alpha: 0.05, rough: 0.06, shine: 1.5 }),
        [CRYSTAL]: clearMaterial({ color: 0xf4f0ff, alpha: 0.16, rough: 0, shine: 1.5, metal: 0.55, side: THREE.DoubleSide, order: 4 }),
        [SWITCH]: new THREE.MeshStandardMaterial({ color: 0xff2b2b, emissive: 0xff1a1a, emissiveIntensity: 0.15, roughness: 0.4 }),
    };
    const edgeGlow = [clear[EDGE], new THREE.Color(0x1d2230), new THREE.Color(0xff4fa6)];
    clear[EDGE].emissive.copy(edgeGlow[1]);

    // ---------- model ----------
    const model = new THREE.Group();
    const assembly = new THREE.Group();
    assembly.position.y = -(Y0 + H) / 2 - 0.15;
    model.add(assembly);
    scene.add(model);

    // Where each part sits in the finished box, where it floats before that, and when it moves in.
    const parts = [];
    function addPart(home, offset, rot, start, homeRot = [0, 0, 0]) {
        const obj = new THREE.Group();
        const qHome = new THREE.Quaternion().setFromEuler(new THREE.Euler(...homeRot));
        const qOut = new THREE.Quaternion().setFromEuler(new THREE.Euler(homeRot[0] + rot[0], homeRot[1] + rot[1], homeRot[2] + rot[2]));
        parts.push({ obj, home: new THREE.Vector3(...home), offset: new THREE.Vector3(...offset), qHome, qOut, start, phase: rand() * Math.PI * 2, ao: { value: 1 } });
        assembly.add(obj);
    }
    // The order is the part number in models/box.bin.
    addPart([0, 0.04, 0], [0.3, -3.1, 1.4], [0.9, 0.3, -0.25], 0.0);                                          // 0 floor
    [[1, 1], [-1, 1], [1, -1], [-1, -1]].forEach(([sx, sz], i) => {                                            // 1-4 corner clamps
        addPart([sx * (W / 2 + 0.22), 0, sz * (D / 2 + 0.22)], [sx * 3.4, -3.2 - i * 0.25, sz * 2.4 + 1.2], [rnd(-1.4, 1.4), rnd(-1.4, 1.4), rnd(-1.4, 1.4)], 0.03 + i * 0.025);
    });
    addPart([0, Y0 + H / 2, -D / 2 + 0.05], [0.8, 0.9, -7.5], [-0.3, 0.55, 0.12], 0.1);                        // 5 back board + wiring
    addPart([-1.2, Y0 + 2.75, -D / 2 + 0.2], [-5.4, 1.4, 2.6], [0.6, 1.1, 0.3], 0.22);                         // 6 big fan
    addPart([-0.75, Y0 + 4.3, -D / 2 + 0.17], [-3.2, 3.5, 3.4], [-0.8, 0.6, 0.9], 0.26);                       // 7 small fan
    addPart([-W / 2 - 0.14, Y0 + 3.2, -0.3], [-6.6, 0.5, 1.6], [0.9, -0.6, 0.5], 0.5, [0, -Math.PI / 2, 0]);  // 8 side fan
    addPart([-0.1, Y0 + 4.85, -D / 2 + 0.15], [-2.5, 3.2, 4.8], [1.2, -0.8, 0.6], 0.3);                        // 9 temperature + humidity
    addPart([1.0, Y0 + 1.75, -D / 2 + 0.28], [4.6, 2.6, 3.0], [0.7, -1.2, -0.5], 0.33);                        // 10 pump
    [[-1.6, [-4.4, -3.0, 3.6]], [-1.15, [-2.7, -3.7, 1.4]], [1.55, [5.6, -2.9, 2.4]]].forEach(([x, off], i) => { // 11-13 bottles
        addPart([x, Y0, -1.0], off, [rnd(-1.2, 1.2), rnd(-1.5, 1.5), rnd(-1.2, 1.2)], 0.18 + i * 0.03);
    });
    addPart([-W / 2 + 0.08, Y0 + 4.0, -0.55], [-5.8, 3.4, 1.2], [0.4, 1.2, -0.6], 0.36);                       // 14 mist nozzles
    addPart([-W / 2, Y0 + H / 2, 0], [-7.6, 0.8, -2.4], [0.15, -0.9, 0.25], 0.4);                              // 15 left wall
    addPart([W / 2, Y0 + H / 2, 0], [7.2, -0.9, -2.6], [-0.2, 0.85, -0.2], 0.43);                              // 16 right wall
    addPart([0, Y0, 0.35], [2.6, -2.7, 3.2], [0.5, 1.4, -0.4], 0.46);                                          // 17 pot
    addPart([0, Y0 + 0.97, 0.35], [3.2, 0.6, 2.4], [0.3, -1.2, 0.5], 0.52);                                    // 18 plant
    addPart([0.42, Y0 + 1.15, 0.2], [3.8, -1.0, 5.0], [1.0, 0.6, -1.3], 0.56);                                 // 19 soil probe
    addPart([W / 2 + 0.42, Y0 + 2.95, -0.35], [7.2, 2.0, -2.2], [0.3, -0.9, 0.4], 0.6);                        // 20 control box
    addPart([W / 2 + 0.2, Y0 + 4.85, -0.55], [5.4, 3.6, 2.6], [-0.5, 0.8, 0.6], 0.64);                         // 21 computer
    addPart([0, Y0 + H + 0.035, 0], [0.4, 4.6, 0.6], [0.6, 0.5, -0.3], 0.68);                                  // 22 lid with LEDs
    addPart([0, Y0 + H / 2, D / 2], [-5.4, 2.4, 1.0], [0.35, -0.6, 0.12], 0.72);                               // 23 front door

    const PLANT = 18, LID = 22;
    const rotors = [];
    modelData.items.forEach(it => {
        const part = parts[it.part];
        const mat = it.solid ? solidMaterial(part.ao, it.part === PLANT) : clear[it.unit];
        const mesh = new THREE.Mesh(it.geo, mat);
        const opaque = it.solid || it.unit === SWITCH;
        mesh.castShadow = mesh.receiveShadow = opaque;
        if (!opaque) mesh.renderOrder = mat.userData.order;
        if (it.solid && it.unit) { mesh.position.set(...it.piv); rotors.push(mesh); }
        part.obj.add(mesh);
    });

    // ---------- LEDs ----------
    const lid = parts[LID].obj;
    const ROWS = 7;
    const LED_OFF = new THREE.Color(0.32, 0.28, 0.2);
    const RED = new THREE.Color(1.0, 0.16, 0.34), BLUE = new THREE.Color(0.28, 0.42, 1.0);
    const RED_CORE = new THREE.Color(1.0, 0.8, 0.86), BLUE_CORE = new THREE.Color(0.78, 0.88, 1.0);
    const ledData = modelData.leds; // [x, y, z, row, blue?]
    const leds = new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 0.008, 0.05), new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false }), ledData.length);
    const place = new THREE.Matrix4();
    ledData.forEach(([x, y, z], i) => { leds.setMatrixAt(i, place.makeTranslation(x, y - 0.004, z)); leds.setColorAt(i, LED_OFF); });
    lid.add(leds);

    // A soft halo round every LED, plus its mirror image in the left acrylic wall and the glossy floor.
    // Mirrored halos only show where the line of sight really passes through that wall or floor.
    const LID_Y = Y0 + H + 0.035, FLOOR = Y0, WALL = -W / 2 + 0.03;
    const haloMat = new THREE.ShaderMaterial({
        uniforms: { map: { value: glowTex }, uLit: lit, uCam: { value: new THREE.Vector3() }, uH: { value: 1 } },
        vertexShader: `
            attribute vec3 color; attribute float aKind; attribute float aRow; uniform vec3 uCam; uniform float uLit, uH; varying vec3 vC;
            void main() {
                float on = clamp(uLit * 1.6 - aRow / 7.0 * 0.6, 0.0, 1.0), size = 0.46, k = 0.5;
                vec3 p = position, hit = p;
                bool show = true;
                if (aKind > 0.5) {
                    float c; bool side = aKind < 1.5;
                    if (side) { c = ${WALL.toFixed(3)}; p.x = 2.0 * c - p.x; } else { c = ${FLOOR.toFixed(3)}; p.y = 2.0 * c - p.y; }
                    float t = side ? (c - uCam.x) / (p.x - uCam.x) : (c - uCam.y) / (p.y - uCam.y);
                    hit = uCam + t * (p - uCam);
                    show = t > 0.0 && t < 1.0 && abs(hit.z) < 1.57 && (side ? uCam.x > c && hit.y > 0.1 && hit.y < 5.45 : uCam.y > c && abs(hit.x) < 1.97);
                    vec3 v = normalize(uCam - hit);
                    float f = 0.04 + 0.96 * pow(1.0 - abs(side ? v.x : v.y), 5.0);
                    size = side ? 0.3 : 0.95; k = side ? min(0.85, 0.22 + f) : min(0.12, 0.02 + f * 0.25);
                }
                vC = color * on * k;
                vec4 mv = modelViewMatrix * vec4(p, 1.0);
                gl_Position = projectionMatrix * mv;
                gl_PointSize = size * length(modelViewMatrix[0].xyz) * projectionMatrix[1][1] * uH * 0.5 / -mv.z;
                if (aKind > 0.5) { vec4 h = projectionMatrix * modelViewMatrix * vec4(hit, 1.0); gl_Position.z = (h.z / h.w - 0.0004) * gl_Position.w; }
                if (!show || on < 0.002) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
            }`,
        fragmentShader: 'uniform sampler2D map; varying vec3 vC; void main() { float a = texture2D(map, gl_PointCoord).a; vec3 c = vC * a; gl_FragColor = vec4(c, max(c.r, max(c.g, c.b)) * 0.4); }',
        transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, toneMapped: false,
    });
    {
        const pos = [], col = [], kind = [], row = [];
        [0, 1, 2].forEach(k => ledData.forEach(([x, y, z, r, b]) => { pos.push(x, LID_Y + y - 0.02, z); const c = b ? BLUE : RED; col.push(c.r, c.g, c.b); kind.push(k); row.push(r); }));
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
        g.setAttribute('aKind', new THREE.Float32BufferAttribute(kind, 1));
        g.setAttribute('aRow', new THREE.Float32BufferAttribute(row, 1));
        const halos = new THREE.Points(g, haloMat);
        halos.frustumCulled = false;
        halos.renderOrder = 5;
        assembly.add(halos); // in the box's own space: the lid is in place long before the lights come on
        assembly.userData.halos = halos;
    }

    // Contact shadow + pink light spilling onto the ground
    const ground = (size, mat, y) => {
        const m = new THREE.Mesh(new THREE.PlaneGeometry(W + size, D + size), mat);
        m.rotation.x = -Math.PI / 2;
        m.position.y = y;
        assembly.add(m);
        return m;
    };
    const shadow = ground(3.5, new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0 }), -0.09);
    const bounce = ground(6, new THREE.MeshBasicMaterial({ map: glowTex, color: 0xff3d8f, transparent: true, depthWrite: false, opacity: 0, blending: THREE.AdditiveBlending, toneMapped: false }), -0.08);

    // ---------- DOM hooks ----------
    const titleEl = stage.querySelector('.hero-title');
    const storyEl = stage.querySelector('.story');
    const countEl = document.getElementById('partCount');
    const totalEl = document.getElementById('partTotal');
    if (totalEl) totalEl.textContent = String(parts.length).padStart(2, '0');

    // ---------- layout ----------
    // Final pose, shared by the timeline and by fitBeside() below.
    const YAW = -0.5, PITCH = -0.03, SWAY = 0.12, CAM_Y = -0.45, LOOK_Y = 0.3;
    const phone = window.matchMedia('(max-width: 760px)'); // same breakpoint as the stylesheet
    const view = { w: 1, h: 1, dist: 14, small: false, spread: 1, tan: Math.tan(THREE.MathUtils.degToRad(15)), endX: 0, endScale: 1 };
    const outline = []; // outermost points of every part of the finished box, in the model's own space
    parts.forEach(pt => {
        pt.obj.position.copy(pt.home);
        pt.obj.quaternion.copy(pt.qHome);
    });
    model.updateMatrixWorld(true); // the model hasn't been moved yet, so world space is its own space
    {
        const DIRS = Array.from({ length: 16 }, (_, i) => [Math.cos(i * Math.PI / 8), Math.sin(i * Math.PI / 8)]);
        const v = new THREE.Vector3();
        parts.forEach(pt => pt.obj.children.forEach(mesh => {
            if (mesh.isInstancedMesh) return;
            const far = DIRS.map(() => ({ d: -Infinity, at: new THREE.Vector3() })), pos = mesh.geometry.attributes.position;
            for (let i = 0; i < pos.count; i++) {
                v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
                for (let k = 0; k < 16; k++) { const d = v.x * DIRS[k][0] + v.z * DIRS[k][1]; if (d > far[k].d) { far[k].d = d; far[k].at.copy(v); } }
            }
            far.forEach(f => outline.push(f.at));
        }));
    }
    function resize() {
        const w = stage.clientWidth, h = stage.clientHeight;
        if (!w || !h) return;
        view.w = w; view.h = h;
        view.small = phone.matches;
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, view.small ? 1.75 : 2));
        renderer.setSize(w, h, false);
        haloMat.uniforms.uH.value = renderer.domElement.height;
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
        view.tan = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
        const fitH = view.small ? 7.6 : 7.7, fitW = 7.8;
        view.dist = Math.max(fitH / 2 / view.tan, fitW / 2 / (view.tan * camera.aspect));
        view.spread = THREE.MathUtils.clamp(camera.aspect / 1.6, 0.42, 1.05);
        fitBeside();
    }

    // Where the finished box stands next to the text: its usual place if there is room,
    // otherwise further right, and smaller only when that still isn't enough.
    function fitBeside() {
        view.endX = view.dist * view.tan * camera.aspect * 0.42;
        view.endScale = 1;
        if (view.small || !storyEl) return;
        const left = stage.getBoundingClientRect().left;
        const textEnd = Math.max(...[...storyEl.querySelectorAll('p, .btn, .story-title em')].map(el => el.getBoundingClientRect().right - left));
        const unit = 2 * view.tan / view.h; // world size of one pixel, per unit of distance
        const from = (textEnd + 24 - view.w / 2) * unit, to = (view.w / 2 - 10) * unit;
        const look = new THREE.Vector3(0, LOOK_Y - CAM_Y, -view.dist).normalize();
        const spots = [];
        [-SWAY, 0, SWAY].forEach(sway => { // the box turns a little with the mouse
            const turn = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(PITCH, YAW + sway, 0));
            outline.forEach(c => spots.push(c.clone().applyMatrix4(turn)));
        });
        for (let s = 1; s >= 0.5; s -= 0.01) {
            let min = -Infinity, max = Infinity;
            spots.forEach(c => {
                const depth = (c.y * s - CAM_Y) * look.y + (c.z * s - view.dist) * look.z;
                min = Math.max(min, from * depth - c.x * s);
                max = Math.min(max, to * depth - c.x * s);
            });
            view.endScale = s;
            if (min <= max) { view.endX = THREE.MathUtils.clamp(view.endX, min, max); return; }
            if (s < 0.51) view.endX = max; // no room at all: keep it on screen
        }
    }
    new ResizeObserver(resize).observe(stage);
    if (storyEl) new ResizeObserver(fitBeside).observe(storyEl); // the text changes size with the language
    resize();

    // ---------- input / visibility ----------
    const state = { p: 0, pm: 0, ps: 0, mx: 0, my: 0, mxs: 0, mys: 0, visible: true, lastL: -1, lastCount: -1, shadowPose: Infinity };
    window.addEventListener('pointermove', e => {
        if (e.pointerType !== 'mouse') return;
        state.mx = (e.clientX / window.innerWidth) * 2 - 1;
        state.my = (e.clientY / window.innerHeight) * 2 - 1;
    }, { passive: true });
    new IntersectionObserver(entries => { state.visible = entries[0].isIntersecting; }).observe(track);

    function readScroll() {
        const r = track.getBoundingClientRect();
        const total = r.height - stage.clientHeight;
        state.p = total > 0 ? clamp01(-r.top / total) : 0;
        if (typeof window.__heroP === 'number') state.p = window.__heroP; // testing hook
    }

    // ---------- frame ----------
    const tmpColor = new THREE.Color();
    const clock = new THREE.Clock();

    function frame() {
        requestAnimationFrame(frame);
        const dt = Math.min(clock.getDelta(), 0.05);
        if (!state.visible || document.hidden || !stage.clientWidth) return;
        const time = clock.elapsedTime;

        readScroll();
        // Two chained low-pass filters: the second follows the first, so speed
        // ramps up and down gently instead of jumping with each wheel tick.
        if (reduceMotion || typeof window.__heroP === 'number') { state.pm = state.ps = state.p; }
        else {
            state.pm += (state.p - state.pm) * (1 - Math.exp(-dt * 7));
            state.ps += (state.pm - state.ps) * (1 - Math.exp(-dt * 7));
        }
        if (Math.abs(state.p - state.ps) < 0.0002 && Math.abs(state.p - state.pm) < 0.0002) state.pm = state.ps = state.p;
        state.mxs += (state.mx - state.mxs) * (1 - Math.exp(-dt * 3));
        state.mys += (state.my - state.mys) * (1 - Math.exp(-dt * 3));
        const p = state.ps;

        // Timeline (p = 0..1 across the hero): three beats and done —
        // parts floating → box assembles → lights come on (and stay on).
        const a = range(p, 0.02, 0.62);                                  // assembly
        const aE = easeInOut(a);
        const L = range(p, 0.6, 0.74);                                   // lights on
        const shift = easeInOut(range(p, 0.7, 0.84));
        const story = range(p, 0.74, 0.86);
        const intro = 1 - range(p, 0, 0.05);
        const titleOut = range(p, 0.06, 0.36);
        const counterVis = range(p, 0.02, 0.06) * (1 - range(p, 0.6, 0.66));

        // Parts
        const float = reduceMotion ? 0 : 1;
        let assembled = 0;
        for (const pt of parts) {
            const s0 = pt.start * 0.86; // longer, overlapping windows so parts glide in together
            const t = smoother(range(a, s0, s0 + 0.38));
            if (t > 0.995) assembled++;
            const k = 1 - t;
            pt.obj.position.set(
                pt.home.x + pt.offset.x * view.spread * k,
                pt.home.y + pt.offset.y * k + Math.sin(time * 0.7 + pt.phase) * 0.16 * k * float,
                pt.home.z + pt.offset.z * k
            );
            pt.obj.quaternion.slerpQuaternions(pt.qOut, pt.qHome, t);
            if (k > 0.001 && float) pt.obj.rotateY(Math.sin(time * 0.35 + pt.phase) * 0.25 * k);
            pt.ao.value = lerp(0.6, 1, t); // the baked shadows belong to the finished box
        }

        // Model pose
        model.rotation.y = lerp(0.85, YAW, aE) + (1 - a) * Math.sin(time * 0.15) * 0.12 * float + state.mxs * SWAY;
        model.rotation.x = lerp(0.16, PITCH, aE) + state.mys * 0.05 + (view.small ? 0.11 * shift : 0); // phones: the box moves up, so tip it to keep the floor in view
        const dist = view.dist * lerp(view.small ? 1.25 : 1.55, 1.0, aE);
        const halfH = dist * view.tan;
        if (view.small) {
            model.position.set(0, shift * halfH * 0.4, 0);
            model.scale.setScalar(1 - 0.36 * shift);
        } else {
            model.position.set(shift * view.endX, 0, 0);
            model.scale.setScalar(lerp(1, view.endScale, shift));
        }
        camera.position.set(0, lerp(1.7, CAM_Y, aE), dist);
        camera.lookAt(0, lerp(0.25, LOOK_Y, aE), 0);

        // Lights on
        if (Math.abs(L - state.lastL) > 0.0005) {
            ledData.forEach(([, , , row, blue], i) => {
                const rowL = clamp01(L * 1.6 - (row / ROWS) * 0.6);
                leds.setColorAt(i, tmpColor.copy(LED_OFF).lerp(blue ? BLUE_CORE : RED_CORE, rowL));
            });
            leds.instanceColor.needsUpdate = true;
            const Le = easeInOut(L);
            lit.value = Le;
            assembly.userData.halos.visible = Le > 0;
            bounce.material.opacity = Le * 0.5;
            edgeGlow[0].emissive.copy(edgeGlow[1]).lerp(edgeGlow[2], Le);
            clear[SWITCH].emissiveIntensity = 0.15 + Le * 2.4;
            hemi.color.copy(HEMI_OFF).lerp(HEMI_ON, Le);
            key.intensity = lerp(KEY_OFF, KEY_ON, Le);
            solids.forEach(m => { m.envMapIntensity = lerp(ENV_OFF, ENV_ON, Le); });
            [PANEL, CASE].forEach(k => { clear[k].envMapIntensity = lerp(1.5, 0.6, Le); });
            root.style.setProperty('--glow', Le.toFixed(3));
            state.lastL = L;
        }
        shadow.material.opacity = aE * 0.9;
        const spin = dt * (16 * easeInOut(L));
        if (spin) rotors.forEach(r => { r.rotation.z += spin; });

        // DOM
        stage.style.setProperty('--intro', intro.toFixed(3));
        stage.style.setProperty('--story', story.toFixed(3));
        stage.style.setProperty('--counter', counterVis.toFixed(3));
        if (titleEl) titleEl.style.setProperty('--out', titleOut.toFixed(3));
        if (storyEl) storyEl.classList.toggle('is-active', story > 0.5);
        if (countEl && assembled !== state.lastCount) {
            countEl.textContent = String(assembled).padStart(2, '0');
            stage.style.setProperty('--assembled', (assembled / parts.length).toFixed(3));
            state.lastCount = assembled;
        }

        // The shadow map costs as much as the picture itself, so skip it while the box stands still.
        const pose = model.rotation.y + model.rotation.x * 7 + model.position.x + model.position.y * 3 + model.scale.x * 5;
        if (assembled < parts.length || Math.abs(pose - state.shadowPose) > 0.004) {
            key.shadow.needsUpdate = true;
            state.shadowPose = assembled < parts.length ? Infinity : pose;
        }

        scene.updateMatrixWorld();
        assembly.worldToLocal(haloMat.uniforms.uCam.value.copy(camera.position));
        renderer.render(scene, camera);
    }
    frame();
}

// The room everything reflects: a dark photo studio with a few large soft boxes.
// Clear acrylic gets its own darker version with slim strips, so walls look like glass, not milk.
function studio(forGlass) {
    const s = new THREE.Scene();
    const flat = (color, power) => new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide });
    s.add(new THREE.Mesh(new THREE.SphereGeometry(20, 32, 16), flat(0x24222c, 1)));
    const feather = forGlass && featherTexture();
    const soft = (w, h, x, y, z, power, color = 0xffffff, tilt = 0) => {
        const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), flat(color, power));
        if (forGlass) Object.assign(m.material, { map: feather, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
        m.position.set(x, y, z);
        m.lookAt(0, 0, 0);
        m.rotateZ(tilt);
        s.add(m);
    };
    if (forGlass) {
        // [direction the assembled front door mirrors, then the side walls]: slanted streaks, as on real glass
        [[-11, 7.4], [11, -7.2]].forEach(([x, z]) => {
            soft(3.4, 26, x, 1, z, 0.6, 0xe9edff, -0.42);
            soft(1.3, 26, x * 1.12, 1, z * 0.62, 0.42, 0xe9edff, -0.42);
        });
        // a ring of faint ones, so floating walls catch a moving glint from any angle
        [-150, -105, -15, 25, 80, 165].forEach(deg => {
            const t = THREE.MathUtils.degToRad(deg);
            soft(3, 26, Math.sin(t) * 13, 1, Math.cos(t) * 13, 0.55, 0xdfe5ff, -0.42);
        });
        soft(2.6, 18, 9.5, 2, 9, 1.6, 0xfff4ea, 0.2);
        soft(9, 1.6, 0, 12, 2, 5);
        soft(12, 1.2, 0, 7, -12, 5, 0xb9c8ff);
        return s;
    }
    soft(11, 7, 1, 12, 3, 5.5);                 // overhead
    soft(2.2, 13, 11, 3, 5, 7, 0xfff4ea);       // right strip
    soft(1.2, 13, 13, 3, 1, 4, 0xfff4ea);
    soft(2.6, 13, -11, 3, 6, 6, 0xf1f4ff);      // left strip
    soft(12, 2.4, -2, 6, -12, 5, 0xb9c8ff);     // cool light from behind
    soft(13, 6, 0, 1, 14, 0.7);                 // gentle fill from the camera
    soft(16, 16, 0, -12, 0, 0.35, 0xd9c9d6);    // floor bounce
    return s;
}

// White in the middle, fading out to both sides.
function featherTexture() {
    const c = document.createElement('canvas');
    c.width = 128; c.height = 1;
    const g = c.getContext('2d'), px = g.createImageData(128, 1);
    for (let i = 0; i < 128; i++) { const t = smoother(1 - Math.abs(i - 63.5) / 63.5); px.data.set([255, 255, 255, Math.round(t * 255)], i * 4); }
    g.putImageData(px, 0, 0);
    return new THREE.CanvasTexture(c);
}

function radialTexture(stops) {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const g = c.getContext('2d'), grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    stops.forEach(([o, col]) => grd.addColorStop(o, col));
    g.fillStyle = grd;
    g.fillRect(0, 0, 128, 128);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
}

start();
