"""Волосы обычной сеткой: каждый волос - изогнутая трёхгранная трубка с тонким концом."""
import bpy
import numpy as np


def posev(P, F, ves, kol, zerno=1):
    """Случайные точки на треугольниках F, чаще там, где ves больше. Возвращает точки, нормали."""
    r = np.random.default_rng(zerno)
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    n = np.cross(b - a, c - a); s = np.linalg.norm(n, axis=1)
    w = s * ves[F].mean(1); i = r.choice(len(F), kol, p=w / w.sum())
    u, v = r.random(kol), r.random(kol); m = u + v > 1; u[m], v[m] = 1 - u[m], 1 - v[m]
    t = lambda A: A[F[i, 0]] * (1 - u - v)[:, None] + A[F[i, 1]] * u[:, None] + A[F[i, 2]] * v[:, None]
    ost = ves[F[i]].mean(1)
    return t(P), n[i] / np.maximum(s[i], 1e-20)[:, None], ost


def volosy(imya, T, N, napr, dlina, tolsh, mat, podyom=.35, razbros=.25, izgib=.5, zveno=5, zerno=1):
    """T, N - корни и нормали; napr (kol,3) - куда лежат; podyom 0 лежит, 1 торчит; izgib - насколько кончик клонится к коже."""
    r = np.random.default_rng(zerno); k = len(T)
    n1 = lambda A: A / np.maximum(np.linalg.norm(A, axis=1, keepdims=True), 1e-12)
    vd = napr - N * np.sum(napr * N, 1, keepdims=True)
    vd = n1(n1(vd) + r.normal(0, razbros, (k, 3))); vd = n1(vd - N * np.sum(vd * N, 1, keepdims=True))
    pod = np.clip(podyom * (1 + r.normal(0, .35, k)), .05, 1.2)[:, None]
    L = (dlina * np.clip(1 + r.normal(0, .28, k), .3, 1.8))[:, None]            # dlina: число или по волосу
    bok = n1(np.cross(vd, N)); krutka = r.normal(0, .22, k)[:, None]
    tol = tolsh * np.clip(1 + r.normal(0, .25, k), .5, 1.6)
    p = T - N * L * .02; V = np.empty((k, zveno + 1, 3, 3), np.float32)
    for j in range(zveno + 1):
        t = j / zveno
        v = n1(vd * (1 - pod * (1 - t * izgib)) + N * pod * (1 - izgib * 1.5 * t) + bok * krutka * t * 1.5)
        e1 = n1(np.cross(v, bok + N * .01)); e2 = np.cross(v, e1)
        rad = (tol * (1 - .82 * t ** 1.6))[:, None]
        for q in range(3):
            a = 2 * np.pi * q / 3; V[:, j, q] = p + (e1 * np.cos(a) + e2 * np.sin(a)) * rad
        p = p + v * L / zveno
    baza = (np.arange(k) * (zveno + 1) * 3)[:, None]
    f = np.array([[j * 3 + q, j * 3 + (q + 1) % 3, (j + 1) * 3 + (q + 1) % 3, (j + 1) * 3 + q] for j in range(zveno) for q in range(3)])
    Fv = (baza[:, :, None] + f[None]).reshape(-1, 4)
    me = bpy.data.meshes.new(imya); V = V.reshape(-1, 3)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(Fv.size); me.loops.foreach_set('vertex_index', Fv.ravel().astype(np.int32))
    me.polygons.add(len(Fv)); me.polygons.foreach_set('loop_start', np.arange(0, Fv.size, 4, dtype=np.int32))
    me.update(calc_edges=True); me.shade_smooth(); me.materials.append(mat)
    o = bpy.data.objects.new(imya, me); bpy.context.scene.collection.objects.link(o)
    return o


def setka(o):
    """Точки и треугольники объекта (в его координатах)."""
    me = o.data; me.calc_loop_triangles()
    P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P)
    F = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('vertices', F)
    return P.reshape(-1, 3), F.reshape(-1, 3)
