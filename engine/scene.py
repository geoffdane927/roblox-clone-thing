"""Scene graph and serializable object model."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from uuid import uuid4
from typing import Any

def uid() -> str:
    return uuid4().hex

@dataclass
class SceneObject:
    name: str = "Part"
    kind: str = "Part"
    id: str = field(default_factory=uid)
    parent_id: str | None = None
    position: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    size: list[float] = field(default_factory=lambda: [2.0, 2.0, 2.0])
    color: list[float] = field(default_factory=lambda: [0.55, 0.68, 0.85])
    anchored: bool = True
    can_collide: bool = True
    mass: float = 1.0
    gravity_scale: float = 1.0
    friction: float = 0.5
    restitution: float = 0.0
    transparency: float = 0.0
    script: str = ""
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneObject":
        allowed = cls.__dataclass_fields__.keys()
        values = {k: v for k, v in data.items() if k in allowed}
        obj = cls(**values)
        for key, length in (("position",3),("rotation",3),("size",3),("color",3)):
            value = getattr(obj, key)
            if not isinstance(value, (list, tuple)) or len(value) != length:
                setattr(obj, key, [0.0]*length if key != "size" else [2.0]*length)
            else:
                setattr(obj, key, [float(x) for x in value])
        obj.mass = max(0.001, float(obj.mass))
        obj.gravity_scale = float(obj.gravity_scale)
        obj.friction = max(0.0, float(obj.friction))
        obj.restitution = min(1.0, max(0.0, float(obj.restitution)))
        obj.transparency = min(1.0, max(0.0, float(obj.transparency)))
        return obj

class Scene:
    def __init__(self):
        self.objects: dict[str, SceneObject] = {}
        self.root_id = "workspace"
        self.objects[self.root_id] = SceneObject(name="Workspace", kind="Workspace", id=self.root_id)

    def add(self, obj: SceneObject, parent_id: str | None = None):
        parent_id = parent_id or self.root_id
        if parent_id not in self.objects: parent_id = self.root_id
        if obj.id in self.objects: obj.id = uid()
        obj.parent_id = parent_id
        self.objects[obj.id] = obj
        return obj

    def children(self, parent_id: str) -> list[SceneObject]:
        return [o for o in self.objects.values() if o.parent_id == parent_id]

    def descendants(self, object_id: str) -> list[str]:
        out = []
        for child in self.children(object_id):
            out.append(child.id); out.extend(self.descendants(child.id))
        return out

    def remove(self, object_id: str):
        if object_id == self.root_id or object_id not in self.objects: return
        for key in self.descendants(object_id): self.objects.pop(key, None)
        self.objects.pop(object_id, None)

    def to_dict(self):
        return {"format": "pystudio-scene", "version": 1,
                "objects": [o.to_dict() for o in self.objects.values()]}

    @classmethod
    def from_dict(cls, data):
        scene = cls()
        scene.objects = {}
        for raw in data.get("objects", []):
            try:
                obj = SceneObject.from_dict(raw)
                if obj.id not in scene.objects: scene.objects[obj.id] = obj
            except (TypeError, ValueError): continue
        if scene.root_id not in scene.objects:
            scene.objects[scene.root_id] = SceneObject(name="Workspace", kind="Workspace", id=scene.root_id)
        for obj in scene.objects.values():
            if obj.id != scene.root_id and obj.parent_id not in scene.objects:
                obj.parent_id = scene.root_id
        return scene
