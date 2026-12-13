"""CPU USD checks; no renderer or proprietary material assets required."""
import sys
import tempfile
import unittest
from pathlib import Path
from pxr import Usd, UsdGeom, UsdShade, Sdf
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'examples'))
from ifc_visual_materials import assign

class MaterialTests(unittest.TestCase):
    def test_ownership_glass_and_source_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Usd.Stage.CreateNew(str(Path(tmp) / 'palette.usda'))
            keys = ('glass', 'metal', 'wood', 'concrete', 'plaster')
            for key in keys:
                UsdShade.Material.Define(lib, '/Looks/' + key)
            lib.GetRootLayer().Save()
            stage = Usd.Stage.CreateInMemory()
            for path in ('/Wall/Mesh', '/Wall/Window/Pane', '/Wall/Window/Frame'):
                UsdGeom.Mesh.Define(stage, path)
            glass = UsdShade.Material.Define(stage, '/SourceGlass')
            shader = UsdShade.Shader.Define(stage, '/SourceGlass/Shader')
            shader.CreateInput('opacity', Sdf.ValueTypeNames.Float).Set(0.1)
            UsdShade.MaterialBindingAPI.Apply(stage.GetPrimAtPath('/Wall/Window/Pane')).Bind(glass)
            before = stage.GetRootLayer().ExportToString()
            meta = {'elements': {
                'wall': {'usd_prim': '/Wall', 'ifc_class': 'IfcWall'},
                'window': {'usd_prim': '/Wall/Window', 'ifc_class': 'IfcWindow'},
            }}
            palette = {k: {'prim': '/Looks/' + k} for k in keys}
            with self.assertRaises(ValueError):
                assign(stage, meta, palette, lib.GetRootLayer().identifier)
            stage.SetEditTarget(stage.GetSessionLayer())
            result = assign(stage, meta, palette, lib.GetRootLayer().identifier)
            actual = {a['prim']: (a['guid'], a['material']) for a in result['assignments']}
            self.assertEqual(actual, {
                '/Wall/Mesh': ('wall', 'plaster'),
                '/Wall/Window/Pane': ('window', 'glass'),
                '/Wall/Window/Frame': ('window', 'metal'),
            })
            self.assertEqual(stage.GetRootLayer().ExportToString(), before)
            self.assertEqual(result['assigned_meshes'], 3)

if __name__ == '__main__':
    unittest.main()
