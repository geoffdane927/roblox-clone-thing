"""Object-scoped Python scripts with lifecycle and interaction callbacks. Not a security sandbox."""
import threading,time,traceback,math
from types import SimpleNamespace
from .scene import SceneObject
class ScriptStopped(BaseException):pass
class Vector3(SimpleNamespace):
 def __init__(self,x=0,y=0,z=0):
  if isinstance(x,(tuple,list,Vector3)) and y==0 and z==0:x,y,z=x
  values=[float(x),float(y),float(z)]
  if not all(math.isfinite(v) for v in values):raise ValueError("Vector3 components must be finite")
  super().__init__(x=values[0],y=values[1],z=values[2])
 def __iter__(self):return iter((self.x,self.y,self.z))
 def __getitem__(self,index):return (self.x,self.y,self.z)[index]
 def __repr__(self):return "Vector3("+str(self.x)+", "+str(self.y)+", "+str(self.z)+")"
 def _v(self,value):
  if isinstance(value,Vector3):return value
  if isinstance(value,(tuple,list)) and len(value)==3:return Vector3(*value)
  raise TypeError("Expected a Vector3 or three-component sequence")
 def __add__(self,value):
  v=self._v(value);return Vector3(self.x+v.x,self.y+v.y,self.z+v.z)
 def __sub__(self,value):
  v=self._v(value);return Vector3(self.x-v.x,self.y-v.y,self.z-v.z)
 def __mul__(self,value):
  if isinstance(value,(int,float)):return Vector3(self.x*value,self.y*value,self.z*value)
  v=self._v(value);return Vector3(self.x*v.x,self.y*v.y,self.z*v.z)
 def __rmul__(self,value):return self*value
 def __neg__(self):return Vector3(-self.x,-self.y,-self.z)
 def __truediv__(self,value):
  value=float(value)
  if not math.isfinite(value):raise ValueError("Vector3 divisor must be finite")
  if abs(value)<1e-12:raise ZeroDivisionError("Vector3 division by zero")
  return Vector3(self.x/value,self.y/value,self.z/value)
 @property
 def Magnitude(self):return math.sqrt(self.x*self.x+self.y*self.y+self.z*self.z)
 @property
 def Unit(self):
  length=self.Magnitude
  return self/length if length>1e-12 else Vector3()
 def Dot(self,value):
  v=self._v(value);return self.x*v.x+self.y*v.y+self.z*v.z
 def Cross(self,value):
  v=self._v(value);return Vector3(self.y*v.z-self.z*v.y,self.z*v.x-self.x*v.z,self.x*v.y-self.y*v.x)
 def Lerp(self,value,alpha):
  v=self._v(value);a=float(alpha);return self+(v-self)*a
class GameState:
 def __init__(self):self.Started=False;self.Touched=False;self.Clicked=False;self.GlobalClicked=False;self.Used=False;self.Damaged=False;self.Died=False;self.Spawned=False;self.Update=False;self.KeyPressed=False;self.Manual=False;self.Key="";self.DeltaTime=0.;self.CameraPosition=Vector3();self.CameraDirection=Vector3(0,0,-1);self._money=0.;self._lock=threading.RLock()
 @property
 def Money(self):
  with self._lock:return self._money
 @Money.setter
 def Money(self,value):
  value=float(value)
  if not math.isfinite(value):raise ValueError("Money must be finite")
  with self._lock:self._money=max(0.,min(1e12,value))
 def AddMoney(self,amount):
  amount=float(amount)
  if not math.isfinite(amount):raise ValueError("Money amount must be finite")
  with self._lock:self._money=max(0.,min(1e12,self._money+amount));return self._money
 def SpendMoney(self,amount):
  amount=float(amount)
  if not math.isfinite(amount) or amount<0:raise ValueError("Cost must be finite and non-negative")
  with self._lock:
   if self._money<amount:return False
   self._money-=amount;return True
