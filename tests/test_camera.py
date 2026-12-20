import unittest
from engine.camera import camera_forward,camera_right,camera_up,camera_relative_position


class CameraBasisTests(unittest.TestCase):
 def test_forward_direction_at_cardinal_yaws(self):
  expected={
   0:(0,0,-1),
   90:(1,0,0),
   180:(0,0,1),
   270:(-1,0,0),
  }
  for yaw,want in expected.items():
   got=camera_forward(yaw,0)
   for actual,target in zip(got,want):self.assertAlmostEqual(actual,target,places=7)

 def test_pitch_changes_vertical_forward_component(self):
  forward=camera_forward(0,30)
  self.assertAlmostEqual(forward[0],0,places=7)
  self.assertAlmostEqual(forward[1],.5,places=7)
  self.assertAlmostEqual(forward[2],-(3**.5)/2,places=7)

 def test_held_item_position_translates_exactly_with_player(self):
  first=camera_relative_position((2,4,6),90,15)
  delta=(7,-3,5)
  second=camera_relative_position(tuple((2,4,6)[i]+delta[i] for i in range(3)),90,15)
  for i in range(3):self.assertAlmostEqual(second[i]-first[i],delta[i],places=7)

 def test_camera_basis_is_orthonormal(self):
  for yaw in (0,37,90,180,271):
   right=camera_right(yaw);forward=camera_forward(yaw,23);up=camera_up(yaw,23)
   dot=lambda a,b:sum(x*y for x,y in zip(a,b))
   self.assertAlmostEqual(dot(right,forward),0,places=7)
   self.assertAlmostEqual(dot(right,up),0,places=7)
   self.assertAlmostEqual(dot(forward,up),0,places=7)
   for axis in (right,forward,up):self.assertAlmostEqual(dot(axis,axis),1,places=7)


if __name__=="__main__":unittest.main()
