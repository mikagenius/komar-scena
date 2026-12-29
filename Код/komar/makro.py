"""Крупные планы на руке. Сцена в миллиметрах, оси как в комнате: +Y к окну, фон - снимок комнаты по кругу."""
import bpy, bmesh, os, sys, math
import numpy as np
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree
TUT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TUT)
from uzly import Uzly
import chelovek, hlopok, volos, komar
MODELI = hlopok.MODELI


def fon(imya, sila=1.):
    sc = bpy.context.scene; w = bpy.data.worlds.new('Fon'); sc.world = w; w.use_nodes = True; t = w.node_tree
    e = t.nodes.new('ShaderNodeTexEnvironment'); e.image = bpy.data.images.load(f'{MODELI}/fon_{imya}.exr')
    m = t.nodes.new('ShaderNodeMapping'); m.inputs['Rotation'].default_value = (0, 0, math.radians(-90)); c = t.nodes.new('ShaderNodeTexCoord')
    t.links.new(c.outputs['Generated'], m.inputs[0]); t.links.new(m.outputs[0], e.inputs[0]); t.links.new(e.outputs[0], t.nodes['Background'].inputs[0]); t.nodes['Background'].inputs[1].default_value = sila
    return w


def ruka(imya, st):
    """Рука от плеча из chelovek.blend, в миллиметрах. st - L или R. Возвращает (сетка, скелет, волосы)."""
    with bpy.data.libraries.load(MODELI + '/chelovek.blend') as (ot, kuda): kuda.objects = ['Telo', 'KostiT', 'VolosyRuk']
    o, a, v = kuda.objects
    for x in kuda.objects: bpy.context.scene.collection.objects.link(x)
    for x in (o, v):
        im = {g.index for g in x.vertex_groups if g.name[-1] == st and g.name[:-1] not in ('kl', 'p0')}; bm = bmesh.new(); bm.from_mesh(x.data); d = bm.verts.layers.deform.active
        bmesh.ops.delete(bm, geom=[q for q in bm.verts if sum(w for g, w in q[d].items() if g in im) < .5], context='VERTS'); bm.to_mesh(x.data); bm.free()
    for x in [x for x in bpy.data.objects if x.type == 'MESH' and x.name.startswith(('Strizhka', 'Brovi', 'Shchetina', 'VolosyGrudi'))]: bpy.data.objects.remove(x)
    o.name = imya; a.name = 'Kosti' + imya; v.name = 'Volosy' + imya
    for m in {s.material for s in o.material_slots}:                                  # глубина рельефа и просвета задана в метрах
        for n in m.node_tree.nodes:
            if n.type == 'BUMP': n.inputs['Distance'].default_value *= 1000
            elif n.type == 'BSDF_PRINCIPLED': n.inputs['Subsurface Scale'].default_value *= 1000; n.inputs['Specular IOR Level'].default_value = .20          # под луной кожа не должна блестеть как мокрая
    return o, a, v


def ruka_lezhit(a, zapyastye):
    """Левая рука ладонью вниз, пальцы к окну (+Y), запястье в точке zapyastye."""
    q = chelovek.ruka_vdol(a, 'L', .10); f = q[1] - q[0]; M = Matrix.Rotation(math.atan2(f[0], f[1]), 4, 'Z') @ Matrix.Scale(1000, 4); M.translation = Vector(zapyastye) - M @ Vector(q[1]); a.matrix_world = M


