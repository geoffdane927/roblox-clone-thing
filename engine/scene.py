"""Validated scene graph and serializable object model."""
from dataclasses import dataclass,field,asdict
from uuid import uuid4
import math

def uid(): return uuid4().hex

def _triple(value, default, *, positive=False):
    if not isinstance(value,(list,tuple)) or len(value)!=3: value=default
    result=[float(x) for x in value]
    if not all(math.isfinite(x) for x in result): raise ValueError("Vector values must be finite")
    if positive: result=[min(1e7,max(.02,x)) for x in result]
    else: result=[min(1e7,max(-1e7,x)) for x in result]
    return result

@dataclass
class SceneObject:
    name:str="Part"
    kind:str="Part"
    id:str=field(default_factory=uid)
    parent_id:str|None=None
    position:list[float]=field(default_factory=lambda:[0.,0.,0.])
    rotation:list[float]=field(default_factory=lambda:[0.,0.,0.])
    size:list[float]=field(default_factory=lambda:[2.,2.,2.])
    color:list[float]=field(default_factory=lambda:[.55,.68,.85])
    anchored:bool=True
    can_collide:bool=True
    mass:float=1.
    gravity_scale:float=1.
    friction:float=.5
    restitution:float=0.
    transparency:float=0.
    script:str=""
    enabled:bool=True
    run_on:str="Start"
    connected_to:str=""
    attachment_a:list[float]=field(default_factory=lambda:[0.,0.,0.])
    attachment_b:list[float]=field(default_factory=lambda:[0.,0.,0.])
    axis:list[float]=field(default_factory=lambda:[0.,1.,0.])
    length:float=5.
    stiffness:float=500.
    damping:float=10.
    motor_speed:float=90.
    max_torque:float=1000.
    lower_limit:float=-90.
    upper_limit:float=90.
    limits_enabled:bool=False
    motor_enabled:bool=False
    is_item:bool=False
    is_npc:bool=False
    health:float=100.
    max_health:float=100.
    is_projectile:bool=False
    damage:float=25.
    owner_id:str=""
    def __post_init__(self):
        if not isinstance(self.name,str) or not self.name.strip(): self.name="Object"
        self.name=self.name.strip()[:256]
        if not isinstance(self.id,str) or not self.id or len(self.id)>128: raise ValueError("Object id must be a non-empty string of at most 128 characters")
        if self.parent_id is not None and (not isinstance(self.parent_id,str) or len(self.parent_id)>128): self.parent_id=None
        if not isinstance(self.kind,str) or self.kind not in ("Workspace","Part","Sphere","SpawnLocation","Script","Hinge","Motor","BallSocket","Weld","Rope","Spring"): self.kind="Part"
        self.position=_triple(self.position,[0,0,0])
        self.rotation=_triple(self.rotation,[0,0,0])
        self.size=_triple(self.size,[2,2,2],positive=True)
        self.color=[min(1.,max(0.,x)) for x in _triple(self.color,[.55,.68,.85])]
        for k,lo,hi in (("mass",.001,1e9),("gravity_scale",-1000.,1000.),("friction",0.,1000.),("restitution",0.,1.),("transparency",0.,1.)):
            value=float(getattr(self,k))
            if not math.isfinite(value): raise ValueError(k+" must be finite")
            setattr(self,k,min(hi,max(lo,value)))
        if not isinstance(self.anchored,bool):self.anchored=True
        if not isinstance(self.can_collide,bool):self.can_collide=True
        if not isinstance(self.enabled,bool):self.enabled=True
        if not isinstance(self.script,str): self.script=""
        if len(self.script)>2_000_000: raise ValueError("Script exceeds 2 MB")
        if self.run_on not in ("Start","Touched","Clicked","GlobalClicked","Used","Update","Manual","KeyPressed"): self.run_on="Start"
        if not isinstance(self.connected_to,str) or len(self.connected_to)>128:self.connected_to=""
        self.attachment_a=_triple(self.attachment_a,[0,0,0])
        self.attachment_b=_triple(self.attachment_b,[0,0,0])
        self.axis=_triple(self.axis,[0,1,0])
        axis_len=math.sqrt(sum(v*v for v in self.axis))
        self.axis=[v/axis_len for v in self.axis] if axis_len>1e-9 else [0.,1.,0.]
        for key,lo,hi in (("length",0.,1e7),("stiffness",0.,1e7),("damping",0.,1e7),("motor_speed",-3600.,3600.),("max_torque",0.,1e9),("lower_limit",-36000.,36000.),("upper_limit",-36000.,36000.)):
            value=float(getattr(self,key))
            if not math.isfinite(value):raise ValueError(key+" must be finite")
            setattr(self,key,min(hi,max(lo,value)))
        if self.lower_limit>self.upper_limit:self.lower_limit,self.upper_limit=self.upper_limit,self.lower_limit
        if not isinstance(self.limits_enabled,bool):self.limits_enabled=False
        if not isinstance(self.motor_enabled,bool):self.motor_enabled=True
        if not isinstance(self.is_item,bool):self.is_item=False
        if not isinstance(self.is_npc,bool):self.is_npc=False
        if not isinstance(self.is_projectile,bool):self.is_projectile=False
        if not isinstance(self.owner_id,str) or len(self.owner_id)>128:self.owner_id=""
        for key in ("health","max_health","damage"):
            value=float(getattr(self,key))
            if not math.isfinite(value):raise ValueError(key+" must be finite")
            setattr(self,key,min(1e9,max(0.,value)))
        self.max_health=max(self.health,self.max_health)
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls,data):
        if not isinstance(data,dict): raise ValueError("Scene object must be an object")
        allowed=cls.__dataclass_fields__
        values={k:v for k,v in data.items() if k in allowed}
        return cls(**values)

