"""Целый человек: тело MakeHuman (CC0) + скан кисти kevinruiz + скан головы Lee Perry-Smith. Пишет Модели/chelovek.blend.
blender -b --factory-startup -P chelovek.py
Поза покоя - лежит на спине в комнате (метры, верх матраса в z=0), руки разведены. Кости не связаны между собой: poza_ruk() ставит каждую сама."""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
TUT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TUT)
import ruka, hlopok, volos
from hlopok import MODELI, PALCY, ramka
from uzly import Uzly
ST = [f'pr{i}' for i in range(5)]                                    # пять долей предплечья: разворот кисти делится между ними
FAL = [f'{p}{k}' for p in PALCY for k in '123']
lezha = lambda P: np.stack([-P[..., 0], .48 - P[..., 2], .085 - P[..., 1]], -1)      # стоит лицом к -Y -> лежит головой к -Y, лицом вверх
n1 = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
pl = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))


def massiv(me, chto='co'):
    A = np.empty(len(me.vertices) * 3); me.vertices.foreach_get(chto, A); return A.reshape(-1, 3)


def pozicii(me, P):
    me.vertices.foreach_set('co', P.astype(np.float32).ravel()); me.update()


def telo_mpfb():
    """Тело лежит. Возвращает объект, суставы и веса {группа: массив}."""
    with bpy.data.libraries.load(MODELI + '/chelovek/mpfb.blend') as (a, b): b.objects = ['Human', 'Human.rig']
    h, r = b.objects; c = bpy.context.scene.collection.objects; c.link(h); c.link(r)
    J = {k.name: np.array(k.head_local) for k in r.data.bones}; J.update({k.name + '|': np.array(k.tail_local) for k in r.data.bones})
    h.modifiers.clear(); h.parent = None
    if h.data.shape_keys:
        me = bpy.data.meshes.new_from_object(h.evaluated_get(bpy.context.evaluated_depsgraph_get())); gr = [g.name for g in h.vertex_groups]; h.shape_key_clear(); pozicii(h.data, massiv(me))
    bpy.data.objects.remove(r)
    bm = bmesh.new(); bm.from_mesh(h.data); d = bm.verts.layers.deform.active; ib = h.vertex_groups['body'].index
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if ib not in v[d]], context='VERTS'); bm.to_mesh(h.data); bm.free()
    m = h.modifiers.new('s', 'SUBSURF'); m.levels = 2; bpy.context.view_layer.objects.active = h; bpy.ops.object.modifier_apply(modifier='s')
    im = {g.index: g.name for g in h.vertex_groups}; n = len(h.data.vertices); W = {}
    for v in h.data.vertices:
        for g in v.groups:
            k = im[g.group]
            if k in J and g.weight > 0: W.setdefault(k, np.zeros(n))[v.index] = g.weight
    pozicii(h.data, lezha(massiv(h.data))); J = {k: lezha(v) for k, v in J.items()}
    h.vertex_groups.clear(); h.name = h.data.name = 'Telo'
    return h, J, W


