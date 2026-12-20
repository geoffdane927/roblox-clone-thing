"""Deterministic lightweight AABB physics for the editor's Play mode."""
from __future__ import annotations
import math

class PhysicsWorld:
    def __init__(self, scene, gravity=(0.0,-24.0,0.0)):
        self.scene=scene
        self.gravity=gravity
        self.velocity={}
        self.grounded=set()

    def set_velocity(self, object_id, velocity):
        self.velocity[object_id]=[float(v) for v in velocity]

    def step(self, dt):
        dt=max(0.0,min(float(dt),1/20))
        solids=[o for o in self.scene.objects.values() if o.kind in ("Part","Sphere","SpawnLocation") and o.can_collide and o.enabled]
        for obj in solids:
            if obj.anchored: continue
            v=self.velocity.setdefault(obj.id,[0.0,0.0,0.0])
            v[1]+=self.gravity[1]*obj.gravity_scale*dt
            old=list(obj.position)
            obj.position=[obj.position[i]+v[i]*dt for i in range(3)]
            self.grounded.discard(obj.id)
            for other in solids:
                if other.id==obj.id: continue
                # Resolve vertical contacts first; this is stable for platform-style games.
                ox,oy,oz=other.position; sx,sy,sz=[max(.02,n)/2 for n in other.size]
                ax,ay,az=[max(.02,n)/2 for n in obj.size]
                overlap_x=abs(obj.position[0]-ox)<ax+sx
                overlap_z=abs(obj.position[2]-oz)<az+sz
                if not (overlap_x and overlap_z): continue
                bottom=obj.position[1]-ay; top=oy+sy
                previous_bottom=old[1]-ay
                if v[1]<=0 and previous_bottom>=top-0.06 and bottom<top:
                    obj.position[1]=top+ay; v[1]=max(0.0,-v[1]*obj.restitution)
                    v[0]*=max(0.0,1.0-obj.friction*dt*5); v[2]*=max(0.0,1.0-obj.friction*dt*5)
                    self.grounded.add(obj.id)
                elif v[1]>0 and old[1]+ay<=oy-sy/2+0.06 and obj.position[1]+ay>oy-sy/2:
                    obj.position[1]=oy-sy/2-ay; v[1]=0.0
