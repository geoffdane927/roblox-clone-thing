"""Small fixed-step-friendly AABB physics used in Play mode.

Supports gravity, mass-independent acceleration, anchored/static bodies, axis-aligned
solid contacts, ground detection, friction and restitution. Rotation-aware convex
collision and joints are future work.
"""
class PhysicsWorld:
 def __init__(self,scene,gravity=(0.,-24.,0.)):
  self.scene=scene;self.gravity=gravity;self.velocity={};self.grounded=set()
 def set_velocity(self,oid,value):self.velocity[oid]=[float(x) for x in value]
 def step(self,dt):
  dt=max(0.,min(float(dt),1/30))
  solids=[o for o in self.scene.objects.values() if o.kind in ("Part","Sphere","SpawnLocation") and o.can_collide and o.enabled]
  for obj in solids:
   if obj.anchored:continue
   v=self.velocity.setdefault(obj.id,[0.,0.,0.]);v[1]+=self.gravity[1]*obj.gravity_scale*dt
   old=list(obj.position);obj.position=[obj.position[i]+v[i]*dt for i in range(3)];self.grounded.discard(obj.id)
   half=[max(.02,n)/2 for n in obj.size]
   for other in solids:
    if other.id==obj.id:continue
    oh=[max(.02,n)/2 for n in other.size]
    # Resolve vertical contacts when the bodies overlap in X/Z.
    ox,oy,oz=other.position
    overlap_x=abs(obj.position[0]-ox)<half[0]+oh[0]
    overlap_z=abs(obj.position[2]-oz)<half[2]+oh[2]
    if overlap_x and overlap_z:
     bottom=obj.position[1]-half[1];top=oy+oh[1];previous_bottom=old[1]-half[1]
     if v[1]<=0 and previous_bottom>=top-.08 and bottom<top:
      obj.position[1]=top+half[1];v[1]=max(0.,-v[1]*obj.restitution)
      v[0]*=max(0.,1.-obj.friction*dt*5);v[2]*=max(0.,1.-obj.friction*dt*5);self.grounded.add(obj.id)
     elif v[1]>0 and old[1]+half[1]<=oy-oh[1]+.08 and obj.position[1]+half[1]>oy-oh[1]:
      obj.position[1]=oy-oh[1]-half[1];v[1]=0.
    # Horizontal side contacts: only resolve when vertical intervals overlap.
    vertical=abs(obj.position[1]-oy)<half[1]+oh[1]
    if vertical:
     if abs(obj.position[2]-oz)<half[2]+oh[2] and abs(obj.position[0]-ox)<half[0]+oh[0]:
      if old[0]<=ox and v[0]>0:obj.position[0]=ox-oh[0]-half[0];v[0]=0.
      elif old[0]>=ox and v[0]<0:obj.position[0]=ox+oh[0]+half[0];v[0]=0.
     if abs(obj.position[0]-ox)<half[0]+oh[0] and abs(obj.position[2]-oz)<half[2]+oh[2]:
      if old[2]<=oz and v[2]>0:obj.position[2]=oz-oh[2]-half[2];v[2]=0.
      elif old[2]>=oz and v[2]<0:obj.position[2]=oz+oh[2]+half[2];v[2]=0.