def cvet_tela(o, Q):
    """Цвет фотокожи тела в точках Q (ближайшая точка поверхности)."""
    me = o.data; me.calc_loop_triangles(); T = np.array([t.vertices[:] for t in me.loop_triangles]); L = np.array([t.loops[:] for t in me.loop_triangles]); P = massiv(me)
    uv = np.empty(len(me.loops) * 2); me.uv_layers['UVMap'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    im = bpy.data.images.load(MODELI + '/chelovek/kozha_tela.png', check_existing=True); w, h = im.size; X = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(X); X = X.reshape(h, w, 4)[..., :3]
    b = BVHTree.FromPolygons(P.tolist(), T.tolist()); C = np.empty((len(Q), 3)); N = np.empty((len(Q), 3)); S = np.empty((len(Q), 3))
    for i, q in enumerate(Q):
        p, n, k, _ = b.find_nearest(q); a, e, c = P[T[k]]; v0, v1, v2 = e - a, c - a, np.array(p) - a; d = v0 @ v0 * (v1 @ v1) - (v0 @ v1) ** 2 + 1e-20
        s = ((v1 @ v1) * (v2 @ v0) - (v0 @ v1) * (v2 @ v1)) / d; t = ((v0 @ v0) * (v2 @ v1) - (v0 @ v1) * (v2 @ v0)) / d; u = (1 - s - t) * uv[L[k][0]] + s * uv[L[k][1]] + t * uv[L[k][2]]
        C[i] = X[int(np.clip(u[1] * h, 0, h - 1)), int(np.clip(u[0] * w, 0, w - 1))]; N[i] = n; S[i] = p
    return np.where(C <= .04045, C / 12.92, ((C + .055) / 1.055) ** 2.4), S, N


def atr(me, imya, A):
    v = np.asarray(A, np.float32); a = me.attributes.get(imya) or me.attributes.new(imya, 'FLOAT_VECTOR' if v.ndim == 2 else 'FLOAT', 'POINT'); a.data.foreach_set('vector' if v.ndim == 2 else 'value', v.ravel())


def kist(telo, J):
    """Скан кисти на левом запястье: дальше к локтю кольца переходят в поверхность предплечья. Возвращает объект, точки покоя, веса."""
    o = ruka.skan()
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); sl = bm.verts.layers.float.new('predplechye')
    # покой скана -> кисть тела
    pk = np.zeros((22, 3)); pk[1] = ruka.ZAPYASTE; pk[0] = ruka.LOKOT
    for i, p in enumerate(PALCY): pk[2 + 4 * i:6 + 4 * i] = ruka.SUST[p]
    pm = np.zeros((22, 3)); pm[1] = J['wrist.L']
    for i in range(5):
        for k in range(3): pm[2 + 4 * i + k] = J[f'finger{i + 1}-{k + 1}.L']
        pm[5 + 4 * i] = J[f'finger{i + 1}-3.L|']
    lok, zap = J['lowerarm01.L'], J['wrist.L']; osj = n1(zap - lok); dl = np.linalg.norm(zap - lok)
    Fm, Fk = ramka(pm, 1), ramka(pk, 1); f = n1(Fm[:, 0] * .55 + osj * .45); s = Fm[:, 1] - f * (Fm[:, 1] @ f); s = n1(s); Fm = np.stack([f, s, np.cross(f, s)], 1); R = Fm @ Fk.T * ruka.M
    kraj = [e for e in bm.edges if e.is_boundary]; Vk = list({v for e in kraj for v in e.verts}); P = np.array([v.co for v in bm.verts]); ck = np.array([v.co for v in Vk]).mean(0)
    sdv = zap - R @ np.array(ruka.ZAPYASTE)
    mir = lambda q: np.asarray(q) @ R.T + sdv
    for v, q in zip(bm.verts, mir(P)): v.co = q
    pk = mir(pk); c0 = mir(ck); nk = np.array([v.co for v in bm.verts]); d = (c0 - nk) @ -osj
    for v, x in zip(bm.verts, d): v[sl] = float(np.clip(1 - x / .034, 0, 1)) if x > 0 else 1.
    me = telo.data; T = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
    KOL, DL = 46, .125; e1 = n1(np.cross(osj, [0, 0, 1])); e2 = np.cross(osj, e1); baza = {v: (v.co.copy(), 0) for v in Vk}; vse = []
    ug = {}; prev = {v: v for v in Vk}
    for v in Vk: q = np.array(v.co) - c0; ug[v] = (math.atan2(q @ e2, q @ e1), math.hypot(q @ e1, q @ e2), q @ osj)
    for k in range(1, KOL + 1):
        g = bmesh.ops.extrude_edge_only(bm, edges=kraj)['geom']; nov = [x for x in g if isinstance(x, bmesh.types.BMVert)]; kraj = [x for x in g if isinstance(x, bmesh.types.BMEdge)]; t = k / KOL; new = {}
        for v in nov:
            r = next(e.other_vert(v) for e in v.link_edges if e.other_vert(v) in prev); r = prev[r]; new[v] = r; al, ra, h = ug[r]
            c = c0 - osj * (DL * t) + osj * h * (1 - pl(t, 0, .5)); di = e1 * math.cos(al) + e2 * math.sin(al); L0 = lok + osj * ((c - lok) @ osj); w = float(pl(t, .02, .62))
            hit = T.ray_cast(Vector(L0), Vector(di), .12)[0]; rm = np.linalg.norm(np.array(hit) - L0) if hit else ra
            v.co = c * (1 - w) + L0 * w + di * (ra * (1 - w) + (rm) * w); v[sl] = 1; vse.append((v, t))
        prev = new
    zona = [v for v, t in vse if t < .55] + Vk
    skan_ = set(Vk)
    for _ in range(9): skan_ |= {e.other_vert(v) for v in skan_ for e in v.link_edges}
    zona = list(set(zona) | skan_)          # и сам край скана: иначе поперёк предплечья видна ступенька
    for _ in range(40): bmesh.ops.smooth_vert(bm, verts=zona, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # скан отрезан чуть вбок от оси руки: середины колец ставим на прямую от предплечья к запястью, иначе над запястьем виден угол
    A = np.array([v.co for v in bm.verts]); x = (A - lok) @ osj; a, b = float(x.min()) + .004, dl; xs = np.linspace(a, b, 40); kol = np.stack([(A - lok) @ e1, (A - lok) @ e2], 1); sr = []
    for z in xs: m = np.abs(x - z) < .005; sr.append((kol[m].max(0) + kol[m].min(0)) / 2)
    sr = np.array(sr); sr = np.stack([np.convolve(np.pad(sr[:, i], 3, 'edge'), np.ones(7) / 7, 'valid') for i in (0, 1)], 1); u = ((xs - a) / (b - a))[:, None]; dv = sr[0] * (1 - u) + sr[-1] * u - sr; print('кисть: сдвиг середины до', round(float(np.linalg.norm(dv, axis=1).max()) * 1000, 1), 'мм')
    for v, q, z in zip(bm.verts, A, x): v.co = q + e1 * np.interp(z, xs, dv[:, 0]) + e2 * np.interp(z, xs, dv[:, 1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    vk = {v: 0. for v in bm.verts}; vk.update({v: t for v, t in vse}); tt = np.array([vk[v] for v in bm.verts])
    cen = pk[10]; f0 = max(bm.faces, key=lambda f: (np.array(f.calc_center_median()) - cen) @ -Fm[:, 2] * (np.linalg.norm(np.array(f.calc_center_median()) - pk[10]) < .03))
    if f0.normal @ Vector(-Fm[:, 2]) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    bm.to_mesh(o.data); bm.free(); o.name = o.data.name = 'Kist'
    if o.data.attributes.get('custom_normal'): o.data.attributes.remove(o.data.attributes['custom_normal'])
    return o, pk, tt, R / ruka.M, osj, float((c0 - lok) @ osj) - DL


def vesa_kisti(P, pk):
    """Веса скана по расстоянию до фаланг, как в ruka.vesa, но в общем покое. Столбцы: kist, FAL, предплечье."""
    im = ['kist'] + FAL + ['pr']; H, T = [pk[1]], [pk[10]]
    for i in range(5):
        for k in range(3): H.append(pk[2 + 4 * i + k]); T.append(pk[3 + 4 * i + k])
    H.append(pk[1] + n1(pk[0] - pk[1]) * .25); T.append(pk[1] + n1(pk[0] - pk[1]) * .006); H, T = np.array(H), np.array(T)
    def ras(h, t): ab = t - h; u = np.clip((P - h) @ ab / (ab @ ab), 0, 1); return np.linalg.norm(P - h - u[:, None] * ab, axis=1)
    D = np.stack([ras(h, t) for h, t in zip(H, T)], 1)
    for i in range(1, 5): D[:, 0] = np.minimum(D[:, 0], ras(pk[1], pk[2 + 4 * i]))
    W = 1 / np.maximum(D, 1e-4) ** 5; sem = np.array([x[:-1] if x[-1] in '123' else x for x in im]); bl = sem[np.argmin(D, 1)]
    for j, s in enumerate(sem):
        if s not in ('kist', 'pr'): m = bl != s; W[m, j] *= np.isin(bl[m], ['kist', 'pr'])
    return im, W / W.sum(1, keepdims=True)


def sgladit(me, W, raz):
    n = len(W); E = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', E); E = E.reshape(-1, 2); st = np.maximum(np.bincount(E.ravel(), minlength=n), 1)[:, None]
    for _ in range(raz): S = np.stack([np.bincount(E[:, 0], W[E[:, 1], j], n) + np.bincount(E[:, 1], W[E[:, 0], j], n) for j in range(W.shape[1])], 1); W = .5 * W + .5 * S / st
    return W


def doli(P, lok, zap):
    """Вес пяти долей предплечья по длине: линейно между соседними."""
    x = np.clip((P - lok) @ n1(zap - lok) / np.linalg.norm(zap - lok), 0, 1) * 4; return np.stack([np.clip(1 - np.abs(x - k), 0, 1) for k in range(5)], 1)


def zapisat_vesa(o, im, W):
    W = np.where(W < .004, 0, W); W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for j, x in enumerate(im):
        i = np.nonzero(W[:, j])[0]
        if not len(i): continue
        g = o.vertex_groups.get(x) or o.vertex_groups.new(name=x); q = np.round(W[i, j], 3)
        for z in np.unique(q): g.add(i[q == z].tolist(), float(z), 'REPLACE')


def golova(telo):
    """Скан головы и шеи: подбирается к плечам тела и переходит в них."""
    bpy.ops.import_scene.gltf(filepath=MODELI + '/golova/LeePerrySmith.glb'); g = next(x for x in bpy.data.objects if x.name.startswith('LeePerry') and x.type == 'MESH'); g.parent = None; g.matrix_world = Matrix()
    for x in [x for x in bpy.data.objects if x.type == 'EMPTY']: bpy.data.objects.remove(x)
    g.name = g.data.name = 'Golova'; bm = bmesh.new(); bm.from_mesh(g.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bm.to_mesh(g.data); bm.free()
    if 'custom_normal' in g.data.attributes: g.data.attributes.remove(g.data.attributes['custom_normal'])
    m = g.modifiers.new('s', 'SUBSURF'); m.levels = 1; bpy.context.view_layer.objects.active = g; bpy.ops.object.modifier_apply(modifier='s')
    G = massiv(g.data); zm = G[:, 2].max()
    uv = np.empty(len(g.data.loops) * 2); g.data.uv_layers[0].data.foreach_get('uv', uv); uv[1::2] = 1 - uv[1::2]; g.data.uv_layers[0].data.foreach_set('uv', uv)          # фото лица в наборе перевёрнуто
    atr(g.data, 'skan', G); S = .0555; Q = G * S; Q = Q - np.array([-.08, 0, zm]) * S + np.array([0, -.035, 1.785])          # стоя, лицом к -Y
    Q = lezha(Q); me = telo.data; T = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons]); z = G[:, 2] - zm
    m = np.nonzero((z < -5.7) & (z > -7.2) & (np.abs(G[:, 0]) < 3.2))[0][::3]
    for _ in range(40):                                                                # подгонка плеч скана к плечам тела: сдвиг и наклон вперёд-назад
        q = Q[m]; c = np.array([T.find_nearest(x)[0] for x in q]); a, b = q.mean(0), c.mean(0); H = (q - a).T @ (c - b); an = math.atan2(H[1, 2] - H[2, 1], H[1, 1] + H[2, 2]); an = max(-.05, min(.05, an)); co, si = math.cos(an), math.sin(an); R = np.array([[1, 0, 0], [0, co, -si], [0, si, co]]); b[0] = a[0]; Q = (Q - a) @ R.T + b
    w = pl((Q - SHEYA[0]) @ SHEYA[1], .060, .004); C, B, _ = cvet_tela(telo, Q); Q = Q * (1 - w)[:, None] + B * w[:, None]; pozicii(g.data, Q)
    print('голова: шов', round(float(np.linalg.norm(Q - B, axis=1)[w > .3].mean()), 4), 'верх', Q.min(0).round(3), Q.max(0).round(3))
    if 'custom_normal' in g.data.attributes: g.data.attributes.remove(g.data.attributes['custom_normal'])
    g.data.shade_smooth(); atr(g.data, 'rest', Q); atr(g.data, 'cvet_tela', C); atr(g.data, 'perehod', w)
    for x, k in (('ladon', 0), ('skladka', 0), ('predplechye', 1)): atr(g.data, x, np.full(len(Q), float(k)))
    atr(g.data, 'os_ruki', np.zeros((len(Q), 3))); return g, Q, w


SHEYA = np.array([0, -1.040, .095]), n1(np.array([0., -1, .62]))          # плоскость у основания шеи: точка и куда голова


def vesa_golovy(o):
    """Кость golova: шея сгибается плавно от основания к подбородку."""
    w = pl((massiv(o.data) - SHEYA[0]) @ SHEYA[1], -.01, .11); t = o.vertex_groups.get('telo') or o.vertex_groups.new(name='telo'); g = o.vertex_groups.new(name='golova')
    for i in range(len(w)):
        x = next((q.weight for q in o.data.vertices[i].groups if q.group == t.index), 0. if len(o.data.vertices[i].groups) else 1.)
        t.add([i], float(x * (1 - w[i])), 'REPLACE')
        if x * w[i] > 0: g.add([i], float(x * w[i]), 'REPLACE')


def srezat(o, tochka, norm, gde):
    """Плоский срез: всё со стороны norm удаляется. gde(точка) ограничивает место."""
    bm = bmesh.new(); bm.from_mesh(o.data); f = [f for f in bm.faces if gde(f.calc_center_median())]; g = list({x for q in f for x in (q, *q.edges, *q.verts)})
    bmesh.ops.bisect_plane(bm, geom=g, dist=1e-5, plane_co=Vector(tochka), plane_no=Vector(norm), clear_outer=True); bm.to_mesh(o.data); bm.free()


def sshit(o, mesta):
    """Мостики между парами краёв рядом с каждым из mesta, потом лёгкое сглаживание шва."""
    bm = bmesh.new(); bm.from_mesh(o.data); kr = {e for e in bm.edges if e.is_boundary}; pet = []
    while kr:
        st = [kr.pop()]; c = list(st)
        while st:
            for v in st.pop().verts:
                for e in v.link_edges:
                    if e in kr: kr.remove(e); st.append(e); c.append(e)
        pet.append((c, np.mean([v.co for e in c for v in e.verts], 0)))
    for m in mesta:
        p = sorted((x for x in pet if len(x[0]) > 20), key=lambda x: np.linalg.norm(x[1] - m))[:2]; print('шов', [len(x[0]) for x in p], 'зазор', np.linalg.norm(p[0][1] - p[1][1]).round(4))
        assert np.linalg.norm(p[0][1] - p[1][1]) < .02, 'края не сошлись'
        mt = max(f.material_index for x in p for e in x[0] for f in e.link_faces); v = {v for x in p for e in x[0] for v in e.verts}; f = bmesh.ops.bridge_loops(bm, edges=p[0][0] + p[1][0])['faces']
        for q in f: q.material_index = mt; q.smooth = True
        for _ in range(3): v |= {e.other_vert(q) for q in v for e in q.link_edges}
        for _ in range(6): bmesh.ops.smooth_vert(bm, verts=list(v), factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()


def sobrat():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    t, J, W = telo_mpfb(); P = massiv(t.data); n = len(P)
    g, Qg, wg = golova(t); o, pk, tt, Rk, osj, srez = kist(t, J); K = massiv(o.data); lok, zap, ple = J['lowerarm01.L'], J['wrist.L'], J['upperarm01.L']
    # цвет тела на переходной части кисти
    C = np.zeros((len(K), 3)); i = np.nonzero(tt > 0)[0]; C[i] = cvet_tela(t, K[i])[0]; C[tt == 0] = C[i][tt[i] < .1].mean(0); C = sgladit(o.data, C, 60)
    atr(o.data, 'rest', K); atr(o.data, 'cvet_tela', C); atr(o.data, 'perehod', pl(tt, .04, .85)); im, Wk = vesa_kisti(K, pk); Wk = sgladit(o.data, Wk, 14); D = doli(K, lok, zap)
    imk = im[:-1] + ST; Wk = np.concatenate([Wk[:, :-1], Wk[:, -1:] * D], 1)
    # ладонь и линии
    N = massiv(o.data, 'normal'); ld = Rk @ np.array([-1., 0, 0]); dal = 1 - np.clip((K - pk[1]) @ -osj / .012 + .3, 0, 1); lad = pl(N @ ld, -.05, .40) * dal; lad = sgladit(o.data, lad[:, None], 25)[:, 0]; atr(o.data, 'ladon', lad)
    yz = ((K - pk[1]) @ Rk / ruka.M + np.array(ruka.ZAPYASTE))[:, 1:]; skl = np.zeros(len(K))
    for L in ruka.LINII.values():
        L = np.array(L); f = np.linspace(0, len(L) - 1, 90); q = np.stack([np.interp(f, range(len(L)), L[:, k]) for k in (0, 1)], 1); q = np.stack([np.convolve(np.pad(q[:, k], 8, 'edge'), np.ones(17) / 17, 'valid') for k in (0, 1)], 1); d = np.min([np.linalg.norm(yz - x, axis=1) for x in q], 0); skl = np.maximum(skl, np.exp(-(d / .0075) ** 2) * (N @ ld > .1) * dal)
    atr(o.data, 'skladka', skl); pozicii(o.data, K - N * (skl * .0007)[:, None])
    atr(o.data, 'skan_yz', np.concatenate([yz, np.zeros((len(yz), 1))], 1))
    # тело: веса, без кисти и головы
    sm = lambda *k: sum(W.get(x, np.zeros(n)) for x in k); ves = {}
    for s in 'LR':
        z = 1 if s == 'L' else -1; Pm = P * np.array([z, 1, 1]) if s == 'L' else P * np.array([-1, 1, 1]); pre = sm(*[k for k in W if k.endswith('.' + s) and k.split('.')[0].rstrip('0123456789-') in ('lowerarm', 'wrist', 'finger', 'metacarpal')])
        ves.update({'kl' + s: sm('clavicle.' + s), 'p0' + s: sm('shoulder01.' + s), 'p1' + s: sm('upperarm01.' + s), 'p2' + s: sm('upperarm02.' + s)}); D = doli(Pm, lok, zap)
        for k in range(5): ves[ST[k] + s] = pre * D[:, k]
    V = np.stack(list(ves.values()), 1); V = np.concatenate([np.maximum(0, 1 - V.sum(1, keepdims=True)), V], 1); imt = ['telo'] + list(ves)
    m = np.exp(-(np.linalg.norm(np.abs(P) * (1, 0, 0) + P * (0, 1, 1) - np.abs(lok) * (1, 0, 0) - lok * (0, 1, 1), axis=1) / .075) ** 4)[:, None]; V = V * (1 - m) + sgladit(t.data, V, 12) * m          # локоть сгибается плавно, без излома на коже
    from mathutils.kdtree import KDTree
    kd = KDTree(n); [kd.insert(q, i) for i, q in enumerate(P)]; kd.balance(); Wg = V[[kd.find(q)[1] for q in Qg]] * wg[:, None]; Wg[:, 0] += 1 - Wg.sum(1)
    zapisat_vesa(g, imt, Wg); zapisat_vesa(t, imt, V); atr(t.data, 'rest', P); atr(t.data, 'cvet_tela', np.zeros((n, 3))); atr(t.data, 'perehod', np.ones(n)); atr(t.data, 'ladon', np.zeros(n)); atr(t.data, 'skladka', np.zeros(n)); atr(t.data, 'predplechye', np.ones(n)); rk = np.clip(sum(V[:, k] for k, x in enumerate(imt) if x[:2] in ('pr', 'p2')), 0, 1); atr(t.data, 'os_ruki', osj * np.stack([np.where(P[:, 0] < 0, 1, -1), np.ones(n), np.ones(n)], 1) * rk[:, None])
    # ровные срезы: оба запястья и шея. Потом края сшиваются мостиком в одну сетку
    blizko = np.nonzero((np.abs((P - SHEYA[0]) @ SHEYA[1]) < .03) & (np.abs(P[:, 0]) < .16) | (np.abs((P * np.stack([np.where(P[:, 0] < 0, 1, -1), np.ones(n), np.ones(n)], 1) - lok) @ osj - srez) < .03) & (rk > .5))[0]
    Ct = np.zeros((n, 3)); Ct[blizko] = cvet_tela(t, P[blizko])[0]; atr(t.data, 'cvet_tela', Ct)
    for m in (np.array([1, 1, 1]), np.array([-1, 1, 1])): srezat(t, (lok + osj * (srez - .003)) * m, osj * m, lambda q, m=m: (np.array(q) * m - lok) @ osj > .02 and (np.array(q) * m)[0] < -.30)
    srezat(t, SHEYA[0] - SHEYA[1] * .003, SHEYA[1], lambda q: q[1] < -.93 and abs(q[0]) < .17); srezat(g, SHEYA[0], -SHEYA[1], lambda q: True)
    # правая кисть - зеркало
    zapisat_vesa(o, [x + 'L' for x in imk], Wk); r = o.copy(); r.data = o.data.copy(); bpy.context.scene.collection.objects.link(r); r.data.transform(Matrix.Diagonal((-1, 1, 1, 1))); r.data.flip_normals(); X = K * np.array([-1, 1, 1]); atr(r.data, 'rest', X); atr(r.data, 'os_ruki', np.tile(osj * np.array([-1, 1, 1]), (len(K), 1)))
    for q in r.vertex_groups: q.name = q.name[:-1] + 'R'
    kk = bpy.data.materials.new('KozhaKisti')
    for m in (o, r): m.data.materials.clear(); m.data.materials.append(kk)
    t.data.materials.clear(); t.data.materials.append(bpy.data.materials.new('KozhaTela'))
    bpy.ops.object.select_all(action='DESELECT'); g.data.materials.clear(); g.data.materials.append(bpy.data.materials.new('KozhaLica')); g.data.uv_layers[0].name = 'UVMap'; [x.select_set(True) for x in (t, o, r, g)]; bpy.context.view_layer.objects.active = t; bpy.ops.object.join(); sshit(t, [(lok + osj * srez) * np.array([z, 1, 1]) for z in (1, -1)] + [SHEYA[0]]); t.data.shade_smooth(); vesa_golovy(t)
    # кости
    a = bpy.data.objects.new('KostiT', bpy.data.armatures.new('KostiT')); bpy.context.scene.collection.objects.link(a); bpy.context.view_layer.objects.active = a; bpy.ops.object.mode_set(mode='EDIT')
    mesta = {'telo': (0, -.3, .1), 'golova': (0, -1.05, .07)}; tk = {'kl': J['clavicle.L'], 'p0': J['shoulder01.L'], 'p1': ple, 'p2': J['upperarm02.L'], 'kist': pk[1], **{x: lok for x in ST}, **{f'{p}{k + 1}': pk[2 + 4 * i + k] for i, p in enumerate(PALCY) for k in range(3)}}
    for x, q in tk.items(): mesta[x + 'L'] = q; mesta[x + 'R'] = np.array(q) * np.array([-1, 1, 1])
    for x, q in mesta.items(): b = a.data.edit_bones.new(x); b.head = q; b.tail = np.array(q) + np.array([0, .03, 0])
    bpy.ops.object.mode_set(mode='OBJECT')
    m = t.modifiers.new('Kosti', 'ARMATURE'); m.object = a; t.parent = a
    for k, v in dict(pk=pk, lok=lok, ple=ple, kl=J['clavicle.L']).items(): a[k] = np.asarray(v, float).ravel().tolist()
    print('тело', len(t.data.vertices), 'плечо', ple.round(3), 'локоть', lok.round(3), 'запястье', pk[1].round(3), 'длины', np.linalg.norm(ple - lok).round(3), np.linalg.norm(lok - pk[1]).round(3))
    return t, a


def vokrug(R, c, k=None):
    """Поворот R вокруг точки покоя c, которая переезжает в k."""
    M = Matrix(np.asarray(R).tolist()).to_4x4(); M.translation = Vector(c if k is None else k) - M.to_3x3() @ Vector(c); return M


def mezhdu(a, b): return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())
def osv(o, u): return np.array(Matrix.Rotation(u, 3, Vector(o)))
def chast(R, k): return np.array(Quaternion().slerp(Matrix(np.asarray(R).tolist()).to_quaternion(), k).to_matrix())
def kruchenie(R, o):
    """Угол поворота R вокруг оси o."""
    q = Matrix(np.asarray(R).tolist()).to_quaternion(); return (2 * math.atan2(Vector((q.x, q.y, q.z)) @ Vector(o), q.w) + math.pi) % (2 * math.pi) - math.pi


def poza_ruki(a, storona, q, loktem=(-.5, .1, -.8), plecho=None):
    """q: 22 точки записи (локоть, запястье, пальцы) в осях скелета. Кисть встаёт точно, локоть находит обратная кинематика:
    длины костей всегда настоящие, рука не отрывается. loktem - куда смотрит локоть (для левой); None - сам, по направлению кисти. Возвращает локоть."""
    Z = np.array([1, 1, 1]) if storona == 'L' else np.array([-1, 1, 1]); q = np.asarray(q, float) * Z; pk = np.array(a['pk']).reshape(22, 3); lok, ple, kl = (np.array(a[x]) for x in ('lok', 'ple', 'kl'))
    Fs, Ft = ramka(q, 1), ramka(pk, 1); Rh = Fs @ Ft.T; W = q[1].copy(); l1, l2 = np.linalg.norm(lok - ple), np.linalg.norm(pk[1] - lok); S = ple.copy() if plecho is None else np.array(plecho) * Z
    # плечо чуть тянется за кистью
    d = W - S; L = np.linalg.norm(d); S = S + d / L * float(np.clip(L - .93 * (l1 + l2), 0, .055)); d = W - S; L = np.linalg.norm(d); mx = .997 * (l1 + l2)
    if L > mx: W = S + d / L * mx; d = W - S; L = mx
    if loktem is None: loktem = W - Fs[:, 0] * l2 - S                    # локоть там, где предплечье продолжает кисть: запястье не заламывается
    u = d / L; x = (l1 ** 2 - l2 ** 2 + L ** 2) / (2 * L); v = np.array(loktem, float); v = n1(v - u * (v @ u)); E = S + u * x + v * math.sqrt(max(l1 ** 2 - x ** 2, 0))
    up0, fo0, up, fo = n1(lok - ple), n1(pk[1] - lok), n1(E - S), n1(W - E); h0 = n1(np.cross(up0, fo0)); h = np.cross(up, fo); h = n1(h) if np.linalg.norm(h) > .02 else n1(np.cross(v, u))
    a['izlom' + storona] = math.degrees(math.acos(float(np.clip(fo @ Fs[:, 0], -1, 1))))
    f3 = lambda o, h: np.stack([o, h, np.cross(o, h)], 1); Ru = f3(up, h) @ f3(up0, h0).T; Rf = f3(fo, h) @ f3(fo0, h0).T; sw = mezhdu(up0, up); tu = kruchenie(Ru @ sw.T, up); tf = kruchenie(Rh @ Rf.T, fo)
    D = {'kl': vokrug(mezhdu(n1(ple - kl), n1(S - kl)), kl), 'p0': vokrug(chast(sw, .5), ple, S), 'p1': vokrug(osv(up, tu * .35) @ sw, ple, S), 'p2': vokrug(osv(up, tu * .85) @ sw, ple, S), 'kist': vokrug(Rh, pk[1], W)}
    for k in range(5): D[ST[k]] = vokrug(osv(fo, tf * k / 4) @ Rf, lok, E)
    vA = lambda w: Rh.T @ w
    for i, p in enumerate(PALCY):
        Rp = np.eye(3); G = pk[2 + 4 * i].copy()
        for k in range(3):
            v0 = pk[3 + 4 * i + k] - pk[2 + 4 * i + k]; Rp = mezhdu(Rp @ v0, vA(q[3 + 4 * i + k] - q[2 + 4 * i + k])) @ Rp; D[f'{p}{k + 1}'] = vokrug(Rh, pk[1], W) @ vokrug(Rp, pk[2 + 4 * i + k], G); G = G + Rp @ v0
    X = Matrix.Diagonal((*Z.astype(float), 1))
    for b, M in D.items():
        B = a.data.bones[b + storona].matrix_local; pb = a.pose.bones[b + storona]; pb.rotation_mode = 'QUATERNION'; pb.matrix_basis = B.inverted() @ (X @ M @ X) @ B
    return E * Z


def tochki_pokoya(a): return np.array(a['pk']).reshape(22, 3)


def ruka_vdol(a, storona, z, x=.345, y=-.49):
    """Рука вытянута вдоль тела ладонью вниз, запястье на высоте z над матрасом. Возвращает 22 точки (оси скелета), локоть настоящий."""
    p = hlopok.pryamye(tochki_pokoya(a), 1); F = ramka(p, 1); f = n1(np.array([.10, 1, -.07])); s = np.array([1., 0, -.10]); s = n1(s - f * (s @ f)); G = np.stack([f, s, np.cross(f, s)], 1)
    q = ((p - p[1]) @ (G @ F.T).T + np.array([-x, y, z])) * (np.array([1, 1, 1]) if storona == 'L' else np.array([-1, 1, 1])); q[0] = poza_ruki(a, storona, q, (-1, .1, -.25)); return q


if __name__ == '__main__':
    import kozha
    t, a = sobrat(); kozha.odet(t)
    bpy.ops.wm.save_as_mainfile(filepath=MODELI + '/chelovek.blend', compress=True)
