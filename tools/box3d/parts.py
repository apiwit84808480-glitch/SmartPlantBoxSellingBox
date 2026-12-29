"""Every part of the Smart Plant Box, in the same 24-part breakdown the web page assembles."""
import json, math, os
import numpy as np
from kit import *

HERE = os.path.dirname(os.path.abspath(__file__))
D_ = json.load(open(os.path.join(HERE, 'layout.json')))
W, D, H, Y0 = 4.0, 3.2, 5.4, 0.08

# ---------- finishes ----------
ALU = Mat(0xc9ccd2, 0.36, 0.92, 'brushed')
ALU_DK = Mat(0x8d9198, 0.38, 0.9, 'brushed')
STEEL = Mat(0xd6d8dc, 0.24, 1.0)
BLACK = Mat(0x1b1a1f, 0.48)
BLACK2 = Mat(0x28272d, 0.6)
RUBBER = Mat(0x141416, 0.82)
WHITE = Mat(0xf1eeea, 0.42)
IVORY = Mat(0xe8dfcb, 0.5)
BOARD = Mat(0xeee5ea, 0.62, 0, 'board')
FLOOR = Mat(0xf0e9ef, 0.26, 0, 'floor')
PCB_BLUE = Mat(0x174aa8, 0.38, 0, 'pcb')
PCB_GREEN = Mat(0x176338, 0.38, 0, 'pcb')
PCB_BLACK = Mat(0x17181c, 0.4, 0, 'pcb')
RELAY = Mat(0x2a66ea, 0.3)
CHIP = Mat(0x121216, 0.35)
GOLD = Mat(0xd9b45a, 0.28, 1.0)
SOLDER = Mat(0xc4c7cc, 0.3, 0.9)
TERM = Mat(0x2d8f57, 0.42)
POT = Mat(0xd64a4e, 0.42, 0, 'pot')
SOIL = Mat(0x3a281d, 0.95, 0, 'soil')
WIRES = {'red': Mat(0xd3242c, .34), 'black': Mat(0x202024, .38), 'white': Mat(0xf1efea, .36), 'yellow': Mat(0xf0bf2a, .36),
         'blue': Mat(0x2c6fe4, .34), 'green': Mat(0x2f9e57, .34), 'grey': Mat(0x5c5f68, .45), 'plug': Mat(0x1a1a1d, .5),
         'socket': Mat(0xebe6da, .45), 'tie': Mat(0x121214, .42), 'clip': Mat(0xe9e6ea, .5), 'rubber': RUBBER}

m = Model()
glass = Model()          # see-through pieces, kept apart: class number goes in `unit`
G_PANEL, G_EDGE, G_BOTTLE, G_HOSE, G_CASE, G_CRYSTAL, G_SWITCH, G_LED = range(1, 9)
_ = Mat(0xffffff)


def G(cls, sh, M=None):
    glass.part = m.part; glass.unit = cls; glass.stack = m.stack; glass.add(sh, _, M)


# ---------- hardware ----------
def hex_bolt(M, r=0.05, h=0.035, washer=True):
    with m.at(M):
        if washer: m.add(cyl(r * 1.45, r * 1.45, 0.012, 20, 0.004), STEEL, T(0, 0.006, 0))
        s = cyl(r, r, h, 6, 0.008); m.add(shape(s['v'], s['f'], flat_normals(s['v'], s['f']), None), STEEL, T(0, 0.012 + h / 2, 0))

def acorn(M, r=0.048):
    with m.at(M):
        m.add(cyl(r * 1.5, r * 1.5, 0.012, 20, 0.004), STEEL, T(0, 0.006, 0))
        s = cyl(r, r, 0.05, 6, 0.006); m.add(shape(s['v'], s['f'], flat_normals(s['v'], s['f']), None), STEEL, T(0, 0.036, 0))
        m.add(dome(r * 0.82, 0.055, 14, 4), STEEL, T(0, 0.06, 0))

def screw(M, r=0.032, mat=STEEL):
    """Pan-head screw with a cross slot, head pointing +Y."""
    with m.at(M):
        m.add(lathe([(r, 0), (r, r * .3), (r * .75, r * .6), (0, r * .7)], 14, sharp=181), mat)
        for a in (0, PI / 2): m.add(box(r * 1.1, 0.002, r * .22), BLACK, T(0, r * .7, 0) @ RY(a))

FWD = RX(PI / 2)          # +Y  ->  +Z
LEFT = RZ(PI / 2)         # +Y  ->  -X
RIGHT = RZ(-PI / 2)       # +Y  ->  +X


# ---------- 0 floor plate ----------
m.part = 0
m.add(rbox(W + 0.3, 0.08, D + 0.3, 0.014, 2), FLOOR)


