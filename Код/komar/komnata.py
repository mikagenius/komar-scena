"""Спальня. Пишет Модели/komnata.blend. Метры. Изголовье у стены -Y, окно на стене +Y.
blender -b --factory-startup -P komnata.py [-- proba put]   пробы: put_0..5.png"""
import bpy, bmesh, math, os, sys, random
import numpy as np
from mathutils import Vector, Matrix, Euler, noise

TUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TUT)
from uzly import Uzly
import volos
MODELI = os.path.normpath(os.path.join(TUT, '..', '..', 'Модели'))
KOM, TK = MODELI + '/komnata', MODELI + '/komnata/tkani'
X0, X1, Y0, Y1, H = -2.0, 2.0, -1.75, 2.3, 2.75
OKNO = (-.95, .15, .82, 2.28)         # x0 x1 z0 z1 на стене +Y
KROVAT_Y = -.68


def obj(imya, verts, faces, mat=None, gladko=False):
    me = bpy.data.meshes.new(imya); me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(imya, me); bpy.context.scene.collection.objects.link(o)
    if mat: me.materials.append(mat)
    if gladko: me.shade_smooth()
    return o


def yashchik(imya, a, b, mat, faska=.004):
    x0, y0, z0 = a; x1, y1, z1 = b
    o = obj(imya, [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)],
            [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)
    if faska:
        m = o.modifiers.new('f', 'BEVEL'); m.width = faska; m.segments = 2
    return o


def vrashchenie(imya, prof, mat, n=48, zub=None):
    v = [(r * (1 + (zub(a, z) if zub else 0)) * math.cos(a), r * (1 + (zub(a, z) if zub else 0)) * math.sin(a), z)
         for r, z in prof for a in [2 * math.pi * i / n for i in range(n)]]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(prof) - 1) for i in range(n)]
    return obj(imya, v, f, mat, True)


def tkan(imya, karta, razmer, cvet=None, sher=None, glub=.002, dvuhton=None, povorot=0, blesk=0, ton=1., per='Object', polosy=None):
    """Материал из набора Poly Haven, наложен по месту. dvuhton красит узор в два цвета."""
    u = Uzly(imya)
    v = u.n('TexCoord').outputs[per]
    v = u.n('Mapping', {'Vector': v, 'Scale': 1 / razmer, 'Rotation': (0, 0, 0)}).outputs[0]
    def k(chto, cv):
        p = f'{TK}/{karta}_{chto}.jpg'
        im = bpy.data.images.load(p, check_existing=True)
        if not cv: im.colorspace_settings.name = 'Non-Color'
        t = u.n('TexImage', image=im, projection='BOX', projection_blend=.15)
        if povorot:                                      # поворот рисунка на стенах: меняем местами оси
            s = u.n('SeparateXYZ', {0: v})
            c = u.n('CombineXYZ', {0: s.outputs[2], 1: s.outputs[2], 2: u.m('ADD', s.outputs[0], s.outputs[1])})
            t.projection = 'FLAT'
            c = u.n('CombineXYZ', {0: s.outputs[2], 1: u.m('ADD', s.outputs[0], s.outputs[1])})
            u.v(t.inputs[0], c.outputs[0])
        else: u.v(t.inputs[0], v)
        return t.outputs[0]
    c = k('Diffuse', True)
    if dvuhton:
        f = u.plavno(u.n('RGBToBW', {0: c}).outputs[0], dvuhton[2], dvuhton[3])
        c = u.mix(u.mix(dvuhton[0], dvuhton[1], f), c, .06, 'OVERLAY')
    elif cvet:
        if polosy: x = u.n('SeparateXYZ', {0: u.n('TexCoord').outputs['Object']}).outputs[0]; cvet = u.mix(cvet, polosy, u.plavno(u.m('ABSOLUTE', u.m('SUBTRACT', u.m('FRACT', u.m('DIVIDE', x, .026)), .5)), .085, .06))
        bw = u.n('RGBToBW', {0: c}).outputs[0]
        c = u.mix(cvet, u.m('MULTIPLY', bw, ton), 1, 'MULTIPLY')
    r = k('Rough', False)
    if sher is not None: r = u.m('MULTIPLY', r, sher)
    return u.itog(cvet=c, sher=r, norm=u.bugor(k('Displacement', False), glub), vors=blesk)


def prostoj(imya, cvet, sher=.5, metal=0., **kw):
    return Uzly(imya).itog(cvet=cvet, sher=sher, metal=metal, **kw)


def mebel(imya, mesto=(0, 0, 0), ugol=0, masht=1., tolko=None, bez=()):
    bylo = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f'{KOM}/{imya}/{imya}.gltf')
    nov = [o for o in bpy.data.objects if o not in bylo]
    R = Matrix.Translation(mesto) @ Matrix.Rotation(math.radians(ugol), 4, 'Z') @ Matrix.Scale(masht, 4)
    for o in nov:
        if o.type != 'MESH' or (tolko and tolko not in o.name) or any(b in o.name for b in bez):
            bpy.data.objects.remove(o)
    ost = [o for o in bpy.data.objects if o not in bylo]
    for o in ost:
        if o.parent is None: o.matrix_world = R @ o.matrix_world
    bpy.context.view_layer.update()
    return ost


