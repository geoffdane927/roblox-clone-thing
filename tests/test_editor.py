import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest,time
from PySide6.QtWidgets import QApplication,QWidget,QDialog
from PySide6.QtCore import QEvent,Qt,Signal
from PySide6.QtGui import QKeyEvent
from unittest.mock import patch
from main import Editor
from engine.scene import SceneObject

class FakeViewport(QWidget):
 object_clicked=Signal(str)
 def rebuild(self,scene):self.scene=scene
 def select(self,object_id):self.selected=object_id
 def follow(self,position):self.camera_target=position
 def enter_first_person(self):self.first_person=True;self.camera_yaw=0.;self.camera_pitch=0.
 def exit_first_person(self):self.first_person=False
 def release_mouse_capture(self):self.mouse_released=True
 def set_first_person_camera(self,position,yaw,pitch):self.camera_target=position;self.camera_yaw=yaw;self.camera_pitch=pitch
 def update_positions(self,scene,object_ids):self.updated_ids=list(object_ids)
 def set_graphics_settings(self,settings):self.graphics_settings=dict(settings)

class EditorSmokeTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.app=QApplication.instance() or QApplication([])
 def setUp(self):
  self.viewport_patch=patch("main.SceneViewport",FakeViewport);self.viewport_patch.start()
  self.editor=Editor()
 def tearDown(self):
  self.editor.close()
  self.app.removeEventFilter(self.editor)
  self.app.processEvents()
  self.viewport_patch.stop()
 def test_default_scene_and_inserted_script_hierarchy(self):
  self.assertIn(self.editor.selected,self.editor.scene.objects)
  part=self.editor.scene.objects[self.editor.selected]
  script=self.editor.scene.add(SceneObject(name="Logic",kind="Script"),part.id)
  self.editor.refresh_all()
  self.assertEqual(script.parent_id,part.id)
  self.assertEqual(self.editor.tree.topLevelItem(0).childCount(),1)
 def test_duplicate_undo_redo_and_delete(self):
  original=self.editor.scene.objects[self.editor.selected]
  self.editor.duplicate_selected()
  duplicate=self.editor.scene.objects[self.editor.selected]
  self.assertEqual(duplicate.name,original.name+" Copy")
  self.editor.undo()
  self.assertNotIn(duplicate.id,self.editor.scene.objects)
  self.editor.redo()
  self.assertEqual(len([o for o in self.editor.scene.objects.values() if o.name.endswith("Copy")]),1)
  restored=next(o for o in self.editor.scene.objects.values() if o.name.endswith("Copy"))
  self.editor.select(restored.id)
  self.editor.delete_selected()
  self.assertEqual(self.editor.selected,self.editor.scene.root_id)
 def test_script_objects_only_expose_script_properties(self):
  parent=self.editor.scene.objects[self.editor.selected]
  script=self.editor.scene.add(SceneObject(name="Logic",kind="Script"),parent.id)
  self.editor.refresh_all();self.editor.select(script.id)
  self.assertTrue(self.editor.fields["name"].isEnabled())
  self.assertTrue(self.editor.fields["enabled"].isEnabled())
  self.assertFalse(self.editor.fields["x"].isEnabled())
  self.assertFalse(self.editor.fields["anchored"].isEnabled())
  self.assertFalse(self.editor.color_button.isEnabled())
 def test_property_edits_and_undo_restore_values(self):
  self.editor.fields["name"].setText("Renamed")
  self.editor.apply_properties()
  self.assertEqual(self.editor.scene.objects[self.editor.selected].name,"Renamed")
  self.editor.undo()
  self.assertEqual(self.editor.scene.objects[self.editor.selected].name,"Part")
 def test_script_and_trigger_edits_keep_separate_undo_steps(self):
  parent=self.editor.scene.objects[self.editor.selected]
  script=self.editor.scene.add(SceneObject(name="Logic",kind="Script",script="x=1"),parent.id)
  self.editor.refresh_all();self.editor.select(script.id)
  self.editor.script.setPlainText("x=2")
  self.editor.trigger.setCurrentText("Manual")
  self.editor.script.setPlainText("x=3")
  self.editor.undo()
  restored=self.editor.scene.objects[script.id]
  self.assertEqual(restored.run_on,"Manual")
  self.assertEqual(restored.script,"x=2")
 def test_unchanged_properties_do_not_create_undo_entry(self):
  before=len(self.editor.undo_stack)
  self.editor.apply_properties()
  self.assertEqual(len(self.editor.undo_stack),before)
 def test_play_stop_restores_edit_scene(self):
  before=set(self.editor.scene.objects)
  self.editor.start_test()
  self.assertTrue(self.editor.playing)
  self.assertIsNone(self.editor.floor)
  self.assertNotIn("PlayFloor",[o.name for o in self.editor.scene.objects.values()])
  self.assertIn(self.editor.player_id,self.editor.scene.objects)
  self.assertTrue(self.editor.viewport.first_person)
  self.editor.stop_test()
  self.assertFalse(self.editor.viewport.first_person)
  self.assertFalse(self.editor.playing)
  self.assertEqual(set(self.editor.scene.objects),before)
 def test_character_visuals_spawn_around_player_body(self):
  self.editor.start_test()
  for part,offset in self.editor.character_parts:
   expected=[self.editor.player.position[i]+offset[i] for i in range(3)]
   self.assertEqual(part.position,expected)
  self.editor.stop_test()
 def test_sprint_increases_horizontal_speed(self):
  self.editor.start_test();self.editor.keys={"W","SHIFT"}
  self.editor.last_tick=__import__("time").monotonic()-.05;self.editor._tick_impl()
  velocity=self.editor.physics.velocity[self.editor.player_id]
  self.assertAlmostEqual((velocity[0]**2+velocity[2]**2)**.5,14.,places=5)
  self.editor.stop_test()
 def test_viewport_click_dispatches_clicked_script_to_target_object(self):
  parent=self.editor.scene.objects[self.editor.selected]
  script=self.editor.scene.add(SceneObject(name="ClickLogic",kind="Script",run_on="Clicked",script="def on_click():\n print('clicked target')\n"),parent.id)
  self.editor.refresh_all();self.editor.start_test()
  self.editor.on_viewport_clicked(parent.id)
  self.assertIn("clicked target",self.editor.log.toPlainText())
  self.editor.stop_test()

 def test_clicking_item_picks_it_up_and_q_drops_it(self):
  item=self.editor.scene.objects[self.editor.selected];item.is_item=True;item.anchored=True
  self.editor.start_test();self.editor.on_viewport_clicked(item.id)
  self.assertEqual(self.editor.held_item_id,item.id);self.assertFalse(item.can_collide)
  self.assertTrue(self.editor.drop_held_item());self.assertIsNone(self.editor.held_item_id)
  self.assertTrue(item.can_collide);self.editor.stop_test()

 def test_mouse_yaw_changes_forward_movement_direction(self):
  self.editor.start_test();self.editor.viewport.camera_yaw=90.;self.editor.keys={"W"}
  self.editor.last_tick=__import__("time").monotonic()-.05;self.editor._tick_impl()
  velocity=self.editor.physics.velocity[self.editor.player_id]
  self.assertAlmostEqual(velocity[0],8.,places=5)
  self.assertAlmostEqual(velocity[2],0.,places=5)
  self.editor.stop_test()
 def test_play_movement_is_normalized_and_updates_only_moving_meshes(self):
  self.editor.start_test();self.editor.player.friction=0.;self.editor.keys={"W","D"};self.editor.last_tick=__import__("time").monotonic()-.05
  self.editor._tick_impl()
  velocity=self.editor.physics.velocity[self.editor.player_id]
  self.assertAlmostEqual((velocity[0]**2+velocity[2]**2)**.5,8.,places=5)
  self.assertAlmostEqual(velocity[2],-velocity[0],places=5)
  self.assertIn(self.editor.player_id,self.editor.viewport.updated_ids)
  self.editor.stop_test()
 def test_space_key_dispatches_keypressed_script(self):
  parent=self.editor.scene.objects[self.editor.selected]
  self.editor.scene.add(SceneObject(name="KeyLogic",kind="Script",run_on="KeyPressed",script="def on_key(key):\n print('key:', key)\n"),parent.id)
  self.editor.refresh_all();self.editor.start_test()
  event=QKeyEvent(QEvent.KeyPress,Qt.Key_Space,Qt.NoModifier)
  self.app.sendEvent(self.editor.viewport,event)
  self.assertIn("key: SPACE",self.editor.log.toPlainText())
  self.editor.stop_test()
 def test_runtime_script_updates_explorer_and_locks_properties(self):
  parent=self.editor.scene.objects[self.editor.selected]
  self.editor.scene.add(SceneObject(name="Rename",kind="Script",run_on="Start",script="def on_start():\n Main.Name='RuntimeName'\n"),parent.id)
  self.editor.refresh_all();self.editor.start_test()
  self.assertFalse(self.editor.fields["x"].isEnabled())
  deadline=time.monotonic()+1.
  while time.monotonic()<deadline:
   self.app.processEvents()
   names=[self.editor.tree.topLevelItem(0).child(i).text(0) for i in range(self.editor.tree.topLevelItem(0).childCount())]
   if "RuntimeName" in names:break
   time.sleep(.005)
  self.assertEqual(parent.name,"RuntimeName")
  self.assertIn("RuntimeName",names)
  self.editor.stop_test()
 def test_explorer_build_handles_deep_hierarchies(self):
  parent=self.editor.scene.root_id
  for i in range(1200):
   obj=self.editor.scene.add(SceneObject(name="Node"+str(i),kind="Script"),parent)
   parent=obj.id
  self.editor.refresh_all()
  self.assertEqual(self.editor.tree.topLevelItem(0).childCount(),2)
  node=self.editor.tree.topLevelItem(0).child(1)
  for _ in range(1199):node=node.child(0)
  self.assertEqual(node.text(0),"Node1199")


 def test_test_menu_keeps_ground_option_available_outside_play(self):
  self.assertTrue(self.editor.test_menu.isEnabled())
  self.assertFalse(self.editor.graphics_action.isEnabled())
  self.editor.ground_action.setChecked(True)
  self.assertTrue(self.editor.spawn_default_ground)
  self.editor.start_test()
  self.assertIsNotNone(self.editor.floor)
  self.assertTrue(self.editor.graphics_action.isEnabled())
  self.editor.stop_test()
  self.assertFalse(self.editor.graphics_action.isEnabled())
  self.editor.ground_action.setChecked(False)
  self.editor.start_test()
  self.assertIsNone(self.editor.floor)
  self.editor.stop_test()
 def test_graphics_settings_are_applied_to_viewport_and_frame_timer(self):
  self.editor.start_test()
  self.editor.apply_graphics_settings({"render_distance":400,"lighting":False,"grid":False,"fps":30})
  self.assertEqual(self.editor.viewport.graphics_settings["render_distance"],400)
  self.assertFalse(self.editor.viewport.graphics_settings["lighting"])
  self.assertNotIn("grid",self.editor.viewport.graphics_settings)
  self.assertEqual(self.editor.timer.interval(),33)
  self.editor.stop_test()
 def test_load_game_from_file_replaces_scene_then_enters_test(self):
  import tempfile,os
  from engine.project_file import save_project
  loaded=SceneObject(name="LoadedPart")
  game_scene=__import__("engine.scene",fromlist=["Scene"]).Scene()
  game_scene.add(loaded)
  with tempfile.TemporaryDirectory() as folder:
   path=os.path.join(folder,"saved_game.rbxpy");save_project(path,game_scene)
   with patch("main.QFileDialog.getOpenFileName",return_value=(path,"")):
    self.editor.load_game_file()
   self.assertTrue(self.editor.playing)
   self.assertIn(loaded.id,self.editor.scene.objects)
   self.editor.stop_test()
   self.assertIn(loaded.id,self.editor.scene.objects)


 def test_graphics_settings_are_clamped_and_invalid_fps_defaults(self):
  self.editor.apply_graphics_settings({"render_distance":1,"lighting":False,"grid":True,"fps":75})
  self.assertEqual(self.editor.graphics_settings["render_distance"],25)
  self.assertEqual(self.editor.graphics_settings["fps"],60)
  self.assertEqual(self.editor.timer.interval(),17)
  self.editor.apply_graphics_settings({"render_distance":5000,"fps":120})
  self.assertEqual(self.editor.graphics_settings["render_distance"],2000)
  self.assertEqual(self.editor.timer.interval(),8)


 def test_jump_buffer_fires_on_ground_contact(self):
  self.editor.start_test();self.editor.physics.grounded.add(self.editor.player_id);self.editor.jump_buffer=.12
  self.editor.last_tick=time.monotonic()-.016;self.editor._tick_impl()
  self.assertGreater(self.editor.physics.velocity[self.editor.player_id][1],9.)
  self.assertEqual(self.editor.jump_buffer,0.)
  self.editor.stop_test()
 def test_coyote_time_allows_jump_after_leaving_ground(self):
  self.editor.start_test();self.editor.physics.grounded.discard(self.editor.player_id)
  self.editor.coyote_timer=.12;self.editor.jump_buffer=.12
  self.editor.last_tick=time.monotonic()-.016;self.editor._tick_impl()
  self.assertGreater(self.editor.physics.velocity[self.editor.player_id][1],9.)
  self.assertEqual(self.editor.coyote_timer,0.)
  self.editor.stop_test()


 def test_joint_dialog_creates_constraint_between_two_parts(self):
  first=self.editor.scene.objects[self.editor.selected]
  second=self.editor.scene.add(SceneObject(name="Second",position=[6,0,0],anchored=False))
  self.editor.refresh_all();self.editor.select(first.id)
  with patch("main.QDialog.exec",return_value=QDialog.Accepted):
   self.editor.add_constraint_dialog()
  joint=self.editor.scene.objects[self.editor.selected]
  self.assertEqual(joint.kind,"Hinge")
  self.assertEqual(joint.parent_id,first.id)
  self.assertEqual(joint.connected_to,second.id)
 def test_double_clicking_constraint_opens_configuration_in_edit_mode(self):
  first=self.editor.scene.objects[self.editor.selected]
  second=self.editor.scene.add(SceneObject(name="Second"))
  joint=self.editor.scene.add(SceneObject(kind="Rope",connected_to=second.id),first.id)
  with patch.object(self.editor,"edit_constraint") as edit:
   item=__import__("PySide6.QtWidgets",fromlist=["QTreeWidgetItem"]).QTreeWidgetItem(["Rope","Rope"])
   item.setData(0,Qt.UserRole,joint.id)
   self.editor.on_tree_double_click(item,0)
   edit.assert_called_once_with(joint.id)


 def test_local_attachment_transform_is_inverse_of_physics_rotation(self):
  rotation=[31.,-47.,82.];vector=[1.25,-2.5,.75]
  local=self.editor._world_to_local(rotation,vector)
  world=__import__("engine.physics",fromlist=["PhysicsWorld"]).PhysicsWorld._rotate_offset(rotation,local)
  for actual,expected in zip(world,vector):self.assertAlmostEqual(actual,expected,places=6)


 def test_duplicate_assembly_remaps_internal_joint_endpoints(self):
  root=self.editor.scene.objects[self.editor.selected]
  root.name="Assembly"
  child=self.editor.scene.add(SceneObject(name="Child",position=[3,0,0]),root.id)
  joint=self.editor.scene.add(SceneObject(kind="Rope",connected_to=child.id,length=3.),root.id)
  self.editor.duplicate_selected()
  clone_root=self.editor.scene.objects[self.editor.selected]
  clone_ids=self.editor.scene.descendants(clone_root.id)
  clone_joint=next(self.editor.scene.objects[oid] for oid in clone_ids if self.editor.scene.objects[oid].kind=="Rope")
  clone_child=self.editor.scene.objects[clone_joint.connected_to]
  self.assertNotEqual(clone_child.id,child.id)
  self.assertEqual(clone_child.parent_id,clone_root.id)

 def test_player_recovers_after_falling_below_safety_boundary(self):
  self.editor.start_test()
  player=self.editor.scene.objects[self.editor.player_id]
  player.position[1]=-501.
  self.editor.last_tick=time.monotonic()-.016
  self.editor._tick_impl()
  self.assertGreater(player.position[1],self.editor.spawn_position[1]-1.)
  self.assertIn("fell below the safety boundary",self.editor.log.toPlainText())
  self.editor.stop_test()


if __name__=="__main__":unittest.main()
