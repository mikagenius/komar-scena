"""Съёмка кадров ролика «Одна минута в роли комара».
blender -b --factory-startup -P kadry.py -- <сцена> <папка> [процент=100] [с] [по] [шаг]
Сцены: hlop(0-359) temno(360-509) odeyalo(510-629) uho(630-779) glaz(780-899) ruka(900-1439) vozduh(1530-1589) ugol(1590-1859) posle(1900-1959). Порядок в ролике другой, он в sborka.MONTAZH
Кадры 1440-1529 чёрные: удар и тишина. Номер файла = номер кадра ролика, 30 в секунду."""
import bpy, bmesh, os, sys, math, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion, noise
noise.seed_set(1)          # иначе дрожание полёта у каждого запуска своё и камера прыгает на стыке
TUT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TUT)
from uzly import Uzly
import komnata, komar, makro, hlopok, chelovek
MODELI = hlopok.MODELI
SCENY = dict(temno=(2475, 2625), odeyalo=(510, 630), glaz=(780, 900), ruka=(900, 1440), vozduh=(2700, 2790), ugol=(1590, 1860), posle=(1900, 1990), uho=(2000, 2160), vkl=(2200, 2270), hlop=(3070, 3430))          # hlop снимается с кадра -70: рука ещё на выключателе; temno с -75: улица


def pl(x, a, b, c=0., d=1.):
    """Плавный переход c -> d, пока x идёт a -> b."""
    t = min(1, max(0, (x - a) / (b - a))); return c + (d - c) * t * t * (3 - 2 * t)


def put(tochki, t):
    """Плавная кривая через точки [(кадр, вектор)]."""
    i = max(0, min(len(tochki) - 2, sum(k <= t for k, _ in tochki) - 1)); g = lambda j: Vector(tochki[max(0, min(len(tochki) - 1, j))][1])
    a, b = tochki[i][0], tochki[i + 1][0]; f = min(1, max(0, (t - a) / (b - a))); p0, p1, p2, p3 = g(i - 1), g(i), g(i + 1), g(i + 2)
    return .5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3)


def drozh(t, sila, zer=0):
    """Живое дрожание полёта."""
    return Vector(noise.noise_vector(Vector((t * .11, zer, 0)))) * sila + Vector(noise.noise_vector(Vector((t * .45, zer, 7)))) * sila * .22


def smotri(otkuda, kuda, kren=0., verh=None):
    d = Vector(kuda) - Vector(otkuda); z = -d.normalized(); v = Vector(verh or (0, 0, 1)); x = v.cross(z)
    x = x.normalized() if x.length > 1e-4 else Vector((1, 0, 0)); R = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    return Matrix.Translation(otkuda) @ R @ Matrix.Rotation(math.radians(kren), 4, 'Z')


def perehod(A, B, k):
    """Между двумя взглядами без рывка: место по прямой, поворот по кратчайшей дуге."""
    a, b = A.to_quaternion(), B.to_quaternion(); a = -a if a.dot(b) < 0 else a; return Matrix.Translation(A.translation.lerp(B.translation, k)) @ a.slerp(b, k).to_matrix().to_4x4()


_kv = {}
def klyuch(o, t, masht=False):
    """Ставит ключи объекту: место и поворот, без скачка знака кватерниона."""
    o.rotation_mode = 'QUATERNION'; q = o.rotation_quaternion.copy()
    if o.name in _kv and q.dot(_kv[o.name]) < 0: q.negate(); o.rotation_quaternion = q
    _kv[o.name] = q; o.keyframe_insert('location', frame=t); o.keyframe_insert('rotation_quaternion', frame=t)
    if masht: o.keyframe_insert('scale', frame=t)


def klyuch_kosti(a, t):
    klyuch(a, t, True)
    for b in a.pose.bones:
        b.rotation_mode = 'QUATERNION'; n = a.name + b.name; q = b.rotation_quaternion.copy()
        if n in _kv and q.dot(_kv[n]) < 0: q.negate(); b.rotation_quaternion = q
        _kv[n] = q; b.keyframe_insert('rotation_quaternion', frame=t); b.keyframe_insert('location', frame=t)


def pole(vl, imya, x, t):
    setattr(vl, imya, x); vl.keyframe_insert(imya, frame=t)


# ---------- комната ----------
def otkryt_okno():
    """Средняя створка распахнута на улицу: через неё комар и влетает. В остальных стёкла."""
    a, b, c, d = komnata.OKNO; Y = komnata.Y1; sh = (b - a) / 3; bel = bpy.data.materials['BelayaKraska']; D = bpy.data.objects
    for o in [o for o in D if o.name.startswith('Per') and max(abs(v.co.x - w.co.x) for v in o.data.vertices for w in o.data.vertices) > .5]: D.remove(o)          # сплошные поперечины
    u = Uzly('SteklO'); tr = u.n('BsdfTransparent'); gl = u.n('BsdfGlossy', {'Roughness': .02}); mx = u.n('MixShader', {0: u.m('MULTIPLY', u.n('LayerWeight', {0: .25}).outputs[0], .6)}); u.t.links.new(tr.outputs[0], mx.inputs[1]); u.t.links.new(gl.outputs[0], mx.inputs[2]); u.t.links.new(mx.outputs[0], u.vyhod.inputs[0])
    st = []
    for i in range(3):
        x0, x1 = a + sh * i, a + sh * (i + 1); r = .030 if i == 1 else 0; n = []
        for j in (1, 2, 3): z = c + (d - c) * j / 4; h = .022 if j == 2 else .013; n.append(komnata.yashchik('Per', (x0 + r, Y + .02, z - h), (x1 - r, Y + .06, z + h), bel))
        g = komnata.obj('PerSteklo', [(x0 + r, Y + .04, c), (x1 - r, Y + .04, c), (x1 - r, Y + .04, d), (x0 + r, Y + .04, d)], [(0, 1, 2, 3)], u.mat); g.visible_shadow = False; n.append(g)
        if i == 1:
            for p, q in (((x0 + .015, c + .004), (x0 + .045, d - .004)), ((x1 - .045, c + .004), (x1 - .015, d - .004)), ((x0 + .015, c + .004), (x1 - .015, c + .045)), ((x0 + .015, d - .045), (x1 - .015, d - .004))): n.append(komnata.yashchik('Per', (p[0], Y + .02, p[1]), (q[0], Y + .06, q[1]), bel))
            pet = Vector((x1 - .013, Y + .06, 0)); st = n
    for o in st: o.matrix_world = Matrix.Translation(pet) @ Matrix.Rotation(math.radians(-104), 4, 'Z') @ Matrix.Translation(-pet)


def fasad():
    """Стена дома снаружи: кирпич, откосы и каменный подоконник."""
    a, b, c, d = komnata.OKNO; Y = komnata.Y1 + .16; k = komnata.tkan('Kirpich', 'red_brick_03', 1.3, cvet=(.36, .24, .21), glub=.006); s = komnata.tkan('Kamen', 'white_plaster_rough_01', .8, cvet=(.55, .55, .55), glub=.003); r = []
    for p, q in (((-6, -3), (a, 6)), ((b, -3), (6, 6)), ((a, -3), (b, c)), ((a, d), (b, 6))): r.append(komnata.yashchik('Fasad', (p[0], Y, p[1]), (q[0], Y + .05, q[1]), k, 0))
    r.append(komnata.yashchik('Fasad', (a - .12, Y - .02, c - .09), (b + .12, Y + .13, c - .002), s, .008)); r.append(komnata.yashchik('Fasad', (a - .16, Y + .01, d), (b + .16, Y + .075, d + .15), s, .008))
    for x in (a - .11, b): r.append(komnata.yashchik('Fasad', (x, Y + .01, c), (x + .11, Y + .065, d), s, .006))
    return r