class Scene:
    def __init__(self):
        self.root_id="workspace"
        self.objects={self.root_id:SceneObject(name="Workspace",kind="Workspace",id=self.root_id)}
    def add(self,obj,parent_id=None):
        if not isinstance(obj,SceneObject): raise TypeError("Expected SceneObject")
        if not isinstance(obj.id,str) or not obj.id or len(obj.id)>128: raise ValueError("Invalid object id")
        parent_id=parent_id or self.root_id
        if not isinstance(parent_id,str): parent_id=self.root_id
        if parent_id not in self.objects: parent_id=self.root_id
        if obj.id in self.objects: obj.id=uid()
        obj.parent_id=parent_id;self.objects[obj.id]=obj
        return obj
    def children(self,parent_id): return [o for o in list(self.objects.values()) if o.parent_id==parent_id]
    def descendants(self,oid):
        if not isinstance(oid,str) or oid not in self.objects:return []
        by_parent={}
        for child in list(self.objects.values()):
            by_parent.setdefault(child.parent_id,[]).append(child.id)
        result=[];seen={oid};stack=[oid]
        while stack:
            parent=stack.pop()
            for child_id in by_parent.get(parent,[]):
                if child_id not in seen:
                    seen.add(child_id);result.append(child_id);stack.append(child_id)
        return result
    def remove(self,oid):
        if not isinstance(oid,str) or oid==self.root_id or oid not in self.objects:return
        removed=set(self.descendants(oid));removed.add(oid)
        for key in removed:self.objects.pop(key,None)
        # Constraints are owned by endpoint A and reference endpoint B. Removing
        # either endpoint must remove the now-orphaned constraint.
        orphaned=[key for key,obj in list(self.objects.items()) if obj.kind in ("Hinge","Motor","BallSocket","Weld","Rope","Spring") and (obj.parent_id in removed or obj.connected_to in removed)]
        for key in orphaned:
            removed.update(self.descendants(key));removed.add(key)
        for key in removed:self.objects.pop(key,None)
    def to_dict(self):return {"format":"pystudio-scene","version":2,"objects":[o.to_dict() for o in list(self.objects.values())]}
    @classmethod
    def from_dict(cls,data):
        if not isinstance(data,dict): raise ValueError("Scene data must be an object")
        raw_objects=data.get("objects",[])
        if not isinstance(raw_objects,list) or len(raw_objects)>50000: raise ValueError("Invalid or oversized scene object list")
        scene=cls()
        for raw in raw_objects:
            try:
                obj=SceneObject.from_dict(raw)
                if not isinstance(obj.id,str) or not obj.id or obj.id==scene.root_id or obj.id in scene.objects: continue
                scene.objects[obj.id]=obj
            except (TypeError,ValueError,OverflowError): continue
        # Restore a single canonical workspace root.
        scene.objects[scene.root_id]=SceneObject(name="Workspace",kind="Workspace",id=scene.root_id)
        for obj in list(scene.objects.values()):
            if obj.id!=scene.root_id and (obj.parent_id not in scene.objects or obj.parent_id==obj.id):obj.parent_id=scene.root_id
        # Break parent cycles in linear time, including hostile deep chains.
        state={scene.root_id:2}
        for start_id in scene.objects:
            if state.get(start_id)==2:continue
            path=[];path_index={};current=start_id
            while current!=scene.root_id and current in scene.objects and state.get(current,0)==0:
                state[current]=1;path_index[current]=len(path);path.append(current);current=scene.objects[current].parent_id
            if current in path_index:
                scene.objects[path[path_index[current]]].parent_id=scene.root_id
            for object_id in path:state[object_id]=2
        orphaned=[]
        for key,obj in list(scene.objects.items()):
            if obj.kind in ("Hinge","Motor","BallSocket","Weld","Rope","Spring"):
                target=scene.objects.get(obj.connected_to)
                if target is None or target.kind not in ("Part","Sphere","SpawnLocation") or target.id==obj.parent_id:
                    orphaned.append(key)
                elif obj.parent_id not in scene.objects or scene.objects[obj.parent_id].kind not in ("Part","Sphere","SpawnLocation"):
                    orphaned.append(key)
        for key in orphaned:
            for child_id in scene.descendants(key):scene.objects.pop(child_id,None)
            scene.objects.pop(key,None)
        return scene