def kozha_makro():
    """Кожа под комаром: клетки, борозды, поры. Координата rest в миллиметрах."""
    u = Uzly('KozhaMakro'); r = u.atr('rest', 'Vector'); kl = u.atr('kletka'); bor = u.atr('borozda')
    c = u.mix((.57, .305, .215), (.66, .385, .285), kl)
    c = u.mix(c, (.60, .27, .20), u.m('MULTIPLY', u.plavno(u.noise(r, .22, 4), .42, .75), .55))          # кровь под кожей
    c = u.mix(c, (.42, .32, .36), u.m('MULTIPLY', u.atr('vena'), .30))
    pu = u.n('Value'); pu.name = 'Puls'; pu.outputs[0].default_value = 0
    c = u.mix(c, (.62, .10, .08), u.m('MULTIPLY', u.m('MULTIPLY', u.atr('vena'), pu.outputs[0]), .22))
    c = u.mix(c, u.mix(c, (.55, .34, .30), 1, 'MULTIPLY'), u.m('MULTIPLY', bor, .6))
    c = u.mix(c, u.mix(c, (1.12, 1.08, 1.04), 1, 'MULTIPLY'), u.noise(r, 7, 5))
    h = u.m('ADD', u.m('MULTIPLY', u.noise(r, 16, 5, .4), .7), u.m('MULTIPLY', u.vor(r, 22, 'DISTANCE_TO_EDGE'), .5))
    return u.itog(cvet=c, sher=u.m('ADD', .50, u.m('MULTIPLY', u.noise(r, 9, 3), .18)), norm=u.bugor(h, .020), alfa=u.plavno(u.m('ADD', u.atr('kraj'), u.m('MULTIPLY', u.m('SUBTRACT', u.noise(r, .5, 4), .5), .8)), .15, .75), sss=.45, radius=(1, .42, .26), sssm=.9, blik=.22)


