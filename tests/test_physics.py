import unittest,math
from engine.scene import Scene,SceneObject
from engine.physics import PhysicsWorld

class PhysicsTests(unittest.TestCase):
 def test_projectile_does_not_collide_with_its_owner(self):
  scene=Scene()
  player=scene.add(SceneObject(name="Player",position=[0,0,0],size=[1.2,2.6,1.2],anchored=False))
  projectile=scene.add(SceneObject(name="Projectile",kind="Sphere",position=[0,0,0],size=[.5,.5,.5],anchored=False,is_projectile=True,owner_id=player.id))
  world=PhysicsWorld(scene);world.step(1/60)
  self.assertNotIn(frozenset((player.id,projectile.id)),world.contacts)

 def test_falling_body_lands_on_floor(self):
  scene=Scene();scene.add(SceneObject(name="Floor",position=[0,-1,0],size=[20,1,20],anchored=True))
  body=scene.add(SceneObject(name="Player",position=[0,3,0],size=[1,2,1],anchored=False))
  world=PhysicsWorld(scene)
  for _ in range(180):world.step(1/60)
  self.assertAlmostEqual(body.position[1],0.5,places=2);self.assertIn(body.id,world.grounded)
 def test_ground_friction_reduces_horizontal_velocity(self):
  scene=Scene();scene.add(SceneObject(name="Floor",position=[0,-1,0],size=[20,1,20],anchored=True))
  body=scene.add(SceneObject(name="Slider",position=[0,0,0],size=[1,1,1],anchored=False,friction=.8))
  world=PhysicsWorld(scene);world.set_velocity(body.id,[5,0,0]);world.step(1/60)
  self.assertIn(body.id,world.grounded)
  self.assertLess(world.velocity[body.id][0],5.)
 def test_restitution_bounces_body_upward(self):
  scene=Scene();scene.add(SceneObject(name="Floor",position=[0,-1,0],size=[20,1,20],anchored=True))
  body=scene.add(SceneObject(name="Bouncer",position=[0,.5,0],size=[1,1,1],anchored=False,restitution=.5))
  world=PhysicsWorld(scene);world.set_velocity(body.id,[0,-10,0]);world.step(.1)
  self.assertGreater(world.velocity[body.id][1],0.)
  self.assertGreaterEqual(body.position[1],-1e-6)
 def test_anchored_body_does_not_fall(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,4,0],anchored=True));world=PhysicsWorld(scene)
  for _ in range(60):world.step(1/60)
  self.assertEqual(body.position,[0.,4.,0.])
 def test_zero_gravity_body_stays_in_place(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,4,0],anchored=False,gravity_scale=0));world=PhysicsWorld(scene)
  for _ in range(60):world.step(1/60)
  self.assertAlmostEqual(body.position[1],4.,places=5)
 def test_side_collision_stops_fast_body(self):
  scene=Scene();scene.add(SceneObject(name="Wall",position=[2,0,0],size=[1,10,10],anchored=True))
  body=scene.add(SceneObject(name="Mover",position=[0,0,0],size=[1,1,1],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene);world.set_velocity(body.id,[30,0,0]);world.step(.1)
  self.assertLessEqual(body.position[0],1.001);self.assertAlmostEqual(world.velocity[body.id][0],0.)
 def test_non_collidable_part_is_ignored(self):
  scene=Scene();scene.add(SceneObject(name="Ghost",position=[0,-1,0],size=[20,1,20],anchored=True,can_collide=False))
  body=scene.add(SceneObject(position=[0,1,0],anchored=False));world=PhysicsWorld(scene)
  for _ in range(60):world.step(1/60)
  self.assertLess(body.position[1],-1.)
 def test_non_collidable_dynamic_body_still_falls(self):
  scene=Scene();body=scene.add(SceneObject(name="Ghost",position=[0,3,0],anchored=False,can_collide=False))
  world=PhysicsWorld(scene)
  for _ in range(30):world.step(1/60)
  self.assertLess(body.position[1],3.)
 def test_invalid_dt_is_ignored(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,1,0],anchored=False));world=PhysicsWorld(scene)
  world.step(float("nan"));world.step(-1);world.step(None);self.assertEqual(body.position,[0.,1.,0.])
 def test_velocity_validation(self):
  world=PhysicsWorld(Scene())
  with self.assertRaises(ValueError):world.set_velocity("missing",[1,2])
  with self.assertRaises(ValueError):world.set_velocity([], [1,2,3])
  with self.assertRaises(ValueError):world.set_velocity("missing",[1,float("inf"),3])
  with self.assertRaises(ValueError):world.set_velocity("missing",None)
 def test_removed_body_state_is_pruned(self):
  scene=Scene();body=scene.add(SceneObject(anchored=False))
  world=PhysicsWorld(scene);world.set_velocity(body.id,[1,0,0]);world.grounded.add(body.id)
  scene.remove(body.id);world.step(1/60)
  self.assertNotIn(body.id,world.velocity);self.assertNotIn(body.id,world.grounded)
 def test_invalid_gravity_is_rejected(self):
  with self.assertRaises(ValueError):PhysicsWorld(Scene(),gravity=(0,float("nan"),0))
  with self.assertRaises(ValueError):PhysicsWorld(Scene(),gravity=(0,1))
  with self.assertRaises(ValueError):PhysicsWorld(Scene(),gravity=None)
 def test_body_spawned_overlapping_floor_is_resolved(self):
  scene=Scene();scene.add(SceneObject(name="Floor",position=[0,0,0],size=[10,1,10],anchored=True))
  body=scene.add(SceneObject(name="Player",position=[0,.2,0],size=[1,2,1],anchored=False))
  world=PhysicsWorld(scene);world.step(1/60)
  self.assertGreaterEqual(body.position[1],1.49)
 def test_thin_wall_cannot_be_tunnelled_through(self):
  scene=Scene();scene.add(SceneObject(name="Wall",position=[2,0,0],size=[.1,10,10],anchored=True))
  body=scene.add(SceneObject(name="Fast",position=[0,0,0],size=[.2,.2,.2],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene);world.set_velocity(body.id,[10000,0,0]);world.step(.1)
  self.assertLessEqual(body.position[0],1.951)

 def test_position_verlet_integrates_constant_acceleration(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=1))
  world=PhysicsWorld(scene,gravity=(0,-10,0));world.step(.1)
  self.assertAlmostEqual(body.position[1],99.95,places=6)
  self.assertAlmostEqual(world.velocity[body.id][1],-1.,places=6)
 def test_position_verlet_handles_variable_frame_steps(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,10,0],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[5,0,0])
  world.step(.05);world.step(.1)
  self.assertAlmostEqual(body.position[0],.75,places=5)
  self.assertAlmostEqual(world.velocity[body.id][0],5.,places=5)
 def test_force_uses_mass_and_is_consumed_after_step(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0,mass=2))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.apply_force(body.id,[10,0,0]);world.step(.1)
  self.assertAlmostEqual(body.position[0],.025,places=6)
  self.assertAlmostEqual(world.velocity[body.id][0],.5,places=6)
  world.step(.1)
  self.assertAlmostEqual(body.position[0],.075,places=6)
 def test_impulse_uses_mass(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0,mass=4))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.apply_impulse(body.id,[8,0,0]);world.step(.1)
  self.assertAlmostEqual(world.velocity[body.id][0],2.,places=6)
 def test_force_validation_and_inactive_state_cleanup(self):
  scene=Scene();body=scene.add(SceneObject(anchored=False));world=PhysicsWorld(scene)
  with self.assertRaises(ValueError):world.apply_force(body.id,[1,float("nan"),0])
  world.apply_force(body.id,[1,0,0]);world.step(.01)
  self.assertNotIn(body.id,world.forces)
  scene.remove(body.id);world.step(.01)
  self.assertNotIn(body.id,world.previous_position)


 def test_external_teleport_does_not_create_artificial_velocity(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[1,0,0])
  world.step(.1);body.position=[50,100,0];world.step(.1)
  self.assertAlmostEqual(body.position[0],50.1,places=5)
  self.assertAlmostEqual(world.velocity[body.id][0],1.,places=5)


 def test_force_is_applied_across_every_substep(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0,mass=2))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[100,0,0])
  world.apply_force(body.id,[10,0,0]);world.step(.1)
  self.assertAlmostEqual(body.position[0],10.025,places=4)
  self.assertAlmostEqual(world.velocity[body.id][0],100.5,places=4)
 def test_teleport_history_is_pruned_when_body_is_removed(self):
  scene=Scene();body=scene.add(SceneObject(anchored=False));world=PhysicsWorld(scene,gravity=(0,0,0))
  world.step(.01);self.assertIn(body.id,world.last_position)
  scene.remove(body.id);world.step(.01)
  self.assertNotIn(body.id,world.last_position)


 def test_rope_prevents_stretching_beyond_maximum_length(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[10,100,0],anchored=False,gravity_scale=0))
  rope=SceneObject(name="Rope",kind="Rope",connected_to=body.id,length=5.)
  scene.add(rope,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(1/60)
  distance=abs(body.position[0]-anchor.position[0])
  self.assertLessEqual(distance,5.0001)
 def test_rope_remains_slack_below_maximum_length(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[3,100,0],anchored=False,gravity_scale=0))
  scene.add(SceneObject(kind="Rope",connected_to=body.id,length=5.),anchor.id)
  PhysicsWorld(scene,gravity=(0,0,0)).step(1/60)
  self.assertAlmostEqual(body.position[0],3.,places=5)
 def test_spring_is_compliant_and_pulls_toward_rest_length(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[10,100,0],anchored=False,gravity_scale=0))
  spring=SceneObject(kind="Spring",connected_to=body.id,length=5.,stiffness=100.,damping=0.)
  scene.add(spring,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(.1)
  self.assertLess(world.velocity[body.id][0],0.)
  world.step(.1)
  self.assertGreater(body.position[0],5.)
  self.assertLess(body.position[0],10.)
 def test_hinge_keeps_attachment_points_together(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[4,100,0],anchored=False,gravity_scale=0))
  joint=SceneObject(kind="Hinge",connected_to=body.id,attachment_a=[1,0,0],attachment_b=[-1,0,0])
  scene.add(joint,anchor.id);PhysicsWorld(scene,gravity=(0,0,0)).step(1/60)
  world=PhysicsWorld(scene,gravity=(0,0,0));pa=world._anchor(anchor,joint.attachment_a);pb=world._anchor(body,joint.attachment_b)
  self.assertLess(math.dist(pa,pb),1e-4)
 def test_motor_drives_attached_body_rotation(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[2,100,0],anchored=False,gravity_scale=0))
  motor=SceneObject(kind="Motor",connected_to=body.id,motor_enabled=True,motor_speed=90.,max_torque=1e9,axis=[0,1,0])
  scene.add(motor,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(.1)
  self.assertGreater(body.rotation[1],0.)
 def test_disabled_joint_does_not_move_connected_bodies(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[10,100,0],anchored=False,gravity_scale=0))
  scene.add(SceneObject(kind="Rope",connected_to=body.id,length=2.,enabled=False),anchor.id)
  PhysicsWorld(scene,gravity=(0,0,0)).step(.1)
  self.assertAlmostEqual(body.position[0],10.,places=5)
 def test_joint_endpoint_deletion_removes_constraint(self):
  scene=Scene();a=scene.add(SceneObject());b=scene.add(SceneObject())
  joint=scene.add(SceneObject(kind="Spring",connected_to=b.id),a.id)
  scene.remove(b.id)
  self.assertNotIn(joint.id,scene.objects)
 def test_joint_solver_ignores_missing_or_disabled_endpoints(self):
  scene=Scene();a=scene.add(SceneObject(position=[0,100,0],anchored=True))
  b=scene.add(SceneObject(position=[10,100,0],anchored=False,gravity_scale=0))
  joint=scene.add(SceneObject(kind="Rope",connected_to=b.id,length=1.),a.id)
  b.enabled=False
  PhysicsWorld(scene,gravity=(0,0,0)).step(.1)
  self.assertAlmostEqual(b.position[0],10.,places=5)


 def test_accumulated_torque_changes_angular_velocity_and_rotation(self):
  scene=Scene();body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.apply_torque(body.id,[0,100,0]);world.step(.1)
  self.assertAlmostEqual(world.angular_velocity[body.id][1],15.,places=5)
  self.assertAlmostEqual(body.rotation[1],math.degrees(.75),places=5)
  self.assertNotIn(body.id,world.torques)
 def test_hinge_motor_respects_angle_limits(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[2,100,0],anchored=False,gravity_scale=0))
  joint=SceneObject(kind="Motor",connected_to=body.id,motor_enabled=True,motor_speed=360.,max_torque=1e9,limits_enabled=True,lower_limit=-5.,upper_limit=5.)
  scene.add(joint,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(.1)
  self.assertLessEqual(world.joint_angles[joint.id],5.0001)
  self.assertGreaterEqual(world.joint_angles[joint.id],-5.0001)
  self.assertLessEqual(body.rotation[1],5.1)


 def test_hard_joint_projection_does_not_launch_body_on_next_step(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[10,100,0],anchored=False,gravity_scale=0))
  scene.add(SceneObject(kind="Weld",connected_to=body.id),anchor.id)
  world=PhysicsWorld(scene,gravity=(0,0,0));world.step(1/60);first=body.position[:]
  world.step(1/60)
  self.assertLess(math.dist(body.position,first),1e-4)
  self.assertLess(max(abs(v) for v in world.velocity[body.id]),1e-4)
 def test_spring_damping_reduces_radial_velocity(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[10,100,0],anchored=False,gravity_scale=0))
  spring=SceneObject(kind="Spring",connected_to=body.id,length=5.,stiffness=0.,damping=100.)
  scene.add(spring,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[5,0,0]);world.step(.05)
  self.assertLess(abs(world.velocity[body.id][0]),5.)


 def test_dynamic_bodies_do_not_remain_interpenetrating(self):
  scene=Scene();a=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0))
  b=scene.add(SceneObject(position=[1.5,100,0],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.step(1/60)
  self.assertGreaterEqual(abs(a.position[0]-b.position[0]),1.999)
  self.assertIn(frozenset((a.id,b.id)),world.contacts)
 def test_rope_anchor_offsets_rotate_with_parts(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],rotation=[0,0,90],anchored=True,can_collide=False))
  body=scene.add(SceneObject(position=[10,101,0],anchored=False,gravity_scale=0))
  rope=SceneObject(kind="Rope",connected_to=body.id,length=1.,attachment_a=[1,0,0])
  scene.add(rope,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(1/60)
  pa=world._anchor(anchor,rope.attachment_a);pb=world._anchor(body,rope.attachment_b)
  self.assertLessEqual(math.dist(pa,pb),1.0001)


 def test_hinge_aligns_local_axes_but_preserves_axis_rotation(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[0,100,0],rotation=[0,0,90],anchored=False,gravity_scale=0))
  joint=SceneObject(kind="Hinge",connected_to=body.id,axis=[0,1,0])
  scene.add(joint,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(1/60)
  axis_a=world._rotate_offset(anchor.rotation,joint.axis);axis_b=world._rotate_offset(body.rotation,joint.axis)
  dot=sum(axis_a[i]*axis_b[i] for i in range(3))
  self.assertGreater(dot,.999)


 def test_motor_joint_is_passive_until_motor_drive_is_enabled(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[2,100,0],anchored=False,gravity_scale=0))
  motor=SceneObject(kind="Motor",connected_to=body.id,motor_speed=180.,max_torque=1e9)
  scene.add(motor,anchor.id);PhysicsWorld(scene,gravity=(0,0,0)).step(.1)
  self.assertEqual(body.rotation,[0.,0.,0.])
 def test_removed_joint_angle_state_is_pruned(self):
  scene=Scene();a=scene.add(SceneObject(anchored=True));b=scene.add(SceneObject(anchored=False,gravity_scale=0))
  joint=scene.add(SceneObject(kind="Hinge",connected_to=b.id),a.id)
  world=PhysicsWorld(scene,gravity=(0,0,0));world.joint_angles[joint.id]=12.
  scene.remove(joint.id);world.step(.01)
  self.assertNotIn(joint.id,world.joint_angles)


 def test_taut_rope_cancels_outward_velocity(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[5,100,0],anchored=False,gravity_scale=0))
  scene.add(SceneObject(kind="Rope",connected_to=body.id,length=5.),anchor.id)
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[4,0,0]);world.step(.01)
  self.assertAlmostEqual(world.velocity[body.id][0],0.,places=5)


 def test_constant_angular_velocity_integrates_rotation(self):
  scene=Scene();body=scene.add(SceneObject(anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_angular_velocity(body.id,[0,1,0]);world.step(.1)
  self.assertAlmostEqual(body.rotation[1],math.degrees(.1),places=5)


 def test_hinge_limits_clamp_external_angular_torque(self):
  scene=Scene();anchor=scene.add(SceneObject(position=[0,100,0],anchored=True))
  body=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0))
  joint=SceneObject(kind="Hinge",connected_to=body.id,limits_enabled=True,lower_limit=-5.,upper_limit=5.)
  scene.add(joint,anchor.id);world=PhysicsWorld(scene,gravity=(0,0,0))
  world.apply_torque(body.id,[0,100,0]);world.step(.1)
  self.assertAlmostEqual(world.joint_angles[joint.id],5.,places=4)
  self.assertAlmostEqual(body.rotation[1],5.,places=4)


 def test_motor_applies_equal_and_opposite_drive_to_two_dynamic_parts(self):
  scene=Scene();a=scene.add(SceneObject(position=[0,100,0],anchored=False,gravity_scale=0))
  b=scene.add(SceneObject(position=[2,100,0],anchored=False,gravity_scale=0))
  joint=SceneObject(kind="Motor",connected_to=b.id,motor_enabled=True,motor_speed=90.,max_torque=1e9)
  scene.add(joint,a.id);world=PhysicsWorld(scene,gravity=(0,0,0));world.step(.1)
  self.assertLess(a.rotation[1],0.)
  self.assertGreater(b.rotation[1],0.)
  self.assertAlmostEqual(world.joint_angles[joint.id],9.,places=4)


 def test_static_dynamic_contact_is_reported(self):
  scene=Scene();floor=scene.add(SceneObject(position=[0,-1,0],size=[20,1,20],anchored=True))
  body=scene.add(SceneObject(position=[0,.5,0],anchored=False))
  world=PhysicsWorld(scene)
  for _ in range(5):world.step(1/60)
  self.assertIn(frozenset((floor.id,body.id)),world.contacts)


 def test_rotated_parallel_parts_do_not_collide_from_aabb_false_positive(self):
  scene=Scene()
  scene.add(SceneObject(position=[0,100,0],size=[4,.2,.2],rotation=[0,0,45],anchored=True))
  body=scene.add(SceneObject(position=[-.848528,100.848528,0],size=[4,.2,.2],rotation=[0,0,45],anchored=False,gravity_scale=0))
  original=body.position[:]
  PhysicsWorld(scene,gravity=(0,0,0)).step(1/60)
  for i in range(3):self.assertAlmostEqual(body.position[i],original[i],places=4)

 def test_rotated_thin_wall_blocks_fast_swept_body(self):
  scene=Scene()
  wall=scene.add(SceneObject(position=[5,100,0],size=[.15,8,8],rotation=[0,0,20],anchored=True))
  body=scene.add(SceneObject(position=[0,100,0],size=[.2,.2,.2],rotation=[0,0,30],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[10000,0,0])
  world.step(.1)
  self.assertLess(body.position[0],5.0)
  self.assertIn(frozenset((wall.id,body.id)),world.contacts)


 def test_off_center_obb_impact_generates_angular_velocity(self):
  floor=SceneObject(position=[-.7,-.5,0],size=[1,1,10],anchored=True)
  body=SceneObject(position=[0,.45,0],size=[2,2,2],anchored=False,gravity_scale=0)
  scene=Scene();scene.add(floor);scene.add(body)
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[0,-10,0])
  world._solve_dynamic_contacts([floor,body],1/60,iterations=1)
  self.assertGreater(abs(world.angular_velocity.get(body.id,[0,0,0])[2]),1e-5)

 def test_contact_impulse_changes_linear_velocity_without_moving_static_body(self):
  floor=SceneObject(position=[0,0,0],size=[10,1,10],anchored=True)
  body=SceneObject(position=[0,.4,0],size=[2,2,2],anchored=False,gravity_scale=0)
  scene=Scene();scene.add(floor);scene.add(body)
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(body.id,[0,-5,0])
  floor_position=floor.position[:]
  world._solve_dynamic_contacts([floor,body],1/60,iterations=2)
  self.assertEqual(floor.position,floor_position)
  self.assertGreater(world.velocity[body.id][1],-5.)


 def test_asymmetric_free_spinner_has_gyroscopic_precession(self):
  scene=Scene();body=scene.add(SceneObject(size=[1,2,3],anchored=False,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_angular_velocity(body.id,[0,2,3])
  world.step(.01)
  self.assertGreater(world.angular_velocity[body.id][0],0.)


 def test_player_pushes_dynamic_props_with_limited_mass_scaled_speed(self):
  scene=Scene()
  player=scene.add(SceneObject(name="Player",position=[0,100,0],size=[2,2,2],anchored=False,mass=70,gravity_scale=0))
  light=scene.add(SceneObject(name="Crate",position=[2,100,0],size=[1,1,1],anchored=False,mass=1,gravity_scale=0))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(player.id,[8,0,0])
  self.assertTrue(world.move_axis(player,0,2.,[player,light]))
  self.assertGreater(world.velocity[light.id][0],0.)
  self.assertLessEqual(world.velocity[light.id][0],3.25)
 def test_player_pushes_heavy_props_less_than_light_props(self):
  def pushed_speed(mass):
   scene=Scene()
   player=scene.add(SceneObject(name="Player",position=[0,100,0],size=[2,2,2],anchored=False,mass=70,gravity_scale=0))
   prop=scene.add(SceneObject(name="Crate",position=[2,100,0],size=[1,1,1],anchored=False,mass=mass,gravity_scale=0))
   world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(player.id,[8,0,0])
   world.move_axis(player,0,2.,[player,prop])
   return world.velocity.get(prop.id,[0,0,0])[0]
  self.assertGreater(pushed_speed(1),pushed_speed(100))
 def test_player_cannot_push_anchored_geometry(self):
  scene=Scene()
  player=scene.add(SceneObject(name="Player",position=[0,100,0],size=[2,2,2],anchored=False,mass=70,gravity_scale=0))
  wall=scene.add(SceneObject(name="Wall",position=[2,100,0],size=[1,1,1],anchored=True))
  world=PhysicsWorld(scene,gravity=(0,0,0));world.set_velocity(player.id,[8,0,0])
  world.move_axis(player,0,2.,[player,wall])
  self.assertNotIn(wall.id,world.velocity)

if __name__=="__main__":unittest.main()