def otkryt_komnatu(den):
    bpy.ops.wm.open_mainfile(filepath=f"{MODELI}/komnata_{'den' if den else 'noch'}.blend")
    for i in bpy.data.images:
        if i.source == 'FILE' and not i.packed_file: i.filepath = i.filepath.replace('\\', '/'); assert os.path.exists(bpy.path.abspath(i.filepath)), i.filepath          # файл сохранён в Windows
    sc = bpy.context.scene; cam = bpy.data.objects.new('Kamera', bpy.data.cameras.new('Kamera')); sc.collection.objects.link(cam); sc.camera = cam
    c = cam.data; c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; c.lens = 18; c.clip_start = .0008; c.clip_end = 40; c.dof.use_dof = True; c.dof.aperture_fstop = 90
    vyklyuchatel(); s = dict(sc=sc, cam=cam)
    if not den: otkryt_okno()
    s['telo'], s['krov'] = komar.sozdat(.001); s['nogi'] = bpy.data.objects['Nogi']
    a, poza, _ = chelovek_(); [chelovek.poza_ruki(a, z, poza[z] - np.array(a.location), (-1, .1, -.25)) for z in 'LR']; vdavit(poza); bpy.context.view_layer.update()
    return s


def telo_v_polyote(s, t):
    """Хоботок и поджатые лапы летят вместе с камерой."""
    k = s['telo']['k']; M = s['cam'].matrix_world @ Matrix.Rotation(-.15, 4, 'X')          # в полёте тело ниже: не закрывает середину
    s['telo'].matrix_world = M @ Matrix.Scale(k, 4)
    s['nogi'].matrix_world = M @ Matrix.Translation((0, k * (.10 + .10 * math.sin(t * .21)), 0)) @ Matrix.Rotation(.05 * math.sin(t * .17), 4, 'Z') @ Matrix.Scale(k, 4)
    for o in (s['telo'], s['nogi']): klyuch(o, t)


def luch(x, y, z=1.6, tolko=None):
    """Высота поверхности под точкой (одеяло, постель)."""
    dg = bpy.context.evaluated_depsgraph_get(); ok, p, n, i, o, m = bpy.context.scene.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
    return p.z if ok else 0.


def polozhit(q, zn, naruzhu=.20, kren=.42):
    """Одеяло у бедра поднимается горкой: лежащая кисть чуть отведена от тела и наклонена по склону, большим пальцем вверх. Пальцы прямые."""
    F = hlopok.ramka(q, zn); f, s, n = F.T; f1 = f * math.cos(naruzhu) - s * math.sin(naruzhu); s1 = s * math.cos(naruzhu) + f * math.sin(naruzhu)
    G = np.stack([f1, s1 * math.cos(kren) - n * math.sin(kren), n * math.cos(kren) + s1 * math.sin(kren)], 1); r = (q - q[1]) @ (G @ F.T).T + q[1]; r[0] = q[0]; return r


def vdavit(poza):
    """Ткань проминается под лежащими пальцами: опускается ниже них, рядом плавно поднимается."""
    o = bpy.data.objects['Odeyalo']; P = chelovek.massiv(o.data); z = P[:, 2].copy()
    for q in poza.values():
        for i in range(5):
            c = 2 + 4 * i
            for A, B in ((q[1], q[c]), *((q[c + j], q[c + j + 1]) for j in range(3))):
                R = .012 if i == 0 else .010; d = B - A; h = np.clip(((P[:, :2] - A[:2]) @ d[:2]) / (d[:2] @ d[:2]), 0, 1); r = np.linalg.norm(P[:, :2] - A[:2] - h[:, None] * d[:2], axis=1)
                z = np.minimum(z, A[2] + h * d[2] - R - .010 + .9 * np.maximum(r - R, 0))
    print('одеяло промято на', round(float((P[:, 2] - z).max()) * 1000), 'мм'); P[:, 2] = z; o.data.vertices.foreach_set('co', P.astype(np.float32).ravel()); o.data.update()


def chelovek_():
    """Скелет спящего, позы рук вдоль тела в мировых точках и место на левом предплечье, куда сядет комар."""
    a = bpy.data.objects['KostiT']; sm = np.array(a.location); poza = {s: hlopok.pryamye(np.array(a['pokoj' + s]).reshape(22, 3) + sm, 1 if s == 'L' else -1) for s in 'LR'}; poza = {s: polozhit(p, 1 if s == 'L' else -1) for s, p in poza.items()}; q = poza['L']
    return a, poza, Vector(q[1]) * .65 + Vector(q[0]) * .35 + Vector((0, 0, .030))


def dyhanie(kadry):
    """Грудь и одеяло поднимаются на вдохе: 7 мм, вдох раз в четыре секунды."""
    for im in ('Telo', 'VolosyGrudi', 'Odeyalo'):
        o = bpy.data.objects[im]; P = chelovek.massiv(o.data); P[:, 2] += .007 * np.exp(-(P[:, 0] / .17) ** 2 - ((P[:, 1] + .74) / .22) ** 2); o.shape_key_add(name='0'); k = o.shape_key_add(name='vdoh'); k.data.foreach_set('co', P.astype(np.float32).ravel())
        for t in kadry: k.value = .5 - .5 * math.cos(2 * math.pi * t / 120); k.keyframe_insert('value', frame=t)


OPORA = (.037, .018)          # полтолщины ладони у запястья и у костяшек, м


def kontakt(q, gib):
    """Ладони встречаются на плоскости x=0 и зеркальны, поэтому палец упирается в неё, как в палец другой руки, и сквозь не проходит. gib - упругий отгиб пальцев от ладони, радианы. Когда ладони почти сошлись, пальцы ложатся друг на друга по всей длине."""
    q = q.copy(); st = np.sign(q[10, 0]); zhim = max(0, 1 - max(0, st * q[10, 0] - OPORA[1]) / .02); f = q[10] - q[1]; s = (q - q[1]) @ f / (f @ f)
    q[:, 0] += st * (max(0, OPORA[0] - st * q[1, 0]) * (1 - s) + max(0, OPORA[1] - st * q[10, 0]) * s)          # запястье и костяшки не ближе толщины ладони
    for i in range(5):
        c = 2 + 4 * i; g = gib * (.6 if i == 0 else 1)
        for j in range(1, 4):
            v = q[c + j] - q[c + j - 1]; L = np.linalg.norm(v); v = v + np.array([st * g * j / 2 * L, 0, 0]); v *= L / np.linalg.norm(v)
            nado = ((.022, .014, .011) if i == 0 else (.0105, .0095, .0085))[j - 1] - st * (q[c + j - 1, 0] + v[0])
            if nado < 0: nado = max(nado, -.012) * zhim
            if nado: vx = np.clip(v[0] + st * nado, -.95 * L, .95 * L); r = np.hypot(v[1], v[2]); v = np.array([vx, *(v[1:] / r * math.sqrt(L * L - vx * vx))])
            d = q[c + j - 1] + v - q[c + j]; q[c + j:c + 4] += d
    return q


def poza_hlopka(a, z, q, u, lok=(-.6, .4, -.6), gib=0.):
    """u: 0 хлопает, 1 рука лежит. В записи правая кисть заломлена на 60 градусов: доворачиваем её в плоскости ладони вслед за предплечьем."""
    l = tuple(np.array(lok) * (1 - u) + np.array((-1, .1, -.25)) * u); E = np.array(chelovek.poza_ruki(a, z, q, l))
    if u < 1:
        f, s, n = hlopok.ramka(q, 1 if z == 'L' else -1).T; v = q[1] - E; v = v / np.linalg.norm(v); ug = math.atan2(np.cross(f, v) @ n, f @ v); c = (q[1] + q[10]) / 2
        q = (q - c) @ chelovek.osv(n, float(np.clip(ug * .75, -.85, .85)) * (1 - u)).T + c; E = np.array(chelovek.poza_ruki(a, z, kontakt(q, gib), l))
    return E


