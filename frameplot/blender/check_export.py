"""Offline exporter checks with a small bpy stand-in; not a Blender 4.x run."""
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('exporter', Path(__file__).with_name('export_frameplot.py'))
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class ExportChecks(unittest.TestCase):
    def setup_bpy(self, filepath='demo.blend', objects=()):
        scene = NS(objects=objects, unit_settings=NS(scale_length=1), render=NS(
            resolution_x=1920, resolution_y=1080, pixel_aspect_x=1, pixel_aspect_y=1))
        exporter.bpy = NS(data=NS(filepath=filepath), context=NS(
            scene=scene, evaluated_depsgraph_get=lambda: None))

    def test_unsaved(self):
        self.setup_bpy(filepath='')
        with self.assertRaisesRegex(RuntimeError, 'Save the .blend file first.'):
            exporter.export_scene()

    def test_skips_and_optics(self):
        def item(name, kind, visible=True, **data):
            obj = NS(name=name, type=kind, data=NS(**data), visible_get=lambda: visible,
                     matrix_world=NS(decompose=lambda: ([0, 0, 2], NS(to_euler=lambda order: [0, 0, 0]), None)))
            obj.evaluated_get = lambda graph: obj
            return obj
        self.setup_bpy(objects=[
            item('Empty demo', 'EMPTY'), item('Hidden demo cube', 'MESH', False),
            item('Demo camera', 'CAMERA', type='PERSP', lens=50, sensor_width=36,
                 sensor_height=24, sensor_fit='VERTICAL'),
            item('Demo spot', 'LIGHT', type='SPOT', energy=100, color=[1, 1, 1], spot_size=math.pi/3),
            item('Demo area', 'LIGHT', type='AREA', energy=100, color=[1, 1, 1], size=2),
        ])
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as directory:
            data = exporter.export_scene(str(Path(directory)/'demo.json'))
        self.assertEqual(len(data['skipped']), 2)
        self.assertEqual(data['objects'], [])
        self.assertEqual(data['cameras'][0]['sensor_fit'], 'VERTICAL')
        self.assertAlmostEqual(data['cameras'][0]['sensor_width'], 24*1920/1080)
        self.assertAlmostEqual(data['lights'][0]['spot_size'], 60)
        self.assertEqual(data['lights'][1]['size'], 2)


if __name__ == '__main__':
    unittest.main()