# ---------- 1-4 cast aluminium corner clamps ----------
def clamp(sx, sz):
    m.add(rbox(0.6, 0.075, 0.6, 0.02, 2), ALU, T(-sx * .2, -.0385, -sz * .2))
    with m.at(T(0, 0, 0)):
        # two upright jaws that hold the acrylic, each a channel with a bolt
        for ax in (0, 1):
            s = sx if ax == 0 else sz
            Mx = T(-sx * .045, .33, -sz * .24) @ RY(PI / 2 * sx) if ax == 0 else T(-sx * .24, .33, -sz * .045) @ RY(0 if sz > 0 else PI)
            with m.at(Mx):      # local +Z looks outwards
                m.add(rbox(0.42, 0.66, 0.07, 0.014, 2), ALU)
                for q in (-1, 1): m.add(rbox(0.095, 0.66, 0.06, 0.016, 2), ALU, T(q * .162, 0, .055))
                hex_bolt(T(0, .05, .035) @ FWD, .062, .05)
        m.add(rbox(0.12, 0.66, 0.12, 0.028, 3), ALU, T(sx * .0, .33, sz * .0))
        # flat bar along the floor with two cap nuts
        m.add(rbox(0.7, 0.06, 0.15, 0.018, 2), ALU, T(-sx * .78, .112, -sz * .36))
        for q in (.62, .92): acorn(T(-sx * q, .142, -sz * .36))
for i, (sx, sz) in enumerate([(1, 1), (-1, 1), (1, -1), (-1, -1)]):
    m.part = 1 + i; clamp(sx, sz)


# ---------- wires and connectors carried over from the live layout ----------
def harness(part, skip=()):
    for o in D_['out']:
        if o['part'] != part: continue
        if o['type'] == 'TubeGeometry':
            k = o['mat'].split('.')[1]
            if k in skip: continue
            mat = WIRES.get(k, BLACK); r = o['r']; twisted = r == 0.014; spiral = k == 'tie'
            if o['mat'] == 'M.hose': continue
            m.add(tube(o['pts'], r, 4 if spiral else (5 if twisted else 7), .006 if spiral else (.002 if twisted else .0014)), mat)
            continue
        if not o['mat'].startswith('W.'): continue
        mat = WIRES[o['mat'][2:]]; M = np.array(o['m']).reshape(4, 4).T; p = o['p']
        if o['type'] == 'BoxGeometry': m.add(rbox(p['width'], p['height'], p['depth'], .007), mat, M)
        elif o['type'] == 'TorusGeometry': m.add(torus(p['radius'], p['tube'], 28, 8 if p['tube'] > .02 else 5), mat, M @ RX(PI / 2))
        elif o['type'] == 'CylinderGeometry': m.add(cyl(p['radiusTop'], p['radiusBottom'], p['height'], 20, .01), mat, M)


# ---------- small electronics ----------
def pins(n, M, pitch=.05, long=.05):
    with m.at(M):
        m.add(rbox(n * pitch, .05, .045, .005), BLACK, T(0, 0, .0225))
        for i in range(n): m.add(box(.012, .012, long), GOLD, T((i - (n - 1) / 2) * pitch, 0, .045 + long / 2))

def terminal(n, M, pitch=.085, mat=TERM):
    with m.at(M):
        m.add(rbox(n * pitch, .11, .1, .01), mat, T(0, 0, .05))
        for i in range(n):
            x = (i - (n - 1) / 2) * pitch
            m.add(cyl(.026, .026, .012, 12, .003), STEEL, T(x, .012, .104) @ FWD); m.add(box(.042, .007, .002), BLACK, T(x, .012, .1115) @ RZ(.5 + i))
            m.add(box(.045, .002, .04), BLACK, T(x, -.0558, .045))

def smd(M, seed, w, h, n=10):
    rr = random.Random(seed)
    with m.at(M):
        for _i in range(n):
            x, y = rr.uniform(-w, w), rr.uniform(-h, h); a = rr.choice((0, PI / 2)); c = rr.choice((CHIP, IVORY, Mat(0xb08a5a, .5)))
            m.add(box(.026, .014, .012), c, T(x, y, .006) @ RZ(a)); [m.add(box(.006, .015, .0125), SOLDER, T(x, y, .006) @ RZ(a) @ T(q * .014, 0, 0)) for q in (-1, 1)]

def relay_board(M, w=.42, h=.36):
    with m.at(M):
        m.add(rbox(w, h, .028, .008), PCB_BLUE, T(0, 0, .014))
        with m.at(T(0, 0, .028)):
            for q in (-1, 1):
                m.add(rbox(.17, .13, .135, .012, 2), RELAY, T(.035, q * .083, .0675)); m.add(box(.1, .05, .001), WHITE, T(.035, q * .083, .1357))
                m.add(box(.024, .016, .014), Mat(0xff4d4d if q > 0 else 0x4dff86, .3), T(-.09, q * .12, .007))
            terminal(3, T(w / 2 - .055, 0, 0) @ RZ(-PI / 2), .095)
            pins(4, T(-w / 2 + .035, 0, 0) @ RZ(PI / 2), .05, .03); smd(T(-.1, 0, 0), 3, .03, .1, 7)
        for a in (-1, 1):
            for b in (-1, 1): screw(T(a * (w / 2 - .028), b * (h / 2 - .028), .028) @ FWD, .017)