def promyat(s, dugi):
    """Одеяло уступает рукам. dugi: {кадр: [(плечо, локоть, запястье), ...]} в комнате; ткань под рукой опускается ниже неё, рядом плавно поднимается."""
    o = bpy.data.objects['Odeyalo']; P = chelovek.massiv(o.data); o.shape_key_add(name='0'); kk = sorted(dugi)
    for i, t in enumerate(kk):
        z = P[:, 2].copy()
        for tri in dugi[t]:
            for A, B, ra, rb in zip(tri, tri[1:], (.056, .046), (.046, .034)):
                A, B = np.array(A), np.array(B); d = B - A; h = np.clip(((P[:, :2] - A[:2]) @ d[:2]) / max(d[:2] @ d[:2], 1e-6), 0, 1); r = np.linalg.norm(P[:, :2] - A[:2] - h[:, None] * d[:2], axis=1); R = ra + (rb - ra) * h
                z = np.minimum(z, A[2] + h * d[2] - np.sqrt(np.maximum(R ** 2 - r ** 2, 0)) - .014 + 1.6 * np.maximum(r - R, 0))
        k = o.shape_key_add(name=f'p{t}'); Q = P.copy(); Q[:, 2] = z; k.data.foreach_set('co', Q.astype(np.float32).ravel())
        for j in (i - 1, i, i + 1):
            if 0 <= j < len(kk): k.value = float(j == i); k.keyframe_insert('value', frame=kk[j])
        for f in k.id_data.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            if f.data_path.endswith(f'["p{t}"].value'): [setattr(q, 'interpolation', 'LINEAR') for q in f.keyframe_points]


VYKL = Vector((.585, -.36, .468))


def vyklyuchatel():
    """Выключатель на проводе от лампы лежит на краю кровати рядом с кистью: до самой лампы лёжа не дотянуться."""
    u = Uzly('Vykl'); u.itog(cvet=(.62, .56, .46), sher=.35, blik=.5); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); [setattr(v, 'co', Vector((v.co.x * .062, v.co.y * .026, v.co.z * .016))) for v in bm.verts]; bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.005, segments=3, affect='EDGES')
    me = bpy.data.meshes.new('Vykl'); bm.to_mesh(me); me.shade_smooth(); me.materials.append(u.mat); o = bpy.data.objects.new('Vykl', me); o.location = VYKL + Vector((0, 0, .008)); o.rotation_euler.z = 1.5; bpy.context.scene.collection.objects.link(o)
    c = bpy.data.curves.new('Provod', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = .0022; p = c.splines.new('NURBS'); q = [Vector(x) for x in ((.587, -.388, .476), (.592, -.44, .474), (.612, -.56, .471), (.596, -.70, .471), (.615, -.84, .472), (.68, -1.0, .445), (.765, -1.14, .52), (.825, -1.245, .67), (.85, -1.265, .714), (.885, -1.275, .708), (.965, -1.325, .708), (1.035, -1.365, .708))]; p.points.add(len(q) - 1)
    for a, b in zip(p.points, q): a.co = (*b, 1)
    p.use_endpoint_u = True; c.materials.append(u.mat); bpy.context.scene.collection.objects.link(bpy.data.objects.new('Provod', c))


def ruka_na(a, sm, cel, opora, lok):
    """22 точки правой руки (комната): ладонь вниз, точка opora(q) попадает в cel. Кисть продолжает предплечье: вбок запястье почти не гнётся."""
    p = hlopok.pryamye(chelovek.tochki_pokoya(a), 1); f = np.array([-.4, .8, 0]); cel = np.array(cel)
    for _ in range(8):
        f = np.array([f[0], f[1], 0]); f = f / np.linalg.norm(f) + [0, 0, -.10]; f /= np.linalg.norm(f); s = np.cross([0, 0, -1.], f); s /= np.linalg.norm(s); G = np.stack([f, s, np.cross(f, s)], 1)
        q = (p - p[1]) @ (G @ hlopok.ramka(p, 1).T).T * [-1, 1, 1]; q = q - opora(q) + cel; f = (q[1] - sm - chelovek.poza_ruki(a, 'R', q - sm, lok)) * [-1, 1, 1]
    return q


def ruka_na_vykl(a, sm): return ruka_na(a, sm, VYKL + Vector((0, 0, .024)), lambda q: q[9], LOKOT)


LOKOT = (-1, .1, -.25)          # локоть наружу и чуть вниз


def k_vyklyuchatelyu(a, pokoj, sm, u):
    """Правая рука: 0 лежит вдоль тела, 1 палец на выключателе. Рука отводится от плеча почти прямой."""
    q = hlopok.mezhdu_poz(pokoj['R'], ruka_na_vykl(a, sm), u, -1) + np.array([0, 0, .05]) * math.sin(math.pi * u); chelovek.poza_ruki(a, 'R', q - sm, LOKOT); assert a['izlomR'] < 40, 'запястье заломлено'


def u_vykl(t):
    """Комар висит у выключателя: видно и палец, и лампу за ним. t - кадров до щелчка или после."""
    return smotri(Vector((.52, -.17, .63)) + drozh(t, .008, 5), (.62, -.60, .53))


def zazor(t):
    """Половина расстояния между ладонями, t - кадров до касания. Одна плавная кривая без изломов: настоящая замедленная съёмка, а не растянутое видео."""
    return .25 * (1 - (max(0, 40 + t) / 40) ** 1.6) if t < 0 else pl(t, 3, 40, 0, .25)


def snyat_hlop(s, kadry):
    """Два хлопка (запись Rocketbox). Оба с одной скоростью: руки сводятся спокойно, под конец быстрее. Первый (52) мимо: комар ушёл вбок. Второй (142): ладони почти сомкнулись на нём, в последний миг он уходит назад. Потом человек сам гасит лампу (354)."""
    d = np.load(MODELI + '/hlopok/f_claphands_01.npz')['d']; a, pokoj, _ = chelovek_(); sm = np.array(a.location)
    # как на видео автора: руки почти прямые, сходятся узким клином вперёд-вверх, кисть продолжает предплечье. F - откуда смотрит комар
    F, U = np.array([0, .10, .995]), np.array([0, -.995, .10]); vdol = np.array([0, .88, .475]); C = np.array([0, -.949, sm[2] + .10]) + np.array([0, .40, .41]); vverh = np.cross(vdol, [1., 0, 0]); vverh *= np.sign(vverh @ U)
    pr_ = hlopok.udar(d, 28, C, (-1, 0, 0), vdol); pov = chelovek.osv(np.array([1., 0, 0]), .025); kon = 142                                                                  # кадр касания
    kz = np.arange(16, 28.1, .25); zaz = np.array([(pr_(k)[1] + pr_(k)[10])[0] / 2 for k in kz])
    def ruki(k):                                                              # в записи одна ладонь выше другой: берём правую и отражаем, вторая чуть повёрнута и на сантиметр дальше: сбоку одна ладонь почти закрывает другую, как на видео автора
        q = pr_(k); return (q * [-1, 1, 1] - C) @ pov.T + C - .005 * vdol + .004 * vverh, q + .005 * vdol
    dugi = {}; vykl = ruka_na_vykl(a, sm)
    def poza(t, klyuchi=True):
        g = max(zaz[-1], zazor(t - (52 if t < 97 else kon))); k = float(np.interp(-g, -zaz, kz)) if t < kon else 28 + min(max(0, t - kon - 14), 16) * .33
        p = ruki(k); tri = []; y = t - (52 if t < 97 else kon); gib = .10 * pl(y, -14, -4) if y < 0 else .10 * math.exp(-y / 4) * math.cos(y * .9)          # на замахе пальцы отстают, после удара пружинят
        for i, z in enumerate('LR'):
            u = pl(t, 158, 244) if t > 0 else 1 - pl(t, -58 + 8 * (z == 'L'), -4); lezh = vykl if t < 0 and z == 'R' else pokoj[z]          # до нуля: щёлкнул светом и поднимает руки
            E = poza_hlopka(a, z, hlopok.mezhdu_poz(p[i], lezh, u, 1 - 2 * i) + np.array([0, 0, .06 * math.sin(math.pi * u) * (t < 0)]) - sm, u, (-.8, -.2, -.6), gib); tri.append((np.array(a['ple']) * (1 if z == 'L' else -1, 1, 1) + sm, E + sm, (p[i] * (1 - u) + lezh * u)[1]))
        return tri
    for t in range(-72, 253, 4): dugi[t] = poza(t)
    dugi[260] = []; promyat(s, dugi)
    for t in kadry:
        poza(t)
        if t > 256: k_vyklyuchatelyu(a, pokoj, sm, pl(t, 268, 346) - .004 * pl(t, 346, 352))
        klyuch_kosti(a, t)
        Fv, Cv = Vector(F), Vector(C)
        W = lambda f, x=0., y=0.: Cv + Fv * f + Vector((x, y, 0))
        v = put([(0, W(.30)), (34, W(.27)), (43, W(.27, .07)), (55, W(.31, .19, .03)), (72, W(.29, .13, .03)), (98, W(.16)), (118, W(.13)), (131, W(.14)), (kon, W(.25)), (152, W(.40)), (170, W(.49)), (216, W(.55))], t) + drozh(t, .006, 5)
        g = put([(0, W(-.18, 0, -.18)), (124, W(-.18, 0, -.18)), (kon, W(-.18, 0, -.06)), (170, W(-.18, 0, -.10)), (236, (0, -.74, .74))], t)
        M = smotri(v, g, -13 * pl(t, 36, 50) * (1 - pl(t, 58, 92)), verh=Vector(U)); k = pl(t, 212, 292) if t > 100 else 1 - pl(t, -64, -6)
        M = perehod(M, u_vykl(t - 352 if t > 100 else t + 70), k); M.translation.z += .10 * math.sin(math.pi * k) * (t < 0); s['cam'].matrix_world = M; v = M.translation; klyuch(s['cam'], t); telo_v_polyote(s, t)
        pole(s['cam'].data.dof, 'focus_distance', max(.07, (Cv - v).length) * (1 - k) + (VYKL - v).length * k, t)
    s['cam'].data.lens = 15; s['cam'].data.dof.aperture_fstop = 45; s['sc'].render.use_motion_blur = True; s['sc'].render.motion_blur_shutter = .2


def volny(kadry, rot):
    """Волны дыхания: полупрозрачные оболочки, расходятся ото рта в темноту."""
    u = Uzly('Dyhanie'); f = u.n('LayerWeight', {0: .32}).outputs[1]; p = u.n('TexCoord').outputs['Object']
    q = u.m('MULTIPLY', u.m('POWER', f, 1.8), u.plavno(u.noise(p, 1.5, 5, .6), .40, .68)); si = u.n('ObjectInfo').outputs['Alpha']
    e = u.n('Emission', {0: (.25, .75, 1), 1: 1.3}); tr = u.n('BsdfTransparent'); mx = u.n('MixShader', {0: u.m('MULTIPLY', u.m('MULTIPLY', q, si), .42)}); u.t.links.new(tr.outputs[0], mx.inputs[1]); u.t.links.new(e.outputs[0], mx.inputs[2]); u.t.links.new(mx.outputs[0], u.vyhod.inputs[0])
    u.mat.surface_render_method = 'BLENDED'; ob = []
    for i in range(5):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1, location=rot); o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(u.mat); o.visible_shadow = False; ob.append(o)
    for t in kadry:
        for i, o in enumerate(ob):
            f = ((t + i * 38) % 190) / 190; r = .04 + 1.9 * f; o.location = Vector(rot) + Vector((0, .55 * f, .75 * f)); o.scale = (r * .8, r * .8, r); o.color = (1, 1, 1, min(1, f * 8) * (1 - f) ** 1.3 * pl(t, 4, 44) * (1 - pl(t, 118, 148)))
            for c in ('location', 'scale', 'color'): o.keyframe_insert(c, frame=t)


