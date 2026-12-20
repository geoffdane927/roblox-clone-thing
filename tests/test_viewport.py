import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QVector3D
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


 def test_graphics_settings_control_culling_and_lighting_without_grid(self):
  viewport=SceneViewport();scene=Scene();near=scene.add(SceneObject(name="Near"));far=scene.add(SceneObject(name="Far",position=[500,0,0]))
  viewport.set_graphics_settings({"render_distance":100,"lighting":False,"grid":False})
  viewport.rebuild(scene)
  self.assertTrue(viewport.meshes[near.id].visible())
  self.assertFalse(viewport.meshes[far.id].visible())
  self.assertNotIn("grid",viewport.graphics_settings)
  self.assertFalse(hasattr(viewport,"grid"))
  self.assertFalse(viewport.graphics_settings["lighting"])
  viewport.set_graphics_settings({"anti_aliasing":False,"quality":"Ultra"})
  self.assertFalse(viewport.graphics_settings["anti_aliasing"])
  self.assertEqual(viewport.graphics_settings["quality"],"Ultra")
  viewport.set_graphics_settings({"quality":"not-a-quality"})
  self.assertEqual(viewport.graphics_settings["quality"],"High")
  viewport.follow([450,0,0])
  self.assertTrue(viewport.meshes[far.id].visible())
  self.assertFalse(viewport.meshes[near.id].visible())
  viewport.close()


 def test_first_person_camera_tracks_eye_position_and_clamps_pitch(self):
  viewport=SceneViewport()
  viewport.enter_first_person()
  viewport.set_first_person_camera([1,2,3],90,120)
  self.assertTrue(viewport.first_person)
  self.assertEqual(viewport.camera_yaw,90)
  self.assertEqual(viewport.camera_pitch,85)
  self.assertEqual(viewport._fp_position,(1.0,2.0,3.0))
  center=viewport.opts["center"]
  self.assertEqual((center.x(),center.y(),center.z()),(1.0,2.0,3.0))
  viewport.exit_first_person()
  self.assertFalse(viewport.first_person)
  viewport.close()

 def test_first_person_does_not_grab_mouse_and_menus_can_keep_input(self):
  viewport=SceneViewport()
  viewport.enter_first_person()
  self.assertTrue(viewport.first_person)
  self.assertTrue(viewport.hasMouseTracking())
  self.assertTrue(viewport._mouse_look_active)
  self.assertIsNot(viewport.mouseGrabber(),viewport)
  viewport.release_mouse_capture()
  self.assertFalse(viewport._mouse_look_active)
  viewport.exit_first_person()
  viewport.close()

 def test_fully_transparent_colliders_are_not_rendered(self):
  viewport=SceneViewport();scene=Scene()
  # Play mode uses an invisible, collidable root body. It must remain in the
  # scene for physics but must not write invisible fragments into the depth buffer.
  player=scene.add(SceneObject(name="Player",transparency=1.0,anchored=False))
  viewport.rebuild(scene)
  self.assertIn(player.id,scene.objects)
  self.assertNotIn(player.id,viewport.meshes)
  visible=scene.add(SceneObject(name="Visible",transparency=.5))
  viewport.rebuild(scene)
  self.assertIn(visible.id,viewport.meshes)
  viewport.close()

 def test_first_person_hides_player_collision_body_even_when_selected(self):
  viewport=SceneViewport();scene=Scene()
  player=scene.add(SceneObject(name="Player",transparency=0.0,anchored=False))
  viewport.rebuild(scene)
  self.assertIn(player.id,viewport.meshes)
  viewport.enter_first_person([player.id])
  self.assertFalse(viewport.meshes[player.id].isVisible())
  viewport.select(player.id)
  self.assertFalse(viewport.meshes[player.id].isVisible())
  viewport.exit_first_person()
  self.assertTrue(viewport.meshes[player.id].isVisible())
  viewport.close()

 def test_first_person_hides_local_character_and_restores_it_on_exit(self):
  viewport=SceneViewport();scene=Scene()
  player=scene.add(SceneObject(name="Player",transparency=1.0))
  torso=scene.add(SceneObject(name="Torso",parent_id=player.id))
  viewport.rebuild(scene)
  self.assertTrue(viewport.meshes[torso.id].visible())
  viewport.enter_first_person([torso.id])
  self.assertFalse(viewport.meshes[torso.id].visible())
  viewport.exit_first_person()
  self.assertTrue(viewport.meshes[torso.id].visible())
  viewport.close()

 def test_editor_camera_uses_world_y_as_vertical_axis(self):
  viewport=SceneViewport()
  matrix=viewport.viewMatrix()
  world_up=matrix.mapVector(QVector3D(0,1,0))
  world_forward=matrix.mapVector(QVector3D(0,0,-1))
  self.assertGreater(world_up.y(),0.0)
  self.assertGreater(abs(world_up.y()),abs(world_up.x()))
  self.assertGreater(abs(world_up.y()),abs(world_up.z()))
  viewport.close()

 def test_first_person_raycast_hits_centered_part_and_nearest_target(self):
  viewport=SceneViewport();viewport.resize(320,240)
  scene=Scene()
  far=scene.add(SceneObject(name="Far",position=[0,0,-12],size=[4,4,1]))
  near=scene.add(SceneObject(name="Near",position=[0,0,-6],size=[2,2,1]))
  viewport.rebuild(scene);viewport.enter_first_person()
  viewport.set_first_person_camera([0,0,0],0,0)
  self.assertEqual(viewport.raycast(160,120),near.id)
  viewport.exit_first_person();viewport.close()

 def test_first_person_click_always_emits_global_click_even_on_empty_sky(self):
  viewport=SceneViewport();viewport.resize(320,240);scene=Scene()
  viewport.rebuild(scene);viewport.enter_first_person();viewport.set_first_person_camera([0,0,0],0,0)
  clicks=[];viewport.global_clicked.connect(lambda:clicks.append(True))
  target=viewport.handle_game_click()
  self.assertIsNone(target)
  self.assertEqual(clicks,[True])
  viewport.exit_first_person();viewport.close()

 def test_first_person_center_ray_tracks_positive_x_at_ninety_degree_yaw(self):
  viewport=SceneViewport();viewport.resize(320,240);scene=Scene()
  target=scene.add(SceneObject(name="EastTarget",position=[8,0,0],size=[3,3,3]))
  scene.add(SceneObject(name="NorthTarget",position=[0,0,-8],size=[3,3,3]))
  viewport.rebuild(scene);viewport.enter_first_person();viewport.set_first_person_camera([0,0,0],90,0)
  self.assertEqual(viewport.raycast(160,120),target.id)
  viewport.exit_first_person();viewport.close()

 def test_first_person_raycast_ignores_hidden_avatar_meshes(self):
  viewport=SceneViewport();viewport.resize(320,240);scene=Scene()
  avatar=scene.add(SceneObject(name="Torso",position=[0,0,-3],size=[2,2,1],can_collide=False))
  target=scene.add(SceneObject(name="Target",position=[0,0,-8],size=[3,3,1]))
  viewport.rebuild(scene);viewport.enter_first_person([avatar.id]);viewport.set_first_person_camera([0,0,0],0,0)
  self.assertEqual(viewport.raycast(160,120),target.id)
  viewport.exit_first_person();viewport.close()

 def test_first_person_raycast_respects_object_rotation(self):
  viewport=SceneViewport();viewport.resize(320,240)
  scene=Scene()
  part=scene.add(SceneObject(name="Rotated",position=[0,0,-8],size=[4,1,1],rotation=[0,45,0]))
  viewport.rebuild(scene);viewport.enter_first_person()
  viewport.set_first_person_camera([0,0,0],0,0)
  self.assertEqual(viewport.raycast(160,120),part.id)
  viewport.exit_first_person();viewport.close()

 def test_constraint_guides_render_and_update_with_scene(self):
  viewport=SceneViewport();scene=Scene()
  a=scene.add(SceneObject(name="Anchor",position=[0,0,0]))
  b=scene.add(SceneObject(name="Body",position=[5,0,0]))
  rope=scene.add(SceneObject(kind="Rope",connected_to=b.id,length=5.),a.id)
  viewport.rebuild(scene)
  self.assertIn(rope.id,viewport.constraint_items)
  first=viewport.constraint_items[rope.id]
  rope.kind="Spring";viewport.update_positions(scene,[a.id,b.id])
  self.assertIs(viewport.constraint_items[rope.id],first)
  scene.remove(rope.id);viewport.rebuild(scene)
  self.assertNotIn(rope.id,viewport.constraint_items)
  viewport.close()

if __name__=="__main__":unittest.main()