def mcu_board(M, w=.36, h=.42):
    with m.at(M):
        m.add(rbox(w, h, .026, .008), PCB_GREEN, T(0, 0, .013))
        with m.at(T(0, 0, .026)):
            m.add(rbox(.18, .2, .03, .008), STEEL, T(0, .07, .015)); m.add(box(.18, .06, .012), CHIP, T(0, .2, .006))
            for q in (-1, 1):
                for i in range(7): m.add(box(.016, .016, .05), GOLD, T(q * (w / 2 - .03), -.15 + i * .05, .04))
                m.add(rbox(.045, .36, .04, .005), BLACK, T(q * (w / 2 - .03), 0, .02))
            m.add(rbox(.09, .07, .045, .012), STEEL, T(0, -h / 2 + .035, .0225)); m.add(rbox(.09, .09, .014, .003), CHIP, T(0, -.08, .007)); smd(T(0, -.04, 0), 8, .1, .1, 9)


# ---------- 5 back board with wiring ----------
m.part = 5
m.add(rbox(W - .06, H - .04, .05, .01), BOARD)
for x in (-1.84, -.62, .74, 1.84):
    for y in (-2.56, 2.56): screw(T(x, y, .025) @ FWD, .036)
for y in (-1.3, 0.02, 1.3):
    for x in (-1.84, 1.84): screw(T(x, y, .025) @ FWD, .036)
relay_board(T(1.5, .25, .025)); mcu_board(T(1.25, -.42, .025))
m.add(cyl(.155, .155, .006, 32, .001), Mat(0x070608, .9), T(.35, 2.44, .0265) @ FWD)
# louvred air outlet low on the board
with m.at(T(-1.22, -1.55, .025)):
    m.add(rbox(.78, .52, .03, .012), BLACK2, T(0, 0, .015)); m.add(box(.68, .42, .002), Mat(0x060507, .9), T(0, 0, .0305))
    for i in range(6): m.add(rbox(.69, .055, .012, .004), BLACK, T(0, -.175 + i * .07, .044) @ RX(-.55))
harness(5)


# ---------- fans ----------
rotor_pivots = {}
def rotor(r, unit, M, blades=9, hub=None):
    m.unit = unit; rotor_pivots[unit] = (m.part, (m.stack[-1] @ M)[:3, 3].tolist())
    hub = hub or r * .36
    with m.at(M):
        m.add(lathe([(hub, -.05), (hub, .022), (hub - .016, .036), (0, .036)], 28), BLACK2, FWD)
        m.add(cyl(hub * .74, hub * .74, .004, 28, .001), IVORY, T(0, 0, .037) @ FWD); m.add(cyl(hub * .2, hub * .2, .004, 14, .001), ALU_DK, T(0, 0, .0395) @ FWD)
        for i in range(blades):
            def bl(u, v, i=i):
                rr = hub * .97 + (r - hub * .97) * u; ang = 2 * PI * i / blades + .5 * u + (v - .5) * (2 * PI / blades) * (.98 - .06 * u)
                tw = lerp(.085, .045, u) * (r / .47)
                return (rr * math.cos(ang), rr * math.sin(ang), -(v - .5) * tw * 1.7 + .012 * math.sin(v * PI))
            m.add(grid(4, 4, bl, two=.008), BLACK2)
    m.unit = 0
lerp = lambda a, b, t: a + (b - a) * t

m.part = 6          # big round exhaust fan
r = .52
m.add(lathe([(r - .035, -.13), (r + .03, -.13), (r + .035, -.12), (r + .035, .07), (r + .085, .075), (r + .1, .09), (r + .1, .115), (r + .085, .13), (r - .02, .13), (r - .035, .115), (r - .035, -.13)], 56), BLACK, FWD)
m.add(cyl(r - .03, r - .03, .006, 40, .001), Mat(0x0a090b, .9), T(0, 0, -.115) @ FWD)
rotor(r * .86, 1, T(0, 0, .02))
for k in (.3, .55, .8): m.add(torus(r * k, .009, 44, 5), STEEL, T(0, 0, .135) @ FWD)
for i in range(3): m.add(cyl(.009, .009, r * 2.02, 6, .002), STEEL, T(0, 0, .142) @ RZ(i * PI / 3))
for i in range(4):
    a = PI / 4 + i * PI / 2; screw(T((r + .055) * math.cos(a), (r + .055) * math.sin(a), .125) @ FWD, .026)
harness(6)

def square_fan(s, depth, unit):
    m.add(plate_with_hole(s, s * .45, depth, s * .1), BLACK)
    m.add(cyl(s * .449, s * .449, .004, 40, .001), Mat(0x0a090b, .9), T(0, 0, -depth / 2 + .012) @ FWD)
    rotor(s * .43, unit, T(0, 0, depth / 2 - .05), 7)
    for a in (-1, 1):
        for b in (-1, 1): screw(T(a * s * .42, b * s * .42, depth / 2) @ FWD, s * .045)
    for i in range(3): m.add(rbox(s * .3, s * .035, .02, .004), BLACK, RZ(PI / 2 + i * 2 * PI / 3) @ T(s * .31, 0, -depth / 2 + .03))