ROT = (-.01, -1.11, .715)


def styk(t, n, a, b):
    """Полёт не обрывается: первые n кадров сцены взгляд a (конец прошлой) перетекает в b. Взгляд: место, цель, крен."""
    k = pl(t, 0, n); return Vector(a[0]).lerp(Vector(b[0]), k), Vector(a[1]).lerp(Vector(b[1]), k), a[2] + (b[2] - a[2]) * k


def vzgl_temno(t):
    zh = pl(t, 30, 80) + pl(t, -30, 0, 1, 0)          # в самом проёме летит ровно
    return put([(-75, (.75, 5.2, .95)), (-38, (.10, 4.0, 1.45)), (0, (-.40, 2.95, 1.72)), (34, (-.40, 2.36, 1.735)), (60, (-.38, 1.98, 1.76)), (150, (-.10, .95, 1.55))], t) + drozh(t, .035 * zh), put([(-75, (-.35, 2.3, 1.5)), (-20, (-.38, 2.1, 1.72)), (20, (-.33, 0, 1.35)), (60, (-.10, -.8, .9)), (150, (0, -.95, .72))], t), 5 * math.sin(t * .05) * zh


def vzgl_odeyalo():
    ys = np.linspace(.27, -.70, 40); xs = .10 * np.sin(np.linspace(0, 4.2, 40)); hs = [max(luch(x + a, y + b) for a in (-.05, 0, .05) for b in (-.07, 0, .05)) for x, y in zip(xs, ys)]; hs = np.convolve(np.pad(hs, 3, 'edge'), np.ones(7) / 7, 'valid')
    def f(t):
        i = (t / 120) ** .95; x, y, h = (float(np.interp(i, np.linspace(0, 1, 40), q)) for q in (xs, ys, hs))
        return styk(t, 44, vzgl_temno(150 + t), (Vector((x, y, h + .055 + .05 * (1 - pl(t, 0, 40)))) + drozh(t, .010), Vector((x * .3, min(y - .35, -1.0), .78)), -14 * math.cos(i * 4.2 + .4)))
    return f


def vzgl_vozduh(t, p):
    return put([(0, p + Vector((.10, .20, .32))), (60, p + Vector((-.10, .60, .85)))], t) + drozh(t, .03), p + Vector((.05 + .18 * pl(t, 0, 60), -.16 * pl(t, 0, 60), 0)), 20 * math.sin(t * .06)


def snyat_temno(s, kadry):
    dyhanie(kadry)
    fas = fasad(); volny(kadry, ROT); ne, ne2 = bpy.data.collections.new('BezLuny'), bpy.data.collections.new('BezLuny2')          # раму видно с улицы в упор: в лунном свете она выгорает добела
    for o in bpy.data.objects:
        if o.name.startswith(('Rama', 'Per', 'StenaO', 'Podok')): ne.objects.link(o); ne2.objects.link(o)
    for o in fas: ne2.objects.link(o)          # свет проёма висит перед стеной и выжег бы её
    for l, n in (('Luna', ne), ('LunaNebo', ne2)):
        for co in n.collection_objects: co.light_linking.link_state = 'EXCLUDE'
        bpy.data.objects[l].light_linking.receiver_collection = n
    for t in kadry: s['cam'].matrix_world = smotri(*vzgl_temno(t)); klyuch(s['cam'], t); telo_v_polyote(s, t)


def u_ruki(t):
    """Первые кадры посадки (snyat_ruka, мм) в координатах комнаты: руки лежат одинаково, сдвиг по запястью. Менялся подлёт в snyat_ruka - переписать числа."""
    K = [((12.34, -26.04, 88.66), ((1, 0, 0), (0, .45647, -.88974), (0, .88974, .45647))), ((10.87, -25.35, 86.44), ((.99708, -.07631, 0), (.03483, .45514, -.88974), (.06789, .88714, .45647))), ((8.86, -25.01, 82.70), ((.98891, -.14853, 0), (.0678, .45141, -.88974), (.13215, .87987, .45647)))]
    M = [Matrix.Translation(Vector((-.345, -.585, .528)) + Vector(p) * .001) @ Matrix(R).to_4x4() for p, R in K]; t = min(8, max(0, t)); i = int(t >= 4); return perehod(M[i], M[i + 1], t / 4 - i)


def snyat_vkl(s, kadry):
    """Проснулся: комар отлетает от лица, в темноте рука ползёт к выключателю и нажимает (62-66). Дальше тот же взгляд при свете: snyat_hlop с кадра -70."""
    a, pokoj, _ = chelovek_(); sm = np.array(a.location)
    for t in kadry:
        k = pl(t, 0, 40); M = perehod(u_glaza(84 + t), u_vykl(t - 68), k); M.translation.z += .10 * math.sin(math.pi * k); s['cam'].matrix_world = M; klyuch(s['cam'], t); telo_v_polyote(s, t)
        k_vyklyuchatelyu(a, pokoj, sm, pl(t, 14, 58) - .004 * pl(t, 60, 65)); klyuch_kosti(a, t); pole(s['cam'].data, 'lens', pl(t, 0, 24, 27, 15), t); pole(s['cam'].data.dof, 'focus_distance', pl(t, 0, 36, .055, .42), t)


