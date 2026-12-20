import unittest
from engine.scene import Scene,SceneObject
class SceneValidationTests(unittest.TestCase):
 def test_non_boolean_flags_use_safe_defaults(self):
  o=SceneObject(anchored="false",can_collide=0,enabled=None)
  self.assertTrue(o.anchored);self.assertTrue(o.can_collide);self.assertTrue(o.enabled)
 def test_invalid_vector_is_rejected(self):
  with self.assertRaises(ValueError):SceneObject(position=[0,float("nan"),0])
 def test_size_is_clamped_positive(self):
  self.assertEqual(SceneObject(size=[0,-4,2]).size,[.02,.02,2.])
 def test_colors_and_physics_values_are_clamped(self):
  o=SceneObject(color=[2,-1,.5],mass=-5,restitution=2,transparency=-2)
  self.assertEqual(o.color,[1.,0.,.5]);self.assertEqual(o.mass,.001);self.assertEqual(o.restitution,1.);self.assertEqual(o.transparency,0.)
 def test_duplicate_ids_are_ignored(self):
  d={"objects":[{"id":"workspace","kind":"Workspace"},{"id":"same","kind":"Part","name":"first","parent_id":"workspace"},{"id":"same","kind":"Part","name":"second","parent_id":"workspace"}]}
  s=Scene.from_dict(d);self.assertEqual(s.objects["same"].name,"first")
 def test_parent_cycle_is_broken(self):
  d={"objects":[{"id":"workspace","kind":"Workspace"},{"id":"a","kind":"Part","parent_id":"b"},{"id":"b","kind":"Part","parent_id":"a"}]}
  s=Scene.from_dict(d);self.assertNotEqual(s.objects["a"].parent_id,"b")
 def test_recursive_delete_handles_hierarchy(self):
  s=Scene();a=s.add(SceneObject(name="A"));b=s.add(SceneObject(name="B"),a.id);c=s.add(SceneObject(name="C"),b.id)
  s.remove(a.id);self.assertNotIn(b.id,s.objects);self.assertNotIn(c.id,s.objects)
 def test_name_is_trimmed_and_bounded(self):
  o=SceneObject(name="  "+("x"*400)+"  ")
  self.assertEqual(len(o.name),256);self.assertEqual(o.name[0],"x")
 def test_invalid_parent_is_repaired(self):
  s=Scene.from_dict({"objects":[{"id":"child","kind":"Part","parent_id":"missing"}]})
  self.assertEqual(s.objects["child"].parent_id,s.root_id)
 def test_invalid_object_rows_are_skipped(self):
  s=Scene.from_dict({"objects":[None,[],{"id":"ok","kind":"Part"}]})
  self.assertIn("ok",s.objects);self.assertEqual(len(s.objects),2)
 def test_unhashable_parent_reference_is_repaired(self):
  s=Scene.from_dict({"objects":[{"id":"child","kind":"Part","parent_id":["not","an","id"]}]})
  self.assertEqual(s.objects["child"].parent_id,s.root_id)
 def test_invalid_object_id_is_skipped(self):
  s=Scene.from_dict({"objects":[{"id":["bad"],"kind":"Part"},{"id":"good","kind":"Part"}]})
  self.assertIn("good",s.objects);self.assertEqual(len(s.objects),2)
 def test_invalid_delete_identifiers_are_ignored(self):
  s=Scene();part=s.add(SceneObject(name="Safe"))
  s.remove(["not","an","id"])
  self.assertIn(part.id,s.objects)
 def test_deep_parent_chain_deserializes_and_deletes(self):
  rows=[];parent="workspace"
  for i in range(5000):
   oid="node"+str(i);rows.append({"id":oid,"kind":"Script","parent_id":parent});parent=oid
  s=Scene.from_dict({"objects":rows})
  self.assertEqual(len(s.descendants("node0")),4999)
  s.remove("node0")
  self.assertEqual(len(s.objects),1)
 def test_oversized_scene_is_rejected(self):
  with self.assertRaises(ValueError):Scene.from_dict({"objects":[{}]*50001})

 def test_joint_properties_are_normalized(self):
  joint=SceneObject(kind="Spring",connected_to="part-b",axis=[0,0,0],length=-4,stiffness=1e9,damping=-1,motor_speed=9999,lower_limit=50,upper_limit=-50)
  self.assertEqual(joint.axis,[0.,1.,0.])
  self.assertEqual(joint.length,0.)
  self.assertEqual(joint.stiffness,1e7)
  self.assertEqual(joint.damping,0.)
  self.assertEqual(joint.motor_speed,3600.)
  self.assertEqual((joint.lower_limit,joint.upper_limit),(-50.,50.))
 def test_constraint_with_missing_endpoint_is_removed_on_load(self):
  data={"objects":[{"id":"workspace","kind":"Workspace"},{"id":"a","kind":"Part","parent_id":"workspace"},{"id":"j","kind":"Rope","parent_id":"a","connected_to":"missing"}]}
  scene=Scene.from_dict(data)
  self.assertNotIn("j",scene.objects)
 def test_constraint_with_non_physical_endpoint_is_removed_on_load(self):
  data={"objects":[{"id":"workspace","kind":"Workspace"},{"id":"a","kind":"Part","parent_id":"workspace"},{"id":"script","kind":"Script","parent_id":"workspace"},{"id":"j","kind":"Hinge","parent_id":"a","connected_to":"script"}]}
  scene=Scene.from_dict(data)
  self.assertNotIn("j",scene.objects)


 def test_deleting_endpoint_cascades_to_constraint_scripts(self):
  scene=Scene();a=scene.add(SceneObject());b=scene.add(SceneObject())
  joint=scene.add(SceneObject(kind="Hinge",connected_to=b.id),a.id)
  script=scene.add(SceneObject(kind="Script"),joint.id)
  scene.remove(b.id)
  self.assertNotIn(joint.id,scene.objects);self.assertNotIn(script.id,scene.objects)
 def test_invalid_constraint_load_cascades_to_child_scripts(self):
  data={"objects":[{"id":"workspace","kind":"Workspace"},{"id":"a","kind":"Part","parent_id":"workspace"},{"id":"j","kind":"Rope","parent_id":"a","connected_to":"missing"},{"id":"s","kind":"Script","parent_id":"j"}]}
  scene=Scene.from_dict(data)
  self.assertNotIn("j",scene.objects);self.assertNotIn("s",scene.objects)

if __name__=="__main__":unittest.main()