m.part = 7; square_fan(.48, .18, 2); harness(7)
m.part = 8; square_fan(.8, .22, 3)


# ---------- 9 temperature + humidity sensor ----------
m.part = 9
m.add(rbox(.42, .64, .026, .01), PCB_BLUE, T(0, -.04, -.072))
m.add(rbox(.34, .5, .12, .026, 3), WHITE, T(0, 0, 0))
m.add(rbox(.285, .43, .012, .005), WHITE.tint(.93), T(0, .005, .06))
for r_ in range(8):
    for c_ in range(3): m.add(rbox(.07, .02, .004, .001), Mat(0x55525a, .8), T((c_ - 1) * .09, -.165 + r_ * .048, .0672))
for x in (-.075, -.025, .025, .075): m.add(box(.016, .17, .016), GOLD, T(x, -.42, -.05))
m.add(rbox(.22, .06, .05, .006), BLACK, T(0, -.335, -.045))
for x in (-.18, .18): screw(T(x, -.31, -.059) @ FWD, .016)


# ---------- 10 water pump ----------
m.part = 10
with m.at(T(-.2, 0, 0) @ LEFT):
    m.add(lathe([(0, -.2), (.15, -.2), (.15, .17), (.142, .185), (.12, .19), (.12, .2), (.05, .2), (.05, .225), (0, .225)], 32), ALU)
    m.add(cyl(.152, .152, .1, 32, .004), Mat(0xd8dade, .5, .3), T(0, -.02, 0))
    for q in (-1, 1): m.add(rbox(.03, .06, .012, .003), GOLD, T(q * .075, .22, 0))
m.add(torus(.153, .012, 32, 6), BLACK, T(-.02, 0, 0) @ LEFT)
m.add(rbox(.09, .3, .3, .03, 2), BLACK2, T(.03, 0, 0))
m.add(rbox(.2, .34, .3, .045, 3), WHITE, T(.16, 0, 0))
for q in (-1, 1):
    for p in (-1, 1): screw(T(.262, q * .115, p * .1) @ RIGHT, .02)
    m.add(rbox(.012, .22, .02, .004), WHITE, T(.262, 0, q * .045))
for sgn in (1, -1):
    pr = [(.05, 0), (.05, .06)] + [(x, .06 + .034 * k + d) for k in range(3) for x, d in ((.056, .002), (.04, .034))]
    m.add(lathe(pr + [(.022, pr[-1][1]), (.022, 0)], 16), WHITE, T(.15, sgn * .165, 0) @ (np.eye(4) if sgn > 0 else RX(PI)))
m.add(rbox(.34, .05, .1, .012), BLACK2, T(-.2, -.17, -.06)); m.add(rbox(.34, .32, .03, .008), BLACK2, T(-.16, -.03, -.17))
hose = [o for o in D_['out'] if o['part'] == 10 and o['type'] == 'TubeGeometry'][0]
G(G_HOSE, tube(hose['pts'], .036, 10, .003))
G(G_HOSE, tube([(.15, -.3, 0), (.15, -.5, .02), (.1, -.85, .1), (-.02, -1.2, .16), (-.02, -1.6, .16)] if False else [(.15, -.27, 0), (.15, -.42, 0), (.15, -.62, .0)], .036, 10, 0))
m.add(torus(.041, .008, 16, 6), BLACK, T(.15, .34, 0)); m.add(torus(.041, .008, 16, 6), BLACK, T(.15, -.31, 0))


# ---------- 11-13 misting bottles ----------
for p_ in (11, 12, 13):
    m.part = p_
    G(G_BOTTLE, rbox(.23, .9, .23, .034, 3), T(0, .45, 0))
    m.add(cyl(.018, .018, .82, 8, .003), WHITE, T(0, .5, 0)); m.add(cyl(.034, .034, .05, 10, .006), WHITE, T(0, .075, 0))
    neck = [(.075, 0), (.085, .008)] + [(x, .02 + k * .034 + d) for k in range(4) for x, d in ((.092, 0), (.092, .012), (.08, .02), (.08, .03))]
    m.add(lathe(neck + [(.07, .165), (0, .165)], 24), STEEL, T(0, .89, 0))
    m.add(lathe([(.095, 0), (.105, .01), (.105, .2), (.092, .215), (0, .215)], 28), BLACK, T(0, 1.02, 0))
    m.add(rbox(.07, .11, .012, .01), Mat(0x3a3942, .25), T(0, 1.13, .1)); m.add(cyl(.02, .02, .01, 12, .003), Mat(0x7fd6ff, .2), T(0, 1.13, .108) @ FWD)
    m.add(lathe([(.05, 0), (.15, .02), (.172, .035), (.176, .055), (.165, .072), (.12, .082), (0, .086)], 32, sharp=40), BLACK, T(0, 1.225, 0))