def loskut(o, centr, shir=58., dlin=130., shag=.115):
    """Плотный кусок кожи с настоящим рельефом поверх предплечья. Возвращает (объект, bvh гладкой руки)."""
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); W = o.matrix_world
    bvh = BVHTree.FromPolygons([W @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); e.to_mesh_clear()
    # гладкая высота по крупной сетке, потом интерполяция
    gx = np.arange(-shir / 2, shir / 2 + 2, 2.); gy = np.arange(-dlin / 2, dlin / 2 + 2, 2.)
    Z = np.array([[(bvh.ray_cast(Vector((centr[0] + x, centr[1] + y, 400)), Vector((0, 0, -1)))[0] or Vector((0, 0, np.nan))).z for x in gx] for y in gy])
    pol = np.nanmin(Z); Z = np.where(np.isnan(Z), pol, Z)
    for _ in range(3): Zp = np.pad(Z, 1, 'edge'); Z = (Zp[1:-1, 1:-1] * 4 + Zp[:-2, 1:-1] + Zp[2:, 1:-1] + Zp[1:-1, :-2] + Zp[1:-1, 2:]) / 8
    x = np.arange(-shir / 2, shir / 2, shag); y = np.arange(-dlin / 2, dlin / 2, shag); nx, ny = len(x), len(y)
    ix = (x - gx[0]) / 2; iy = (y - gy[0]) / 2; x0 = ix.astype(int); y0 = iy.astype(int); fx = ix - x0; fy = (iy - y0)[:, None]
    zz = (Z[y0][:, x0] * (1 - fx) + Z[y0][:, x0 + 1] * fx) * (1 - fy) + (Z[y0 + 1][:, x0] * (1 - fx) + Z[y0 + 1][:, x0 + 1] * fx) * fy
    X, Y = np.meshgrid(x, y)
    # клетки: вороной с шагом 0,75 мм, вытянут поперёк руки, плюс мелкий
    def vor(X, Y, h, sx, zer):
        r = np.random.default_rng(zer); N = 512; J = r.random((N, N, 2)); T = r.random((N, N))
        a, b = X / (h * sx), Y / h; ia, ib = np.floor(a).astype(int), np.floor(b).astype(int)
        d1 = np.full(X.shape, 9.); d2 = d1.copy(); c = np.zeros(X.shape)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                p, q = (ia + i) % N, (ib + j) % N; d = np.hypot(a - ia - i - J[p, q, 0], b - ib - j - J[p, q, 1])
                m = d < d1; d2 = np.where(m, d1, np.minimum(d2, d)); c = np.where(m, T[p, q], c); d1 = np.where(m, d, d1)
        return d2 - d1, c
    wx = X + .35 * np.sin(Y * 1.3 + 2 * np.sin(X * .6)) + .2 * np.sin(Y * 3.1); wy = Y + .35 * np.sin(X * 1.1 + 1.5 * np.sin(Y * .7)) + .2 * np.sin(X * 2.7)
    k1, t1 = vor(wx, wy, .62, 1.3, 1); k2, t2 = vor(wx, wy, .27, 1.1, 2)
    b1, b2 = np.exp(-(k1 / .10) ** 2), np.exp(-(k2 / .13) ** 2)
    rel = .024 * (1 - np.exp(-(k1 / .28) ** 2)) - .020 * b1 + .010 * (1 - np.exp(-(k2 / .3) ** 2)) + .010 * (t1 - .5) + .05 * np.sin(X * .9 + Y * .4) * np.sin(Y * .7)
    kraj = np.minimum(np.minimum(X + shir / 2, shir / 2 - X), np.minimum(Y + dlin / 2, dlin / 2 - Y)); f = np.clip(kraj / 6, 0, 1)
    zz = zz + (rel + .12) * f - .5 * (1 - f)
    V = np.stack([X + centr[0], Y + centr[1], zz], 2).reshape(-1, 3)
    i = np.arange((ny - 1) * nx).reshape(ny - 1, nx)[:, :-1].ravel(); F = np.stack([i, i + 1, i + nx + 1, i + nx], 1)
    m = bpy.data.meshes.new('Loskut'); m.vertices.add(len(V)); m.vertices.foreach_set('co', V.astype(np.float32).ravel())
    m.loops.add(F.size); m.loops.foreach_set('vertex_index', F.ravel().astype(np.int32)); m.polygons.add(len(F)); m.polygons.foreach_set('loop_start', np.arange(0, F.size, 4, dtype=np.int32)); m.update(calc_edges=True); m.shade_smooth()
    vena = np.exp(-((X - 1.2 - 2.2 * np.sin(Y * .11) - 1.1 * np.sin(Y * .29)) / 1.1) ** 2)
    for n, A in dict(kletka=t1 * .7 + t2 * .3, borozda=np.maximum(b1, b2 * .4), vena=vena, kraj=np.clip(np.minimum(np.minimum(X + shir / 2, shir / 2 - X) / 15, np.minimum(Y + dlin / 2, dlin / 2 - Y) / 34), 0, 1)).items(): m.attributes.new(n, 'FLOAT', 'POINT').data.foreach_set('value', A.astype(np.float32).ravel())
    m.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', V.astype(np.float32).ravel())
    m.materials.append(kozha_makro()); l = bpy.data.objects.new('Loskut', m); bpy.context.scene.collection.objects.link(l)
    tk = lambda px, py: float(zz[int(np.clip((py - centr[1] + dlin / 2) / shag, 0, ny - 1)), int(np.clip((px - centr[0] + shir / 2) / shag, 0, nx - 1))])
    return l, tk


def ubrat_dlinnye(v, centr, r0, r1, glaz):
    """Рядом с комаром длинные волосы уступают место коротким: редеют от r1 к r0. Рука в этой сцене неподвижна."""
    dg = bpy.context.evaluated_depsgraph_get(); e = v.evaluated_get(dg); m = bpy.data.meshes.new_from_object(e); m.transform(v.matrix_world); n = 21
    P = np.empty(len(m.vertices) * 3); m.vertices.foreach_get('co', P); P = P.reshape(-1, n, 3); d = np.linalg.norm(P[:, 0, :2] - np.array(centr), axis=1)
    ost = np.random.default_rng(1).random(len(P)) < np.clip((d - r0) / (r1 - r0), 0, 1); ost &= ~((np.abs(P[:, :, 0]) < 3) & (np.abs(P[:, :, 1]) < 4.5)).any(1); ost &= ~((np.abs(P[:, :, 0]) < 40) & (P[:, :, 1] > -2) & (P[:, :, 1] < 32) & (P[:, :, 2] > glaz + .1 * np.abs(P[:, :, 1]))).any(1); P = P[ost]          # и ни один не лезет в глаз
    f = np.array([[j * 3 + q, j * 3 + (q + 1) % 3, (j + 1) * 3 + (q + 1) % 3, (j + 1) * 3 + q] for j in range(6) for q in range(3)]); m = v.data.materials[0]; bpy.data.objects.remove(v); chast = np.random.default_rng(2).random(len(P)) < .30
    for im, p in (('Dlinnye', P[chast]), ('DlinnyeB', P[~chast])):
        g = bpy.data.meshes.new(im); g.from_pydata(p.reshape(-1, 3).tolist(), [], (np.arange(len(p))[:, None, None] * n + f[None]).reshape(-1, 4).tolist()); g.shade_smooth(); g.materials.append(m)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(im, g))


