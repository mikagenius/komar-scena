"""Кожа и волосы человека. Все размеры в метрах: атрибут rest - место точки в покое, поэтому стык тела, кисти и головы не виден."""
import numpy as np
from uzly import Uzly
from hlopok import MODELI
import volos

TON = (.747, .698, .85)          # общий множитель фотокожи тела: подогнан под участок кожи под комаром (.62, .32, .23), иначе на руке видно пятно


def detali(u, r, cvet, lad=0., norm=None, sher=None, vena=1.):
    """Живая кожа: кровь пятнами, родинки, веснушки, вены, поры, сетка складок."""
    krov = u.plavno(u.noise(r, 34, 5, .5), .36, .72); cvet = u.mix(cvet, u.mix(cvet, (1.05, .84, .80), 1, 'MULTIPLY'), u.m('MULTIPLY', krov, .55))
    svetl = u.plavno(u.noise(r, 75, 4, .3), .50, .75); cvet = u.mix(cvet, u.mix(cvet, (1.05, 1.06, 1.05), 1, 'MULTIPLY'), svetl)
    ne = u.m('SUBTRACT', 1, lad) if lad != 0. else 1.
    # родинки: редкие ячейки, размер у каждой свой
    n = u.n('TexVoronoi', {'Vector': u.vm('ADD', r, u.vm('SCALE', u.noise(r, 300, 2, 0, 'Color'), sc=.0009)), 'Scale': 17}); sl = u.n('SeparateColor', {0: n.outputs['Color']})
    rad = u.m('MULTIPLY', u.plavno(sl.outputs[0], .78, 1.), .030); rod = u.m('MULTIPLY', u.plavno(u.m('SUBTRACT', rad, n.outputs['Distance']), 0, .012), ne); cvet = u.mix(cvet, u.mix(cvet, (.36, .24, .20), 1, 'MULTIPLY'), rod)
    n2 = u.n('TexVoronoi', {'Vector': r, 'Scale': 95}); s2 = u.n('SeparateColor', {0: n2.outputs['Color']}); ves = u.m('MULTIPLY', u.plavno(u.m('SUBTRACT', u.m('MULTIPLY', u.plavno(s2.outputs[0], .55, 1.), .16), n2.outputs['Distance']), 0, .10), u.m('MULTIPLY', ne, .38)); cvet = u.mix(cvet, u.mix(cvet, (.72, .55, .46), 1, 'MULTIPLY'), ves)
    # вены: гребень шума, вытянутого вдоль руки; на туловище os_ruki = 0 и вен нет
    o = u.atr('os_ruki', 'Vector'); vd = u.vm('SUBTRACT', r, u.vm('SCALE', o, sc=u.m('MULTIPLY', u.vm('DOT_PRODUCT', r, o), .80))); v = u.noise(u.vm('ADD', vd, u.vm('SCALE', u.noise(r, 14, 2, 0, 'Color'), sc=.012)), 24, 0, 0); v = u.plavno(u.m('ABSOLUTE', u.m('SUBTRACT', v, .5)), .035, .0)
    v = u.m('MULTIPLY', u.m('MULTIPLY', v, u.plavno(u.noise(r, 16, 2), .42, .62)), u.m('MULTIPLY', u.m('MULTIPLY', ne, vena), u.vm('LENGTH', o))); cvet = u.mix(cvet, u.mix(cvet, (.80, .90, .98), 1, 'MULTIPLY'), u.m('MULTIPLY', v, .5))
    # рельеф от крупного к мелкому
    h = u.bugor(v, .0005, norm); h = u.bugor(u.noise(r, 150, 4), .0004, h); isk = u.vm('ADD', r, u.vm('SCALE', u.noise(r, 120, 2, 0, 'Color'), sc=.004))
    kl = u.plavno(u.vor(isk, 1250, 'DISTANCE_TO_EDGE'), 0, .22); h = u.bugor(u.m('MULTIPLY', kl, ne), .00006, h); h = u.bugor(u.m('MULTIPLY', u.plavno(u.vor(r, 520), .30, .0), ne), -.00016, h)
    cvet = u.mix(cvet, u.mix(cvet, (.90, .82, .78), 1, 'MULTIPLY'), u.m('MULTIPLY', u.m('SUBTRACT', 1, kl), .22))
    sh = u.m('ADD', .47 if sher is None else sher, u.m('MULTIPLY', u.m('SUBTRACT', u.noise(r, 420, 3), .5), .22)); sh = u.m('SUBTRACT', sh, u.m('MULTIPLY', u.plavno(u.noise(r, 11, 3), .5, .75), .07))
    return cvet, sh, h