def snyat_posle(s, kadry):
    """Свет только что погас: рука возвращается с выключателя, комар пикирует на другую."""
    a, pokoj, p = chelovek_(); sm = np.array(a.location)
    for t in kadry:
        M = smotri(put([(0, (.40, -.10, .82)), (24, (.24, -.34, 1.02)), (50, (-.10, -.72, .92)), (80, (-.31, -.70, .68))], t) + drozh(t, .012), put([(0, (.50, -.60, .55)), (24, (-.10, -.70, .60)), (50, (-.40, -.42, .52)), (80, (-.34, -.20, .50))], t), 8 * math.sin(math.pi * pl(t, 6, 74)))
        M = perehod(perehod(u_vykl(t + 1), M, pl(t, 2, 30)), u_ruki(t - 80), pl(t, 44, 80)); s['cam'].matrix_world = M; k_vyklyuchatelyu(a, pokoj, sm, 1 - pl(t, 6, 60)); klyuch_kosti(a, t); pole(s['cam'].data, 'lens', pl(t, 0, 70, 15, 24), t); pole(s['cam'].data.dof, 'focus_distance', pl(t, 10, 76, .4, .10), t); klyuch(s['cam'], t); telo_v_polyote(s, t)


def snyat_odeyalo(s, kadry):
    """Бреющий полёт над складками, тело греет тёплым светом."""
    dyhanie(kadry)
    L = bpy.data.objects.new('Teplo', bpy.data.lights.new('Teplo', 'POINT')); s['sc'].collection.objects.link(L); L.location = (0, -.88, 1.0); L.data.color = (1, .30, .08); L.data.shadow_soft_size = .12
    vz = vzgl_odeyalo()
    for t in kadry:
        s['cam'].matrix_world = smotri(*vz(t)); pole(s['cam'].data, 'lens', pl(t, 0, 44, 18, 16), t); klyuch(s['cam'], t); telo_v_polyote(s, t)
        pole(L.data, 'energy', pl(t, 0, 50) * (1 - pl(t, 84, 119)) * (5.0 + 1.6 * math.sin(t * .42) ** 8), t); pole(s['cam'].data.dof, 'focus_distance', pl(t, 0, 44, 1.6, .30), t)


def snyat_uho(s, kadry):
    import lico; konec = vzgl_odeyalo()(120)
    mm = .00093; g = bpy.data.objects['Telo']; W = np.array([v.co for v in g.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]) + np.array(bpy.data.objects['KostiT'].location); P = np.empty(len(W) * 3); g.data.attributes['skan'].data.foreach_get('vector', P); P = P.reshape(-1, 3); zn = -1          # ухо у левой руки, скан смотрит в -Y
    zm = P[np.abs(P).sum(1) > 0][:, 2].max(); m = (np.abs(P).sum(1) > 0) & (P[:, 2] > zm - 3.4); A = P[m] - P[m].mean(0); H = W[m] - W[m].mean(0); u_, _, v_ = np.linalg.svd(A.T @ H); Q = Matrix((v_.T @ np.diag([1, 1, np.linalg.det(v_.T @ u_.T)]) @ u_.T).tolist())          # поворот головы: скан -> комната
    z = P[:, 2] - zm; yu, zu = P[:, 1] + .17 - .20 * (z + 2.70), z + 2.70; k = (np.abs(P).sum(1) > 0) & (P[:, 0] * zn > .6) & (np.hypot(yu / .34, zu / .66) < 1); U = Vector(W[k].mean(0)); s['U'] = U
    M = Matrix.Translation(U) @ Q.to_4x4() @ Matrix.Scale(mm, 4); I = np.array(M.inverted()); el = np.hypot(yu / .34, zu / .66); bl = (np.abs(P).sum(1) > 0) & (P[:, 0] * zn > .6) & (el < 2); nov = np.cumsum(bl) - 1; W1 = W[bl] @ I[:3, :3].T + I[:3, 3]; k1 = .0555 / mm
    lico.uho(M, zn, W1, [[int(nov[i]) for i in p.vertices] for p in g.data.polygons if all(bl[i] for i in p.vertices)], el[bl], np.hypot(P[bl, 1] + .30, z[bl] + 2.72) * k1, np.hypot(P[bl, 1] + .41, z[bl] + 2.72) * k1)
    for o in bpy.data.objects:                                                                                                                  # подушка промята рядом с ухом, чтобы оно было на виду
        if o.type == 'MESH' and o.name.startswith('Podushka'):
            M = np.array(o.matrix_world); V = chelovek.massiv(o.data) @ M[:3, :3].T + M[:3, 3]; r = np.hypot(np.maximum(np.abs(V[:, 0] - U.x - .04) - .03, 0), V[:, 1] - U.y); dno = U.z - .030 + 1.6 * r ** 1.3; h = .035
            V[:, 2] = -np.log(np.exp(-(V[:, 2] - U.z) / h * 3) + np.exp(-(dno - U.z) / h * 3)) * h / 3 + U.z; I = np.linalg.inv(M); o.data.vertices.foreach_set('co', (V @ I[:3, :3].T + I[:3, 3]).astype(np.float32).ravel()); o.data.update()
    L = bpy.data.objects.new('Teplo', bpy.data.lights.new('Teplo', 'POINT')); s['sc'].collection.objects.link(L); L.location = U + Vector((.10, .16, .13)); L.data.color = (1, .42, .16); L.data.energy = .55; L.data.shadow_soft_size = .03
    K = bpy.data.objects.new('Sin', bpy.data.lights.new('Sin', 'POINT')); s['sc'].collection.objects.link(K); K.location = U + Vector((.12, -.10, .25)); K.data.color = (.45, .62, 1); K.data.energy = .9; K.data.shadow_soft_size = .05
    for t in kadry:
        v = U + put([(0, (.085, .20, .085)), (55, (.066, .062, .036)), (95, (.050, .006, .022)), (150, (.095, -.085, .075))], t) + drozh(t, .006); c = U + put([(0, (0, -.02, .01)), (95, (-.004, 0, 0)), (150, (-.02, .03, .01))], t)
        v, c, kr = styk(t, 40, konec, (v, c, 24 * math.sin(t * .035))); v.z += .075 * math.sin(math.pi * min(1, t / 40)) ** 2; k = pl(t, 100, 150); M = perehod(smotri(v, c, kr), u_glaza(t - 150), k); M.translation.z += .035 * math.sin(math.pi * k); s['cam'].matrix_world = M; pole(s['cam'].data, 'lens', pl(t, 0, 40, 16, 18) + 9 * k, t); klyuch(s['cam'], t); telo_v_polyote(s, t); pole(s['cam'].data.dof, 'focus_distance', ((c - v).length - .012) * (1 - k) + .055 * k, t)
    s['cam'].data.dof.aperture_fstop = 60
    for n in next(m for m in g.data.materials if m.name.startswith('KozhaLica')).node_tree.nodes:                                                  # в упор клетки кожи мельче и мягче
        if n.type == 'TEX_VORONOI' and n.inputs['Scale'].default_value > 500: n.inputs['Scale'].default_value *= 2
        elif n.type == 'BUMP' and abs(n.inputs['Distance'].default_value) < .0002: n.inputs['Distance'].default_value *= .45


def snyat_vozduh(s, kadry):
    """Ладонь только что отскочила от своей же руки у локтя: дальше лёжа не достать. Рука уходит дугой над грудью, комар вылетает из-под неё, человек спит дальше."""
    dyhanie(kadry)
    a, pokoj, p = chelovek_(); sm = np.array(a.location); LK = (0, -.3, 1.); lk = Vector(pokoj['L'][1] * .1 + pokoj['L'][0] * .9) + Vector((0, 0, .034)); shl = ruka_na(a, sm, lk + Vector((0, 0, .024)), lambda q: (q[1] + q[10]) / 2, LK)
    for t in kadry:
        u = .20 + .80 * pl(t, -8, 86); q = hlopok.mezhdu_poz(shl, pokoj['R'], u, -1) + np.array([0, 0, .30]) * math.sin(math.pi * u); chelovek.poza_ruki(a, 'R', q - sm, tuple(Vector(LK).lerp(LOKOT, u))); klyuch_kosti(a, t); zal = max(s.get('izl', 0), a['izlomR']); s['izl'] = zal
        k = pl(t, 14, 62); w, c, kr = vzgl_vozduh(t - 30, p); v = (lk + Vector((-.03, .16, .05)).lerp(Vector((-.03, .34, .16)), pl(t, 0, 22))).lerp(w, k); s['cam'].matrix_world = smotri(v, lk.lerp(Vector((q[1] + q[10]) / 2), .62).lerp(c, k), kr * k)          # сначала следим за уходящей рукой
        klyuch(s['cam'], t); telo_v_polyote(s, t); pole(s['cam'].data.dof, 'focus_distance', (p - v).length, t)
    print('укол: запястье при сползании до', round(s['izl']), 'градусов')