def derevo(imya, cvet, sher=.42):
    u = Uzly(imya); v = u.n('TexCoord').outputs['Object']
    s = u.n('Mapping', {'Vector': v, 'Scale': (14, 14, 1.3)}).outputs[0]
    f = u.noise(s, 3, 8, 1.4)
    t = u.mix(u.vm('SCALE', cvet, sc=.35), cvet, u.plavno(f, .3, .7))
    return u.itog(cvet=t, sher=u.m('ADD', sher, u.m('MULTIPLY', f, .15)), norm=u.bugor(f, .0006), lak=.15, laksher=.3)


def steny():
    oboi = tkan('Oboi', 'floral_jacquard', .80, dvuhton=((.010, .075, .080), (.085, .235, .225), .058, .085), povorot=1, glub=.0012, sher=.9)
    beloe = tkan('Potolok', 'painted_plaster_wall', 1.6, cvet=(1.25, 1.22, 1.15), glub=.004)
    panel = derevo('Panel', (.060, .026, .013))
    parket = tkan('Parket', 'herringbone_parquet', 1.5, sher=.75, cvet=(.62, .36, .20), ton=1.25, glub=.003)
    belaya = prostoj('BelayaKraska', (.70, .69, .65), .38)
    obj('Pol', [(X0, Y0, 0), (X1, Y0, 0), (X1, Y1, 0), (X0, Y1, 0)], [(0, 1, 2, 3)], parket)
    obj('PotolokO', [(X0, Y0, H), (X1, Y0, H), (X1, Y1, H), (X0, Y1, H)], [(3, 2, 1, 0)], beloe)
    T = .16
    yashchik('StenaL', (X0 - T, Y0 - T, 0), (X0, Y1 + T, H), oboi, 0)
    yashchik('StenaP', (X1, Y0 - T, 0), (X1 + T, Y1 + T, H), oboi, 0)
    yashchik('StenaG', (X0, Y0 - T, 0), (X1, Y0, H), oboi, 0)
    a, b, c, d = OKNO
    for i, (x0, x1, z0, z1) in enumerate([(X0, a, 0, H), (b, X1, 0, H), (a, b, 0, c), (a, b, d, H)]):
        yashchik(f'StenaO{i}', (x0, Y1, z0), (x1, Y1 + T, z1), oboi, 0)
    # карниз, панели, плинтус вдоль всех стен
    def vdol(imya, prof, mat, okno=False):
        for n, (p, q, nor) in enumerate([((X0, Y0), (X0, Y1), (1, 0)), ((X1, Y1), (X1, Y0), (-1, 0)), ((X1, Y0), (X0, Y0), (0, 1)), ((X0, Y1), (X1, Y1), (0, -1))]):
            v = [(e[0] + nor[0] * g, e[1] + nor[1] * g, z) for e in (p, q) for g, z in prof]
            k = len(prof)
            obj(f'{imya}{n}', v, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)], mat)
    vdol('Karniz', [(0, H - .16), (.012, H - .16), (.018, H - .145), (.03, H - .13), (.045, H - .10), (.075, H - .06), (.10, H - .035), (.115, H - .03), (.115, H - .012), (.13, H - .01), (.13, H)], beloe)
    vdol('Panel', [(.0, .80), (.030, .80), (.034, .79), (.030, .765), (.016, .755), (.014, .74), (.014, .13), (.022, .125), (.024, .02), (.02, 0)], panel)
    # филёнки на панелях
    for n, (ax, w, dlina) in enumerate([('L', X0, (Y0, Y1)), ('P', X1, (Y0, Y1)), ('O', Y1, (X0, X1))]):
        k = 7; sh = (dlina[1] - dlina[0]) / k
        for i in range(k):
            s0, s1 = dlina[0] + sh * i + .05, dlina[0] + sh * (i + 1) - .05
            z = -1 if ax != 'L' else 1
            for (u0, u1, v0, v1) in [(s0, s1, .20, .222), (s0, s1, .66, .682), (s0, s0 + .022, .222, .66), (s1 - .022, s1, .222, .66)]:
                g0, g1 = sorted((w + z * .012, w + z * .026))
                if ax == 'O': yashchik('Fil', (u0, g0, v0), (u1, g1, v1), panel, .003)
                else: yashchik('Fil', (g0, u0, v0), (g1, u1, v1), panel, .003)
    # окно: рама 3 на 4, подоконник
    for x in (a, b): yashchik('Rama', (x - .05, Y1 - .035, c - .05), (x + .05, Y1 + .10, d + .05), belaya)
    for z in (c, d): yashchik('Rama', (a - .05, Y1 - .035, z - .05), (b + .05, Y1 + .10, z + .05), belaya)
    for i in (1, 2): x = a + (b - a) * i / 3; yashchik('Per', (x - .013, Y1 + .02, c), (x + .013, Y1 + .06, d), belaya)
    for i in (1, 2, 3): z = c + (d - c) * i / 4; h = .022 if i == 2 else .013; yashchik('Per', (a, Y1 + .02, z - h), (b, Y1 + .06, z + h), belaya)
    yashchik('Podok', (a - .10, Y1 - .13, c - .075), (b + .10, Y1 + .02, c - .045), belaya)
    # дверь на правой стене
    dy0, dy1 = -.95, -.12
    dub = derevo('Dver', (.085, .038, .018))
    yashchik('DverP', (X1 - .035, dy0, 0), (X1 + .01, dy1, 2.05), dub)
    for y in (dy0 - .05, dy1 + .05): yashchik('Nal', (X1 - .06, y - .05, 0), (X1 + .01, y + .05, 2.15), panel)
    yashchik('Nal', (X1 - .06, dy0 - .10, 2.05), (X1 + .01, dy1 + .10, 2.17), panel)
    for z0, z1 in ((.22, .85), (1.02, 1.85)):
        for y0 in (dy0 + .10, (dy0 + dy1) / 2 + .03): yashchik('DFil', (X1 - .05, y0, z0), (X1 - .03, y0 + .28, z1), dub, .012)
    lat = prostoj('Latun', (.75, .48, .16), .28, 1.)
    r = vrashchenie('Ruchka', [(.0, .0), (.012, 0), (.011, .03), (.026, .045), (.030, .06), (.022, .078), (0, .082)], lat); r.location = (X1 - .035, dy0 + .07, 1.0); r.rotation_euler = (0, -math.pi / 2, 0)


