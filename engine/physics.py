"""Sub-stepped AABB physics for Play mode."""
import math
class PhysicsWorld:
    def __init__(self,scene,gravity=(0.,-24.,0.)):
        self.scene=scene;self.gravity=tuple(float(x) for x in gravity)
        if len(self.gravity)!=3 or not all(math.isfinite(x) for x in self.gravity):raise ValueError("Gravity must be three finite values")
        self.velocity={};self.grounded=set()
    def set_velocity(self,oid,value):
        v=[float(x) for x in value]
        if len(v)!=3 or not all(math.isfinite(x) for x in v):raise ValueError("Velocity must be three finite values")
        self.velocity[oid]=v
    @staticmethod
    def half(o):return [max(.02,float(v))/2 for v in o.size]
    def overlaps_other_axes(self,a,b,axis):
        ah=self.half(a);bh=self.half(b)
        return all(axis==i or abs(a.position[i]-b.position[i])<ah[i]+bh[i]-1e-9 for i in range(3))
    def move_axis(self,obj,axis,delta,solids):
        if abs(delta)<1e-12:return False
        old=obj.position[axis];target=old+delta;half=self.half(obj);obj.position[axis]=target;hit=False
        for other in solids:
            if other.id==obj.id or not other.enabled or not other.can_collide or not self.overlaps_other_axes(obj,other,axis):continue
            oh=self.half(other);low=other.position[axis]-oh[axis];high=other.position[axis]+oh[axis]
            if delta>0 and old+half[axis]<=low+1e-7 and target+half[axis]>low:
                obj.position[axis]=min(obj.position[axis],low-half[axis]);hit=True
            elif delta<0 and old-half[axis]>=high-1e-7 and target-half[axis]<high:
                obj.position[axis]=max(obj.position[axis],high+half[axis]);hit=True
        return hit
    def step(self,dt):
        dt=float(dt)
        if not math.isfinite(dt) or dt<=0:return
        dt=min(dt,.1)
        solids=[o for o in list(self.scene.objects.values()) if o.kind in ("Part","Sphere","SpawnLocation") and o.enabled and o.can_collide]
        dynamic=[o for o in solids if not o.anchored]
        max_speed=max((max(abs(v) for v in self.velocity.get(o.id,[0.,0.,0.])) for o in dynamic),default=0.)
        min_size=min((max(.1,min(o.size)) for o in dynamic),default=1.)
        steps=max(1,min(16,int(math.ceil(max_speed*dt/max(.05,min_size*.35)))))
        sub=dt/steps
        for _ in range(steps):
            for obj in dynamic:
                v=self.velocity.setdefault(obj.id,[0.,0.,0.]);self.grounded.discard(obj.id)
                for axis in (0,2,1):
                    v[axis]+=self.gravity[axis]*obj.gravity_scale*sub
                    if self.move_axis(obj,axis,v[axis]*sub,solids):
                        if axis==1 and v[axis]<0:self.grounded.add(obj.id);v[axis]=max(0.,-v[axis]*obj.restitution)
                        else:v[axis]=0.
                if obj.id in self.grounded:
                    damp=max(0.,1.-obj.friction*sub*6);v[0]*=damp;v[2]*=damp