def snyat_ugol(s, kadry):
    """Полёт в угол, рывок (84), поворот вдоль сети (100-150), глаза в темноте (165), паук идёт по сети (180-248), бросок (249-269)."""
    import pauk; p0 = chelovek_()[2]
    A = 84; h = .0145; U = Vector((-1.60, -1.36, 2.26)); osj = (Vector((-2, -1.75, 2.42)) - Vector((-.55, -.2, 1.75))).normalized(); bok = osj.cross(Vector((0, 0, 1))).normalized(); vv = bok.cross(osj)
    ploskost = U + osj * h; k = (bok * .94 + vv * .34).normalized(); nrm = -osj; sboku = k.cross(nrm)                  # k - вдоль сети к её середине, nrm - от сети в комнату
    C = ploskost + k * .125
    def stena(a):
        d = bok * math.cos(a) + vv * math.sin(a); q = []
        for o, m in ((0, komnata.X0 + .004), (1, komnata.Y0 + .004), (2, komnata.H - .004)):
            if (d[o] < 0) == (o < 2) and abs(d[o]) > 1e-4: q.append((m - C[o]) / d[o])
        return min([x for x in q if x > 0] + [.62])
    u = Uzly('Nit'); u.itog(cvet=(.80, .86, 1), sher=.25, svet=(.50, .68, 1), sila=.05, blik=1.); em = u.bsdf.inputs['Emission Strength']
    g = Uzly('Kaplya'); g.itog(cvet=(.85, .9, 1), sher=.05, blik=1., svet=(.6, .75, 1), sila=.12)
    w = pauk.set_(C, bok, vv, stena, u.mat, g.mat, U)
    for o in w:
        for t in (0, A - 1): o.hide_render = t < A - 1; o.keyframe_insert('hide_render', frame=t)                            # до рывка сеть не видна
    m, K = pauk.sozdat(); MS = .0110
    for t in (0, A - 1): m.hide_render = t < A - 1; m.keyframe_insert('hide_render', frame=t)
    def L(im, tip, cv, r): x = bpy.data.objects.new(im, bpy.data.lights.new(im, tip)); s['sc'].collection.objects.link(x); x.data.color = cv; (setattr(x.data, 'size', r) if tip == 'AREA' else setattr(x.data, 'shadow_soft_size', r)); return x
    b = L('Blesk', 'SPOT', (.55, .72, 1), .02); b.location = U + nrm * .75 - k * .35 + sboku * .35; b.rotation_euler = (U + k * .05 - b.location).to_track_quat('-Z', 'Y').to_euler(); b.data.spot_size = .9
    gl, gl2, kn, zp = L('Glaza', 'AREA', (.75, .88, 1), .004), L('Glaza2', 'AREA', (1, .62, .35), .0025), L('Kontur', 'AREA', (.42, .60, 1), .03), L('Zapolnenie', 'AREA', (1, .80, .62), .02)
    for x in (gl, gl2): x.data.diffuse_factor = 0
    kr = bpy.data.collections.new('Pauch'); [kr.objects.link(o) for o in (m, *w)]
    for x in (gl, gl2, kn, zp): x.light_linking.receiver_collection = kr                                       # свет паука не попадает на комара
    osn = Matrix((-sboku, -k * -1, nrm)).transposed()                                                      # оси паука: -Y к комару, Z от сети
    vdol = Matrix((sboku, nrm, -k)).transposed().to_quaternion(); pryamo = smotri(U, U + osj, 8 * math.sin(A * .06)).to_quaternion()
    if pryamo.dot(vdol) < 0: vdol.negate()
    for t in kadry:
        if t <= A: v = put([(0, (-.55, .15, 1.40)), (40, (-1.02, -.60, 1.98)), (A, U)], t) + drozh(t, .02) * (1 - pl(t, A - 12, A)); M = smotri(*styk(t, 30, vzgl_vozduh(60 + t, p0), (v, put([(0, (-1.3, -1.0, 2.0)), (A, U + osj)], t), 8 * math.sin(t * .06))))
        else:
            q = t - A; z = math.exp(-q / 13); bj = z + .30 * abs(math.sin(q * .07)) * (1 - pl(t, 150, 170)) + .05
            v = U + osj * (.006 * math.sin(q * .95) * z) + bok * .0045 * math.sin(q * 1.9) * bj + vv * .0040 * math.sin(q * 2.3 + 1) * bj - k * .006 * pl(t, 100, 150)
            R = pryamo.slerp(vdol, pl(t, 100, 150)); M = Matrix.Translation(v) @ R.to_matrix().to_4x4() @ Matrix.Rotation(-.13 * pl(t, 100, 150) + .03 * math.sin(q * 2.1) * bj, 4, 'X') @ Matrix.Rotation(.10 * math.sin(q * .7) * bj, 4, 'Z')
        s['cam'].matrix_world = M; klyuch(s['cam'], t); telo_v_polyote(s, t)
        # паук: от середины сети к комару, шаг связан с путём; перед броском замирает
        d = .125 - .058 * pl(t, 176, 236) - .040 * pl(t, 250, 264) ** 1.6; pt = (.125 - d) / MS; pr = pl(t, 250, 264)
        X = ploskost + k * d + sboku * .0015 * math.sin(pt * .5) + nrm * (-pauk.POL * MS + .0025 * pr + .0004 * abs(math.sin(pt * 1.6)))
        K.matrix_world = Matrix.Translation(X) @ (osn @ Matrix.Rotation(-.16 * pr, 3, 'X') @ Matrix.Rotation(.03 * math.sin(pt * 1.1), 3, 'Z')).to_4x4() @ Matrix.Scale(MS, 4); klyuch(K, t, True)
        for bo in pauk.shag(K, pt, t, 1., .55 * pl(t, 238, 252)): bo.keyframe_insert('rotation_quaternion', frame=t)
        lico = X - k * .0132 - nrm * .0039
        for x, mst, e in ((gl, lico - k * .028 + nrm * .016 - sboku * .010, .0022 * pl(t, 160, 172)), (gl2, lico - k * .028 + nrm * .006 + sboku * .012, .0010 * pl(t, 166, 180)), (kn, X + k * .035 + nrm * .040 - sboku * .02, .30 * pl(t, 172, 205)), (zp, lico - k * .030 + sboku * .040 + nrm * .018, .07 * pl(t, 180, 215))):
            x.matrix_world = Matrix.Translation(mst) @ (lico - mst).to_track_quat('-Z', 'Y').to_matrix().to_4x4(); klyuch(x, t); pole(x.data, 'energy', e, t)
        pole(b.data, 'energy', 1.0 + 18 * pl(t, A - 3, A + 3) * (.40 + .60 * math.exp(-max(0, t - A) / 30)) * (1 - .55 * pl(t, 150, 166)), t); pole(em, 'default_value', .02 + .16 * pl(t, A - 2, A + 4) * (.45 + .55 * math.exp(-max(0, t - A) / 25)) * (1 - .4 * pl(t, 150, 166)), t)
        pole(s['cam'].data.dof, 'focus_distance', 1.2 if t < A - 10 else pl(t, A - 10, A, 1.2, .03) if t < 100 else max(.012, pl(t, 100, 150, .03, d - .006)), t)
        for n, f0, f1 in (('LunaNebo', 1., .30), ('Luna', 1., .5)): x = bpy.data.objects[n].data; s.setdefault(n, x.energy); pole(x, 'energy', s[n] * pl(t, 146, 164, f0, f1), t)
    s['cam'].data.dof.aperture_fstop = 55; s['smaz'] = lambda t: 76 < t < 112 or t > 249; s['sc'].render.motion_blur_shutter = .3


