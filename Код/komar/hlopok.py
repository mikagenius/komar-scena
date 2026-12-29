"""Готовый хлопок из Microsoft Rocketbox (MIT): чтение записи. На скелет ставит chelovek.poza_ruki.
blender -b --factory-startup -P hlopok.py   читает Модели/hlopok/*.fbx, пишет рядом .npz"""
import bpy, os, sys, math
import numpy as np
from mathutils import Vector, Matrix
TUT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TUT)
MODELI = os.path.normpath(os.path.join(TUT, '..', '..', 'Модели'))
PALCY = ('bolsh', 'ukaz', 'sred', 'bezym', 'mizin')          # Finger0..4 у Rocketbox


def snyat(fayl):
    """Положения суставов в мире: [кадр, рука L/R, точка]. Точки: локоть, запястье, потом 4 на палец."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f'{MODELI}/hlopok/{fayl}.fbx')
    a = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); sc = bpy.context.scene; d = []
    for f in range(1, 121):
        sc.frame_set(f); w = a.matrix_world
        d.append([[list(w @ a.pose.bones[f'Bip01 {s} {b}'].head) for b in ['Forearm', 'Hand'] + [f'Finger{p}{k}' for p in range(5) for k in ('', '1', '2', 'Nub')]] for s in 'LR'])
    d = np.array(d); np.savez(f'{MODELI}/hlopok/{fayl}.npz', d=d)
    rasst = np.linalg.norm(d[:, 0, 1] - d[:, 1, 1], axis=1); print(fayl, 'кадров', len(d), 'разведены', rasst.max().round(3), 'вместе', rasst.min().round(3), 'первый удар в кадре', 1 + int(np.argmax(rasst < .11)))


def ramka(p, znak):
    """Оси кисти: вдоль пальцев, к указательному, из ладони. p: [22,3]; znak +1 левая, -1 правая."""
    z, uk, sr, mi = p[1], p[6], p[10], p[18]
    f = sr - z; f = f / np.linalg.norm(f)
    s = uk - mi; s = s - f * (s @ f); s = s / np.linalg.norm(s)
    return np.stack([f, s, np.cross(f, s) * znak], 1)


def kadr(d, t):
    """Дробный кадр записи."""
    i = int(np.clip(math.floor(t), 0, len(d) - 2)); k = min(1., t - i)
    return np.stack([pryamye(d[i, r] * (1 - k) + d[i + 1, r] * k, zn) for r, zn in ((0, 1), (1, -1))])


def pryamye(p, zn, k=1.):
    """В записи пальцы вялые и согнутые, а хлопают прямыми: фаланги ставим на линию ладони, k - насколько. Большой палец лежит вдоль указательного, отведён градусов на 35, как на видео автора ролика."""
    p = p.copy(); f, s, n = ramka(p, zn).T
    for i, raz in enumerate((None, .03, .01, -.015, -.04)):
        g = p[2 + 4 * i:6 + 4 * i].copy(); v = np.diff(g, axis=0); dl = np.linalg.norm(v, axis=1); v /= dl[:, None]
        for j in range(3):
            a = (.74, .60, .54)[j]; c, w = (math.cos(a) * f + math.sin(a) * s + .10 * n, k) if i == 0 else (f + raz * s + (.02, .04, .05)[j] * n, k); u = v[j] * (1 - w) + c / np.linalg.norm(c) * w; g[j + 1] = g[j] + u / np.linalg.norm(u) * dl[j]
        p[2 + 4 * i:6 + 4 * i] = g
    return p


def mezhdu_poz(p, q, u, zn):
    """Кисть переходит из позы p в q целиком: поворачивается как твёрдая. Если смешивать сами точки, пальцы на полпути комкаются."""
    A, B = ramka(p, zn), ramka(q, zn); a, b = (Matrix(M.tolist()).to_quaternion() for M in (A * [1, 1, zn], B * [1, 1, zn])); R = np.array(a.slerp(b, u).to_matrix()) * [1, 1, zn]
    r = ((p - p[1]) @ A * (1 - u) + (q - q[1]) @ B * u) @ R.T + p[1] * (1 - u) + q[1] * u; return r


def udar(d, k0, centr, normal, palcy):
    """Правая рука из хлопка бьёт не в левую ладонь, а в точку centr сцены (метры). k0 - кадр касания.
    Возвращает функцию: кадр записи -> 22 точки. normal - куда смотрит ладонь в момент удара, palcy - куда пальцы."""
    p0 = d[k0, 1]; F = ramka(p0, -1); f = np.array(palcy, float); n = np.array(normal, float); n /= np.linalg.norm(n); f -= n * (f @ n); f /= np.linalg.norm(f)
    s = np.cross(f, n)                                              # правая рука: из ладони = -(f x s)
    G = np.stack([f, s, n], 1); R = G @ F.T; lad = (p0[1] + p0[10]) / 2 + F[:, 2] * .018
    return lambda t: (kadr(d, t)[1] - lad) @ R.T + np.array(centr)


if __name__ == '__main__':
    snyat('f_claphands_01')