# ---------- 14 mist nozzles ----------
m.part = 14
for z in (-.32, .32):
    with m.at(T(0, 0, z) @ RIGHT):
        m.add(cyl(.06, .06, .1, 18, .01), BLACK, T(0, .01, 0))
        m.add(lathe([(.07, .05), (.13, .055), (.15, .075), (.155, .1), (.146, .15), (.118, .195), (.075, .225), (.06, .222), (.055, .205), (0, .2)], 32, sharp=60), WHITE)
        m.add(cyl(.05, .05, .006, 20, .002), GOLD, T(0, .205, 0))
harness(14)


# ---------- see-through panels ----------
def panel(w, h, d, r=.012):
    s = rbox(w, h, d, r); fn, ar = face_normals(s['v'], s['f']); big = ar.max() * .6
    for cls, pick in ((G_PANEL, lambda a: a > big), (G_EDGE, lambda a: a <= big)):
        ids = [i for i, a in enumerate(ar) if pick(a)]
        G(cls, shape(s['v'], [s['f'][i] for i in ids], [s['n'][i] for i in ids]))
m.part = 15; panel(.06, H, D)
m.part = 16; panel(.06, H, D)
m.part = 23; panel(W + .06, H, .06)


# ---------- 17 pot ----------
m.part = 17
def flute(a, r, y, i):
    k = max(0, min(1, (y - .06) / .1)) * max(0, min(1, (.86 - y) / .12))
    return (r - .016 * k * (0.5 + 0.5 * math.cos(20 * a)) ** 3, y) if r > .3 else (r, y)
m.add(lathe([(.001, .012), (.5, .012), (.53, 0), (.57, 0), (.59, .02), (.62, .14), (.66, .32), (.705, .52), (.745, .7), (.775, .84), (.785, .9)], 100, wobble=flute), POT)
m.add(lathe([(.785, .88), (.87, .9), (.885, .915), (.888, .99), (.876, 1.012), (.855, 1.018), (.832, 1.008), (.815, .97), (.79, .86)], 64, sharp=75), POT)
SC = 18
def edge_y(a): return .905 - .062 * abs(math.sin(a * SC / 2)) ** .62
def skirt(u, v):
    a = 2 * PI * u; y = edge_y(a); return (lerp(.884, .897, v) * math.sin(a), lerp(.985, y, v), lerp(.884, .897, v) * math.cos(a))
m.add(grid(SC * 6, 2, lambda u, v: skirt(u, 1 - v), two=.012), POT)
m.add(tube([(.899 * math.sin(a), edge_y(a), .899 * math.cos(a)) for a in np.linspace(0, 2 * PI, SC * 6 + 1)], .0145, 5, 0, cap=False), POT.tint(1.06))
def soil(u, v):
    a = 2 * PI * v; q = .815 * u; n = math.sin(q * 11 + 3 * a) * .5 + math.sin(7 * a - q * 9) * .35 + math.sin(q * 23 + 13 * a) * .25
    return (q * math.sin(a), .945 + .02 * n * min(1, (1 - u) * 5) + .035 * (1 - u * u), q * math.cos(a))
m.add(grid(9, 40, soil), SOIL)
for i in range(90):
    a, q = R.uniform(0, 2 * PI), .78 * math.sqrt(R.random()); s = R.uniform(.014, .042); kind = R.random()
    mat = Mat(0xe9e4da, .85) if kind < .16 else (Mat(0x6b4a2f, .9) if kind < .36 else SOIL.tint(R.uniform(.7, 1.35)))
    if kind < .16: s *= .62
    m.add(ico(1), mat, T(q * math.sin(a), .957 + .035 * (1 - (q / .815) ** 2), q * math.cos(a)) @ RY(R.uniform(0, 6)) @ RX(R.uniform(0, 6)) @ S(s, s * R.uniform(.5, .9), s * R.uniform(.7, 1.3)))


# ---------- 18 ZZ plant ----------
m.part = 18
def mix(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))
LEAF_D, LEAF_M, LEAF_L = hexc(0x1f4a27), hexc(0x2f6a34), hexc(0x6fae4c)
def leaf(L, Wd, bend, cup, young, tw):
    prof = lambda u: max(.0, (u ** .62) * ((1 - u) ** .8)) * 1.86
    def f(u, v):
        x = (v * 2 - 1); w = Wd / 2 * prof(min(.9995, u * .985 + .008)); k = bend
        yy = L * (math.sin(k * u) / k if abs(k) > 1e-3 else u); zz = -L * ((1 - math.cos(k * u)) / k if abs(k) > 1e-3 else 0)
        rise = cup * abs(x) * w - .9 * cup * x * x * w * .5 + .012 * math.sin(u * 9 + 2 * x) * abs(x)
        nx, ny = math.sin(k * u), math.cos(k * u)
        a = tw * u; X = x * w
        return (X * math.cos(a) - rise * math.sin(a) * .3, yy + rise * nx, zz + rise * ny + X * math.sin(a))
    def c(u, v):
        x = abs(v * 2 - 1); base = mix(LEAF_D, LEAF_M, .35 + .4 * u); base = mix(base, LEAF_L, young * .75)
        base = mix(base, LEAF_L, .55 * max(0, 1 - x * 6)); return mix(base, LEAF_D, .3 * x ** 3 * (1 - young))
    return grid(10, 6, lambda u, v: f(u, 1 - v), lambda u, v: c(u, 1 - v))
