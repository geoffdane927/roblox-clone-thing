"""Position-Verlet physics with continuous swept oriented-box collision resolution.

The integrator stores each body's previous position. Velocity is reconstructed
from the current/previous positions, so acceleration is integrated with the
position-Verlet equation. The public velocity mapping remains available for
controllers and backwards compatibility.
"""
import math

from .collision import obb_contact, obb_manifold, rotation_axes, sweep_obb


class PhysicsWorld:
    MAX_SPEED = 10000.0
    MAX_POSITION = 1e7

    def __init__(self, scene, gravity=(0.0, -24.0, 0.0)):
        self.scene = scene
        try:
            self.gravity = tuple(float(x) for x in gravity)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Gravity must be three finite values") from exc
        if len(self.gravity) != 3 or not all(math.isfinite(x) for x in self.gravity):
            raise ValueError("Gravity must be three finite values")
        self.gravity = tuple(max(-10000.0, min(10000.0, x)) for x in self.gravity)
        self.velocity = {}
        self.grounded = set()
        self.previous_position = {}
        self.previous_dt = {}
        self.last_position = {}
        self._reported_velocity = {}
        self.forces = {}
        self.angular_velocity = {}
        self.angular_acceleration = {}
        self.torques = {}
        self.joint_angles = {}
        self.contacts = set()

    def set_velocity(self, oid, value):
        if not isinstance(oid, str) or not oid:
            raise ValueError("Body id must be a non-empty string")
        try:
            v = [float(x) for x in value]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Velocity must be three finite values") from exc
        if len(v) != 3 or not all(math.isfinite(x) for x in v):
            raise ValueError("Velocity must be three finite values")
        v = [max(-self.MAX_SPEED, min(self.MAX_SPEED, x)) for x in v]
        self.velocity[oid] = v[:]
        self._reported_velocity[oid] = v[:]
        obj = self.scene.objects.get(oid)
        if obj is not None and oid in self.previous_position:
            dt = self.previous_dt.get(oid, 1.0 / 60.0)
            self.previous_position[oid] = [obj.position[i] - v[i] * dt for i in range(3)]

    def set_angular_velocity(self, oid, value):
        if not isinstance(oid,str) or oid not in self.scene.objects:
            raise ValueError("Unknown body id")
        try:values=[float(x) for x in value]
        except (TypeError,ValueError,OverflowError) as exc:raise ValueError("Angular velocity must be three finite values") from exc
        if len(values)!=3 or not all(math.isfinite(x) for x in values):raise ValueError("Angular velocity must be three finite values")
        self.angular_velocity[oid]=[max(-100.,min(100.,x)) for x in values]

    def apply_torque(self, oid, torque):
        obj=self.scene.objects.get(oid) if isinstance(oid,str) else None
        if obj is None or obj.anchored:return
        try:values=[float(x) for x in torque]
        except (TypeError,ValueError,OverflowError) as exc:raise ValueError("Torque must be three finite values") from exc
        if len(values)!=3 or not all(math.isfinite(x) for x in values):raise ValueError("Torque must be three finite values")
        current=self.torques.setdefault(oid,[0.,0.,0.])
        for i in range(3):current[i]=max(-1e9,min(1e9,current[i]+values[i]))

    def apply_force(self, oid, force):
        """Accumulate a force for the next step; acceleration is force / mass."""
        if not isinstance(oid, str) or oid not in self.scene.objects:
            raise ValueError("Unknown body id")
        try:
            values = [float(x) for x in force]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Force must be three finite values") from exc
        if len(values) != 3 or not all(math.isfinite(x) for x in values):
            raise ValueError("Force must be three finite values")
        current = self.forces.setdefault(oid, [0.0, 0.0, 0.0])
        for i in range(3):
            current[i] = max(-1e9, min(1e9, current[i] + values[i]))

    def apply_impulse(self, oid, impulse):
        """Apply an instantaneous momentum change, respecting body mass."""
        obj = self.scene.objects.get(oid) if isinstance(oid, str) else None
        if obj is None or obj.anchored:
            return
        try:
            values = [float(x) for x in impulse]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Impulse must be three finite values") from exc
        if len(values) != 3 or not all(math.isfinite(x) for x in values):
            raise ValueError("Impulse must be three finite values")
        mass = max(0.001, float(obj.mass))
        velocity = self.velocity.setdefault(oid, [0.0, 0.0, 0.0])
        self.set_velocity(oid, [velocity[i] + values[i] / mass for i in range(3)])

    @staticmethod
    def _wrap_degrees(value):
        return (float(value)+180.0)%360.0-180.0

    @staticmethod
    def half(obj):
        return [max(0.02, float(v)) / 2.0 for v in obj.size]

    def overlaps_other_axes(self, a, b, axis):
        ah = self.half(a)
        bh = self.half(b)
        return all(axis == i or abs(a.position[i] - b.position[i]) < ah[i] + bh[i] - 1e-9 for i in range(3))

    def move_axis(self, obj, axis, delta, solids):
        """Sweep an OBB along one world axis and stop at the earliest SAT impact."""
        if abs(delta) < 1e-12:
            return False
        displacement = [0.0, 0.0, 0.0]
        displacement[axis] = float(delta)
        best_fraction = 1.0
        hit_objects = []
        for other in solids:
            if other.id == obj.id or obj.owner_id==other.id or other.owner_id==obj.id or not other.enabled or not other.can_collide:
                continue
            # Initial overlaps are handled by resolve_overlaps before integration.
            if obb_contact(obj, other) is not None:
                continue
            hit = sweep_obb(obj, other, displacement)
            if hit is None:
                continue
            fraction, _normal = hit
            # The first-person character is a moving body controlled by the
            # character controller. Transfer a deliberately limited amount of
            # its horizontal motion to light/dynamic props when it walks into
            # them. Static geometry and very heavy props remain effectively
            # immovable; the target speed cap prevents runaway acceleration
            # across the physics substeps of a single frame.
            if (obj.name == "Player" and not other.anchored
                    and other.kind in ("Part", "Sphere", "SpawnLocation")
                    and axis in (0, 2) and delta * _normal[axis] > 0):
                player_mass = max(0.001, float(obj.mass))
                other_mass = max(0.001, float(other.mass))
                player_speed = abs(self.velocity.get(obj.id, [0.0] * 3)[axis])
                target_speed = min(3.25, max(0.65, player_speed * 0.35))
                target_speed *= player_mass / (player_mass + other_mass)
                direction = 1.0 if delta > 0 else -1.0
                other_velocity = self.velocity.setdefault(other.id, [0.0, 0.0, 0.0])[:]
                current_along = other_velocity[axis] * direction
                if current_along < target_speed:
                    other_velocity[axis] = direction * target_speed
                    self.set_velocity(other.id, other_velocity)
            if fraction <= best_fraction + 1e-8:
                if fraction < best_fraction - 1e-8:
                    hit_objects = []
                best_fraction = min(best_fraction, fraction)
                hit_objects.append(other)
        if not hit_objects:
            obj.position[axis] += delta
            return False
        safe_fraction = max(0.0, best_fraction - 1e-6)
        obj.position[axis] += delta * safe_fraction
        for other in hit_objects:
            self.contacts.add(frozenset((obj.id, other.id)))
        return True

    def resolve_overlaps(self, obj, solids):
        """Depenetrate an initially overlapping oriented box using SAT's MTV."""
        supported = False
        for other in solids:
            if other.id == obj.id or obj.owner_id==other.id or other.owner_id==obj.id or not other.enabled or not other.can_collide:
                continue
            contact = obb_contact(obj, other)
            if contact is None:
                continue
            normal, penetration, _point = contact
            self.contacts.add(frozenset((obj.id, other.id)))
            obj.position = [obj.position[i] - normal[i] * (penetration + 1e-7)
                            for i in range(3)]
            velocity = self.velocity.setdefault(obj.id, [0.0, 0.0, 0.0])
            inward = sum(velocity[i] * normal[i] for i in range(3))
            if inward > 0:
                for i in range(3):
                    velocity[i] -= normal[i] * inward
            if normal[1] < -0.5:
                supported = True
        return supported

    @staticmethod
    def _rotate_offset(rotation, offset):
        x,y,z=[math.radians(v) for v in rotation]
        cx,sx=math.cos(x),math.sin(x);cy,sy=math.cos(y),math.sin(y);cz,sz=math.cos(z),math.sin(z)
        # Euler X then Y then Z, matching the viewport transform order.
        v=[float(offset[0]),float(offset[1]),float(offset[2])]
        v=[v[0],cx*v[1]-sx*v[2],sx*v[1]+cx*v[2]]
        v=[cy*v[0]+sy*v[2],v[1],-sy*v[0]+cy*v[2]]
        return [cz*v[0]-sz*v[1],sz*v[0]+cz*v[1],v[2]]

    def _anchor(self,obj,local):
        rotated=self._rotate_offset(obj.rotation,local)
        return [obj.position[i]+rotated[i] for i in range(3)]

    @staticmethod
    def _inverse_mass(obj):
        return 0.0 if obj is None or obj.anchored or not obj.enabled else 1.0/max(.001,float(obj.mass))

    def _solve_motor(self,joint,a,b,dt):
        if joint.kind not in ("Motor","Hinge"):return
        axis=self._rotate_offset(a.rotation,joint.axis)
        length=math.sqrt(sum(x*x for x in axis))
        if length<1e-9:return
        axis=[x/length for x in axis]
        ia=self._inverse_angular_mass(a);ib=self._inverse_angular_mass(b);total=ia+ib
        if total<=0:return
        wa=self.angular_velocity.setdefault(a.id,[0.,0.,0.]) if ia else [0.,0.,0.]
        wb=self.angular_velocity.setdefault(b.id,[0.,0.,0.]) if ib else [0.,0.,0.]
        aa=self.angular_acceleration.get(a.id,[0.,0.,0.])
        ab=self.angular_acceleration.get(b.id,[0.,0.,0.])
        # Hinge motion is restricted to the configured axis on both endpoints.
        pa=sum(wa[i]*axis[i] for i in range(3));pb=sum(wb[i]*axis[i] for i in range(3))
        alpha_a=sum(aa[i]*axis[i] for i in range(3));alpha_b=sum(ab[i]*axis[i] for i in range(3))
        for i in range(3):
            if ia:wa[i]=axis[i]*pa;aa[i]=axis[i]*alpha_a
            if ib:wb[i]=axis[i]*pb;ab[i]=axis[i]*alpha_b
        relative=pb-pa
        relative_alpha=alpha_b-alpha_a
        impulse=0.
        if joint.motor_enabled:
            target=math.radians(joint.motor_speed)
            impulse=max(-joint.max_torque*dt,min(joint.max_torque*dt,(target-relative)/total))
            for i in range(3):
                if ia:wa[i]-=axis[i]*impulse*ia
                if ib:wb[i]+=axis[i]*impulse*ib
        old_angle=self.joint_angles.get(joint.id,0.)
        predicted=old_angle+math.degrees((relative+impulse*total)*dt+.5*relative_alpha*dt*dt)
        predicted=max(-1e9,min(1e9,predicted))
        self.joint_angles[joint.id]=predicted
        if joint.limits_enabled:
            clamped=max(joint.lower_limit,min(joint.upper_limit,predicted))
            if clamped!=predicted:
                self.joint_angles[joint.id]=clamped
                desired=math.radians((clamped-old_angle)/max(dt,1e-9))
                current=sum((wb[i]-wa[i])*axis[i] for i in range(3))
                correction=(desired-current)/total
                for i in range(3):
                    if ia:wa[i]-=axis[i]*correction*ia
                    if ib:wb[i]+=axis[i]*correction*ib
                    # A hard angular stop cancels torque acceleration along its axis.
                    if ia:aa[i]+=axis[i]*relative_alpha*ia/total
                    if ib:ab[i]-=axis[i]*relative_alpha*ib/total

    @staticmethod
    def _inverse_angular_mass(obj):
        if obj is None or obj.anchored or not obj.enabled:return 0.0
        inertia=max(.001,obj.mass*(obj.size[0]**2+obj.size[1]**2+obj.size[2]**2)/18.)
        return 1.0/inertia

    def _solve_hinge_axes(self,joint,a,b):
        """Align both local hinge axes while leaving rotation around the axis free."""
        axis_a=self._rotate_offset(a.rotation,joint.axis)
        axis_b=self._rotate_offset(b.rotation,joint.axis)
        la=math.sqrt(sum(x*x for x in axis_a));lb=math.sqrt(sum(x*x for x in axis_b))
        if la<1e-9 or lb<1e-9:return
        axis_a=[x/la for x in axis_a];axis_b=[x/lb for x in axis_b]
        cross=[axis_b[1]*axis_a[2]-axis_b[2]*axis_a[1],axis_b[2]*axis_a[0]-axis_b[0]*axis_a[2],axis_b[0]*axis_a[1]-axis_b[1]*axis_a[0]]
        sine=math.sqrt(sum(x*x for x in cross));cosine=max(-1.,min(1.,sum(axis_a[i]*axis_b[i] for i in range(3))))
        if sine<1e-9:
            if cosine>0:return
            reference=[1.,0.,0.] if abs(axis_a[0])<.8 else [0.,0.,1.]
            cross=[axis_b[1]*reference[2]-axis_b[2]*reference[1],axis_b[2]*reference[0]-axis_b[0]*reference[2],axis_b[0]*reference[1]-axis_b[1]*reference[0]]
            sine=math.sqrt(sum(x*x for x in cross))
            if sine<1e-9:return
            angle=math.pi
        else:angle=math.atan2(sine,cosine)
        ia=self._inverse_angular_mass(a);ib=self._inverse_angular_mass(b);total=ia+ib
        if total<=0:return
        for i in range(3):
            correction=cross[i]/sine*angle
            if ia:a.rotation[i]=self._wrap_degrees(a.rotation[i]-math.degrees(correction*ia/total))
            if ib:b.rotation[i]=self._wrap_degrees(b.rotation[i]+math.degrees(correction*ib/total))

    def solve_constraints(self,dt,iterations=8):
        """Solve scene joints with iterative inverse-mass position projection."""
        joints=[o for o in self.scene.objects.values() if o.kind in ("Hinge","Motor","BallSocket","Weld","Rope","Spring") and o.enabled]
        for joint in joints:
            a=self.scene.objects.get(joint.parent_id);b=self.scene.objects.get(joint.connected_to)
            if a is None or b is None or a is b or not a.enabled or not b.enabled:continue
            self._solve_motor(joint,a,b,dt)
        passes=max(1,min(32,int(iterations)))
        for _ in range(passes):
            for joint in joints:
                a=self.scene.objects.get(joint.parent_id);b=self.scene.objects.get(joint.connected_to)
                if a is None or b is None or a is b or not a.enabled or not b.enabled:continue
                if joint.kind in ("Hinge","Motor"):self._solve_hinge_axes(joint,a,b)
                pa=self._anchor(a,joint.attachment_a);pb=self._anchor(b,joint.attachment_b)
                delta=[pb[i]-pa[i] for i in range(3)]
                distance=math.sqrt(sum(x*x for x in delta))
                if distance<1e-9:continue
                wa=self._inverse_mass(a);wb=self._inverse_mass(b);total=wa+wb
                if total<=0:continue
                if joint.kind=="Rope":
                    error=max(0.,distance-joint.length)
                    if error<=0:continue
                    # A taut rope removes only outward radial velocity.
                    va=self.velocity.setdefault(a.id,[0.,0.,0.]);vb=self.velocity.setdefault(b.id,[0.,0.,0.])
                    normal=[delta[i]/distance for i in range(3)]
                    relative=sum((vb[i]-va[i])*normal[i] for i in range(3))
                    if relative>0:
                        impulse=relative/total
                        for i in range(3):
                            va[i]+=normal[i]*impulse*wa
                            vb[i]-=normal[i]*impulse*wb
                    correction=error
                elif joint.kind=="Spring":
                    if _>0:continue
                    error=distance-joint.length
                    va=self.velocity.setdefault(a.id,[0.,0.,0.]);vb=self.velocity.setdefault(b.id,[0.,0.,0.])
                    normal=[delta[i]/distance for i in range(3)]
                    relative=sum((vb[i]-va[i])*normal[i] for i in range(3))
                    # Implicit spring-damper impulse remains stable at high
                    # stiffness/damping and is distributed by inverse mass.
                    denominator=1.0+(joint.stiffness*dt*dt+joint.damping*dt)*total
                    impulse=-(joint.stiffness*error+joint.damping*relative)*dt/denominator
                    impulse=max(-self.MAX_SPEED/total,min(self.MAX_SPEED/total,impulse))
                    for i in range(3):
                        va[i]-=normal[i]*impulse*wa
                        vb[i]+=normal[i]*impulse*wb
                    continue
                elif joint.kind in ("Hinge","Motor","BallSocket","Weld"):
                    # A rigid attachment shares translational velocity at its anchors.
                    va=self.velocity.setdefault(a.id,[0.,0.,0.]);vb=self.velocity.setdefault(b.id,[0.,0.,0.])
                    for i in range(3):
                        impulse=(vb[i]-va[i])/total
                        va[i]+=impulse*wa;vb[i]-=impulse*wb
                    correction=distance
                else:continue
                for i in range(3):
                    shift=delta[i]/distance*correction
                    if wa:a.position[i]+=shift*wa/total
                    if wb:b.position[i]-=shift*wb/total
        for obj in self.scene.objects.values():
            if obj.kind in ("Part","Sphere","SpawnLocation"):
                obj.position=[max(-self.MAX_POSITION,min(self.MAX_POSITION,x)) for x in obj.position]
        # Integrate angular velocity after motor impulses have been applied.
        for obj in self.scene.objects.values():
            if self._inverse_mass(obj)<=0:continue
            omega=self.angular_velocity.get(obj.id)
            alpha=self.angular_acceleration.get(obj.id,[0.,0.,0.])
            if omega is not None or any(alpha):
                omega=self.angular_velocity.setdefault(obj.id,[0.,0.,0.])
                for i in range(3):
                    obj.rotation[i]=self._wrap_degrees(obj.rotation[i]+math.degrees(omega[i]*dt+.5*alpha[i]*dt*dt))
                    omega[i]=max(-100.,min(100.,omega[i]+alpha[i]*dt))
        # Keep Verlet history consistent with positional corrections.
        for obj in self.scene.objects.values():
            if self._inverse_mass(obj)<=0:continue
            oid=obj.id;dt0=max(dt,1e-9)
            previous=self.previous_position.get(oid)
            if previous is not None:
                # Constraint projection corrects position without injecting a
                # spurious velocity when a joint is first created or repaired.
                velocity=self.velocity.setdefault(oid,[0.,0.,0.])
                self._reported_velocity[oid]=velocity[:]
                self.previous_position[oid]=[obj.position[i]-velocity[i]*dt0 for i in range(3)]
                self.last_position[oid]=obj.position[:]

    @staticmethod
    def _cross(a, b):
        return [a[1]*b[2]-a[2]*b[1],
                a[2]*b[0]-a[0]*b[2],
                a[0]*b[1]-a[1]*b[0]]

    def _inertia_world_apply(self, obj, vector):
        """Apply the world-space box inertia tensor to a world vector."""
        axes = rotation_axes(obj.rotation)
        x, y, z = [max(.02, float(v)) for v in obj.size]
        mass = max(.001, float(obj.mass))
        moments = [max(.001, mass*(y*y+z*z)/12.0),
                   max(.001, mass*(x*x+z*z)/12.0),
                   max(.001, mass*(x*x+y*y)/12.0)]
        result = [0.0, 0.0, 0.0]
        for i in range(3):
            component = sum(vector[k]*axes[i][k] for k in range(3)) * moments[i]
            for k in range(3):
                result[k] += axes[i][k] * component
        return result

    def _inverse_inertia_world(self, obj, vector):
        """Apply the inverse box inertia tensor to a world-space vector."""
        if self._inverse_mass(obj) <= 0:
            return [0.0, 0.0, 0.0]
        axes = rotation_axes(obj.rotation)
        x, y, z = [max(.02, float(v)) for v in obj.size]
        mass = max(.001, float(obj.mass))
        moments = [max(.001, mass*(y*y+z*z)/12.0),
                   max(.001, mass*(x*x+z*z)/12.0),
                   max(.001, mass*(x*x+y*y)/12.0)]
        result = [0.0, 0.0, 0.0]
        for i in range(3):
            component = sum(vector[k]*axes[i][k] for k in range(3)) / moments[i]
            for k in range(3):
                result[k] += axes[i][k] * component
        return result

    def _point_velocity(self, obj, point):
        linear = self.velocity.setdefault(obj.id, [0.0, 0.0, 0.0]) if self._inverse_mass(obj) else [0.0]*3
        angular = self.angular_velocity.setdefault(obj.id, [0.0, 0.0, 0.0]) if self._inverse_mass(obj) else [0.0]*3
        arm = [point[i]-obj.position[i] for i in range(3)]
        spin = self._cross(angular, arm)
        return [linear[i]+spin[i] for i in range(3)]

    def _apply_contact_impulse(self, obj, impulse, point, sign):
        inv_mass = self._inverse_mass(obj)
        if inv_mass <= 0:
            return
        velocity = self.velocity.setdefault(obj.id, [0.0, 0.0, 0.0])
        for i in range(3):
            velocity[i] += impulse[i] * sign * inv_mass
        arm = [point[i]-obj.position[i] for i in range(3)]
        angular_impulse = self._cross(arm, [v*sign for v in impulse])
        angular_delta = self._inverse_inertia_world(obj, angular_impulse)
        omega = self.angular_velocity.setdefault(obj.id, [0.0, 0.0, 0.0])
        for i in range(3):
            omega[i] = max(-100.0, min(100.0, omega[i]+angular_delta[i]))

    def _contact_effective_mass(self, a, b, point, direction):
        total = self._inverse_mass(a) + self._inverse_mass(b)
        ra = [point[i]-a.position[i] for i in range(3)]
        rb = [point[i]-b.position[i] for i in range(3)]
        ca = self._cross(ra, direction)
        cb = self._cross(rb, direction)
        ia = self._inverse_inertia_world(a, ca)
        ib = self._inverse_inertia_world(b, cb)
        total += sum(direction[i]*self._cross(ia, ra)[i] for i in range(3))
        total += sum(direction[i]*self._cross(ib, rb)[i] for i in range(3))
        return max(1e-9, total)

    def _solve_dynamic_contacts(self, bodies, dt, iterations=6):
        """Solve OBB contact patches with angular impulses and Coulomb friction."""
        colliders = [o for o in bodies if o.can_collide and o.enabled]
        for _ in range(max(1, iterations)):
            for index, a in enumerate(colliders):
                for b in colliders[index + 1:]:
                    if a.owner_id==b.id or b.owner_id==a.id:
                        continue
                    wa, wb = self._inverse_mass(a), self._inverse_mass(b)
                    if wa + wb <= 0:
                        continue
                    manifold = obb_manifold(a, b)
                    if manifold is None:
                        continue
                    normal, penetration, points = manifold
                    self.contacts.add(frozenset((a.id, b.id)))
                    # Split positional correction avoids adding artificial spin.
                    correction = max(0.0, penetration-1e-5) * 0.65
                    if correction:
                        total = wa+wb
                        for i in range(3):
                            a.position[i] -= normal[i]*correction*wa/total
                            b.position[i] += normal[i]*correction*wb/total
                    # Recompute contact arms after positional correction.
                    for point in points:
                        va = self._point_velocity(a, point)
                        vb = self._point_velocity(b, point)
                        relative = [vb[i]-va[i] for i in range(3)]
                        closing = sum(relative[i]*normal[i] for i in range(3))
                        if closing >= -1e-8:
                            continue
                        restitution = min(a.restitution, b.restitution)
                        denominator = self._contact_effective_mass(a,b,point,normal)
                        normal_impulse = -(1.0+restitution)*closing/denominator
                        impulse = [normal[i]*normal_impulse for i in range(3)]
                        self._apply_contact_impulse(a,impulse,point,-1.0)
                        self._apply_contact_impulse(b,impulse,point,1.0)

                        # Re-evaluate point velocity after normal impulse, then
                        # solve a tangent impulse bounded by Coulomb friction.
                        va = self._point_velocity(a, point)
                        vb = self._point_velocity(b, point)
                        relative = [vb[i]-va[i] for i in range(3)]
                        tangent = [relative[i]-normal[i]*sum(relative[k]*normal[k] for k in range(3))
                                   for i in range(3)]
                        tangent_speed = math.sqrt(sum(v*v for v in tangent))
                        if tangent_speed > 1e-8:
                            tangent = [v/tangent_speed for v in tangent]
                            tangent_mass = self._contact_effective_mass(a,b,point,tangent)
                            friction_impulse = min(tangent_speed/tangent_mass,
                                math.sqrt(max(0.0,a.friction)*max(0.0,b.friction))*normal_impulse)
                            friction = [v*friction_impulse for v in tangent]
                            self._apply_contact_impulse(a,friction,point,1.0)
                            self._apply_contact_impulse(b,friction,point,-1.0)
            # Keep Verlet history aligned with all solver impulses/corrections.
            for obj in colliders:
                if self._inverse_mass(obj) <= 0:
                    continue
                oid = obj.id
                velocity = self.velocity.setdefault(oid, [0.0,0.0,0.0])
                obj.position = [max(-self.MAX_POSITION,min(self.MAX_POSITION,x)) for x in obj.position]
                self.previous_position[oid] = [obj.position[i]-velocity[i]*dt for i in range(3)]
                self._reported_velocity[oid] = velocity[:]
                self.last_position[oid] = obj.position[:]

    def _prune_inactive(self, active_ids):
        """Discard integrator and force state for bodies no longer dynamic."""
        for mapping in (self.velocity, self.previous_position, self.previous_dt,
                        self.last_position, self._reported_velocity, self.forces,
                        self.angular_velocity, self.angular_acceleration, self.torques):
            for oid in list(mapping):
                if oid not in active_ids:
                    mapping.pop(oid, None)
        self.grounded.intersection_update(active_ids)
        joint_ids = {o.id for o in self.scene.objects.values()
                     if o.kind in ("Hinge", "Motor") and o.enabled}
        for joint_id in list(self.joint_angles):
            if joint_id not in joint_ids:
                self.joint_angles.pop(joint_id, None)

    def step(self, dt):
        try:
            dt = float(dt)
        except (TypeError, ValueError, OverflowError):
            return
        if not math.isfinite(dt) or dt <= 0:
            return
        dt = min(dt, 0.1)
        self.contacts=set()
        bodies = [o for o in list(self.scene.objects.values())
                  if o.kind in ("Part", "Sphere", "SpawnLocation") and o.enabled]
        solids = [o for o in bodies if o.can_collide]
        dynamic = [o for o in bodies if not o.anchored]
        active_ids = {o.id for o in dynamic}
        self._prune_inactive(active_ids)
        max_speed = max((max(abs(v) for v in self.velocity.get(o.id, [0.0] * 3)) for o in dynamic), default=0.0)
        min_size = min((max(0.1, min(o.size)) for o in dynamic), default=1.0)
        steps = max(1, min(32, int(math.ceil(max_speed * dt / max(0.025, min_size * 0.25)))))
        sub = dt / steps

        for _ in range(steps):
            self.angular_acceleration={}
            for obj in dynamic:
                torque = self.torques.get(obj.id, [0.0, 0.0, 0.0])
                omega = self.angular_velocity.get(obj.id, [0.0, 0.0, 0.0])
                if any(abs(v) > 1e-10 for v in torque) or any(abs(v) > 1e-10 for v in omega):
                    angular_momentum = self._inertia_world_apply(obj, omega)
                    gyroscopic = self._cross(omega, angular_momentum)
                    effective_torque = [torque[i]-gyroscopic[i] for i in range(3)]
                    self.angular_acceleration[obj.id] = self._inverse_inertia_world(obj, effective_torque)
            for obj in dynamic:
                oid = obj.id
                current = obj.position[:]
                reported = self._reported_velocity.get(oid, [0.0, 0.0, 0.0])
                requested = self.velocity.setdefault(oid, reported[:])
                last_dt = self.previous_dt.get(oid, sub)
                previous = self.previous_position.get(
                    oid, [current[i] - requested[i] * last_dt for i in range(3)]
                )
                # A script/editor teleport must not be mistaken for a huge Verlet
                # velocity. Rebase the previous position while preserving velocity.
                last_integrated = self.last_position.get(oid)
                if last_integrated is not None and any(abs(current[i] - last_integrated[i]) > 1e-6 for i in range(3)):
                    previous = [current[i] - requested[i] * last_dt for i in range(3)]
                # Direct writes to velocity (used by the character controller) are
                # treated as an explicit velocity change, not stale Verlet state.
                if any(abs(requested[i] - reported[i]) > 1e-8 for i in range(3)):
                    previous = [current[i] - requested[i] * last_dt for i in range(3)]
                if last_dt <= 0 or not math.isfinite(last_dt):
                    last_dt = sub
                v0 = [(current[i] - previous[i]) / last_dt for i in range(3)]
                v0 = [max(-self.MAX_SPEED, min(self.MAX_SPEED, x)) for x in v0]

                supported = self.resolve_overlaps(obj, solids)
                if supported:
                    v0 = self.velocity.get(oid, v0)[:]
                acceleration = [self.gravity[i] * obj.gravity_scale for i in range(3)]
                force = self.forces.get(oid)
                if force is not None:
                    mass = max(0.001, float(obj.mass))
                    acceleration = [acceleration[i] + force[i] / mass for i in range(3)]

                predicted = [
                    current[i] + v0[i] * sub + 0.5 * acceleration[i] * sub * sub
                    for i in range(3)
                ]
                delta = [predicted[i] - obj.position[i] for i in range(3)]
                obj.position = obj.position[:]
                self.grounded.discard(oid)
                v1 = [v0[i] + acceleration[i] * sub for i in range(3)]
                for axis in (0, 2, 1):
                    hit = self.move_axis(obj, axis, delta[axis], solids)
                    if hit:
                        if axis == 1 and v1[axis] < 0:
                            self.grounded.add(oid)
                            v1[axis] = -v1[axis] * max(0.0, min(1.0, obj.restitution))
                        else:
                            v1[axis] = 0.0
                if supported:
                    self.grounded.add(oid)
                if oid in self.grounded:
                    damping = max(0.0, 1.0 - min(1000.0, obj.friction) * sub * 6.0)
                    v1[0] *= damping
                    v1[2] *= damping
                obj.position = [max(-self.MAX_POSITION, min(self.MAX_POSITION, x)) for x in obj.position]
                self.previous_position[oid] = [obj.position[i] - v1[i] * sub for i in range(3)]
                self.previous_dt[oid] = sub
                self.last_position[oid] = obj.position[:]
                self.velocity[oid] = [max(-self.MAX_SPEED, min(self.MAX_SPEED, x)) for x in v1]
                self._reported_velocity[oid] = self.velocity[oid][:]
            self.solve_constraints(sub)
            self._solve_dynamic_contacts(bodies,sub)
        # Forces are one-step accumulators, not permanent accelerations.
        self.forces.clear()
        self.torques.clear()
