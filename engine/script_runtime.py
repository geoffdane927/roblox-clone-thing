"""Small object-scoped Python scripting API. Not a security sandbox."""
import threading, time, traceback
from types import SimpleNamespace

class Vector3(SimpleNamespace):
    def __init__(self, x=0, y=0, z=0): super().__init__(x=float(x), y=float(y), z=float(z))
    def __iter__(self): return iter((self.x,self.y,self.z))

class ObjectProxy:
    def __init__(self, obj, changed): object.__setattr__(self,"_obj",obj); object.__setattr__(self,"_changed",changed)
    def __getattr__(self, key):
        obj=object.__getattribute__(self,"_obj")
        if key in ("Position","Rotation","Size","Color"):
            return Vector3(*getattr(obj, key.lower()))
        if key == "Name": return obj.name
        if key == "Anchored": return obj.anchored
        if key == "CanCollide": return obj.can_collide
        if key == "Transparency": return obj.transparency
        if key == "Mass": return obj.mass
        if key == "GravityScale": return obj.gravity_scale
        if key == "Enabled": return obj.enabled
        raise AttributeError(key)
    def __setattr__(self,key,value):
        obj=object.__getattribute__(self,"_obj")
        vectors={"Position":"position","Rotation":"rotation","Size":"size","Color":"color"}
        if key in vectors:
            if isinstance(value, Vector3): value=list(value)
            if not isinstance(value,(tuple,list)) or len(value)!=3: raise ValueError(key+" must have 3 values")
            setattr(obj,vectors[key],[float(v) for v in value])
        elif key=="Name": obj.name=str(value)
        elif key=="Anchored": obj.anchored=bool(value)
        elif key=="CanCollide": obj.can_collide=bool(value)
        elif key=="Transparency": obj.transparency=max(0,min(1,float(value)))
        elif key=="Mass": obj.mass=max(.001,float(value))
        elif key=="GravityScale": obj.gravity_scale=float(value)
        elif key=="Enabled": obj.enabled=bool(value)
        else: raise AttributeError("Unknown or read-only property: "+key)
        object.__getattribute__(self,"_changed")()

class ScriptRunner:
    def __init__(self, scene, changed, output):
        self.scene=scene; self.changed=changed; self.output=output
        self.stop_event=threading.Event(); self.threads=[]
    def stop(self):
        self.stop_event.set()
    def run(self):
        self.stop_event.clear()
        def launch(script_obj):
            parent=self.scene.objects.get(script_obj.parent_id)
            if not parent or not script_obj.enabled: return
            main=ObjectProxy(parent,self.changed)
            workspace=SimpleNamespace()
            workspace.FindFirstChild=lambda name: next((ObjectProxy(x,self.changed) for x in self.scene.objects.values() if x.name==name),None)
            def wait(seconds=.03): self.stop_event.wait(max(0,min(float(seconds),10)))
            def log(*args): self.output(" ".join(map(str,args)))
            env={"Main":main,"workspace":workspace,"Vector3":Vector3,"wait":wait,"print":log,
                 "math":__import__("math"),"time":time,"__builtins__":{"abs":abs,"min":min,"max":max,"round":round,"range":range,"len":len,"float":float,"int":int,"str":str,"bool":bool,"list":list,"tuple":tuple,"enumerate":enumerate}}
            try:
                exec(compile(script_obj.script, script_obj.name+".py","exec"),env,env)
                update=env.get("update")
                if callable(update):
                    previous=time.monotonic()
                    while not self.stop_event.is_set():
                        now=time.monotonic(); update(min(.1,now-previous)); previous=now; self.changed(); time.sleep(.016)
            except Exception: self.output(traceback.format_exc())
        for obj in list(self.scene.objects.values()):
            if obj.kind=="Script": 
                t=threading.Thread(target=launch,args=(obj,),daemon=True); t.start(); self.threads.append(t)