def shtory():
    m = tkan('Barhat', 'velour_velvet', .5, cvet=(.40, .018, .028), ton=1.6, blesk=.5, glub=.0008)
    a, b, c, d = OKNO
    for n, (x0, x1, f) in enumerate([(a - .42, a + .02, 0), (b - .02, b + .42, 2)]):
        nx, nz = 150, 60; v = []
        for j in range(nz + 1):
            t = j / nz; z = 2.50 - t * 2.47
            for i in range(nx + 1):
                s = i / nx
                skl = .036 * math.sin(s * 2 * math.pi * 7 + f + .7 * math.sin(3 * s + t)) + .012 * math.sin(s * 41 + t * 2 + f)
                v.append((x0 + (x1 - x0) * (s + .012 * math.sin(s * 30 + t * 3)), Y1 - .105 + skl * (.55 + .45 * t), z))
        o = obj(f'Shtora{n}', v, [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(nz) for i in range(nx)], m, True)
        o.modifiers.new('t', 'SOLIDIFY').thickness = .004
    lat = bpy.data.materials['Latun']
    k = vrashchenie('Karn', [(.0, 0), (.013, 0), (.013, 2.1), (0, 2.1)], lat, 20); k.rotation_euler = (0, math.pi / 2, 0); k.location = ((a + b) / 2 - 1.05, Y1 - .105, 2.51)


def lampa():
    """Настольная лампа: ваза, тканевый абажур."""
    x, y, z = 1.10, -1.42, .70
    for o in mebel('ceramic_vase_02', (x, y, z), 0, .72): o.name = 'LampaVaza'
    lat = bpy.data.materials['Latun']
    vrashchenie('Sterzhen', [(.0, 0), (.02, 0), (.012, .02), (.006, .03), (.006, .16), (0, .16)], lat).location = (x, y, z + .215)
    u = Uzly('Abazhur'); v = u.n('TexCoord').outputs['Object']
    t = u.noise(u.n('Mapping', {'Vector': v, 'Scale': (300, 300, 40)}).outputs[0], 1, 3)
    c = u.mix((.78, .62, .42), (.95, .82, .62), t)
    u.itog(cvet=c, sher=.9, svet=u.mix(c, (1, .55, .22), .6), sila=0.)
    s = vrashchenie('AbazhurO', [(.165, 0), (.163, .006), (.105, .205), (.103, .21)], u.mat, 64, lambda a, z: .008 * math.sin(a * 32)); s.location = (x, y, z + .255)
    L = bpy.data.objects.new('LampaSvet', bpy.data.lights.new('LampaSvet', 'POINT')); bpy.context.scene.collection.objects.link(L)
    L.location = (x, y, z + .38); L.data.color = (1, .60, .28); L.data.shadow_soft_size = .05
    s.visible_shadow = False


