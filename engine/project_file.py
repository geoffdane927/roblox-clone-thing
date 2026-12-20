"""Defensive, atomic single-file project persistence."""
import json,zipfile,tempfile,os
from pathlib import Path
from engine.scene import Scene,SceneObject

FORMAT="pystudio-project"
VERSION=1
MAX_PROJECT_BYTES=64*1024*1024
MAX_ENTRIES=10000

def save_project(path,scene):
    if not isinstance(scene,Scene):raise TypeError("Expected a Scene")
    if len(scene.objects)>50000:raise ValueError("Scene contains too many objects")
    if any(not isinstance(obj,SceneObject) for obj in scene.objects.values()):raise ValueError("Scene contains an invalid object")
    script_count=sum(1 for obj in scene.objects.values() if obj.kind=="Script")
    if 1+script_count>MAX_ENTRIES:raise ValueError("Project contains too many entries")
    script_bytes=0
    for obj in scene.objects.values():
        if not isinstance(obj.script,str) or len(obj.script)>2_000_000:raise ValueError("Scene contains an invalid or oversized script")
        try:encoded=obj.script.encode("utf-8")
        except UnicodeEncodeError as exc:raise ValueError("Scripts must contain valid UTF-8 text") from exc
        script_bytes+=len(encoded)+len(json.dumps(obj.script,ensure_ascii=True).encode("utf-8"))
        if script_bytes>MAX_PROJECT_BYTES:raise ValueError("Project scripts exceed the 64 MB archive limit")
    raw_scene=scene.to_dict()
    if any(key!=obj.id for key,obj in scene.objects.items()):raise ValueError("Scene object map contains mismatched identifiers")
    validated_scene=Scene.from_dict(raw_scene)
    try:
        raw_signature=json.dumps(raw_scene,sort_keys=True,allow_nan=False)
        valid_signature=json.dumps(validated_scene.to_dict(),sort_keys=True,allow_nan=False)
    except (TypeError,ValueError,OverflowError) as exc:raise ValueError("Scene contains invalid values") from exc
    if raw_signature!=valid_signature:raise ValueError("Scene contains invalid or inconsistent objects")
    scene=validated_scene
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    payload={"format":FORMAT,"version":VERSION,"scene":scene.to_dict()}
    fd,tmp=tempfile.mkstemp(prefix=path.name,suffix=".tmp",dir=str(path.parent));os.close(fd)
    try:
        with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("project.json",json.dumps(payload,allow_nan=False,indent=2))
            for obj in scene.objects.values():
                if obj.kind=="Script":z.writestr("scripts/"+obj.id+".py",obj.script)
            if sum(info.file_size for info in z.infolist())>MAX_PROJECT_BYTES:raise ValueError("Uncompressed project exceeds 64 MB")
        if os.path.getsize(tmp)>MAX_PROJECT_BYTES:raise ValueError("Project exceeds 64 MB")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def _load_project(path):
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
        manifest_info=z.getinfo("project.json")
        if manifest_info.file_size>MAX_PROJECT_BYTES:raise ValueError("Project manifest is too large")
        try: raw=json.loads(z.read("project.json").decode("utf-8"))
        except (UnicodeDecodeError,json.JSONDecodeError,RecursionError) as exc: raise ValueError("Project manifest is invalid") from exc
        if not isinstance(raw,dict) or raw.get("format")!=FORMAT:raise ValueError("Unsupported project format")
        version=raw.get("version",1)
        if isinstance(version,bool) or not isinstance(version,int) or version<1:raise ValueError("Invalid project version")
        if version>VERSION:raise ValueError("Project was saved by a newer PyStudio version")
        scene=Scene.from_dict(raw.get("scene",{}))
        for obj in scene.objects.values():
            name="scripts/"+obj.id+".py"
            if obj.kind=="Script" and name in names:
                info=z.getinfo(name)
                if info.file_size>2_000_000:raise ValueError("Script exceeds 2 MB")
                try: obj.script=z.read(name).decode("utf-8")
                except (UnicodeDecodeError,RuntimeError,zipfile.BadZipFile) as exc: raise ValueError("Script file is corrupt or not UTF-8") from exc
        return scene


def load_project(path):
    """Load a project and normalize malformed ZIP errors for callers."""
    try:
        return _load_project(path)
    except (zipfile.BadZipFile, EOFError, RuntimeError, NotImplementedError) as exc:
        raise ValueError("Project archive is corrupt or uses unsupported compression") from exc
