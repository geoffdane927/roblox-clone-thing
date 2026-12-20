import json,tempfile,unittest,zipfile
from pathlib import Path
from engine.project_file import load_project,save_project,FORMAT
from engine.scene import Scene,SceneObject
from unittest.mock import patch

class ProjectFileValidationTests(unittest.TestCase):
 def make_zip(self,path,manifest=None,entries=None):
  with zipfile.ZipFile(path,"w") as z:
   if manifest is not None:z.writestr("project.json",json.dumps(manifest))
   for name,data in (entries or []):z.writestr(name,data)
 def test_missing_manifest_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"bad.rbxpy";self.make_zip(p,entries=[("readme.txt","no")])
   with self.assertRaises(ValueError):load_project(p)
 def test_wrong_format_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"bad.rbxpy";self.make_zip(p,{"format":"other","scene":{}})
   with self.assertRaises(ValueError):load_project(p)
 def test_newer_version_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"new.rbxpy";self.make_zip(p,{"format":FORMAT,"version":999,"scene":{}})
   with self.assertRaises(ValueError):load_project(p)
 def test_save_rejects_large_uncompressed_project_even_if_compressible(self):
  scene=Scene();scene.add(SceneObject(name="Logic",kind="Script",script="a"*400))
  with tempfile.TemporaryDirectory() as d:
   with patch("engine.project_file.MAX_PROJECT_BYTES",500):
    with self.assertRaises(ValueError):save_project(Path(d)/"too-large.rbxpy",scene)
 def test_load_rejects_uncompressed_archive_over_limit(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"zip-bomb.rbxpy"
   with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr("project.json",json.dumps({"format":FORMAT,"version":1,"scene":{}}))
    z.writestr("padding.txt","x"*1000)
   with patch("engine.project_file.MAX_PROJECT_BYTES",500):
    with self.assertRaises(ValueError):load_project(p)
 def test_save_rejects_non_utf8_script_text(self):
  scene=Scene();script=scene.add(SceneObject(name="Logic",kind="Script"))
  script.script="\ud800"
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):save_project(Path(d)/"surrogate.rbxpy",scene)
 def test_save_rejects_scene_mutated_beyond_script_limit(self):
  scene=Scene();script=scene.add(SceneObject(name="Logic",kind="Script"))
  script.script="x"*2_000_001
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):save_project(Path(d)/"invalid.rbxpy",scene)
 def test_failed_save_preserves_existing_project(self):
  scene=Scene()
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"existing.rbxpy";p.write_bytes(b"keep-this-file")
   with patch("engine.project_file.MAX_PROJECT_BYTES",1):
    with self.assertRaises(ValueError):save_project(p,scene)
   self.assertEqual(p.read_bytes(),b"keep-this-file")
   self.assertEqual(list(Path(d).glob("*.tmp")),[])
 def test_save_rejects_too_many_archive_entries(self):
  scene=Scene()
  scene.add(SceneObject(name="One",kind="Script"))
  scene.add(SceneObject(name="Two",kind="Script"))
  with tempfile.TemporaryDirectory() as d:
   with patch("engine.project_file.MAX_ENTRIES",2):
    with self.assertRaises(ValueError):save_project(Path(d)/"too-many.rbxpy",scene)
 def test_non_integer_version_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"bad-version.rbxpy";self.make_zip(p,{"format":FORMAT,"version":"1","scene":{}})
   with self.assertRaises(ValueError):load_project(p)
 def test_boolean_version_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"bad-version.rbxpy";self.make_zip(p,{"format":FORMAT,"version":True,"scene":{}})
   with self.assertRaises(ValueError):load_project(p)
 def test_duplicate_archive_names_are_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"duplicate.rbxpy"
   with zipfile.ZipFile(p,"w") as z:
    z.writestr("project.json",json.dumps({"format":FORMAT,"version":1,"scene":{}}))
    z.writestr("extra.txt","one");z.writestr("extra.txt","two")
   with self.assertRaises(ValueError):load_project(p)
 def test_oversized_script_entry_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"large-script.rbxpy"
   manifest={"format":FORMAT,"version":1,"scene":{"objects":[{"id":"script1","kind":"Script","parent_id":"workspace"}]}}
   with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr("project.json",json.dumps(manifest))
    z.writestr("scripts/script1.py","x"*2_000_001)
   with self.assertRaises(ValueError):load_project(p)
 def test_non_zip_file_is_rejected_cleanly(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"not-zip.rbxpy";p.write_text("not a zip")
   with self.assertRaises(ValueError):load_project(p)
 def test_invalid_json_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"broken.rbxpy"
   with zipfile.ZipFile(p,"w") as z:z.writestr("project.json","{not json")
   with self.assertRaises(ValueError):load_project(p)
if __name__=="__main__":unittest.main()
