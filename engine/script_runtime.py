"""Object-scoped Python scripts with lifecycle and interaction callbacks. Not a security sandbox."""
import threading,time,traceback,math
from types import SimpleNamespace
class Vector3(SimpleNamespace):
 def __init__(self,x=0,y=0,z=0):super().__init__(x=float(x),y=float(y),z=float(z))
 def __iter__(self):return iter((self.x,self.y,self.z))
class ObjectProxy:
 def __init__(self,obj,changed,scene=None):object.__setattr__(self,"_obj",obj);object.__setattr__(self,"_changed",changed);object.__setattr__(self,"_scene",scene)
 def __getattr__(self,k):
  o=self._obj;v={"Position":"position","Rotation":"rotation","Size":"size","Color":"color","Axis":"axis","AttachmentA":"attachment_a","AttachmentB":"attachment_b"};p={"Name":"name","Anchored":"anchored","CanCollide":"can_collide","Transparency":"transparency","Mass":"mass","GravityScale":"gravity_scale","Friction":"friction","Restitution":"restitution","Enabled":"enabled","ConnectedTo":"connected_to","Length":"length","Stiffness":"stiffness","Damping":"damping","MotorSpeed":"motor_speed","MaxTorque":"max_torque","LowerLimit":"lower_limit","UpperLimit":"upper_limit","LimitsEnabled":"limits_enabled","MotorEnabled":"motor_enabled","Item":"is_item"}
  if k in v:return Vector3(*getattr(o,v[k]))
  if k in p:return getattr(o,p[k])
  raise AttributeError(k)
 def __setattr__(self,k,val):
  o=self._obj;v={"Position":"position","Rotation":"rotation","Size":"size","Color":"color","Axis":"axis","AttachmentA":"attachment_a","AttachmentB":"attachment_b"};p={"Name":"name","Anchored":"anchored","CanCollide":"can_collide","Transparency":"transparency","Mass":"mass","GravityScale":"gravity_scale","Friction":"friction","Restitution":"restitution","Enabled":"enabled","ConnectedTo":"connected_to","Length":"length","Stiffness":"stiffness","Damping":"damping","MotorSpeed":"motor_speed","MaxTorque":"max_torque","LowerLimit":"lower_limit","UpperLimit":"upper_limit","LimitsEnabled":"limits_enabled","MotorEnabled":"motor_enabled","Item":"is_item"}
  if k in v:
   if isinstance(val,Vector3):val=list(val)
   if not isinstance(val,(tuple,list)) or len(val)!=3:raise ValueError(k+" needs 3 values")
   values=[float(x) for x in val]
   if not all(math.isfinite(x) for x in values):raise ValueError(k+" values must be finite")
   if k=="Size":values=[min(1e7,max(.02,x)) for x in values]
   else:values=[min(1e7,max(-1e7,x)) for x in values]
   if k=="Color":values=[min(1.,max(0.,x)) for x in values]
   if k=="Axis":
    length=math.sqrt(sum(x*x for x in values))
    values=[x/length for x in values] if length>1e-9 else [0.,1.,0.]
   setattr(o,v[k],values)
  elif k=="ConnectedTo":
   if not isinstance(val,str) or len(val)>128:raise ValueError("ConnectedTo must be an object id")
   if val and val==o.parent_id:raise ValueError("ConnectedTo cannot reference the constraint's own parent")
   scene=self._scene
   if val and scene is not None:
    target=scene.objects.get(val)
    if target is None or target.kind not in ("Part","Sphere","SpawnLocation"):raise ValueError("ConnectedTo must identify an existing physical part")
   o.connected_to=val
  elif k in p:
   if k=="Name":
    if not isinstance(val,str) or not val.strip():raise ValueError("Name must be a non-empty string")
    o.name=val.strip()[:256]
   elif k in ("Anchored","CanCollide","Enabled","LimitsEnabled","MotorEnabled","Item"):
    if not isinstance(val,bool):raise ValueError(k+" must be a boolean")
    setattr(o,p[k],val)
   else:
    number=float(val)
    if not math.isfinite(number):raise ValueError(k+" must be finite")
    limits={"Mass":(.001,1e9),"GravityScale":(-1000.,1000.),"Transparency":(0.,1.),"Restitution":(0.,1.)}
    if k in limits:number=min(limits[k][1],max(limits[k][0],number))
    elif k=="Friction":number=min(1000.,max(0.,number))
    elif k=="Length":number=min(1e7,max(0.,number))
    elif k in ("Stiffness","Damping"):number=min(1e7,max(0.,number))
    elif k=="MotorSpeed":number=min(3600.,max(-3600.,number))
    elif k=="MaxTorque":number=min(1e9,max(0.,number))
    elif k in ("LowerLimit","UpperLimit"):number=min(36000.,max(-36000.,number))
    setattr(o,p[k],number)
    if k in ("LowerLimit","UpperLimit") and o.lower_limit>o.upper_limit:o.lower_limit,o.upper_limit=o.upper_limit,o.lower_limit
  else:raise AttributeError("Unknown property "+k)
  self._changed()