class ObjectProxy:
 def __init__(self,obj,changed,scene=None,physics=None,dispatch=None):object.__setattr__(self,"_obj",obj);object.__setattr__(self,"_changed",changed);object.__setattr__(self,"_scene",scene);object.__setattr__(self,"_physics",physics);object.__setattr__(self,"_dispatch",dispatch)
 def __getattr__(self,k):
  o=self._obj;v={"Position":"position","Rotation":"rotation","Size":"size","Color":"color","Axis":"axis","AttachmentA":"attachment_a","AttachmentB":"attachment_b"};p={"Name":"name","Anchored":"anchored","CanCollide":"can_collide","Transparency":"transparency","Mass":"mass","GravityScale":"gravity_scale","Friction":"friction","Restitution":"restitution","Enabled":"enabled","ConnectedTo":"connected_to","Length":"length","Stiffness":"stiffness","Damping":"damping","MotorSpeed":"motor_speed","MaxTorque":"max_torque","LowerLimit":"lower_limit","UpperLimit":"upper_limit","LimitsEnabled":"limits_enabled","MotorEnabled":"motor_enabled","Item":"is_item","IsNPC":"is_npc","Health":"health","MaxHealth":"max_health","IsProjectile":"is_projectile","Damage":"damage"}
  if k in v:return Vector3(*getattr(o,v[k]))
  if k in p:return getattr(o,p[k])
  if k=="Velocity":return Vector3(*(self._physics.velocity.get(o.id,[0.,0.,0.]) if self._physics else [0.,0.,0.]))
  if k=="TakeDamage":
   def take_damage(amount,source=None):
    amount=float(amount)
    if not math.isfinite(amount) or amount<0:raise ValueError("Damage must be finite and non-negative")
    if not o.enabled or o.health<=0:return 0.
    dealt=min(o.health,amount);o.health-=dealt;self._changed()
    if self._dispatch:self._dispatch("Damaged",o.id,dealt,source)
    if o.health<=0:
     o.health=0.;self._changed()
     # Deliver Died while the NPC's scripts are still eligible to run.
     if self._dispatch:self._dispatch("Died",o.id,source)
     o.enabled=False;self._changed()
    return dealt
   return take_damage
  if k=="Heal":
   def heal(amount):
    amount=float(amount)
    if not math.isfinite(amount) or amount<0:raise ValueError("Healing must be finite and non-negative")
    o.health=min(o.max_health,o.health+amount)
    if o.is_npc and o.health>0:o.enabled=True
    self._changed();return o.health
   return heal
  if k=="ApplyImpulse":
   def impulse(value):
    if self._physics:self._physics.apply_impulse(o.id,value)
   return impulse
  if k=="ApplyForce":
   def force(value):
    if self._physics:self._physics.apply_force(o.id,value)
   return force
  if k=="SetVelocity":
   def velocity(value):
    if self._physics:self._physics.set_velocity(o.id,value)
   return velocity
  if k=="Destroy":
   def destroy():
    if self._scene:self._scene.remove(o.id);self._changed()
   return destroy
  raise AttributeError(k)
 def __setattr__(self,k,val):
  o=self._obj;v={"Position":"position","Rotation":"rotation","Size":"size","Color":"color","Axis":"axis","AttachmentA":"attachment_a","AttachmentB":"attachment_b"};p={"Name":"name","Anchored":"anchored","CanCollide":"can_collide","Transparency":"transparency","Mass":"mass","GravityScale":"gravity_scale","Friction":"friction","Restitution":"restitution","Enabled":"enabled","ConnectedTo":"connected_to","Length":"length","Stiffness":"stiffness","Damping":"damping","MotorSpeed":"motor_speed","MaxTorque":"max_torque","LowerLimit":"lower_limit","UpperLimit":"upper_limit","LimitsEnabled":"limits_enabled","MotorEnabled":"motor_enabled","Item":"is_item","IsNPC":"is_npc","Health":"health","MaxHealth":"max_health","IsProjectile":"is_projectile","Damage":"damage"}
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
   elif k in ("Anchored","CanCollide","Enabled","LimitsEnabled","MotorEnabled","Item","IsNPC","IsProjectile"):
    if not isinstance(val,bool):raise ValueError(k+" must be a boolean")
    setattr(o,p[k],val)
   else:
    number=float(val)
    if not math.isfinite(number):raise ValueError(k+" must be finite")
    limits={"Mass":(.001,1e9),"GravityScale":(-1000.,1000.),"Transparency":(0.,1.),"Restitution":(0.,1.),"Health":(0.,1e9),"MaxHealth":(0.,1e9),"Damage":(0.,1e9)}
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
  if k=="MaxHealth" and o.health>o.max_health:o.health=o.max_health
  if k=="Health":o.health=min(o.max_health,max(0.,o.health))
  if k in ("Health","MaxHealth") and o.is_npc and o.health<=0 and o.enabled:
   if self._dispatch:self._dispatch("Died",o.id,None)
   o.enabled=False
  self._changed()
