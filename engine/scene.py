"""Scene graph and serializable object model."""
from dataclasses import dataclass,field,asdict
from uuid import uuid4
def uid():return uuid4().hex
@dataclass
class SceneObject:
 name:str="Part";kind:str="Part";id:str=field(default_factory=uid);parent_id:str|None=None
 position:list[float]=field(default_factory=lambda:[0.,0.,0.]);rotation:list[float]=field(default_factory=lambda:[0.,0.,0.]);size:list[float]=field(default_factory=lambda:[2.,2.,2.]);color:list[float]=field(default_factory=lambda:[.55,.68,.85])
 anchored:bool=True;can_collide:bool=True;mass:float=1.;gravity_scale:float=1.;friction:float=.5;restitution:float=0.;transparency:float=0.;script:str="";enabled:bool=True;run_on:str="Start"
 def to_dict(self):return asdict(self)
 @classmethod
 def from_dict(cls,d):
  o=cls(**{k:v for k,v in d.items() if k in cls.__dataclass_fields__})
  for k in ("position","rotation","size","color"):
   v=getattr(o,k)
   if not isinstance(v,(list,tuple)) or len(v)!=3:v=[2.,2.,2.] if k=="size" else [0.,0.,0.]
   setattr(o,k,[float(x) for x in v])
  o.mass=max(.001,float(o.mass));o.gravity_scale=float(o.gravity_scale);o.friction=max(0.,float(o.friction));o.restitution=min(1.,max(0.,float(o.restitution)));o.transparency=min(1.,max(0.,float(o.transparency)))
  if o.run_on not in ("Start","Touched","Clicked","Update","Manual"):o.run_on="Start"
  return o
class Scene:
 def __init__(self):self.root_id="workspace";self.objects={self.root_id:SceneObject(name="Workspace",kind="Workspace",id=self.root_id)}
 def add(self,o,parent_id=None):
  parent_id=parent_id or self.root_id
  if parent_id not in self.objects:parent_id=self.root_id
  if o.id in self.objects:o.id=uid()
  o.parent_id=parent_id;self.objects[o.id]=o;return o
 def children(self,p):return [o for o in self.objects.values() if o.parent_id==p]
 def descendants(self,oid):
  r=[]
  for c in self.children(oid):r.append(c.id);r.extend(self.descendants(c.id))
  return r
 def remove(self,oid):
  if oid!=self.root_id and oid in self.objects:
   for k in self.descendants(oid):self.objects.pop(k,None)
   self.objects.pop(oid,None)
 def to_dict(self):return {"format":"pystudio-scene","version":2,"objects":[o.to_dict() for o in self.objects.values()]}
 @classmethod
 def from_dict(cls,d):
  s=cls();s.objects={}
  for raw in d.get("objects",[]):
   try:
    o=SceneObject.from_dict(raw)
    if o.id not in s.objects:s.objects[o.id]=o
   except (TypeError,ValueError):pass
  if s.root_id not in s.objects:s.objects[s.root_id]=SceneObject(name="Workspace",kind="Workspace",id=s.root_id)
  for o in s.objects.values():
   if o.id!=s.root_id and o.parent_id not in s.objects:o.parent_id=s.root_id
  return s
