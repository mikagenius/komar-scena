"""Готовая модель лица ICT FaceKit (MIT): гладкая сетка, кожа крупным планом, ухо с волосами. Миллиметры, смотрит в -Y, верх +Z."""
import bpy, os
import numpy as np
from uzly import Uzly
import volos
PAPKA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Модели', 'lico'))
LICO, GOLOVA, GLAZNICA, SLEZA, RESN = slice(0, 9230), slice(9230, 11144), slice(13226, 13630), slice(24692, 24855), slice(25304, 25844)          # грани по описанию модели
VRESN = slice(25351, 26035)


def chitat(f):
    V = []; F = []
    for l in open(f'{PAPKA}/{f}.obj'):
        if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith('f '): F.append([int(x.split('/')[0]) - 1 for x in l.split()[1:]])
    V = np.array(V) * 10; return np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1), F


def gladko(formy, F, ur=2):
    """Сглаживает грани F сразу для нескольких положений точек. Возвращает (список точек, грани)."""
    nado = np.unique([i for f in F for i in f]); nov = np.full(len(formy[0]), -1); nov[nado] = np.arange(len(nado)); F = [[int(nov[i]) for i in f] for f in F]; r = []
    for V in formy:
        me = bpy.data.meshes.new('t'); me.from_pydata(V[nado].tolist(), [], F); o = bpy.data.objects.new('t', me); bpy.context.scene.collection.objects.link(o)
        m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = ur; e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        P = np.empty(len(e.vertices) * 3); e.vertices.foreach_get('co', P); r.append(P.reshape(-1, 3)); gr = [list(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o)
    return r, gr


def obj(imya, V, F, mat, **atr):
    me = bpy.data.meshes.new(imya); me.from_pydata(V.tolist(), [], F); me.shade_smooth(); me.materials.append(mat); o = bpy.data.objects.new(imya, me); bpy.context.scene.collection.objects.link(o)
    for k, x in atr.items():
        x = np.asarray(x, np.float32)
        if x.ndim == 2: me.attributes.new(k, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', x.ravel())
        else: me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', x)
    return o


def kozha(imya, mm):
    """Кожа лица вблизи: клеточки, поры, морщинки, пятна, сосуды. mm - сколько единиц сцены в миллиметре; krasn, mokro - атрибуты 0..1."""
    u = Uzly(imya); r = u.atr('rest', 'Vector'); kr = u.atr('krasn'); mo = u.atr('mokro')
    c = u.mix((.60, .345, .250), (.70, .445, .335), u.noise(r, .16, 5, .6)); c = u.mix(c, (.62, .275, .210), u.m('MULTIPLY', u.plavno(u.noise(r, .33, 6, .5), .44, .74), .50))
    c = u.mix(c, (.72, .50, .38), u.m('MULTIPLY', u.plavno(u.noise(r, .75, 5, .3), .50, .74), .45)); c = u.mix(c, (.58, .19, .15), u.m('MULTIPLY', kr, .55))
    c = u.mix(c, (.40, .215, .135), u.m('MULTIPLY', u.plavno(u.vor(u.vm('ADD', r, u.vm('SCALE', u.noise(r, .9, 3, 0, 'Color'), sc=1.2)), .16), .13, .05), .30))          # веснушки
    so = u.m('ABSOLUTE', u.m('SUBTRACT', u.noise(r, .30, 4, 1.4), .5)); c = u.mix(c, (.48, .27, .28), u.m('MULTIPLY', u.plavno(so, .016, .002), .15))                                                       # жилки
    izg = u.vm('ADD', r, u.vm('SCALE', u.noise(r, 1.1, 3, 0, 'Color'), sc=.42)); suho = u.m('SUBTRACT', 1, mo)
    k1 = u.plavno(u.vor(izg, 1.7, 'DISTANCE_TO_EDGE'), 0, .16); k2 = u.plavno(u.vor(izg, 4.4, 'DISTANCE_TO_EDGE'), 0, .22); por = u.plavno(u.vor(izg, .82), .05, .24)
    mor = u.plavno(u.m('ABSOLUTE', u.m('SUBTRACT', u.noise(u.vm('ADD', u.vm('MULTIPLY', r, (.16, .16, 1.)), u.vm('SCALE', u.noise(r, .22, 3, 0, 'Color'), sc=1.4)), .85, 4, .2), .5)), .0, .045)          # тонкие поперечные морщинки
    h = u.m('ADD', u.m('ADD', u.m('MULTIPLY', k1, .30), u.m('MULTIPLY', k2, .20)), u.m('ADD', u.m('MULTIPLY', por, .50), u.m('MULTIPLY', mor, .26)))
    c = u.mix(c, u.mix(c, (.80, .64, .58), 1, 'MULTIPLY'), u.m('MULTIPLY', suho, u.m('MULTIPLY', u.plavno(h, 1.08, .35), .42))); c = u.mix(c, u.mix(c, (1.10, 1.07, 1.04), 1, 'MULTIPLY'), u.noise(r, 5, 5))
    n = u.bugor(u.noise(r, 9, 5, .3), .020 * mm, u.bugor(h, .050 * mm))
    return u.itog(cvet=c, sher=u.m('SUBTRACT', u.m('ADD', .42, u.m('MULTIPLY', u.noise(r, 1.6, 4), .22)), u.m('MULTIPLY', mo, .33)), norm=n, sss=.65, radius=(1, .30, .15), sssm=1.7 * mm, blik=.42)


def pl(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def uho(matrica, zn, P, F, el, pr, koz):
    """Волосы в ухе скана (сторона zn): пучок из слухового прохода, козелок, край раковины и пушок вокруг. Точки P в мм; el - доля до края раковины, pr и koz - расстояния до прохода и козелка."""
    sk = obj('UhoSetka', P, F, None, rest=P); sk.hide_render = True; Pu, Fu = volos.setka(sk); y, z = P[:, 1], P[:, 2]
    t = Uzly('VolosUha'); t.itog(cvet=(.020, .012, .008), sher=.42, blik=.4); s = Uzly('Pushok'); s.itog(cvet=(.30, .19, .11), sher=.45, blik=.35)
    proh = np.exp(-(pr / 4.5) ** 2) * pl(koz, 1, 3.5); kozl = np.exp(-((koz - 3) / 1.6) ** 2) * np.exp(-(pr / 5) ** 2); kaya = pl(el, .70, .92) * pl(el, 1.10, 1.0) * (.35 + .65 * pl(y, -6, 10)); push = np.maximum(pl(el, 1.12, .95), .45 * pl(el, 1.9, 1.2))
    T = lambda k, a: np.tile((a[0] * zn, a[1], a[2]), (k, 1)); n = []
    for imya, w, kol, dl, tol, mat, pod, raz, izg, zv, na in (('UProhod', proh, 460, 12.0, .036, t.mat, .85, .75, .70, 11, (.4, .9, .35)), ('UKozelok', kozl, 160, 7.0, .034, t.mat, .65, .45, .7, 8, (.3, .9, .1)),
                                                              ('UKraj', kaya, 1300, 6.0, .031, t.mat, .55, .6, .7, 7, (.3, .5, .6)), ('UPushok', push, 12000, 2.8, .012, s.mat, .45, .45, .6, 5, (0, .7, -.4))):
        Tt, N, _ = volos.posev(Pu, Fu, w, kol, 7); n.append(volos.volosy(imya, Tt, N, T(kol, na), dl, tol, mat, pod, raz, izg, zv, 7))
    for o in n: o.matrix_world = matrica