class ScriptRunner:
 def __init__(self,scene,changed,output):self.scene=scene;self.changed=changed;self.output=output;self.stop_event=threading.Event();self.scripts={};self.physics=None;self.game_state=GameState();self.equip_item_callback=None;self.camera_yaw=0.;self.camera_pitch=0.;self._start_lock=threading.Lock();self._start_local=threading.local()
 def _env(self,s,stop_event):
  parent=self.scene.objects.get(s.parent_id)
  if not parent or not parent.enabled:return None
  workspace=SimpleNamespace()
  proxy=lambda obj:ObjectProxy(obj,self.changed,self.scene,self.physics,self.dispatch)
  workspace.FindFirstChild=lambda n:next((proxy(o) for o in list(self.scene.objects.values()) if o.name==n and o.enabled),None)
  workspace.FindAll=lambda n:[proxy(o) for o in list(self.scene.objects.values()) if o.name==n and o.enabled]
  workspace.GetChildren=lambda parent=None:[proxy(o) for o in self.scene.children(parent._obj.id if isinstance(parent,ObjectProxy) else (parent or self.scene.root_id))]
  def vector3(value):
   values=list(value) if isinstance(value,(list,tuple,Vector3)) else []
   if len(values)!=3:raise ValueError("Vector must have three values")
   values=[float(v) for v in values]
   if not all(math.isfinite(v) for v in values):raise ValueError("Vector values must be finite")
   return values
  def boolean(value,label):
   if not isinstance(value,bool):raise ValueError(label+" must be True or False")
   return value
  def ensure_room():
   if len(self.scene.objects)>=50000:raise RuntimeError("Runtime scene object limit (50,000) reached")
  def spawn_part(position=(0,5,0),size=(1,1,1),color=(.7,.7,.8),anchored=False,can_collide=True,name="Part"):
   ensure_room()
   obj=SceneObject(name=str(name)[:256] or "Part",kind="Part",position=vector3(position),size=vector3(size),color=[min(1.,max(0.,v)) for v in vector3(color)],anchored=boolean(anchored,"Anchored"),can_collide=boolean(can_collide,"CanCollide"))
   self.scene.add(obj);self.changed();self.dispatch("Spawned");return proxy(obj)
  workspace.SpawnPart=spawn_part
  def spawn_sphere(position=(0,5,0),radius=.5,color=(.8,.6,.2),anchored=False):
   radius=float(radius)
   if not math.isfinite(radius) or radius<=0:raise ValueError("Sphere radius must be positive and finite")
   ensure_room()
   obj=SceneObject(name="Sphere",kind="Sphere",position=vector3(position),size=[radius*2]*3,color=[min(1.,max(0.,v)) for v in vector3(color)],anchored=boolean(anchored,"Anchored"))
   self.scene.add(obj);self.changed();self.dispatch("Spawned");return proxy(obj)
  workspace.SpawnSphere=spawn_sphere
  def spawn_npc(position=(0,3,0),health=100,size=(1,2,1),name="NPC"):
   hp=float(health)
   if not math.isfinite(hp) or hp<=0:raise ValueError("NPC health must be positive and finite")
   ensure_room()
   obj=SceneObject(name=str(name)[:256] or "NPC",kind="Part",position=vector3(position),size=vector3(size),color=[.8,.25,.25],anchored=False,mass=70,is_npc=True,health=hp,max_health=hp)
   self.scene.add(obj);self.changed();self.dispatch("Spawned",obj.id);return proxy(obj)
  workspace.SpawnNPC=spawn_npc
  def spawn_projectile(origin,direction,speed=40,damage=25,size=.25):
   pos=vector3(origin);direction=vector3(direction);length=math.sqrt(sum(v*v for v in direction))
   if length<1e-9:raise ValueError("Projectile direction cannot be zero")
   speed=float(speed);damage=float(damage);radius=float(size)
   if not all(math.isfinite(v) for v in (speed,damage,radius)) or speed<0 or damage<0 or radius<=0:raise ValueError("Projectile settings must be finite and valid")
   pos=[pos[i]+direction[i]/length*(radius+.7) for i in range(3)]
   owner=next((item for item in list(self.scene.objects.values()) if item.name=="Player" and item.enabled),parent)
   ensure_room()
   obj=SceneObject(name="Projectile",kind="Sphere",position=pos,size=[radius*2]*3,color=[1.,.75,.15],anchored=False,can_collide=True,friction=0.,restitution=.1,is_projectile=True,damage=damage,owner_id=owner.id)
   self.scene.add(obj);self.changed()
   if self.physics:self.physics.set_velocity(obj.id,[v/length*speed for v in direction])
   self.dispatch("Spawned",obj.id);return proxy(obj)
  workspace.SpawnProjectile=spawn_projectile
  workspace.SpawnInDirection=spawn_projectile
  def get_parts_in_radius(center,radius):
   center=vector3(center);radius=float(radius)
   if not math.isfinite(radius) or radius<0:raise ValueError("Radius must be finite and non-negative")
   return [proxy(o) for o in list(self.scene.objects.values()) if o.kind in ("Part","Sphere","SpawnLocation") and o.enabled and sum((o.position[i]-center[i])**2 for i in range(3))<=radius*radius]
  workspace.GetPartsInRadius=get_parts_in_radius
  workspace.Destroy=lambda obj:(self.scene.remove(obj._obj.id if isinstance(obj,ObjectProxy) else str(obj)),self.changed())
  def equip_item(item):
   if not isinstance(item,ObjectProxy):raise TypeError("EquipItem expects an object such as Main")
   obj=item._obj
   if self.scene.objects.get(obj.id) is not obj or obj.kind not in ("Part","Sphere","SpawnLocation") or not obj.enabled:raise ValueError("Only an enabled physical scene object can be equipped")
   obj.is_item=True
   self.changed()
   if self.equip_item_callback:self.equip_item_callback(obj.id)
   return True
  self.game_state.EquipItem=equip_item
  def log(*a):self.output(" ".join(map(str,a)))
  def safe_wait(seconds=.03):
   try:seconds=float(seconds)
   except (TypeError,ValueError,OverflowError):raise ValueError("wait() needs a finite number")
   if not math.isfinite(seconds):raise ValueError("wait() needs a finite number")
   yielding=getattr(self._start_local,"active",False)
   if yielding:self._start_lock.release()
   try:stopped=stop_event.wait(max(.001,min(seconds,10.)))
   finally:
    if yielding:self._start_lock.acquire()
   if stopped:raise ScriptStopped()
   return False
  return {"Main":ObjectProxy(parent,self.changed,self.scene,self.physics,self.dispatch),"workspace":workspace,"game":self.game_state,"Vector3":Vector3,"wait":safe_wait,"print":log,"math":__import__("math"),"random":__import__("random"),"time":time,
   "__builtins__":{"abs":abs,"min":min,"max":max,"round":round,"range":range,"len":len,"float":float,"int":int,"str":str,"bool":bool,"list":list,"tuple":tuple,"enumerate":enumerate,"dict":dict,"set":set,"sum":sum,"zip":zip,"sorted":sorted,"any":any,"all":all,"isinstance":isinstance,"Exception":Exception,"RuntimeError":RuntimeError,"ValueError":ValueError,"TypeError":TypeError,"KeyError":KeyError,"IndexError":IndexError,"ZeroDivisionError":ZeroDivisionError,"NameError":NameError,"AttributeError":AttributeError}}
 def _run_start_callback(self,s,env,callback,run_event):
  with self._start_lock:
   if run_event.is_set() or self.scene.objects.get(s.id) is not s:return
   parent=self.scene.objects.get(s.parent_id)
   if parent is None or not parent.enabled or not s.enabled:return
   self._start_local.active=True
   try:callback()
   except ScriptStopped:pass
   except Exception:self.output(traceback.format_exc());self.scripts.pop(s.id,None)
   finally:self._start_local.active=False
 def run(self):
  self.stop();self.game_state=GameState();self.game_state.Started=True
  player=next((o for o in list(self.scene.objects.values()) if o.name=="Player" and o.enabled),None)
  if player:
   yaw=math.radians(self.camera_yaw);pitch=math.radians(self.camera_pitch)
   self.game_state.CameraPosition=Vector3(player.position[0],player.position[1]+1.15,player.position[2])
   self.game_state.CameraDirection=Vector3(math.sin(yaw)*math.cos(pitch),math.sin(pitch),-math.cos(yaw)*math.cos(pitch))
  run_event=threading.Event();self.stop_event=run_event;run_scripts={};self.scripts=run_scripts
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
      threading.Thread(target=self._run_start_callback,args=(s,env,callback,run_event),daemon=True).start()
   prev=time.monotonic()
   while not run_event.wait(.016):
    now=time.monotonic();dt=min(.1,now-prev);prev=now
    for s,env in list(run_scripts.values()):
     if self.scene.objects.get(s.id) is not s or not s.enabled or s.parent_id not in self.scene.objects or not self.scene.objects[s.parent_id].enabled:run_scripts.pop(s.id,None);continue
     if s.run_on=="Update" and callable(env.get("update")):
      env["game"].Update=True;env["game"].DeltaTime=dt
      try:env["update"](dt)
      except Exception:self.output(traceback.format_exc());run_scripts.pop(s.id,None)
      finally:env["game"].Update=False
  self.thread=threading.Thread(target=loop,daemon=True);self.thread.start()
 def dispatch(self,event,target_id=None,*args,script_id=None):
  names={"Touched":"on_touch","Clicked":"on_click","GlobalClicked":"on_global_click","Used":"on_use","Damaged":"on_damaged","Died":"on_died","Spawned":"on_spawned","KeyPressed":"on_key","Manual":"on_manual"}
  if event=="Touched" and not args:
   player=next((o for o in self.scene.objects.values() if o.name=="Player" and o.kind!="Script"),None)
   if player:args=(ObjectProxy(player,self.changed,self.scene,self.physics,self.dispatch),)
  for s,env in list(self.scripts.values()):
   if self.scene.objects.get(s.id) is not s or not s.enabled or s.parent_id not in self.scene.objects or not self.scene.objects[s.parent_id].enabled:self.scripts.pop(s.id,None);continue
   parent=self.scene.objects.get(s.parent_id)
   # An equipped item can keep its script's default Start trigger and still
   # receive on_global_click. This prevents the common "equipped but never fires"
   # setup mistake while preserving explicit non-Start trigger choices.
   implicit_item_click=(event=="GlobalClicked" and s.run_on=="Start" and parent is not None
                        and parent.is_item and callable(env.get("on_global_click")))
   if (s.run_on!=event and not implicit_item_click) or (target_id is not None and s.parent_id!=target_id) or (script_id is not None and s.id!=script_id):continue
   flag={"Touched":"Touched","Clicked":"Clicked","GlobalClicked":"GlobalClicked","Used":"Used","Damaged":"Damaged","Died":"Died","Spawned":"Spawned","KeyPressed":"KeyPressed","Manual":"Manual"}.get(event)
   if flag:setattr(env["game"],flag,True)
   if event=="KeyPressed" and args:env["game"].Key=str(args[0])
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