LEAFM = Mat(0x2c6433, .27, 0, 'leaf')
def frame_from(o, y, z):
    y = np.array(y, float); y /= np.linalg.norm(y); z = np.array(z, float); z -= y * (z @ y); z /= np.linalg.norm(z); x = np.cross(y, z)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, o; return M
# angle, lean out, height, base thickness, pairs, twist of the leaf plane, youngness
STEMS = [(.2, .6, 3.0, .08, 7, .5, 0), (1.85, .4, 2.2, .07, 5, -.3, .05), (2.85, .8, 2.6, .074, 6, .35, 0),
         (3.95, .6, 1.9, .066, 5, .2, .1), (5.2, .66, 2.25, .07, 5, -.5, 0), (.95, .3, 1.3, .05, 4, .9, .75)]
for a, lean, h, th, pairs, tw, young in STEMS:
    d = np.array([math.cos(a), 0, math.sin(a)]); side = np.array([-math.sin(a), 0, math.cos(a)]); up = np.array([0, 1.0, 0])
    base = d * .16 + side * R.uniform(-.05, .05)
    P = [base + d * (lean * t ** 1.8) + side * (.05 * math.sin(t * 3 + a)) + up * (h * t - .05) for t in np.linspace(0, 1, 15)]
    cs = lambda t, y=young: mix(mix(hexc(0x4c5b2c), hexc(0x7fa04a), min(1, t * 1.3)), hexc(0x9cc768), y * .6)
    m.add(tube(P, lambda t, th=th: th * (1 - .68 * t) + .03 * th * math.sin(t * 40), 9, 0, col=cs), Mat(0x6d8a40, .5, 0, 'stem'))
    P = np.array(P)
    lat = side * math.cos(tw) + np.cross(side, up) * math.sin(tw) * .4; lat /= np.linalg.norm(lat)
    for i in range(pairs * 2):
        q = i / (pairs * 2 - 1); t = .27 + .7 * q; f_ = t * 14; k = min(13, int(f_)); o = P[k] + (P[k + 1] - P[k]) * (f_ - k)
        tan = P[k + 1] - P[k]; tan /= np.linalg.norm(tan); s_ = 1 if i % 2 else -1
        spread = lerp(1.12, .56, q) + R.uniform(-.1, .1)
        dr = tan * math.cos(spread) + lat * s_ * math.sin(spread) + d * .12
        face = tan * .7 - lat * s_ * .5 + d * .5 + up * .3 + np.array([R.uniform(-.15, .15) for _k in range(3)])
        size = (.62 + .3 * math.sin(PI * min(1, q * .9 + .12))) * (1 - .22 * young) * R.uniform(.92, 1.08) * (.72 + .1 * h)
        r_here = th * (1 - .68 * t)
        m.add(leaf(size * .84, size * .56, R.uniform(.3, .85), .42, min(1, young + max(0, q - .8) * 1.6), R.uniform(-.25, .25)), LEAFM, frame_from(o + dr / np.linalg.norm(dr) * r_here * .6, dr, face))
    tip = P[-1] - P[-2]; m.add(leaf(.5 * (.7 + .1 * h), .16, .15, .8, .75, 0), LEAFM, frame_from(P[-1], tip, d + up * .1))


# ---------- 19 soil moisture probe ----------
m.part = 19
m.add(prism([(-.055, .36), (-.055, -.26), (0, -.36), (.055, -.26), (.055, .36)], .026, .005), PCB_BLACK)
for q in (-1, 1): m.add(box(.012, .46, .001), Mat(0x8d8f96, .5), T(q * .028, -.02, .0135))
m.add(rbox(.18, .15, .03, .008), PCB_BLUE, T(0, .41, 0)); m.add(rbox(.07, .05, .018, .003), CHIP, T(-.03, .4, .022)); smd(T(.03, .4, .015), 5, .04, .05, 5)
m.add(rbox(.13, .075, .075, .01), WIRES['socket'], T(0, .49, .02))
harness(19)