# ---------- миллиметры ----------
def snyat_ruka(s, kadry):
    """Посадка (0-149), игла (150-269), кровь (270-419), ладонь (420-539)."""
    d = np.load(MODELI + '/hlopok/f_claphands_01.npz')['d']; f = hlopok.udar(d, 28, (0, .004, .016), (0, 0, -1), (-.85, -.25, 0)); R = makro.ruka('Pravaya', 'R')[1]; R.matrix_world = s['kosti'].matrix_world; Ro = np.array(R.matrix_world.inverted()); vS = lambda x: np.asarray(x) @ Ro[:3, :3].T + Ro[:3, 3]
    nogi = bpy.data.objects['Nogi']; KP = bpy.data.objects.new('Podsvet', bpy.data.lights.new('Podsvet', 'SUN')); s['sc'].collection.objects.link(KP); KP.rotation_euler = Vector((.75, .25, .62)).to_track_quat('-Z', 'Y').to_euler(); KP.data.color = (1, .92, .84); KP.data.angle = .3
    ten_ = bpy.data.collections.new('TenUdara'); pr_ = bpy.data.objects['Pravaya']; ten_.objects.link(pr_); KP.light_linking.blocker_collection = ten_          # тень бросает только бьющая рука, иначе своя рука закрыла бы свет
    puls = next(n for n in bpy.data.materials['KozhaMakro'].node_tree.nodes if n.name == 'Puls').outputs[0]; W = s['sc'].world.node_tree.nodes['Background'].inputs[1]; cam = s['cam']; N = makro.sel(s); bpy.context.view_layer.update()
    makro.sel(s, 0, .92); vz = np.array((s['cam'].matrix_world @ Matrix.Rotation(-.20, 4, 'Y')).to_3x3() @ Vector((0, -.06, -1))); vz /= np.linalg.norm(vz)
    # укол: глаз приподнят и смотрит вниз, голова идёт по оси хоботка, поэтому игла уходит в кожу там же, где коснулась
    VZG = -math.radians(27); DZ = 1.4
    for _ in range(3): makro.sel(s, DZ, VZG); bpy.context.view_layer.update(); E_ = cam.matrix_world @ komar.KONCHIK; DZ += s['vys'](E_.x, E_.y) - E_.z
    OS_ = cam.matrix_world.to_3x3() @ komar.OSJ; naklon = -OS_.z; print('укол в', tuple(round(x, 2) for x in E_), 'угол', round(math.degrees(math.asin(naklon))))
    lo = bpy.data.objects['Loskut']; P = chelovek.massiv(lo.data); r = np.hypot(P[:, 0] - E_.x, P[:, 1] - E_.y); P[:, 2] += -np.exp(-(r / .36) ** 2) + .16 * np.exp(-((r - .75) / .25) ** 2); lo.shape_key_add(name='0'); YA = lo.shape_key_add(name='yamka'); YA.data.foreach_set('co', P.astype(np.float32).ravel())
    ar = s['ruka']; e = ar.evaluated_get(bpy.context.evaluated_depsgraph_get()); Wm = ar.matrix_world; mas = (Wm @ e.data.vertices[0].co - Wm @ e.data.vertices[1].co).length / max(1e-9, (ar.data.vertices[0].co - ar.data.vertices[1].co).length)
    for i in [v.index for v in e.data.vertices if (Wm @ v.co - E_).length < 9]: v = ar.data.vertices[i]; v.co -= v.normal * .5 / mas          # рука под куском кожи опущена на полмиллиметра, чтобы не вылезла в ямке
    dl = 1000 * (.985 * (np.linalg.norm(np.array(R['lok']) - R['ple']) + np.linalg.norm(chelovek.tochki_pokoya(R)[1] - R['lok'])) + .055)          # poza_ruki сама подтянет плечо на 55 мм
    for t in kadry:
        dy = .05 * math.sin(t * .13)                                        # комар дышит
        if t < 100:                                                         # подлёт
            v = put([(0, (12, -26, 78)), (45, (-10, -20, 32)), (80, (2, -12, 11)), (100, (0, 0, .55 + 0))], t); M = makro.sel(s, .55, 0) ; C = cam.matrix_world.copy(); k = 1 - pl(t, 40, 100)
            C.translation = C.translation + Vector((v.x, v.y, v.z - .55)) + drozh(t, 2.2 * k); cam.matrix_world = C @ Matrix.Rotation(-.42 * k, 4, 'X') @ Matrix.Rotation(.35 * math.sin(t * .055) * k, 4, 'Z'); lapy = cam.matrix_world @ Matrix.Translation((0, -.55 * pl(t, 70, 100), 0)); dz = .55
        else:
            dz = .55 + dy * .5 * (t < 150) * (1 - pl(t, 130, 150)) - .18 * math.exp(-(t - 100) / 6) * math.cos((t - 100) * .5) * (t < 150)
            ng = pl(t, 102, 146) * (1 - pl(t, 432, 468)); dz = dz * (1 - ng) + DZ * ng; vyh = 1 - pl(t, 430, 444)
            # остриё касается (164), продавливает ямку (166-184), прокалывает рывком (184-188), кожа отпускает, и оно пилит вглубь (194-236)
            davit = .30 * pl(t, 164, 184); vnutri = .34 * pl(t, 184, 188) + (komar.VHOD - .54) * pl(t, 194, 236) + .020 * math.sin(t * .8) * pl(t, 190, 198) * (1 - pl(t, 228, 238))
            ya = davit * (1 - .65 * pl(t, 184, 190)) * naklon * vyh; hod = (davit + vnutri) * vyh - .45 * (pl(t, 104, 135) * (1 - pl(t, 146, 164)) + pl(t, 434, 446) * (1 - pl(t, 448, 470)))
            tang = pl(t, 432, 468) * .92 + .012 * math.sin(t * .09) * (1 - ng); makro.sel(s, dz, VZG * ng); cam.location += OS_ * hod; lapy = N.copy()
        bpy.context.view_layer.update(); s['telo'].matrix_world = cam.matrix_world.copy()
        zum = pl(t, 146, 178) * (1 - .75 * pl(t, 290, 400)) * (1 - pl(t, 428, 446))                                        # укол крупно, потом отъезд: видно, как наливается кровь и откуда придёт рука
        if t >= 100: cam.matrix_world = cam.matrix_world @ Matrix.Rotation(tang - .24 * zum, 4, 'X') @ Matrix.Rotation(-.20 * pl(t, 432, 468), 4, 'Y')
        if t >= 432: s['telo'].matrix_world = cam.matrix_world @ Matrix.Rotation(-.20 * pl(t, 432, 468), 4, 'X')          # выдернул иглу и поднял голову: хоботок остаётся в кадре
        nogi.matrix_world = lapy
        for o in (cam, s['telo'], nogi): klyuch(o, t)
        pole(YA, 'value', ya if t >= 100 else 0., t)
        pole(s['krov'].outputs[0], 'default_value', 1.1 * pl(t, 262, 350), t); pole(puls, 'default_value', (math.sin(t * .21) ** 6) * pl(t, 150, 190), t)
        # удар: готовый замах, сначала медленно, потом со всей силы
        u = min(1, max(0, (t - 428) / 106)); q = f(16.5 + 11.5 * u ** 1.5) * 1000; ce = (q[1] + q[10]) / 2; ct = np.array([0., 4., 16.]); sm = ce - ct
        # замах настоящий, но путь подтянут к взгляду комара, а ладонь развёрнута к нему
        os_ = vz; al = np.linalg.norm(sm); nov = ct + os_ * al * .62 + .15 * (sm - os_ * (sm @ os_)) + np.array([0, 0, 900.]) * (t < 428)
        Rz = np.array(Matrix.Rotation(-.80 * min(1, al / 260), 3, 'X')); q = (q - ce) @ Rz.T + nov
        F_ = hlopok.ramka(q, -1); pred = -F_[:, 0]; ple = pred * 505 + np.array([20., -30, 60]); ple = q[1] + ple / np.linalg.norm(ple) * dl; chelovek.poza_ruki(R, 'R', vS(q), (-.4, -.3, -.8), vS(ple)); klyuch_kosti(R, t)          # плечо идёт за ударом, рука почти прямая: локоть не торчит углом
        ten = pl(t, 424, 446) * (1 - .0); pole(W, 'default_value', .8 - .38 * ten, t); pole(s['luna'].data, 'energy', 3.2 - 2.2 * ten, t); pole(KP.data, 'energy', 1.45 * ten, t)
        pole(cam.data, 'lens', 24 + 12 * zum, t)                                        # к уколу наезжает
        pole(cam.data.dof, 'focus_distance', 4.6 - .8 * pl(t, 180, 240) if t > 146 else pl(t, 100, 146, 6.2, 4.6) if t > 100 else pl(t, 50, 100, 60, 6.2), t)
        pole(cam.data.dof, 'aperture_fstop', .19 + .16 * zum if t >= 100 else .19, t)
        if t >= 432: pole(cam.data.dof, 'focus_distance', pl(t, 432, 465, 3.8, 90), t)
    ch = bpy.data.objects['DlinnyeB']
    for t in (0, 446): ch.hide_render = t > 0; ch.keyframe_insert('hide_render', frame=t)          # взгляд вдоль кожи сгущает волосы: пока голова поднимается, часть убираем
    s['smaz'] = lambda t: t < 108 or t > 428; s['sc'].render.motion_blur_shutter = .3          # смаз считается долго, пока комар сидит, он не нужен


