import unittest,time
from engine.scene import Scene,SceneObject
from engine.script_runtime import ScriptRunner,ObjectProxy

class ScriptRuntimeTests(unittest.TestCase):
 def setUp(self):
  self.scene=Scene();self.parent=self.scene.add(SceneObject(name="Door"))
  self.player=self.scene.add(SceneObject(name="Player"))
  self.output=[];self.runner=ScriptRunner(self.scene,lambda:None,self.output.append)
 def tearDown(self):self.runner.stop()
 def add_script(self,trigger,code):
  return self.scene.add(SceneObject(name="Logic",kind="Script",run_on=trigger,script=code),self.parent.id)
 def wait_for(self,predicate,timeout=1.):
  deadline=time.monotonic()+timeout
  while time.monotonic()<deadline:
   if predicate():return True
   time.sleep(.005)
  return bool(predicate())
 def test_touch_callback_receives_player_proxy(self):
  self.add_script("Touched","def on_touch(other):\n print('touch:', other.Name)\n")
  self.runner.run();self.runner.dispatch("Touched",self.parent.id)
  self.assertTrue(any("touch: Player" in line for line in self.output))
 def test_manual_trigger_only_runs_on_manual_dispatch(self):
  self.add_script("Manual","def on_manual():\n print('manual fired')\n")
  self.runner.run();self.assertFalse(any("manual fired" in x for x in self.output))
  self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("manual fired" in x for x in self.output))
 def test_manual_dispatch_can_target_one_script(self):
  first=self.add_script("Manual","def on_manual():\n print('first')\n")
  self.add_script("Manual","def on_manual():\n print('second')\n")
  self.runner.run();self.runner.dispatch("Manual",self.parent.id,script_id=first.id)
  self.assertTrue(any("first" in x for x in self.output))
  self.assertFalse(any("second" in x for x in self.output))
 def test_global_clicked_trigger_runs_without_target(self):
  self.add_script("GlobalClicked","def on_global_click():\n print('global click fired')\n")
  self.runner.run();self.runner.dispatch("GlobalClicked",None)
  self.assertTrue(any("global click fired" in line for line in self.output))
 def test_equipped_item_global_click_spawns_projectile_even_with_default_start_trigger(self):
  script=self.add_script("Start", """Main.Item = True
game.EquipItem(Main)

def on_global_click():
 workspace.SpawnProjectile(game.CameraPosition, game.CameraDirection, speed=55, damage=30, size=0.2)
 """)
  self.runner.run()
  self.runner.dispatch("GlobalClicked",None)
  shots=[o for o in self.scene.objects.values() if o.is_projectile]
  self.assertEqual(len(shots),1)
  self.assertEqual(shots[0].owner_id,self.player.id)
  self.assertAlmostEqual(shots[0].damage,30.0)

 def test_clicked_trigger_targets_the_part_under_crosshair(self):
  self.add_script("Clicked","def on_click():\n print('part click fired')\n")
  self.runner.run();self.runner.dispatch("Clicked",self.parent.id)
  self.assertTrue(any("part click fired" in line for line in self.output))
 def test_key_pressed_callback_receives_key(self):
  self.add_script("KeyPressed","def on_key(key):\n print('key:', key)\n")
  self.runner.run();self.runner.dispatch("KeyPressed",None,"W")
  self.assertTrue(any("key: W" in line for line in self.output))
 def test_bad_script_does_not_prevent_other_scripts(self):
  self.add_script("Start","raise RuntimeError('broken script')")
  self.add_script("Start","def on_start():\n print('healthy')\n")
  self.runner.run()
  self.assertTrue(self.wait_for(lambda:any("healthy" in line for line in self.output)))
  self.assertTrue(any("RuntimeError" in line for line in self.output))
 def test_start_callback_exception_does_not_block_other_start_callbacks(self):
  self.add_script("Start","def on_start():\n raise RuntimeError('start failed')\n")
  self.add_script("Start","def on_start():\n print('start healthy')\n")
  self.runner.run()
  self.assertTrue(self.wait_for(lambda:any("start healthy" in x for x in self.output)))
  self.assertTrue(any("start failed" in x for x in self.output))
 def test_disabling_parent_stops_later_start_callbacks(self):
  self.add_script("Start","def on_start():\n Main.Enabled=False\n")
  second=self.add_script("Start","def on_start():\n print('must not start')\n")
  self.runner.run()
  self.assertTrue(self.wait_for(lambda:not self.parent.enabled and second.id not in self.runner.scripts))
  self.assertFalse(any("must not start" in x for x in self.output))
 def test_disabled_script_is_skipped_after_another_start_callback_disables_it(self):
  self.add_script("Start","def on_start():\n workspace.FindFirstChild('Other').Enabled=False\n")
  other=self.add_script("Start","def on_start():\n print('disabled script ran')\n");other.name="Other"
  self.runner.run()
  self.assertTrue(self.wait_for(lambda:other.id not in self.runner.scripts))
  self.assertFalse(any("disabled script ran" in x for x in self.output))
 def test_proxy_rejects_non_finite_position(self):
  proxy=ObjectProxy(self.parent,lambda:None)
  with self.assertRaises(ValueError):proxy.Position=[0,float("nan"),0]
  self.assertEqual(self.parent.position,[0.,0.,0.])
 def test_proxy_clamps_size_and_color(self):
  proxy=ObjectProxy(self.parent,lambda:None)
  proxy.Size=[-2,1,2];proxy.Color=[2,-1,.5]
  self.assertEqual(self.parent.size,[.02,1.,2.])
  self.assertEqual(self.parent.color,[1.,0.,.5])
 def test_proxy_rejects_blank_name_and_clamps_physics(self):
  proxy=ObjectProxy(self.parent,lambda:None)
  with self.assertRaises(ValueError):proxy.Name="  "
  proxy.Mass=-10;proxy.Restitution=4;proxy.Transparency=-1
  self.assertEqual(self.parent.mass,.001);self.assertEqual(self.parent.restitution,1.);self.assertEqual(self.parent.transparency,0.)
  proxy.Friction=-4;self.assertEqual(self.parent.friction,0.)
 def test_disabled_script_is_not_loaded(self):
  script=self.add_script("Start","print('should not run')");script.enabled=False
  self.runner.run()
  self.assertFalse(any("should not run" in x for x in self.output))
 def test_callback_exception_disables_that_script(self):
  script=self.add_script("Manual","def on_manual():\n raise RuntimeError('callback failed')\n")
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertNotIn(script.id,self.runner.scripts)
  count=len(self.output);self.runner.dispatch("Manual",self.parent.id)
  self.assertEqual(len(self.output),count)
 def test_disabled_parent_prevents_script_callback(self):
  self.parent.enabled=False
  self.add_script("Manual","def on_manual():\n print('should not run')\n")
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertFalse(any("should not run" in x for x in self.output))
 def test_wait_rejects_non_finite_duration(self):
  self.add_script("Start","wait(float('nan'))")
  self.runner.run()
  self.assertTrue(any("finite number" in x for x in self.output))
 def test_runner_can_restart_after_stop(self):
  self.add_script("Manual","def on_manual():\n print('again')\n")
  self.runner.run();self.runner.stop();self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("again" in x for x in self.output))
 def test_proxy_requires_boolean_flags(self):
  proxy=ObjectProxy(self.parent,lambda:None)
  with self.assertRaises(ValueError):proxy.Anchored="false"
  proxy.Anchored=False
  self.assertFalse(self.parent.anchored)
 def test_proxy_bounds_transforms_and_trims_name(self):
  proxy=ObjectProxy(self.parent,lambda:None)
  proxy.Name="  Door  ";proxy.Position=[1e99,-1e99,0]
  self.assertEqual(self.parent.name,"Door")
  self.assertEqual(self.parent.position,[1e7,-1e7,0.])

 def test_item_property_is_exposed_and_persisted_on_proxy(self):
  proxy=ObjectProxy(self.parent,lambda:None,self.scene);proxy.Item=True
  self.assertTrue(self.parent.is_item);self.assertIs(proxy.Item,True)

 def test_global_click_and_use_triggers(self):
  self.add_script("GlobalClicked","def on_global_click():\n print('global:', game.GlobalClicked)\n")
  self.add_script("Used","def on_use():\n print('used:', game.Used)\n")
  self.runner.run();self.runner.dispatch("GlobalClicked");self.runner.dispatch("Used",self.parent.id)
  self.assertTrue(any("global: True" in line for line in self.output))
  self.assertTrue(any("used: True" in line for line in self.output))

 def test_game_started_condition_is_available_in_any_callback(self):
  self.add_script("Touched","def on_touch(other):\n if game.Started and game.Touched:\n  print('touch senses active')\n")
  self.runner.run();self.runner.dispatch("Touched",self.parent.id)
  self.assertTrue(any("touch senses active" in line for line in self.output))

 def test_workspace_can_spawn_npcs_and_apply_damage(self):
  self.add_script("Manual","""def on_manual():
 npc = workspace.SpawnNPC((0, 4, 0), health=60)
 npc.TakeDamage(25)
 print('npc:', npc.IsNPC, npc.Health, npc.MaxHealth)
 npc.TakeDamage(50)
 print('dead:', npc.Enabled)
 """)
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("npc: True 35.0 60.0" in line for line in self.output))
  self.assertTrue(any("dead: False" in line for line in self.output))

 def test_workspace_spawns_projectile_in_normalized_direction(self):
  self.add_script("Manual","""def on_manual():
 shot = workspace.SpawnProjectile((0, 2, 0), (0, 0, -2), speed=30, damage=15)
 print('shot:', shot.IsProjectile, shot.Damage, shot.Position.z)
 """)
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("shot: True 15.0 -0.95" in line for line in self.output))

 def test_waiting_start_script_does_not_block_update_scripts(self):
  self.add_script("Start","def on_start():\n wait(0.1)\n print('start resumed')\n")
  self.add_script("Update","def update(dt):\n print('update tick')\n")
  self.runner.run()
  self.assertTrue(self.wait_for(lambda:any("update tick" in line for line in self.output)))
  self.assertTrue(self.wait_for(lambda:any("start resumed" in line for line in self.output)))

 def test_game_money_can_be_earned_and_spent(self):
  self.add_script("Manual","""def on_manual():
 game.AddMoney(150)
 bought = game.SpendMoney(100)
 print('money:', bought, game.Money)
 """)
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("money: True 50.0" in line for line in self.output))

 def test_npc_death_callback_runs_before_npc_is_disabled(self):
  npc=self.scene.add(SceneObject(name="Guard",is_npc=True,health=10,max_health=10))
  script=self.scene.add(SceneObject(name="DeathLogic",kind="Script",run_on="Died",script="def on_died(source):\\n print('npc died:', game.Died)\\n"),npc.id)
  self.runner.run()
  ObjectProxy(npc,self.runner.changed,self.scene,None,self.runner.dispatch).TakeDamage(20)
  self.assertTrue(any("npc died: True" in line for line in self.output))
  self.assertFalse(npc.enabled)

 def test_spawned_event_is_global(self):
  self.add_script("Spawned","def on_spawned():\n if game.Spawned:\n  print('spawned event')\n")
  self.add_script("Manual","def on_manual():\n workspace.SpawnPart((0, 3, 0))\n")
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("spawned event" in line for line in self.output))

 def test_vector3_supports_arithmetic_and_unit_vectors(self):
  self.add_script("Manual","""def on_manual():
 v = Vector3(1, 2, 3)
 result = v + Vector3(1, 1, 1)
 print('vector:', result.x, result.Magnitude, result.Unit.z)
 """)
  self.runner.run();self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("vector: 2.0 5.385164807134504 0.7427813527082074" in line for line in self.output))

 def test_proxy_exposes_customizable_constraint_properties(self):
  body=self.scene.add(SceneObject(name="DoorBody"))
  joint=self.scene.add(SceneObject(name="Spring",kind="Spring",connected_to=body.id),self.parent.id)
  proxy=ObjectProxy(joint,lambda:None)
  proxy.Length=12.5;proxy.Stiffness=250.;proxy.Damping=8.;proxy.Axis=[0,0,4.]
  proxy.MotorEnabled=True;proxy.LimitsEnabled=True;proxy.MotorSpeed=180.
  proxy.ConnectedTo=body.id
  self.assertEqual(proxy.Length,12.5)
  self.assertEqual(proxy.Stiffness,250.)
  self.assertEqual(proxy.Damping,8.)
  self.assertEqual(list(proxy.Axis),[0.,0.,1.])
  self.assertTrue(proxy.MotorEnabled);self.assertTrue(proxy.LimitsEnabled)
  self.assertEqual(proxy.MotorSpeed,180.)
 def test_proxy_rejects_invalid_constraint_properties(self):
  joint=self.scene.add(SceneObject(kind="Rope",connected_to=self.parent.id),self.player.id)
  proxy=ObjectProxy(joint,lambda:None,self.scene)
  with self.assertRaises(ValueError):proxy.Length=float("nan")
  with self.assertRaises(ValueError):proxy.ConnectedTo="not-a-part"
  with self.assertRaises(ValueError):proxy.MotorEnabled="yes"
  with self.assertRaises(ValueError):proxy.ConnectedTo=joint.parent_id
  proxy.Length=-5.
  self.assertEqual(joint.length,0.)


 def test_touch_callback_can_receive_arbitrary_contact_object(self):
  other=self.scene.add(SceneObject(name="OtherPart"))
  self.add_script("Touched","def on_touch(other):\n print('touched:', other.Name)\n")
  self.runner.run();self.runner.dispatch("Touched",self.parent.id,ObjectProxy(other,lambda:None,self.scene))
  self.assertTrue(any("touched: OtherPart" in line for line in self.output))

if __name__=="__main__":unittest.main()