# ---------- 20 control box ----------
m.part = 20
case = rbox(.66, 2.5, 2.2, .045, 3)
G(G_CASE, case)
for y in (-1.262, 1.262): pass
m.add(rbox(.045, 2.3, 2.0, .012), Mat(0xcfd2d8, .42, .55, 'brushed'), T(-.285, 0, 0))
with m.at(T(-.262, .3, -.58) @ RY(PI / 2)):          # +Z now looks out of the case (+X)
    m.add(rbox(.8, 1.5, .27, .012), Mat(0xc4c7cd, .35, .85, 'perf'), T(0, 0, .135))
    m.add(rbox(.46, .52, .003, .001), Mat(0xf2f2ee, .5), T(0, -.28, .2715)); m.add(box(.4, .07, .001), Mat(0x1c62c9, .5), T(0, -.1, .2735))
    for i in range(5): m.add(box(.34 - .05 * (i % 3), .014, .001), Mat(0x6a6c72, .6), T(-.02, -.2 - i * .05, .2735))
    m.add(box(.09, .09, .001), Mat(0xf3c32b, .5), T(.15, -.46, .2735))
    for a_ in (-1, 1):
        for b_ in (-1, 1): screw(T(a_ * .35, b_ * .7, .27) @ FWD, .02)
with m.at(T(-.262, .3, .08) @ RY(PI / 2)):
    m.add(rbox(.17, 1.17, .11, .01), BLACK, T(0, 0, .055))
    for i in range(8):
        y = -.48 + i * .14
        m.add(rbox(.17, .012, .15, .004), BLACK, T(0, y - .07, .08)); m.add(rbox(.12, .1, .012, .003), SOLDER, T(0, y, .115)); screw(T(-.03, y, .121) @ FWD, .032)
    m.add(rbox(.17, .012, .15, .004), BLACK, T(0, -.48 + 8 * .14 - .07, .08))
with m.at(T(-.262, .68, .6) @ RY(PI / 2)): relay_board(np.eye(4), .44, .56)
with m.at(T(-.262, -.28, .6) @ RY(PI / 2)): mcu_board(np.eye(4), .4, .6)
with m.at(T(-.262, -.85, -.35) @ RY(PI / 2)):        # small step-down converter
    m.add(rbox(.62, .3, .026, .008), PCB_BLUE, T(0, 0, .013))
    for x_ in (-.2, .2): m.add(lathe([(.062, 0), (.062, .14), (.055, .148), (0, .148)], 22), Mat(0x23262e, .35), T(x_, .03, .026) @ FWD); m.add(cyl(.05, .05, .003, 20, .001), STEEL, T(x_, .03, .175) @ FWD)
    m.add(torus(.055, .03, 20, 8), Mat(0xb8733a, .35, .5), T(0, .01, .056) @ FWD); m.add(rbox(.1, .06, .05, .006), BLACK, T(.02, -.11, .05)); smd(T(0, -.08, .026), 4, .25, .05, 9)
for i in range(3):                                   # cable duct along the bottom of the plate
    pass
m.add(rbox(.1, .1, 1.7, .012), Mat(0xd9dbe0, .5), T(-.215, -1.05, .05))
for i in range(16): m.add(box(.002, .07, .03), Mat(0x6f7279, .8), T(-.1642, -1.05, -.72 + i * .102))
for y in (-1.14, 1.14):
    for z in (-1.0, 1.0): screw(T(.325, y, z) @ RIGHT, .035)
m.add(rbox(.07, .38, .46, .02, 2), BLACK, T(.355, -.85, .55)); m.add(rbox(.03, .28, .16, .01), BLACK2, T(.385, -.85, .45))
G(G_SWITCH, rbox(.03, .22, .12, .012, 2), T(.402, -.85, .45) @ RZ(.1))
m.add(rbox(.05, .2, .17, .02, 2), Mat(0x0c0c0e, .6), T(.38, -.87, .69)); m.add(cyl(.062, .05, .16, 18, .015), RUBBER, T(.44, -.95, .7) @ RIGHT)
harness(20)


# ---------- 21 single-board computer case ----------
m.part = 21
m.add(rbox(.2, .9, .62, .05, 4), WHITE, T(.045, 0, 0)); m.add(rbox(.1, .902, .622, .03, 3), Mat(0xcf2a46, .4), T(-.095, 0, 0))
for y, h_ in ((.28, .1), (.1, .13), (-.08, .13), (-.27, .09)): m.add(rbox(.045, h_, .012, .005), Mat(0x0c0b0d, .7), T(-.095, y, .308))
m.add(rbox(.006, .3, .012, .002), Mat(0x9a969e, .6), T(.147, .2, -.12)); m.add(cyl(.012, .012, .004, 10, .001), Mat(0x66ff8c, .3), T(.146, -.34, .2) @ RIGHT)
m.add(cyl(.045, .055, .1, 14, .01), RUBBER, T(-.05, -.49, .1)); m.add(tube([(-.05, -.5, .1), (-.05, -.6, .1), (-.03, -.68, .1)], .024, 8, 0), BLACK)