def scena_glaz():
    import oko
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .45
    makro.fon('noch', .55); ob, e, zr = oko.sozdat(); s = dict(sc=sc, ob=ob, yab=e, zr=zr, oko=oko)
    def L(im, m, c, si, r): x = bpy.data.objects.new(im, bpy.data.lights.new(im, 'SUN')); sc.collection.objects.link(x); x.rotation_euler = (-Vector(m)).to_track_quat('-Z', 'Y').to_euler(); x.data.color = c; x.data.energy = si; x.data.angle = r
    L('Luna', (-.7, -.75, .75), (.60, .76, 1), 3.0, .20); L('Teplyj', (.95, -.35, -.15), (1, .60, .38), .6, .25)
    for x in list(sc.objects):
        if x.type == 'LIGHT': x.data.specular_factor = 0
    m = Vector((-230, -520, 330)); q = (-m).to_track_quat('-Z', 'Y').to_matrix()                                # окно в роговице: три на четыре стекла, как в комнате
    for i in range(3):
        for j in range(4): x = bpy.data.objects.new('Steklo', bpy.data.lights.new('Steklo', 'AREA')); sc.collection.objects.link(x); x.data.shape = 'RECTANGLE'; x.data.size = 78; x.data.size_y = 86; x.data.color = (.62, .78, 1); x.data.energy = 1.9e6; x.data.diffuse_factor = 0; x.matrix_world = Matrix.Translation(m + q @ Vector((i * 88 - 88, j * 96 - 144, 0))) @ q.to_4x4()
    kr = bpy.data.collections.new('Glaz'); [kr.objects.link(o) for o in (e, *e.children)]
    for x in list(sc.objects):
        if x.name.startswith('Steklo'): x.light_linking.receiver_collection = kr                                       # окно видно только в глазу
    cam = bpy.data.objects.new('Kamera', bpy.data.cameras.new('Kamera')); sc.collection.objects.link(cam); sc.camera = cam; s['cam'] = cam
    c = cam.data; c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; c.lens = 27; c.clip_start = .15; c.clip_end = 3000; c.dof.use_dof = True; c.dof.aperture_fstop = .10
    s['telo'], s['krov'] = komar.sozdat(1.); s['nogi'] = bpy.data.objects['Nogi']
    return s


def vzgl_glaz(t):
    """Глаз, мм: место, цель, крен. С 78-го кадра отлетает."""
    return put([(0, (8, -70, 9)), (45, (3.5, -58, 3.5)), (76, (2.4, -54, 2.2)), (84, (2.6, -57, 2.6)), (94, (4, -72, 5)), (130, (10, -190, 20))], t) + drozh(t, .9), Vector((1.0, -8, .8)), 6 * math.sin(t * .04)


def u_glaza(t):
    """Тот же взгляд, но в комнате, у правого глаза спящего. Кадры глаза в сборке отражены (модель - левый глаз), поэтому x и крен с обратным знаком."""
    n = Vector((.14, .02, .99)).normalized(); up = Vector((0, -1, 0)); up = (up - n * up.dot(n)).normalized(); x = up.cross(n); x *= 1 if x.x > 0 else -1; E0 = Vector((.0567, -1.194, .694)) - n * .0135
    f = lambda p: E0 + (x * p.x - n * p.y + up * p.z) * .001; v, c, kr = vzgl_glaz(t); return smotri(f(v), f(c), -kr, up)


def snyat_glaz(s, kadry):
    for t in kadry:
        x = .07 * pl(t, 18, 24) * (1 - pl(t, 26, 32)) + pl(t, 42, 52) - pl(t, 77, 83)        # дрогнул, открылся, увидел, моргнул
        s['oko'].otkryt(s['ob'], x)
        for o in s['ob']:
            for n in range(1, 5): o.data.shape_keys.key_blocks[f'o{n}'].keyframe_insert('value', frame=t)
        v, c, kr = vzgl_glaz(t)
        vz = (1 - pl(t, 60, 65)); az = math.atan2(v.x, -v.y) + .42 * vz + .010 * math.sin(t * .9); el = math.atan2(v.z, -v.y) - .16 * vz                       # взгляд прыгает на камеру
        s['yab'].matrix_world = Matrix.Rotation(az, 4, 'Z') @ Matrix.Rotation(-el, 4, 'X'); klyuch(s['yab'], t)
        pole(s['zr'].outputs[0], 'default_value', 3.7 - 1.9 * pl(t, 64, 80), t)
        s['cam'].matrix_world = smotri(v, c, kr); klyuch(s['cam'], t); telo_v_polyote(s, t); pole(s['cam'].data.dof, 'focus_distance', v.length - 14.5, t)


SBOR = dict(hlop=(lambda: otkryt_komnatu(True), snyat_hlop), temno=(lambda: otkryt_komnatu(False), snyat_temno), posle=(lambda: otkryt_komnatu(False), snyat_posle), vkl=(lambda: otkryt_komnatu(False), snyat_vkl), odeyalo=(lambda: otkryt_komnatu(False), snyat_odeyalo), uho=(lambda: otkryt_komnatu(False), snyat_uho), glaz=(scena_glaz, snyat_glaz),
            ruka=(makro.scena, snyat_ruka), vozduh=(lambda: otkryt_komnatu(False), snyat_vozduh), ugol=(lambda: otkryt_komnatu(False), snyat_ugol))

if __name__ == '__main__':
    import time
    a = sys.argv[sys.argv.index('--') + 1:]; imya, papka = a[0], os.path.abspath(a[1]); pr = int(a[2]) if len(a) > 2 else 100; n0, n1 = SCENY[imya]
    f0, f1, sh = (int(a[3]), int(a[4]), int(a[5])) if len(a) > 5 else (0, n1 - n0 - 1, 1); os.makedirs(papka, exist_ok=True)
    nado = [f for f in range(f0, f1 + 1, sh) if not os.path.exists(f'{papka}/{n0 + f:05d}.jpg')]
    if not nado: print(imya, 'уже снята'); sys.exit()
    s = SBOR[imya][0](); t0 = time.time(); SBOR[imya][1](s, sorted({g for f in nado for g in (f - 1, f, f + 1) if min(f0, 0) <= g < n1 - n0})); print(imya, 'ключи', round(time.time() - t0), 'с', flush=True)
    komnata.dvizhok(1080, 1920, 40 if pr > 50 else 32); r = s['sc'].render; r.resolution_percentage = pr; r.fps = 30; r.image_settings.file_format = 'JPEG'; r.image_settings.quality = 96
    for f in nado:
        t0 = time.time(); s['sc'].frame_set(f); r.use_motion_blur = s['smaz'](f) if 'smaz' in s else r.use_motion_blur; vrem = f'{papka}/_{imya}.jpg'; r.filepath = vrem; bpy.ops.render.render(write_still=True); os.replace(vrem, f'{papka}/{n0 + f:05d}.jpg'); print(imya, f, round(time.time() - t0, 1), 'с', flush=True)
