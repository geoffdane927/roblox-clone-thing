import unittest
from engine.scene import Scene,SceneObject
from engine.physics import PhysicsWorld

class PhysicsTests(unittest.TestCase):
 def test_falling_body_lands_on_floor(self):
  scene=Scene()
  scene.add(SceneObject(name="Floor",position=[0,-1,0],size=[20,1,20],anchored=True))
  body=scene.add(SceneObject(name="Player",position=[0,3,0],size=[1,2,1],anchored=False))
  world=PhysicsWorld(scene)
  for _ in range(180):world.step(1/60)
  self.assertAlmostEqual(body.position[1],1.0,places=2)
  self.assertIn(body.id,world.grounded)
 def test_anchored_body_does_not_fall(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,4,0],anchored=True));world=PhysicsWorld(scene)
  for _ in range(60):world.step(1/60)
  self.assertEqual(body.position,[0.,4.,0.])
 def test_gravity_scale_zero_falls_not(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,4,0],anchored=False,gravity_scale=0));world=PhysicsWorld(scene)
  for _ in range(60):world.step(1/60)
  self.assertAlmostEqual(body.position[1],4.,places=5)
if __name__=="__main__":unittest.main()
