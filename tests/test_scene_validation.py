import unittest
from engine.scene import Scene,SceneObject
class SceneValidationTests(unittest.TestCase):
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
if __name__=="__main__":unittest.main()