# ---------- 22 lid: LED strips, corner covers, crystal knob ----------
m.part = 22
panel(W + .16, .07, D + .16, .012)
ROWS, COLS = 7, 22
rz = lambda i: lerp(-D / 2 + .35, D / 2 - .35, i / (ROWS - 1))
wav = lambda x, i: rz(i) + math.sin(x * 1.4 + i) * .035
STRIP = Mat(0xf3ede6, .45); PAD = Mat(0xd08a4a, .35, .7)
leds = []
X1 = 1.72
for i in range(ROWS):
    m.add(grid(26, 1, lambda u, v, i=i: (lerp(-X1, X1, u), -.041, wav(lerp(-X1, X1, u), i) + (v - .5) * .125), two=.008), STRIP)
    if i < ROWS - 1:
        s_ = 1 if i % 2 == 0 else -1; z0, z1 = wav(s_ * X1, i), wav(s_ * X1, i + 1); cz, rr = (z0 + z1) / 2, (z1 - z0) / 2
        m.add(grid(12, 1, lambda u, v: (s_ * (X1 + (rr + (.5 - v) * .125) * math.sin(PI * u) * .75), -.041 - .05 * math.sin(PI * u), cz - (rr + (.5 - v) * .125) * math.cos(PI * u)) if s_ > 0 else
                      (s_ * (X1 + (rr + (v - .5) * .125) * math.sin(PI * u) * .75), -.041 - .05 * math.sin(PI * u), cz - (rr + (v - .5) * .125) * math.cos(PI * u)), two=.008), STRIP)
    for c_ in range(COLS):
        x = lerp(-W / 2 + .3, W / 2 - .3, c_ / (COLS - 1)); z = wav(x, i); leds.append((x, -.066, z, i, 1 if (c_ + i * 2) % 4 == 0 else 0))
        hb = box(.082, .024, .082); keep = [i for i, n_ in enumerate(hb['n']) if n_[0][1] < .5]
        m.add(shape(hb['v'], [hb['f'][i] for i in keep], [hb['n'][i] for i in keep]), Mat(0xf7f4ef, .4), T(x, -.056, z))
        if c_ < COLS - 1:
            m.add(box(.02, .008, .034), CHIP, T(x + .081, -.049, wav(x + .081, i) - .025)); m.add(box(.024, .003, .09), PAD, T(x + .081 + .03, -.0465, wav(x + .1, i)))
def corner(sx, sz):
    ox, oz = sx * 2.095, sz * 1.695; rr = .05; path = [(ox - sx * .72, oz)]
    path += [(ox - sx * rr + sx * rr * math.sin(a), oz - sz * rr + sz * rr * math.cos(a)) for a in np.linspace(0, PI / 2, 7)] + [(ox, oz - sz * .46)]
    P = np.array(path); L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))]); L /= L[-1]
    n = 24
    # sample evenly but keep the bend points
    ts = sorted(set(L.tolist())); f = lambda t: (np.interp(t, L, P[:, 0]), np.interp(t, L, P[:, 1]))
    K = len(ts) - 1
    def g(u, v):
        x, z = f(ts[int(round(u * K))]); return (x, lerp(-.235, .052, v), z)
    s = grid(K, 1, g if sx * sz < 0 else (lambda u, v: g(u, 1 - v)), two=.026); m.add(s, ALU_DK)
    screw(T(ox - sx * .36, -.13, oz + sz * .013) @ (FWD if sz > 0 else RX(-PI / 2)), .034); screw(T(ox + sx * .013, -.13, oz - sz * .24) @ (RIGHT if sx > 0 else LEFT), .034)
for sx, sz in ((1, 1), (-1, 1), (1, -1), (-1, -1)): corner(sx, sz)
m.add(lathe([(0, 0), (.12, 0), (.13, .008), (.125, .022), (.07, .04), (.052, .06), (.05, .1), (.075, .125), (.12, .14), (.125, .152), (0, .152)], 32), STEEL, T(0, .035, 0))
def gem():
    n = 10; v, f = [], []
    rings = [(.105, 0, 0), (.225, .105, .5), (.262, .165, 0), (.262, .185, 0), (.205, .262, .5), (.13, .3, 0)]
    for r_, y, o in rings: v += [(r_ * math.sin(2 * PI * (k + o) / n), y, r_ * math.cos(2 * PI * (k + o) / n)) for k in range(n)]
    I = lambda a, k: a * n + k % n
    for a in range(len(rings) - 1):
        oa, ob = rings[a][2], rings[a + 1][2]
        for k in range(n):
            if oa == ob: f.append((I(a, k), I(a, k + 1), I(a + 1, k + 1), I(a + 1, k)))
            elif ob > oa: f += [(I(a, k), I(a, k + 1), I(a + 1, k)), (I(a, k + 1), I(a + 1, k + 1), I(a + 1, k))]
            else: f += [(I(a, k), I(a + 1, k + 1), I(a + 1, k)), (I(a, k), I(a, k + 1), I(a + 1, k + 1))]
    f += [tuple(I(5, k) for k in range(n)), tuple(I(0, k) for k in range(n - 1, -1, -1))]
    v = np.array(v); return shape(v, f, flat_normals(v, f))
G(G_CRYSTAL, gem(), T(0, .185, 0))
harness(22)

HOMES = [(T(*p['home']) @ quat_m(p['q'])) for p in D_['parts']]
