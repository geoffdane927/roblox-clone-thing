import tempfile
import unittest
from pathlib import Path
from engine.scene import Scene, SceneObject
from engine.project_file import save_project, load_project

class SceneTests(unittest.TestCase):
    def test_parent_child_and_recursive_delete(self):
        scene = Scene()
        parent = scene.add(SceneObject(name="Parent"))
        child = scene.add(SceneObject(name="Child"), parent.id)
        script = scene.add(SceneObject(name="Script", kind="Script"), child.id)
        self.assertEqual(scene.children(parent.id), [child])
        self.assertEqual(scene.objects[script.id].parent_id, child.id)
        scene.remove(child.id)
        self.assertNotIn(child.id, scene.objects)
        self.assertNotIn(script.id, scene.objects)

    def test_project_round_trip_keeps_script_and_properties(self):
        scene = Scene()
        part = scene.add(SceneObject(name="Main", position=[1,2,3], color=[.1,.2,.3]))
        script = scene.add(SceneObject(name="Logic", kind="Script", script="Main.Position = (4, 5, 6)"), part.id)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.rbxpy"
            save_project(path, scene)
            loaded = load_project(path)
        self.assertEqual(loaded.objects[part.id].position, [1,2,3])
        self.assertEqual(loaded.objects[script.id].script, "Main.Position = (4, 5, 6)")
        self.assertEqual(loaded.objects[script.id].parent_id, part.id)

    def test_invalid_parent_is_repaired(self):
        data = {"objects":[{"id":"workspace","name":"Workspace","kind":"Workspace"},
                           {"id":"x","name":"X","kind":"Part","parent_id":"missing"}]}
        scene = Scene.from_dict(data)
        self.assertEqual(scene.objects["x"].parent_id, scene.root_id)

if __name__ == "__main__":
    unittest.main()