class ScriptRunner:
 def __init__(self,scene,changed,output):self.scene=scene;self.changed=changed;self.output=output;self.stop_event=threading.Event();self.scripts={}
 def _env(self,s,stop_event):
  parent=self.scene.objects.get(s.parent_id)
  if not parent or not parent.enabled:return None
  workspace=SimpleNamespace()
  workspace.FindFirstChild=lambda n:next((ObjectProxy(o,self.changed,self.scene) for o in self.scene.objects.values() if o.name==n),None)
  def log(*a):self.output(" ".join(map(str,a)))
  def safe_wait(seconds=.03):
   try:seconds=float(seconds)
   except (TypeError,ValueError,OverflowError):raise ValueError("wait() needs a finite number")
   if not math.isfinite(seconds):raise ValueError("wait() needs a finite number")
   return stop_event.wait(max(0.,min(seconds,10.)))
  return {"Main":ObjectProxy(parent,self.changed,self.scene),"workspace":workspace,"game":SimpleNamespace(Started=False,Touched=False,Clicked=False,GlobalClicked=False,Used=False),"Vector3":Vector3,"wait":safe_wait,"print":log,"math":__import__("math"),"time":time,
   "__builtins__":{"abs":abs,"min":min,"max":max,"round":round,"range":range,"len":len,"float":float,"int":int,"str":str,"bool":bool,"list":list,"tuple":tuple,"enumerate":enumerate,"dict":dict,"set":set,"sum":sum,"zip":zip,"sorted":sorted,"any":any,"all":all,"isinstance":isinstance,"Exception":Exception,"RuntimeError":RuntimeError,"ValueError":ValueError,"TypeError":TypeError,"KeyError":KeyError,"IndexError":IndexError,"ZeroDivisionError":ZeroDivisionError,"NameError":NameError,"AttributeError":AttributeError}}
 def run(self):
  self.stop();run_event=threading.Event();self.stop_event=run_event;run_scripts={};self.scripts=run_scripts
  for s in list(self.scene.objects.values()):
   if s.kind!="Script" or not s.enabled:continue
   try:
    env=self._env(s,run_event)
    if env is None:continue
    exec(compile(s.script,s.name+".py","exec"),env,env);env["game"].Started=True;run_scripts[s.id]=(s,env)
   except Exception:self.output(traceback.format_exc());run_scripts.pop(s.id,None)
  def loop():
   for s,env in list(run_scripts.values()):
    if run_event.is_set():return
    if self.scene.objects.get(s.id) is not s or not s.enabled or s.parent_id not in self.scene.objects or not self.scene.objects[s.parent_id].enabled:
     run_scripts.pop(s.id,None);continue
    if s.run_on=="Start":
     env["game"].Started=True
     callback=env.get("on_game_started") or env.get("on_start")
     if callable(callback):
      try:callback()
      except Exception:self.output(traceback.format_exc());run_scripts.pop(s.id,None)
   prev=time.monotonic()
   while not run_event.wait(.016):
    now=time.monotonic();dt=min(.1,now-prev);prev=now
    for s,env in list(run_scripts.values()):
     if self.scene.objects.get(s.id) is not s or not s.enabled or s.parent_id not in self.scene.objects or not self.scene.objects[s.parent_id].enabled:run_scripts.pop(s.id,None);continue
     if s.run_on=="Update" and callable(env.get("update")):
      try:env["update"](dt)
      except Exception:self.output(traceback.format_exc());run_scripts.pop(s.id,None)
  self.thread=threading.Thread(target=loop,daemon=True);self.thread.start()
 def dispatch(self,event,target_id=None,*args,script_id=None):
  names={"Touched":"on_touch","Clicked":"on_click","GlobalClicked":"on_global_click","Used":"on_use","KeyPressed":"on_key","Manual":"on_manual"}
  if event=="Touched" and not args:
   player=next((o for o in self.scene.objects.values() if o.name=="Player" and o.kind!="Script"),None)
   if player:args=(ObjectProxy(player,self.changed,self.scene),)
  for s,env in list(self.scripts.values()):
   if self.scene.objects.get(s.id) is not s or not s.enabled or s.parent_id not in self.scene.objects or not self.scene.objects[s.parent_id].enabled:self.scripts.pop(s.id,None);continue
   if s.run_on!=event or (target_id is not None and s.parent_id!=target_id) or (script_id is not None and s.id!=script_id):continue
   flag={"Touched":"Touched","Clicked":"Clicked","GlobalClicked":"GlobalClicked","Used":"Used"}.get(event)
   if flag:setattr(env["game"],flag,True)
   fn=env.get(names.get(event,""))
   if callable(fn):
    try:fn(*args)
    except Exception:self.output(traceback.format_exc());self.scripts.pop(s.id,None)
   if flag:setattr(env["game"],flag,False)
 def stop(self):
  self.stop_event.set();self.scripts.clear()
  thread=getattr(self,"thread",None)
  if thread and thread.is_alive() and thread is not threading.current_thread():thread.join(timeout=.25)
  self.thread=None