def pushok(l):
    """Волосы руки: редкие тёмные и светлый пушок, лежат к кисти и вбок. Ровно по всей коже."""
    P, F = volos.setka(l); F = F[::3]
    # один волос на клетку разбросанной сетки: ни кучек, ни лысин
    def rovno(shag, zer):
        r = np.random.default_rng(zer); lo, hi = P.min(0), P.max(0); C = P[F].mean(1); N = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N /= np.linalg.norm(N, axis=1, keepdims=True)
        kl = ((C[:, :2] - lo[:2]) / shag).astype(int); kod = kl[:, 0] * 10000 + kl[:, 1]; por = r.permutation(len(C)); _, i = np.unique(kod[por], return_index=True); i = por[i]
        return C[i], N[i], r
    for n, sh, dl, tol, cv, pod in (('Temnye', 1.45, 2.9, .021, (.035, .020, .013), .24), ('Pushok', .80, 1.6, .010, (.62, .50, .38), .22)):
        T, N, r = rovno(sh, 11 if n == 'Temnye' else 12); u = Uzly(n); u.itog(cvet=cv, sher=.38, blik=.5)
        d = np.hypot(T[:, 0], T[:, 1] - 4); dl = dl * np.interp(d, [6, 24], [1, 2.1]); ost = (np.hypot(T[:, 0] + .9, T[:, 1] + .9) > 2.1) & (np.hypot(T[:, 0], T[:, 1] - 2.6) > .38) & (r.random(len(T)) < np.interp(d, [16, 34], [1, .0 if n == 'Temnye' else .6])); T, N, dl = T[ost], N[ost], dl[ost]
        N0 = N * .4 + np.array([0, 0, .6]); N0 /= np.linalg.norm(N0, axis=1, keepdims=True)
        na = np.stack([.75 + .5 * np.sin(T[:, 1] * .13), .7 + .3 * np.cos(T[:, 0] * .2), np.zeros(len(T))], 1)
        volos.volosy(n, T, N0, na, dl, tol, u.mat, pod, .38, .62, 7, 5)


