import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest
from PySide6.QtWidgets import QApplication
from engine.scene import Scene,SceneObject
from engine.viewport import SceneViewport

class ViewportSyncTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.app=QApplication.instance() or QApplication([])
 def test_mesh_sync_reuses_geometry_and_honors_enabled(self):
  viewport=SceneViewport();scene=Scene();part=scene.add(SceneObject(name="Visible"))
  viewport.rebuild(scene);first=viewport.meshes[part.id]
  part.position=[5,2,1];viewport.rebuild(scene)
  self.assertIs(viewport.meshes[part.id],first)
  viewport.select(part.id);self.assertIs(viewport.meshes[part.id],first)
  part.size=[4,2,2];viewport.rebuild(scene)
  self.assertIsNot(viewport.meshes[part.id],first)
  part.enabled=False;viewport.rebuild(scene)
  self.assertNotIn(part.id,viewport.meshes)
  viewport.close()

if __name__=="__main__":unittest.main()
