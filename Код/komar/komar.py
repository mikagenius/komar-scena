"""Тело комара перед камерой: хоботок и две передние ноги. Миллиметры, оси камеры (-Z вперёд)."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
from uzly import Uzly
import volos

VYS, NAKLON = 1.9, math.radians(10)          # глаз над кожей, наклон вниз
KOREN, KONCHIK = Vector((0, -1.50, -.60)), Vector((0, -1.75, -4.60)); OSJ = (KONCHIK - KOREN).normalized(); VHOD = 1.05          # хоботок в осях камеры; на сколько остриё уходит в кожу


def v_kameru(x, y, z):
    """Точка над плоскостью кожи (x вправо, y вперёд, z вверх от кожи) в осях камеры."""
    z -= VYS; c, s = math.cos(NAKLON), math.sin(NAKLON)
    return Vector((x, z * c + y * s, -(y * c - z * s)))


def trubka(imya, tochki, rad, mat, n=16, shag=60, cheshuya=0.):
    """Труба по плавной линии через точки. Атрибут vdol: 0 у первой точки, 1 у последней."""
    P = np.array([list(p) for p in tochki]); m = len(P); t = np.linspace(0, m - 1, shag)
    def kr(A, x):                                          # Катмулл-Ром
        i = np.clip(np.floor(x).astype(int), 0, m - 2); f = (x - i)[:, None]
        g = lambda j: A[np.clip(j, 0, m - 1)]
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)
    C = kr(P, t); R = np.interp(t, range(m), rad)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    e = np.cross(T, [0.3, 1, .2]); e /= np.linalg.norm(e, axis=1, keepdims=True); q = np.cross(T, e)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rv = R[:, None] * (1 + cheshuya * np.sin(a * 5 + np.arange(shag)[:, None] * 2.4))
    V = (C[:, None] + rv[..., None] * (np.cos(a)[None, :, None] * e[:, None] + np.sin(a)[None, :, None] * q[:, None])).reshape(-1, 3)
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(shag - 1) for j in range(n)] + [tuple(range((shag - 1) * n, shag * n))]
    me = bpy.data.meshes.new(imya); me.from_pydata(V.tolist(), [], F); me.shade_smooth(); me.materials.append(mat)
    me.attributes.new('vdol', 'FLOAT', 'POINT').data.foreach_set('value', np.repeat(np.linspace(0, 1, shag), n).astype(np.float32))
    o = bpy.data.objects.new(imya, me); bpy.context.scene.collection.objects.link(o)
    return o, C, T


def hitin(imya, polosy, cv=((.020, .014, .010), (.085, .055, .032))):
    u = Uzly(imya); t = u.atr('vdol'); r = u.n('TexCoord').outputs['Object']
    c = u.mix(*cv, u.noise(r, 9, 5))
    for a, b in polosy:                                    # светлые перевязи на суставах
        c = u.mix(c, (.55, .47, .36), u.m('MULTIPLY', u.plavno(t, a - .012, a + .012), u.plavno(t, b - .012, b + .012, 1, 0)))
    ch = u.n('TexWave', {'Vector': r, 'Scale': 14, 'Distortion': 5, 'Detail': 3}).outputs[1]
    return u.itog(cvet=u.mix(c, u.vm('SCALE', c, sc=.45), ch), sher=.42, norm=u.bugor(ch, .02), blik=.55)


def shchetina(o, C, T, kol, dl, zerno):
    P, F = volos.setka(o); p, n, _ = volos.posev(P, F, np.ones(len(P)), kol, zerno)
    i = np.argmin(((p[:, None] - C[None]) ** 2).sum(2), 1); p, n, i = (x[i < len(C) - 2] for x in (p, n, i))          # за концом C (голое остриё) щетинок нет
    v = volos.volosy(o.name + 'Shch', p, n, T[i], dl, .008, o.data.materials[0], .45, .2, .3, 3, zerno); v.parent = o
    return v


def sozdat(k=1.):
    """Возвращает (telo, uzel_krovi). telo - пустышка в осях камеры, k: 1 для миллиметров, .001 для метров."""
    telo = bpy.data.objects.new('Komar', None); bpy.context.scene.collection.objects.link(telo); telo['k'] = k
    nogi = bpy.data.objects.new('Nogi', None); bpy.context.scene.collection.objects.link(nogi); nogi['k'] = k
    os_ = KONCHIK - KOREN
    # хоботок один: сужается в голое остриё, оно и входит в кожу. Стенки просвечивают: видно, как снизу поднимается кровь
    u = Uzly('Hobotok'); t = u.atr('vdol'); r = u.n('TexCoord').outputs['Object']; kr = u.n('Value'); kr.name = 'Krov'; kr.outputs[0].default_value = 0
    f = u.plavno(t, u.m('SUBTRACT', 1.02, kr.outputs[0]), u.m('SUBTRACT', 1.10, kr.outputs[0])); ost = u.plavno(t, .57, .64)
    c = u.mix((.085, .052, .028), (.34, .215, .115), u.noise(r, 9, 5)); c = u.mix(c, (.55, .47, .36), u.m('MULTIPLY', u.plavno(t, .36, .38), u.plavno(t, .43, .45, 1, 0))); c = u.mix(c, (.17, .060, .022), ost)
    ch = u.n('TexWave', {'Vector': r, 'Scale': 14, 'Distortion': 5, 'Detail': 3}).outputs[1]
    u.itog(cvet=u.mix(c, (.34, .008, .005), u.m('MULTIPLY', f, .85)), sher=u.mix((.42,) * 3, (.16,) * 3, ost), norm=u.bugor(ch, .02), sss=.4, radius=(1, .3, .15), sssm=.12, svet=(1, .03, .012), sila=u.m('MULTIPLY', f, .05), blik=.55)
    hob, C, T = trubka('Hobotok', [KOREN + os_ * f for f in (0, .15, .3, .42, .52, .58, .62, .66, .74, .84, .93, 1)], (.112, .108, .102, .095, .088, .080, .064, .050, .043, .036, .025, .001), u.mat, shag=160, cheshuya=.04)
    shchetina(hob, C[:90], T[:90], 380, .13, 5)
    nm = hitin('NogaM', [(.30, .345), (.655, .70), (.86, .885)])
    for zn, im in ((-1, 'NogaL'), (1, 'NogaP')):
        q = [Vector((zn * .95, -1.0, -.55)), v_kameru(zn * 1.75, 2.6, 1.7), v_kameru(zn * 1.95, 4.6, 2.65 if zn > 0 else 2.4), v_kameru(zn * 1.85, 5.6, 1.7), v_kameru(zn * 1.75, 6.7, .55), v_kameru(zn * 1.60, 7.4, .06), v_kameru(zn * 1.25, 8.4, .06)]
        n, C, T = trubka(im, q, (.17, .15, .125, .10, .075, .055, .035), nm, shag=110, cheshuya=.06)
        shchetina(n, C, T, 700, .24, 7 + zn); n.parent = nogi
    hob.parent = telo
    telo.scale = (k,) * 3
    nogi.scale = (k,) * 3
    return telo, kr


def za_kameroj(telo, cam):
    k = telo['k']; telo.matrix_world = cam.matrix_world @ Matrix.Scale(k, 4)

