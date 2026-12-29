"""Скан кисти kevinruiz: загрузка, места суставов и главных линий ладони (в единицах скана). Дальше им занимается chelovek.py."""
import bpy, os

TUT = os.path.dirname(os.path.abspath(__file__))
MODELI = os.path.normpath(os.path.join(TUT, '..', '..', 'Модели'))
M = 0.112                      # единица скана в метрах: ладонь с пальцами 19 см
# суставы в единицах скана: основание, средний, верхний, кончик (центры колец пальцев)
SUST = {
    'ukaz':  [(.500, -.300, -.170), (.605, -.367, -.520), (.632, -.378, -.700), (.618, -.402, -.915)],
    'sred':  [(.500, -.160, -.190), (.566, -.156, -.520), (.560, -.165, -.770), (.436, -.160, -.990)],
    'bezym': [(.440,  .030, -.160), (.495,  .046, -.460), (.480,  .044, -.690), (.376,  .015, -.872)],
    'mizin': [(.385,  .165, -.120), (.410,  .210, -.400), (.404,  .206, -.560), (.370,  .157, -.738)],
    'bolsh': [(.130, -.230,  .200), (.060, -.400, -.060), (.022, -.485, -.300), (.060, -.508, -.548)],
}
ZAPYASTE = (.060, .050, .400)
LOKOT = (-.95, .46, 1.26)


def skan():
    bylo = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=MODELI + '/ruka/ruka.glb')
    novye = [x for x in bpy.data.objects if x not in bylo]; kuski = [x for x in novye if x.type == 'MESH' and len(x.data.vertices) > 1000]; lishnie = [x for x in novye if x not in kuski]
    bpy.ops.object.select_all(action='DESELECT')
    for x in kuski:
        x.select_set(True)
    bpy.context.view_layer.objects.active = kuski[0]
    bpy.ops.object.join()
    o = kuski[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply()
    for x in lishnie:
        bpy.data.objects.remove(x)
    o.name = o.data.name = 'Ruka'
    return o


# главные линии ладони в единицах скана (y, z); x находится сам: линия ложится на кожу
LINII = {
    'zhizn':  [(-.315, -.130), (-.215, -.075), (-.135, .030), (-.095, .150), (-.085, .270), (-.100, .350)],
    'golova': [(-.315, -.130), (-.200, -.110), (-.080, -.060), (.050, .010), (.150, .090)],
    'serdce': [(.235, -.060), (.130, -.100), (.010, -.150), (-.110, -.215), (-.185, -.290)],
}
