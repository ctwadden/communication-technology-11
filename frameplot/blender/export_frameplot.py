"""Run in Blender's Scripting workspace. Export the evaluated scene in metres."""
import json
import math
from pathlib import Path
try:
    import bpy
    from mathutils import Vector
except ImportError:
    bpy = None


def export_scene(filepath=None):
    if bpy is None:
        raise RuntimeError('Run this script inside Blender.')
    if not bpy.data.filepath:
        raise RuntimeError('Save the .blend file first.')
    scene = bpy.context.scene
    unit = scene.unit_settings.scale_length or 1.0
    graph = bpy.context.evaluated_depsgraph_get()
    result = {'format': 'frameplot-blender', 'version': 1,
              'units': 'metres', 'rotation_units': 'radians',
              'cameras': [], 'lights': [], 'objects': []}
    skipped = []
    for original in scene.objects:
        if not original.visible_get() or original.type in {'EMPTY', 'ARMATURE', 'LIGHT_PROBE', 'SPEAKER', 'LATTICE'}:
            skipped.append(original.name + ' (hidden or unsupported)')
            continue
        obj = original.evaluated_get(graph)
        location, rotation, _ = obj.matrix_world.decompose()
        base = {'name': obj.name[:140],
                'location': [float(v * unit) for v in location],
                'rotation': [float(v) for v in rotation.to_euler('XYZ')]}
        if obj.type == 'CAMERA':
            if obj.data.type != 'PERSP':
                skipped.append(obj.name + ' (not a perspective camera)')
                continue
            aspect = (scene.render.resolution_x * scene.render.pixel_aspect_x) / max(1, scene.render.resolution_y * scene.render.pixel_aspect_y)
            width = obj.data.sensor_height * aspect if obj.data.sensor_fit == 'VERTICAL' else obj.data.sensor_width
            base.update(lens=float(obj.data.lens), sensor_width=float(width), sensor_fit=obj.data.sensor_fit)
            result['cameras'].append(base)
        elif obj.type == 'LIGHT':
            base.update(type=obj.data.type, power=float(obj.data.energy),
                        color=[float(v) for v in obj.data.color])
            if obj.data.type == 'SPOT':
                base['spot_size'] = math.degrees(obj.data.spot_size)
            if obj.data.type == 'AREA':
                base['size'] = float(obj.data.size * unit)
            result['lights'].append(base)
        else:
            # Centre the world-space bounding box; obj.dimensions is local size × scale, not a rotated world footprint.
            corners = [Vector(v) for v in obj.bound_box]
            if not corners or all(tuple(v) == (-1.0, -1.0, -1.0) for v in corners):
                dims = [0.3, 0.3, 0.3]
            else:
                centre = sum(corners, Vector()) / len(corners)
                base['location'] = [float(v * unit) for v in obj.matrix_world @ centre]
                dims = [float(v * unit) for v in obj.dimensions]
            base['dimensions'] = dims
            result['objects'].append(base)
    result['skipped'] = skipped
    path = Path(filepath or bpy.path.abspath('//scene.frameplot.json'))
    path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print('FramePlot layout written to', path)
    if skipped:
        print('Skipped:', ', '.join(skipped))
    return result


if __name__ == '__main__':
    export_scene()