def scena(noch=True):
    """Рука на одеяле + кожа + пушок + свет. Возвращает словарь."""
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .45
    fon('noch' if noch else 'den', .8)
    o, a, v = ruka('Levaya', 'L'); ruka_lezhit(a, (0, 95, 0)); bpy.context.view_layer.update()
    l, vys = loskut(o, (0, 12)); pushok(l); ubrat_dlinnye(v, (0, 4), 9, 28, vys(0, .6) + komar.VYS)
    from komnata import tkan
    od = bpy.data.meshes.new('Od'); n = 90; v = [(x * 10 - 450, y * 10 - 450, -34 + 14 * noise.noise(Vector((x * .11, y * .07, 1))) + 5 * noise.noise(Vector((x * .3, y * .25, 4)))) for y in range(n + 1) for x in range(n + 1)]
    od.from_pydata(v, [], [(y * (n + 1) + x, y * (n + 1) + x + 1, (y + 1) * (n + 1) + x + 1, (y + 1) * (n + 1) + x) for y in range(n) for x in range(n)]); od.shade_smooth()
    od.materials.append(tkan('OdeyaloMakro', 'rough_linen', 380, cvet=(.085, .16, .34), ton=1.9, glub=.7)); ob = bpy.data.objects.new('Od', od); sc.collection.objects.link(ob)
    def L(imya, tip, mesto, kuda, cvet, sila, r):
        x = bpy.data.objects.new(imya, bpy.data.lights.new(imya, tip)); sc.collection.objects.link(x); x.location = mesto; x.rotation_euler = (Vector(kuda) - Vector(mesto)).to_track_quat('-Z', 'Y').to_euler(); x.data.color = cvet; x.data.energy = sila
        if tip == 'SUN': x.data.angle = r
        else: x.data.shape = 'DISK'; x.data.size = r
        return x
    luna = L('Luna', 'SUN', (-60, 160, 130), (0, 0, 0), (.50, .68, 1), 3.2, .05)
    tepl = L('Teplyj', 'SUN', (-150, -90, 60), (0, 0, 0), (1, .80, .64), 1.5, .12)
    cam = bpy.data.objects.new('Kamera', bpy.data.cameras.new('Kamera')); sc.collection.objects.link(cam); sc.camera = cam
    c = cam.data; c.sensor_fit = 'VERTICAL'; c.sensor_height = 36; c.lens = 24; c.clip_start = .15; c.clip_end = 4000; c.dof.use_dof = True; c.dof.focus_distance = 6.5; c.dof.aperture_fstop = .19
    telo, krov = komar.sozdat(1.)
    sin = L('Sinij', 'SUN', (40, 200, -20), (0, 0, 0), (.42, .60, 1), .08, .3); sin.data.use_shadow = False
    return dict(sc=sc, cam=cam, vys=vys, telo=telo, krov=krov, luna=luna, tepl=tepl, ruka=o, kosti=a)


def sel(s, dz=0., tang=0., dx=0.):
    """Камера сидящего комара: глаз над кожей на VYS; dz опускает голову, tang поднимает взгляд (рад)."""
    # опора - средний уровень кожи под комаром, а не отдельная бороздка
    ur = lambda y: sum(s['vys'](x, y + d) for x in (-.6, 0, .6) for d in (-.6, -.3, 0, .3, .6)) / 15
    a, b = ur(.6), ur(6.6); n = math.atan2(b - a, 6.)
    M = Matrix.Translation((dx, 0, a - math.tan(n) * .6)) @ Matrix.Rotation(n, 4, 'X')
    s['cam'].matrix_world = M @ Matrix.Translation((0, 0, komar.VYS + dz)) @ Matrix.Rotation(math.pi / 2 - komar.NAKLON + tang, 4, 'X')
    return M @ Matrix.Translation((0, 0, komar.VYS)) @ Matrix.Rotation(math.pi / 2 - komar.NAKLON, 4, 'X')      # где стоят лапы


if __name__ == '__main__':
    s = scena(); out = sys.argv[-1]; import komnata; komnata.dvizhok(540, 960, 48)
    s['sc'].render.film_transparent = False
    bpy.data.objects['Nogi'].matrix_world = sel(s)
    for i, (dz, k, t) in enumerate([(.45, 0, 0), (0, 1., 0), (0, 0, .75)]):
        sel(s, dz); bpy.context.view_layer.update(); komar.za_kameroj(s['telo'], s['cam']); sel(s, dz, t); s['krov'].outputs[0].default_value = k
        s['sc'].render.filepath = f'{out}_{i}.png'; bpy.ops.render.render(write_still=True)