def veshchi():
    m = mebel('GothicBed_01', (0, KROVAT_Y, 0), 180)
    mebel('ClassicNightstand_01', (1.12, -1.48, 0), 0); mebel('ClassicNightstand_01', (-1.12, -1.48, 0), 0)
    kr = mebel('ArmChair_01', (1.35, 1.72, 0), -34)
    for o in mebel('throw_pillows_01', (1.33, 1.62, .47), 150, .72, 'pillow01'):
        c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8; o.matrix_world = Matrix.Translation(Vector((1.36, 1.72, .66)) - c) @ o.matrix_world
    mebel('GothicCommode_01', (X0 + .31, .95, 0), 90)
    mebel('ornate_mirror_01', (X0 + .02, .95, 1.75), 90, 1.15)
    mebel('mantel_clock_01', (X0 + .28, 1.22, 1.21), 90)
    mebel('brass_candleholders', (X0 + .30, .55, 1.21), 90, .55, '02')
    mebel('vintage_grandfather_clock_01', (X0 + .25, -.25, 0), 90)
    mebel('fancy_picture_frame_01', (0, Y0 + .02, 2.02), 180, 1.35)
    mebel('fancy_picture_frame_01', (1.28, Y1 - .02, 1.72), 0, 1.0)
    mebel('potted_plant_04', (-.05, Y1 - .055, OKNO[2] - .045), 20, .9)
    mebel('potted_plant_01', (-1.62, 1.92, 0), 40, .85)
    mebel('book_encyclopedia_set_01', (-1.30, -1.45, .70), 0, .75, bez=['06', '07', '08', '04', '05'])
    mebel('alarm_clock_01', (-1.02, -1.36, .70), 195)
    mebel('round_spectacles', (.98, -1.30, .72), 160)
    lyu = mebel('Chandelier_01', (0, .55, H), 0, .9)
    # ковёр
    u = Uzly('Kover'); v = u.n('TexCoord').outputs['Generated']
    s = u.n('SeparateXYZ', {0: v}); kr_ = u.m('MINIMUM', u.m('MINIMUM', s.outputs[0], u.m('SUBTRACT', 1, s.outputs[0])), u.m('MULTIPLY', u.m('MINIMUM', s.outputs[1], u.m('SUBTRACT', 1, s.outputs[1])), .8))
    uz = u.karta(TK + '/floral_jacquard_Diffuse.jpg', u.vm('MULTIPLY', v, (3.2, 2.4, 1)))
    f = u.plavno(u.n('RGBToBW', {0: uz}).outputs[0], .055, .09)
    pole = u.mix((.16, .012, .016), (.36, .19, .08), f); kaima = u.mix((.012, .018, .05), (.42, .26, .11), f)
    c = u.mix(kaima, pole, u.plavno(kr_, .085, .087)); c = u.mix((.45, .30, .14), c, u.plavno(u.m('ABSOLUTE', u.m('SUBTRACT', kr_, .086)), .006, .008))
    u.itog(cvet=u.mix(c, u.vm('SCALE', c, sc=.55), u.noise(v, 260, 3)), sher=.95, norm=u.bugor(u.noise(v, 420, 2), .004), vors=.3)
    o = yashchik('KoverO', (-1.45, .1, 0), (1.05, 1.95, .012), u.mat, .004)


def spyashchij():
    """Человек на спине: скан головы и плеч, под одеялом простые формы тела."""
    # целый человек без одежды: голова на подушке, руки пока подняты над постелью
    import chelovek
    with bpy.data.libraries.load(MODELI + '/chelovek.blend') as (ot, k): k.objects = [x for x in ot.objects]
    for x in k.objects: bpy.context.scene.collection.objects.link(x)
    a = bpy.data.objects['KostiT']; a.location.z = VERH; g = a.pose.bones['golova']; g.rotation_mode = 'QUATERNION'; B = g.bone.matrix_local.to_3x3()
    R = Matrix.Rotation(math.radians(-7), 3, 'X') @ Matrix.Rotation(math.radians(7), 3, 'Y'); g.matrix_basis = (B.inverted() @ R @ B).to_4x4()
    podushka(); return a