def itog(u, c, sh, h, blik=.42): return u.itog(cvet=c, sher=sh, norm=h, sss=.42, radius=(1, .42, .26), sssm=.0012, blik=blik)


def kozha_tela():
    u = Uzly('KozhaTela'); r = u.atr('rest', 'Vector'); c = u.mix(u.karta(MODELI + '/chelovek/kozha_tela.png', u.n('UVMap', uv_map='UVMap').outputs[0]), TON, 1, 'MULTIPLY')
    return itog(u, *detali(u, r, c))


def kozha_kisti():
    """Настоящие цвет, блеск и рельеф скана: линии ладони, вены, складки суставов, ногти. К локтю переходит в кожу тела."""
    u = Uzly('KozhaKisti'); r = u.atr('rest', 'Vector'); uv = u.n('UVMap', uv_map='UVMap').outputs[0]; lad = u.atr('ladon'); skl = u.atr('skladka'); per = u.atr('perehod'); pp = u.atr('predplechye')
    t = u.mix(u.karta(MODELI + '/ruka/cvet.png', uv), (.242, .102, .058), 1, 'DIVIDE'); t = u.mix(t, u.n('RGBToBW', {0: t}).outputs[0], .45)                 # рисунок скана без загара
    t = u.mix(t, u.mix(t, (.80, .56, .52), 1, 'MULTIPLY'), u.m('MULTIPLY', u.plavno(u.n('RGBToBW', {0: t}).outputs[0], 1.25, 1.75), u.plavno(lad, .25, .05)))          # ногти розовые
    telo = u.mix(u.atr('cvet_tela', 'Vector'), TON, 1, 'MULTIPLY')
    tyl = u.mix(u.mix(telo, t, 1, 'MULTIPLY'), telo, pp)
    tl = u.mix(u.karta(MODELI + '/ruka/cvet.png', uv), (.497, .250, .188), 1, 'DIVIDE'); tl = u.n('Gamma', {0: tl, 1: 1.45}).outputs[0]
    pyat = u.noise(r, 62, 4, .5); ld = u.mix((.70, .455, .365), (.665, .375, .30), u.plavno(pyat, .36, .66)); ld = u.mix(ld, (.73, .50, .41), u.plavno(u.noise(r, 150, 3), .56, .74, 0, .6)); ld = u.mix(ld, tl, 1, 'MULTIPLY')
    c = u.mix(u.mix(tyl, ld, lad), telo, per)
    ln = u.m('MULTIPLY', skl, u.plavno(u.noise(r, 130, 4), .25, .65, .35, 1.)); c = u.mix(c, u.mix(c, (.72, .50, .45), 1, 'MULTIPLY'), u.m('MULTIPLY', ln, .60))
    nm = u.n('NormalMap', {'Color': u.karta(MODELI + '/ruka/norm.png', uv, False), 'Strength': u.m('MULTIPLY', u.m('SUBTRACT', 1, u.plavno(pp, .93, 1.)), u.m('ADD', 1.10, u.m('MULTIPLY', lad, .30)))}, uv_map='UVMap').outputs[0]
    # папиллярный узор через 0,5 мм и тонкие поперечные морщинки ладони
    p = u.vm('ADD', r, u.vm('SCALE', u.noise(r, 34, 2, 0, 'Color'), sc=.040)); gr = u.n('TexWave', {'Vector': p, 'Scale': 1000, 'Distortion': .8, 'Detail': 1, 'Detail Scale': .6}, bands_direction='DIAGONAL').outputs[1]
    m = u.noise(u.vm('ADD', u.vm('MULTIPLY', r, (1, 1, .35)), u.vm('SCALE', u.noise(r, 60, 2, 0, 'Color'), sc=.016)), 260, 4, .6); morsh = u.m('MULTIPLY', u.plavno(m, .47, .36), lad)
    c = u.mix(c, u.mix(c, (.80, .62, .57), 1, 'MULTIPLY'), u.m('MULTIPLY', morsh, .30))
    h = u.bugor(u.m('MULTIPLY', gr, lad), .000022, nm); h = u.bugor(morsh, -.00016, h)
    return itog(u, *detali(u, r, c, lad, h, u.m('ADD', .44, u.m('MULTIPLY', lad, .05)), .35), .40)


