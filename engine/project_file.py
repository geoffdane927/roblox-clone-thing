"""Atomic, single-file project persistence."""
import json, zipfile, tempfile, os
from pathlib import Path

FORMAT = "pystudio-project"
VERSION = 1

def save_project(path, scene):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"format": FORMAT, "version": VERSION, "scene": scene.to_dict()}
    fd, tmp = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=str(path.parent))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr("project.json", json.dumps(payload, indent=2))
            for obj in scene.objects.values():
                if obj.kind == "Script":
                    z.writestr("scripts/" + obj.id + ".py", obj.script)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def load_project(path):
    with zipfile.ZipFile(path, "r") as z:
        names = set(z.namelist())
        if "project.json" not in names: raise ValueError("Not a PyStudio project: project.json is missing")
        if len(names) > 10000: raise ValueError("Project contains too many entries")
        raw = json.loads(z.read("project.json").decode("utf-8"))
        if raw.get("format") != FORMAT: raise ValueError("Unsupported project format")
        scene_data = raw.get("scene", {})
        scene = __import__("engine.scene", fromlist=["Scene"]).Scene.from_dict(scene_data)
        for obj in scene.objects.values():
            if obj.kind == "Script" and "scripts/" + obj.id + ".py" in names:
                obj.script = z.read("scripts/" + obj.id + ".py").decode("utf-8")
        return scene