def podushka():
    """Пышная подушка в полосатой наволочке с кантом. Верх промят точно по затылку (высота головы снята с модели), от ямы и углов идут складки."""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); g = bpy.data.objects['Telo']; Y0_ = -1.335; m = g.evaluated_get(dg).data
    H = np.empty(len(m.vertices) * 3); m.vertices.foreach_get('co', H); M = np.array(g.matrix_world); H = H.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3] - [0, Y0_, VERH]; H = H[H[:, 1] < .33]
    nx, ny = 220, 144; u, v = np.meshgrid(np.linspace(-1, 1, nx + 1), np.linspace(-1, 1, ny + 1)); X, Y = .375 * u * (1 - .06 * (1 - v * v)), .25 * v * (1 - .07 * (1 - u * u))
    t = (np.clip(1 - np.abs(u) ** 2.4, 0, 1) * np.clip(1 - np.abs(v) ** 2.4, 0, 1)) ** .55; shum = lambda a, b, s: np.array([noise.noise(Vector((p, q, s))) for p, q in zip(a.ravel(), b.ravel())]).reshape(a.shape)
    verh = .034 + .112 * t + t * (.012 * shum(u * 1.5, v * 1.3, 3) + .004 * shum(u * 5 + v, v * 4, 8))
    niz = np.full(X.shape, 9.); i, j = np.clip(np.round((H[:, 0] / .375 + 1) / 2 * nx), 0, nx).astype(int), np.round((H[:, 1] / .25 + 1) / 2 * ny).astype(int); ok = (np.abs(H[:, 0]) < .25) & (j >= 0) & (j <= ny); np.minimum.at(niz, (j[ok], i[ok]), H[ok, 2])
    D0 = D = np.clip(verh - niz - .002, 0, .13)
    for _ in range(34): q = np.pad(D, 1, 'edge'); D = np.maximum(D0, .985 * (q[1:-1, 1:-1] * 2 + q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 6)
    r, f = np.hypot(X, Y - .06), np.arctan2(Y - .06, X); skl = .0050 * np.abs(shum(np.cos(f) * 5, np.sin(f) * 5, 5)) * np.exp(-((r - .15) / .07) ** 2)          # складки от ямы
    for a in (-1, 1):
        for b in (-1, 1): rr, ff = np.hypot(u - a, v - b), np.arctan2(v - b, u - a); skl += .010 * np.abs(shum(ff * 6, rr * .8, 11 + a + 3 * b)) * np.exp(-((rr - .32) / .22) ** 2)          # складки от углов
    kr_ = np.minimum((1 - np.abs(u)) * .375, (1 - np.abs(v)) * .25); skl += .0022 * shum(X * 90 + 5, Y * 90, 2) * np.exp(-kr_ / .022) * (kr_ > 0)          # шов стягивает ткань
    top = np.maximum(verh - D - skl * (D0 <= 0), .006); dno = np.minimum(.034 - .034 * np.clip(t * 3, 0, 1), top - .004); top[kr_ <= 0] = dno[kr_ <= 0] = .034
    n = (nx + 1) * (ny + 1); V = np.concatenate([np.stack([X, Y, top], -1).reshape(-1, 3), np.stack([X, Y, dno], -1).reshape(-1, 3)]); id_ = lambda j, i: j * (nx + 1) + i; kv = [(id_(j, i), id_(j, i + 1), id_(j + 1, i + 1), id_(j + 1, i)) for j in range(ny) for i in range(nx)]
    kraj = [id_(0, i) for i in range(nx)] + [id_(j, nx) for j in range(ny)] + [id_(ny, i) for i in range(nx, 0, -1)] + [id_(j, 0) for j in range(ny, 0, -1)]; L = V[kraj]; T = np.roll(L, -1, 0) - np.roll(L, 1, 0); N = np.stack([T[:, 1], -T[:, 0], 0 * T[:, 0]], 1); N /= np.linalg.norm(N, axis=1)[:, None]; q = np.arange(8) * math.pi / 4
    K = L[:, None] + .0032 * (np.cos(q)[None, :, None] * N[:, None] + np.sin(q)[None, :, None] * np.array([0, 0, 1.])); k = len(L); kant = [(2 * n + a * 8 + b, 2 * n + (a + 1) % k * 8 + b, 2 * n + (a + 1) % k * 8 + (b + 1) % 8, 2 * n + a * 8 + (b + 1) % 8) for a in range(k) for b in range(8)]
    o = obj('Podushka', np.concatenate([V, K.reshape(-1, 3)]).tolist(), kv + [tuple(n + x for x in f[::-1]) for f in kv] + kant, tkan('Navoloka', 'rough_linen', .22, cvet=(.86, .90, .95), ton=1.7, glub=.0003, polosy=(.16, .27, .46)), True); o.location = (0, Y0_, VERH)
    o.data.materials.append(prostoj('Kant', (.09, .15, .28), .85)); mi = np.zeros(len(o.data.polygons), np.int32); mi[-len(kant):] = 1; o.data.polygons.foreach_set('material_index', mi)
    kr = next(x for x in bpy.data.objects if x.name.startswith('GothicBed')); I = kr.matrix_world.inverted()          # родная подушка кровати примята нашей
    for x in kr.data.vertices:
        w = kr.matrix_world @ x.co
        if w.z > VERH - .01 and w.z < .75 and -1.62 < w.y < -1.0: c = max(0, min(1, (.46 - abs(w.x)) / .10)) * max(0, min(1, (w.y + 1.60) / .06)); w.z += (VERH - .004 - w.z) * c; x.co = I @ w
    print('подушка: высота', top.max().round(3), 'под головой', top[D0 > 0].min().round(3) if (D0 > 0).any() else 'голова не касается'); assert (D0 > 0).any(), 'голова висит над подушкой'


def volosy(g):
    import chelovek
    """Короткая стрижка, брови, щетина: волосы-частицы по группам вершин. Лицо смотрит в -Y скана, верх +Z."""
    me = g.data; P = np.empty(len(me.vertices) * 3); me.attributes['skan'].data.foreach_get('vector', P); P = P.reshape(-1, 3); lic = (np.abs(P).sum(1) > 0); zmax = P[lic][:, 2].max()
    x, y, z = P[:, 0], P[:, 1], P[:, 2] - zmax                       # z: 0 на макушке, вниз минус
    ax = np.abs(x)
    uho = ((ax > 1.17) & (z < -1.45) & (z > -2.75) & (y > -.75) & (y < .55))
    lob = np.interp(ax, [0, .55, .85, 1.05, 1.2], [-.62, -.60, -.85, -1.35, -2.1])      # линия роста спереди
    ch = 1 / (1 + np.exp(-(z - lob) / .05)) * (y < -.35) + (y >= -.35) * 1. * (z > np.interp(y, [-.35, .3, 1.2, 1.6], [-2.0, -2.35, -3.05, -3.1]))
    ch[uho] = 0
    br = np.exp(-((z + 1.86 - .06 * np.sin((ax - .25) / .65 * np.pi)) / .075) ** 2) * (ax > .18) * (ax < .98) * (y < -.9)
    sh = ((z < -2.45) & (z > -3.75) & (y < .1) & (ax < 1.2)) * np.clip((-2.35 - z) / .35, 0, 1); sh *= 1 - np.exp(-((z + 2.78) / .12) ** 2) * (ax < .42)
    u = Uzly('Volos'); u.itog(cvet=(.030, .017, .010), sher=.45, blik=.4)
    from mathutils.kdtree import KDTree
    ch[~lic] = br[~lic] = sh[~lic] = 0; Q, F = volos.setka(g); mm = .001; kd = KDTree(len(Q)); [kd.insert(q, i) for i, q in enumerate(Q)]; kd.balance()
    #            сколько  длина   толщина  подъём
    for n, (w, kol, dl, tol, pod) in dict(Strizhka=(ch, 42000, 11 * mm, .075 * mm, .55), Brovi=(br, 1100, 8 * mm, .06 * mm, .18), Shchetina=(sh, 9000, 1.6 * mm, .05 * mm, .6)).items():
        M, N, _ = volos.posev(Q, F, np.clip(w, 0, 1), kol, 3); T = P[[kd.find(q)[1] for q in M]]
        if n == 'Strizhka': na = np.stack([T[:, 0] * .25, np.where(T[:, 1] < 0, -.6, .5), -.55 * np.ones(kol)], 1)
        elif n == 'Brovi': na = np.stack([np.sign(T[:, 0]), np.zeros(kol), .25 - .5 * (np.abs(T[:, 0]) > .6)], 1)
        else: na = np.tile((0., -.1, -1.), (kol, 1))
        v = volos.volosy(n, M, N, np.stack([-na[:, 0], -na[:, 2], -na[:, 1]], 1), dl, tol, u.mat, pod, .3, .5, 3)          # оси скана -> лежачего
        v.parent = g.parent; chelovek.vesa_golovy(v); v.modifiers.new('Kosti', 'ARMATURE').object = g.parent


VERH = .60          # верх матраса, уточняется лучом в sobrat()


def odeyalo(a):
    """Одеяло ложится симуляцией ткани на матрас и настоящее тело, руки сверху его приминают."""
    import chelovek
    sc = bpy.context.scene; tela = []; t = bpy.data.objects['Telo']; z = VERH; ruk = {g.index for g in t.vertex_groups if g.name not in ('telo', 'golova', 'klL', 'klR', 'p0L', 'p0R')}
    na_ruke = np.array([sum(g.weight for g in v.groups if g.group in ruk) for v in t.data.vertices])
    def snimok(ubrat, dolya):
        m = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); m.transform(t.matrix_world); m.materials.clear(); bm = bmesh.new(); bm.from_mesh(m); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(ubrat)[0]], context='VERTS'); bm.to_mesh(m); bm.free()
        o = bpy.data.objects.new('Tverdoe', m); sc.collection.objects.link(o); d = o.modifiers.new('d', 'DECIMATE'); d.ratio = dolya; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d'); return o
    tela.append(snimok(na_ruke > .5, .06))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, KROVAT_Y + .02, z - .15)); mt = bpy.context.object; mt.scale = (1.30, 1.80, .30)
    m = mt.modifiers.new('f', 'BEVEL'); m.width = .05; m.segments = 4; bpy.ops.object.transform_apply(scale=True); tela.append(mt)
    for e in tela:
        e.modifiers.new('C', 'COLLISION'); e.collision.thickness_outer = .010; e.collision.cloth_friction = 80
    nx, ny = 170, 118; W, L = 1.92, 1.33; y0 = -.865          # край чуть ниже плеч
    v = [(-W / 2 + W * i / nx, y0 + L * j / ny, z + .31 + .02 * noise.noise(Vector((i * .05, j * .05, 1)))) for j in range(ny + 1) for i in range(nx + 1)]
    f = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    o = obj('Odeyalo', v, f, None, True)
    uv = o.data.uv_layers.new(name='UV')
    for l in o.data.loops: uv.data[l.index].uv = (v[l.vertex_index][0], v[l.vertex_index][1])
    c = o.modifiers.new('Cl', 'CLOTH'); s = c.settings
    s.quality = 6; s.mass = .30; s.tension_stiffness = s.compression_stiffness = 15; s.shear_stiffness = 5; s.bending_stiffness = 5; s.air_damping = 4; s.shrink_min = -.012; c.collision_settings.friction = 60
    c.collision_settings.distance_min = .008; c.collision_settings.use_self_collision = True; c.collision_settings.self_distance_min = .006
    c.point_cache.frame_end = 100; sc.frame_end = 100
    for fr in range(1, 101): sc.frame_set(fr)
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = bpy.data.meshes.new_from_object(e); o.modifiers.clear(); o.data = me
    for q in tela: bpy.data.objects.remove(q)
    sc.frame_set(1)
    # руки ложатся сверху: высота по складкам под запястьем, потом ткань под рукой проминается
    from mathutils.bvhtree import BVHTree
    P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
    for st, zn in (('L', -1), ('R', 1)):
        b = (np.abs(P[:, 0] - zn * .345) < .05) & (P[:, 1] > -.56) & (P[:, 1] < -.36); h = float(np.percentile(P[b, 2], 60)) - z; a['pokoj' + st] = chelovek.ruka_vdol(a, st, h + .040).ravel().tolist(); print('рука', st, 'ткань', round(h, 3), 'локоть', np.array(a['pokoj' + st][:3]).round(3))
    bpy.context.view_layer.update(); r = snimok(na_ruke < .5, .25); T = BVHTree.FromPolygons([v.co for v in r.data.vertices], [tuple(p.vertices) for p in r.data.polygons]); bpy.data.objects.remove(r); niz = np.zeros(len(P))
    for i, q in enumerate(P):
        if abs(q[0]) > .12 and q[1] < -.2:
            h = T.ray_cast(Vector((q[0], q[1], z - .2)), Vector((0, 0, 1)), 1.)[0]
            if h: niz[i] = min(0, h.z - .021 - q[2])
    D = niz.reshape(ny + 1, nx + 1)
    for _ in range(14): Q = np.pad(D, 1, 'edge'); D = np.minimum(niz.reshape(D.shape), (Q[1:-1, 1:-1] * 4 + Q[:-2, 1:-1] + Q[2:, 1:-1] + Q[1:-1, :-2] + Q[1:-1, 2:]) / 8)
    P[:, 2] += D.ravel(); me.vertices.foreach_set('co', P.astype(np.float32).ravel()); me.update(); print('примято', round(-float(D.min()), 3))
    # под одеялом тело не видно: убираем, чтобы не просвечивало сквозь ткань
    bm = bmesh.new(); bm.from_mesh(t.data); bm.verts.ensure_lookup_table(); K = np.array([v.co for v in bm.verts]); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero((K[:, 1] > -.72) & (na_ruke < .02))[0]], context='VERTS'); bm.to_mesh(t.data); bm.free()
    zs = [q.co.z for q in me.vertices]; print('одеяло z', round(min(zs), 3), round(max(zs), 3))
    # стёжка: ромбов нет, прямые швы через 24 см с мягким валиком
    u = Uzly('OdeyaloM'); uvn = u.n('TexCoord').outputs['UV']; sp = u.n('SeparateXYZ', {0: uvn})
    def shov(x): return u.m('ABSOLUTE', u.m('SINE', u.m('MULTIPLY', x, math.pi / .20)))
    val = u.m('MULTIPLY', u.m('POWER', shov(sp.outputs[0]), .35), u.m('POWER', shov(sp.outputs[1]), .35))
    ln = u.karta(TK + '/rough_linen_Diffuse.jpg', u.vm('SCALE', uvn, sc=2.6)); bw = u.n('RGBToBW', {0: ln}).outputs[0]
    ds = u.karta(TK + '/rough_linen_Displacement.jpg', u.vm('SCALE', uvn, sc=2.6), False)
    kraj = u.plavno(sp.outputs[1], y0 + .20, y0 + .205)
    cv = u.mix((.85, .84, .80), (.085, .16, .34), kraj); cv = u.mix(cv, u.m('MULTIPLY', bw, 1.9), 1, 'MULTIPLY')
    cv = u.mix(u.vm('SCALE', cv, sc=.72), cv, u.plavno(val, .1, .6))
    nr = u.bugor(u.m('MULTIPLY', val, kraj), .014); nr = u.bugor(u.noise(uvn, 14, 4), .006, nr); nr = u.bugor(ds, .0007, nr)
    o.data.materials.clear(); o.data.materials.append(u.itog(cvet=cv, sher=.9, norm=nr, vors=.25))
    m = o.modifiers.new('t', 'SOLIDIFY'); m.thickness = .016; m.offset = 1
    m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = 1