def kozha_golovy():
    u = Uzly('KozhaLica'); r = u.atr('rest', 'Vector'); uv = u.n('UVMap', uv_map='UVMap').outputs[0]; per = u.atr('perehod'); G = MODELI + '/golova/'
    c = u.mix(u.karta(G + 'Map-COL.jpg', uv), (1.0, .97, .88), 1, 'MULTIPLY'); c = u.mix(c, u.mix(u.atr('cvet_tela', 'Vector'), TON, 1, 'MULTIPLY'), per)
    nm = u.n('NormalMap', {'Color': u.karta(G + 'Infinite-Level_02_Tangent_SmoothUV.jpg', uv, False), 'Strength': u.m('MULTIPLY', u.m('SUBTRACT', 1, per), .95)}).outputs[0]
    sp = u.n('RGBToBW', {0: u.karta(G + 'Map-SPEC.jpg', uv, False)}).outputs[0]
    return itog(u, *detali(u, r, c, 0., nm, u.m('SUBTRACT', .56, u.m('MULTIPLY', u.m('MULTIPLY', sp, .30), u.m('SUBTRACT', 1, per))), .25))


def volosy_tela(t):
    """Обычный мужчина: предплечья густо, плечи редко, грудь от ключиц к животу, немного на тыле кисти и первых фалангах. Плотность в штуках на см2."""
    P, F = volos.setka(t); N = np.empty(P.size); t.data.vertices.foreach_get('normal', N); N = N.reshape(-1, 3); a = t.parent; pk = np.array(a['pk']).reshape(22, 3); lok, ple = np.array(a['lok']), np.array(a['ple'])
    X = P * np.where(P[:, :1] < 0, 1, -1) * np.array([1, 0, 0]) + P * np.array([0, 1, 1]); Nx = N * np.where(P[:, :1] < 0, 1, -1) * np.array([1, 0, 0]) + N * np.array([0, 1, 1])     # всё как левая сторона
    n1 = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True); im = {g.index: g.name for g in t.vertex_groups}; ruk = np.zeros(len(P)); kis = np.zeros(len(P))
    for v in t.data.vertices:
        for g in v.groups:
            k = im[g.group]
            if k[:2] in ('p2', 'pr', 'p1'): ruk[v.index] += g.weight
            elif k[:2] not in ('te', 'kl', 'p0'): kis[v.index] += g.weight
    lad = np.empty(len(P)); t.data.attributes['ladon'].data.foreach_get('value', lad); os_ = n1(pk[1] - lok); s = (X - lok) @ os_ / np.linalg.norm(pk[1] - lok)
    from hlopok import ramka, PALCY
    Fm = ramka(pk, 1); dors = n1(-Fm[:, 2] - os_ * (-Fm[:, 2] @ os_)); miz = n1(-Fm[:, 1] - os_ * (-Fm[:, 1] @ os_)); tyl = np.clip(Nx @ dors * .75 + Nx @ miz * .45 + .42, .06, 1)
    up = (X - ple) @ n1(lok - ple) / np.linalg.norm(lok - ple); pred = np.where(s > 0, np.interp(s, [0, .25, .8, .97, 1.05], [14, 22, 24, 17, 10]), np.interp(up, [.1, .45, .8, 1.], [1.2, 2.2, 5, 12])) * tyl * np.clip(ruk + kis, 0, 1)
    y, x = X[:, 1], np.abs(X[:, 0]); per = np.clip(N[:, 2] * 1.6 - .15, 0, 1); polo = lambda v, a, b, c, d: np.interp(v, [a, b, c, d], [0, 1, 1, 0])
    gr = 30 * np.exp(-(x / .055) ** 2) * polo(y, -1.0, -.935, -.74, -.60) + 20 * np.exp(-((x - .075) / .050) ** 2) * polo(y, -.965, -.90, -.76, -.69) + 7 * np.exp(-(x / .022) ** 2) * polo(y, -.72, -.62, -.45, -.38); gr *= per * np.clip(1 - ruk - kis, 0, 1) * (np.abs(P[:, 1]) < 1.0)
    d = np.where(kis > .5, 0, pred) + gr
    kt = kis * np.clip(-(Nx @ Fm[:, 2]) * 1.5 - .25, 0, 1) * np.clip(.25 + .5 * ((X - pk[10]) @ -Fm[:, 1]) / .035, .1, .9) * 9; dal = np.zeros(len(P), bool)
    for i, p in enumerate(PALCY):
        o, k = pk[2 + 4 * i], pk[3 + 4 * i]; ab = k - o; u = (X - o) @ ab / (ab @ ab); r = np.linalg.norm(X - o - np.clip(u, 0, 1)[:, None] * ab, axis=1) < .014; dal |= (u > .1) & (np.linalg.norm(X - k, axis=1) < .075) & ((X - o) @ Fm[:, 0] > 0)
        d = np.maximum(d, kis * r * np.exp(-((u - .52) / .2) ** 2) * np.clip(-(Nx @ Fm[:, 2]) * 1.5 - .3, 0, 1) * (4 if p == 'bolsh' else 11))
    d = np.maximum(d, np.where(dal, 0, kt)); d *= np.clip(1 - 2.2 * lad, 0, 1)
    pl_ = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2; kol = int((pl_ * d[F].mean(1)).sum() * 1e4); print('волос на теле', kol)
    T, Nk, w = volos.posev(P, F, d, kol, 8); z = np.where(T[:, :1] < 0, 1., -1.); Tx = T * np.concatenate([z, z * 0 + 1, z * 0 + 1], 1); na_ruke = (Tx - lok) @ os_ / np.linalg.norm(pk[1] - lok); r = np.random.default_rng(5)
    grud = (np.abs(T[:, 0]) < .165) & (T[:, 1] < -.30) & (na_ruke < .2)
    vih = .45 * np.sin(na_ruke * 11 + (Tx @ miz) * 60)[:, None]; na = os_ * .75 + miz * (.75 + vih); na = na * np.concatenate([z, z * 0 + 1, z * 0 + 1], 1)
    ng = np.stack([-T[:, 0] * 7 + .5 * np.sin(T[:, 1] * 55 + T[:, 0] * 30), .8 + .5 * np.sin(T[:, 0] * 60 + 1), np.zeros(kol)], 1); na = np.where(grud[:, None], ng, na)
    dl = np.where(grud, r.uniform(.013, .027, kol), np.interp(na_ruke, [-1.0, 0, .8, 1.02, 1.1], [.007, .0125, .0115, .0095, .0080]))
    u = Uzly('VolosTela'); q = u.n('TexCoord').outputs['Object']; u.itog(cvet=u.mix((.030, .017, .011), (.13, .078, .048), u.plavno(u.noise(q, 900, 2), .42, .72)), sher=.42, blik=.45)
    M = np.zeros(kol, bool); out = []
    from mathutils.kdtree import KDTree
    kd = KDTree(len(P)); [kd.insert(p, i) for i, p in enumerate(P)]; kd.balance()
    for imya, m, tol, pod, raz, izg in (('VolosyRuk', ~grud, .000034, .24, .30, .75), ('VolosyGrudi', grud, .000055, .42, .55, 1.0)):
        v = volos.volosy(imya, T[m], Nk[m], na[m], dl[m], tol, u.mat, pod, raz, izg, 6, 8); W = {}
        for i, p in enumerate(T[m]):
            for g in t.data.vertices[kd.find(p)[1]].groups: W.setdefault((g.group, round(g.weight, 2)), []).extend(range(i * 21, i * 21 + 21))
        for (g, x), i in W.items():
            if x > 0: (v.vertex_groups.get(im[g]) or v.vertex_groups.new(name=im[g])).add(i, x, 'REPLACE')
        mo = v.modifiers.new('Kosti', 'ARMATURE'); mo.object = a; v.parent = a; out.append(v); print(imya, int(m.sum()))
    return out


def odet(t):
    """Материалы и волосы на собранного человека."""
    import bpy, komnata
    for i, s in enumerate(t.material_slots): s.material = dict(KozhaKist=kozha_kisti, KozhaLica=kozha_golovy).get(s.material.name[:9], kozha_tela)()
    volosy_tela(t); komnata.volosy(t)
