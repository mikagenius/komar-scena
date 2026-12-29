"""Короткая запись узлов материала: u = Uzly(mat); x = u.noise(vec, 40, 6); u.mix(a, b, fac)."""
import bpy


class Uzly:
    def __init__(s, imya, chistyj=True):
        s.mat = bpy.data.materials.new(imya)
        s.mat.use_nodes = True
        s.t = s.mat.node_tree
        s.bsdf = next(n for n in s.t.nodes if n.type == 'BSDF_PRINCIPLED')
        s.vyhod = next(n for n in s.t.nodes if n.type == 'OUTPUT_MATERIAL')

    def n(s, tip, vhody=None, **kw):
        n = s.t.nodes.new('ShaderNode' + tip)
        for k, v in kw.items():
            setattr(n, k, v)
        for k, v in (vhody or {}).items():
            s.v(n.inputs[k], v)
        return n

    def v(s, vhod, x):
        if isinstance(x, bpy.types.NodeSocket):
            s.t.links.new(x, vhod)
        elif x is not None:
            if hasattr(vhod.default_value, '__len__') and not hasattr(x, '__len__'):
                x = [x] * len(vhod.default_value)
            elif hasattr(x, '__len__') and vhod.type == 'RGBA' and len(x) == 3:
                x = (*x, 1)
            vhod.default_value = x

    def atr(s, imya, chto='Fac'):
        return s.n('Attribute', attribute_name=imya).outputs[chto]

    def m(s, op, a, b=None, c=None, zazhat=False):
        return s.n('Math', {i: x for i, x in enumerate((a, b, c)) if x is not None}, operation=op, use_clamp=zazhat).outputs[0]

    def vm(s, op, a, b=None, sc=None):
        n = s.n('VectorMath', {0: a}, operation=op)
        if b is not None: s.v(n.inputs[1], b)
        if sc is not None: s.v(n.inputs['Scale'], sc)
        return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else 0]

    def mix(s, a, b, f, rezhim='MIX'):
        n = s.n('Mix', data_type='RGBA', blend_type=rezhim, clamp_factor=True)
        s.v(n.inputs[0], f); s.v(n.inputs[6], a); s.v(n.inputs[7], b)
        return n.outputs[2]

    def noise(s, vec, masht, det=4, iskr=0, chto=0, gr=.5):
        return s.n('TexNoise', {'Vector': vec, 'Scale': masht, 'Detail': det, 'Distortion': iskr, 'Roughness': gr}).outputs[chto]

    def vor(s, vec, masht, vid='F1', chto='Distance', sl=1):
        return s.n('TexVoronoi', {'Vector': vec, 'Scale': masht, 'Randomness': sl}, feature=vid).outputs[chto]

    def plavno(s, x, a, b, c=0., d=1.):
        return s.n('MapRange', {0: x, 1: a, 2: b, 3: c, 4: d}, interpolation_type='SMOOTHSTEP').outputs[0]

    def karta(s, put, vec=None, cvet=True, proekcia=None):
        im = bpy.data.images.load(put, check_existing=True)
        if not cvet: im.colorspace_settings.name = 'Non-Color'
        n = s.n('TexImage', image=im)
        if proekcia: n.projection = 'BOX'; n.projection_blend = proekcia
        if vec is not None: s.v(n.inputs[0], vec)
        return n.outputs[0]

    def bugor(s, vysota, glub, norm=None, sila=1.):
        n = s.n('Bump', {'Height': vysota, 'Distance': glub, 'Strength': sila})
        if norm is not None: s.v(n.inputs['Normal'], norm)
        return n.outputs[0]

    def itog(s, **kw):
        im = dict(cvet='Base Color', sher='Roughness', norm='Normal', sss='Subsurface Weight', radius='Subsurface Radius', sssm='Subsurface Scale',
                  metal='Metallic', lak='Coat Weight', laksher='Coat Roughness', skvoz='Transmission Weight', ior='IOR', vors='Sheen Weight',
                  svet='Emission Color', sila='Emission Strength', alfa='Alpha', blik='Specular IOR Level')
        for k, x in kw.items():
            s.v(s.bsdf.inputs[im[k]], x)
        return s.mat