def svet(den):
    """den=True: горит лампа. False: только луна из окна."""
    sc = bpy.context.scene; D = bpy.data
    D.objects['LampaSvet'].data.energy = 130 if den else 0
    next(n for n in D.materials['Abazhur'].node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Emission Strength'].default_value = 5 if den else 0
    D.objects['Luna'].data.energy = .8 if den else 9
    D.objects['LunaNebo'].data.energy = 12 if den else 130
    sc.world.node_tree.nodes['Background'].inputs[1].default_value = .015 if den else .06


def istochniki():
    sc = bpy.context.scene
    def L(imya, tip, mesto, ug, cvet, **kw):
        o = bpy.data.objects.new(imya, bpy.data.lights.new(imya, tip)); sc.collection.objects.link(o); o.location = mesto; o.rotation_euler = ug; o.data.color = cvet
        for k, v in kw.items(): setattr(o.data, k, v)
        return o
    a, b, c, d = OKNO
    v = Vector((.42, -1, -.62)).to_track_quat('-Z', 'Y').to_euler()
    L('Luna', 'SUN', (0, 4, 3), v, (.55, .70, 1), angle=.02)
    L('LunaNebo', 'AREA', ((a + b) / 2, Y1 + .25, (c + d) / 2), (math.radians(-90), 0, 0), (.36, .55, 1), shape='RECTANGLE', size=b - a, size_y=d - c)
    # небо за окном
    w = bpy.data.worlds.new('Mir'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.30, .42, .75, 1)
    u = Uzly('Nebo'); p = u.n('TexCoord').outputs['Object']; gr = u.n('SeparateXYZ', {0: p}).outputs[2]
    c0 = u.mix((.045, .115, .42), (.008, .024, .15), u.plavno(gr, .2, 4.5))
    ob = u.plavno(u.noise(u.vm('MULTIPLY', p, (.35, 1, 1.1)), 1.1, 6, .4), .50, .72)
    c0 = u.mix(c0, (.10, .17, .40), u.m('MULTIPLY', ob, .55))
    zv = u.m('MULTIPLY', u.plavno(u.vor(p, 9), .035, .012), u.m('SUBTRACT', 1, ob))
    c0 = u.mix(c0, (2.2, 2.4, 3), zv)
    lu = u.vm('DISTANCE', p, (-1.55, 7, 3.55)); c0 = u.mix(c0, (.35, .45, .75), u.plavno(lu, 1.1, .15, 0, .7)); c0 = u.mix(c0, u.mix((6, 6, 5.6), (3.4, 3.5, 3.6), u.noise(p, 9, 3)), u.plavno(lu, .165, .155))
    em = u.n('Emission', {0: c0, 1: 1.}); u.t.links.new(em.outputs[0], u.vyhod.inputs[0])
    n = obj('NeboO', [(-7, 7, -3), (7, 7, -3), (7, 7, 7), (-7, 7, 7)], [(0, 1, 2, 3)], u.mat); n.visible_shadow = False
    # силуэты крыш и деревьев
    ch = prostoj('Siluet', (.002, .003, .008), 1.); random.seed(4); v = [(-7, 6.5, -3)]; x = -7
    while x < 7:
        s = random.uniform(.5, 1.1); h = random.uniform(.1, .75); v += [(x, 6.5, h), (x + s / 2, 6.5, h + random.uniform(.1, .45)), (x + s, 6.5, h)]; x += s
    v.append((x, 6.5, -3)); obj('Kryshi', v, [tuple(range(len(v)))], ch).visible_shadow = False


def sobrat():
    global VERH
    bpy.ops.wm.read_factory_settings(use_empty=True)
    steny(); shtory(); veshchi(); lampa()
    kr = next(o for o in bpy.data.objects if o.name.startswith('GothicBed')); bpy.context.view_layer.update()
    ok, p, *_ = kr.ray_cast(kr.matrix_world.inverted() @ Vector((0, -.3, 3)), kr.matrix_world.inverted().to_3x3() @ Vector((0, 0, -1)))
    VERH = (kr.matrix_world @ p).z; print('верх матраса', round(VERH, 3))
    odeyalo(spyashchij()); istochniki(); svet(True)
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        if o.name.startswith('Icosphere'): bpy.data.objects.remove(o)
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .45


def dvizhok(x=1080, y=1920, prob=48):
    """Cycles: честный отражённый свет и настоящая глубина кожи."""
    sc = bpy.context.scene; r = sc.render; r.engine = 'CYCLES'; r.resolution_x = x; r.resolution_y = y; r.use_persistent_data = True
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices()
    for d in p.devices: d.use = d.type == 'OPTIX'
    for o in sc.objects:                                 # в Cycles вклад в блик и рассеяние отключается видимостью
        if o.type == 'LIGHT': o.visible_camera = False; o.visible_glossy = o.data.specular_factor > 0; o.visible_diffuse = o.data.diffuse_factor > 0
    gpu = any(d.use for d in p.devices)          # в облаке видеокарты нет: считает процессор
    c = sc.cycles; c.device = 'GPU' if gpu else 'CPU'; c.samples = prob; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = gpu
    c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 2; c.transmission_bounces = 4; c.transparent_max_bounces = 48; c.sample_clamp_indirect = 4; c.caustics_reflective = c.caustics_refractive = False


def kamera(otkuda, kuda, f=24, kren=0, blizko=.002):
    sc = bpy.context.scene
    c = sc.camera or bpy.data.objects.new('Kamera', bpy.data.cameras.new('Kamera'))
    if c.name not in sc.collection.objects: sc.collection.objects.link(c)
    sc.camera = c; c.data.sensor_fit = 'VERTICAL'; c.data.sensor_height = 36; c.data.lens = f; c.data.clip_start = blizko; c.data.clip_end = 60
    d = Vector(kuda) - Vector(otkuda); c.location = otkuda
    c.matrix_world = Matrix.Translation(otkuda) @ d.to_track_quat('-Z', 'Y').to_matrix().to_4x4() @ Matrix.Rotation(math.radians(kren), 4, 'Z')
    return c


if __name__ == '__main__':
    import time
    sobrat(); out = sys.argv[-1]; dvizhok(540, 960, 24)
    vidy = {True: [((0, -.35, 1.75), (0, -.95, .70), 24), ((-.75, -.55, 1.10), (-.22, -.85, .70), 30), ((-1.3, .35, 1.7), (0, -.9, .65), 22)],
            False: [((0, 1.9, 2.4), (0, -1.0, .5), 18), ((-1.3, .35, 1.7), (0, -.9, .65), 22)]}
    n = 0
    for den in (True, False):
        svet(den)
        bpy.ops.wm.save_as_mainfile(filepath=MODELI + ('/komnata_den.blend' if den else '/komnata_noch.blend'), compress=True)
        if 'proba' in sys.argv:
            for a, b, f in vidy[den]:
                kamera(a, b, f); t = time.time(); bpy.context.scene.render.filepath = f'{out}_{n}.png'; bpy.ops.render.render(write_still=True); print('кадр', n, round(time.time() - t, 1), 'с'); n += 1
