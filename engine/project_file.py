"""Defensive, atomic single-file project persistence."""
import json,zipfile,tempfile,os
from pathlib import Path
from engine.scene import Scene

FORMAT="pystudio-project"
VERSION=1
MAX_PROJECT_BYTES=64*1024*1024
MAX_ENTRIES=10000

def save_project(path,scene):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    payload={"format":FORMAT,"version":VERSION,"scene":scene.to_dict()}
    fd,tmp=tempfile.mkstemp(prefix=path.name,suffix=".tmp",dir=str(path.parent));os.close(fd)
    try:
        with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("project.json",json.dumps(payload,allow_nan=False,indent=2))
            for obj in scene.objects.values():
                if obj.kind=="Script":z.writestr("scripts/"+obj.id+".py",obj.script)
        if os.path.getsize(tmp)>MAX_PROJECT_BYTES:raise ValueError("Project exceeds 64 MB")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def load_project(path):
    path=Path(path)
    if path.stat().st_size>MAX_PROJECT_BYTES:raise ValueError("Project exceeds 64 MB")
    with zipfile.ZipFile(path,"r") as z:
        infos=z.infolist()
        if len(infos)>MAX_ENTRIES:raise ValueError("Project contains too many entries")
        names=[i.filename for i in infos]
        if len(names)!=len(set(names)):raise ValueError("Project contains duplicate entries")
        if "project.json" not in names:raise ValueError("Not a PyStudio project: project.json is missing")
        total=sum(i.file_size for i in infos)
        if total>MAX_PROJECT_BYTES:raise ValueError("Uncompressed project exceeds 64 MB")
        raw=json.loads(z.read("project.json").decode("utf-8"))
        if not isinstance(raw,dict) or raw.get("format")!=FORMAT:raise ValueError("Unsupported project format")
        if raw.get("version",1)>VERSION:raise ValueError("Project was saved by a newer PyStudio version")
        scene=Scene.from_dict(raw.get("scene",{}))
        for obj in scene.objects.values():
            name="scripts/"+obj.id+".py"
            if obj.kind=="Script" and name in names:
                info=z.getinfo(name)
                if info.file_size>2_000_000:raise ValueError("Script exceeds 2 MB")
                obj.script=z.read(name).decode("utf-8")
        return scene
