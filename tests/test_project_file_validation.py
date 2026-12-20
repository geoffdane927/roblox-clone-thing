import json,tempfile,unittest,zipfile
from pathlib import Path
from engine.project_file import load_project,FORMAT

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
 def test_non_integer_version_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"bad-version.rbxpy";self.make_zip(p,{"format":FORMAT,"version":"1","scene":{}})
   with self.assertRaises(ValueError):load_project(p)
 def test_boolean_version_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"bad-version.rbxpy";self.make_zip(p,{"format":FORMAT,"version":True,"scene":{}})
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
