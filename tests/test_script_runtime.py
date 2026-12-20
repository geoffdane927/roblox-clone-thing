import unittest
from engine.scene import Scene,SceneObject
from engine.script_runtime import ScriptRunner

class ScriptRuntimeTests(unittest.TestCase):
 def setUp(self):
  self.scene=Scene();self.parent=self.scene.add(SceneObject(name="Door"))
  self.player=self.scene.add(SceneObject(name="Player"))
  self.output=[];self.runner=ScriptRunner(self.scene,lambda:None,self.output.append)
 def tearDown(self):self.runner.stop()
 def add_script(self,trigger,code):
  return self.scene.add(SceneObject(name="Logic",kind="Script",run_on=trigger,script=code),self.parent.id)
 def test_touch_callback_receives_player_proxy(self):
  self.add_script("Touched","def on_touch(other):\n print('touch:', other.Name)\n")
  self.runner.run();self.runner.dispatch("Touched",self.parent.id)
  self.assertTrue(any("touch: Player" in line for line in self.output))
 def test_manual_trigger_only_runs_on_manual_dispatch(self):
  self.add_script("Manual","def on_manual():\n print('manual fired')\n")
  self.runner.run();self.assertFalse(any("manual fired" in x for x in self.output))
  self.runner.dispatch("Manual",self.parent.id)
  self.assertTrue(any("manual fired" in x for x in self.output))
 def test_key_pressed_callback_receives_key(self):
  self.add_script("KeyPressed","def on_key(key):\n print('key:', key)\n")
  self.runner.run();self.runner.dispatch("KeyPressed",None,"W")
  self.assertTrue(any("key: W" in line for line in self.output))
 def test_bad_script_does_not_prevent_other_scripts(self):
  self.add_script("Start","raise RuntimeError('broken script')")
  self.add_script("Start","def on_start():\n print('healthy')\n")
  self.runner.run()
  self.assertTrue(any("healthy" in line for line in self.output))
  self.assertTrue(any("RuntimeError" in line for line in self.output))
if __name__=="__main__":unittest.main()
