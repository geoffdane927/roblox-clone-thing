"""Sub-stepped AABB physics for Play mode."""
import math
class PhysicsWorld:
    def __init__(self,scene,gravity=(0.,-24.,0.)):
        self.scene=scene
        try:self.gravity=tuple(float(x) for x in gravity)
        except (TypeError,ValueError,OverflowError) as exc:raise ValueError("Gravity must be three finite values") from exc
        if len(self.gravity)!=3 or not all(math.isfinite(x) for x in self.gravity):raise ValueError("Gravity must be three finite values")
        self.gravity=tuple(max(-10000.,min(10000.,x)) for x in self.gravity)
        self.velocity={};self.grounded=set()
    def set_velocity(self,oid,value):
        if not isinstance(oid,str) or not oid:raise ValueError("Body id must be a non-empty string")
        try:v=[float(x) for x in value]
        except (TypeError,ValueError,OverflowError) as exc:raise ValueError("Velocity must be three finite values") from exc
        if len(v)!=3 or not all(math.isfinite(x) for x in v):raise ValueError("Velocity must be three finite values")
        self.velocity[oid]=[max(-10000.,min(10000.,x)) for x in v]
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
    def resolve_overlaps(self,obj,solids):
        """Push a body out of pre-existing penetrations before integrating."""
        ah=self.half(obj)
        for other in solids:
            if other.id==obj.id or not other.enabled or not other.can_collide:continue
            bh=self.half(other)
            penetration=[ah[i]+bh[i]-abs(obj.position[i]-other.position[i]) for i in range(3)]
            if min(penetration)<=0:continue
            axis=min(range(3),key=lambda i:penetration[i])
            direction=1. if obj.position[axis]>=other.position[axis] else -1.
            obj.position[axis]+=direction*(penetration[axis]+1e-7)
            velocity=self.velocity.setdefault(obj.id,[0.,0.,0.])
            if velocity[axis]*direction<0:velocity[axis]=0.
            if axis==1 and direction>0:self.grounded.add(obj.id)
    def step(self,dt):
        try:dt=float(dt)
        except (TypeError,ValueError,OverflowError):return
        if not math.isfinite(dt) or dt<=0:return
        dt=min(dt,.1)
        bodies=[o for o in list(self.scene.objects.values()) if o.kind in ("Part","Sphere","SpawnLocation") and o.enabled]
        solids=[o for o in bodies if o.can_collide]
        dynamic=[o for o in bodies if not o.anchored]
        active_ids={o.id for o in dynamic}
        for oid in list(self.velocity):
            if oid not in active_ids:self.velocity.pop(oid,None)
        self.grounded.intersection_update(active_ids)
        max_speed=max((max(abs(v) for v in self.velocity.get(o.id,[0.,0.,0.])) for o in dynamic),default=0.)
        min_size=min((max(.1,min(o.size)) for o in dynamic),default=1.)
        steps=max(1,min(16,int(math.ceil(max_speed*dt/max(.05,min_size*.35)))))
        sub=dt/steps
        for _ in range(steps):
            for obj in dynamic:
                v=self.velocity.setdefault(obj.id,[0.,0.,0.]);self.grounded.discard(obj.id)
                self.resolve_overlaps(obj,solids)
                for axis in (0,2,1):
                    v[axis]=max(-10000.,min(10000.,v[axis]+self.gravity[axis]*obj.gravity_scale*sub))
                    if self.move_axis(obj,axis,v[axis]*sub,solids):
                        if axis==1 and v[axis]<0:self.grounded.add(obj.id);v[axis]=max(0.,-v[axis]*obj.restitution)
                        else:v[axis]=0.
                obj.position=[max(-1e7,min(1e7,x)) for x in obj.position]
                if obj.id in self.grounded:
                    damp=max(0.,1.-min(1000.,obj.friction)*sub*6);v[0]*=damp;v[2]*=damp
