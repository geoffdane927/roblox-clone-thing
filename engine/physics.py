"""Position-Verlet physics with swept, axis-aligned collision resolution.

The integrator stores each body's previous position. Velocity is reconstructed
from the current/previous positions, so acceleration is integrated with the
position-Verlet equation. The public velocity mapping remains available for
controllers and backwards compatibility.
"""
import math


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
    def half(obj):
        return [max(0.02, float(v)) / 2.0 for v in obj.size]

    def overlaps_other_axes(self, a, b, axis):
        ah = self.half(a)
        bh = self.half(b)
        return all(axis == i or abs(a.position[i] - b.position[i]) < ah[i] + bh[i] - 1e-9 for i in range(3))

    def move_axis(self, obj, axis, delta, solids):
        """Move one axis and clamp against swept AABB contacts."""
        if abs(delta) < 1e-12:
            return False
        old = obj.position[axis]
        target = old + delta
        half = self.half(obj)
        obj.position[axis] = target
        hit = False
        for other in solids:
            if other.id == obj.id or not other.enabled or not other.can_collide:
                continue
            if not self.overlaps_other_axes(obj, other, axis):
                continue
            oh = self.half(other)
            low = other.position[axis] - oh[axis]
            high = other.position[axis] + oh[axis]
            if delta > 0 and old + half[axis] <= low + 1e-7 and target + half[axis] > low:
                obj.position[axis] = min(obj.position[axis], low - half[axis])
                hit = True
            elif delta < 0 and old - half[axis] >= high - 1e-7 and target - half[axis] < high:
                obj.position[axis] = max(obj.position[axis], high + half[axis])
                hit = True
        return hit

    def resolve_overlaps(self, obj, solids):
        """Depenetrate initial overlaps; returns whether the body is supported."""
        supported = False
        ah = self.half(obj)
        for other in solids:
            if other.id == obj.id or not other.enabled or not other.can_collide:
                continue
            bh = self.half(other)
            penetration = [ah[i] + bh[i] - abs(obj.position[i] - other.position[i]) for i in range(3)]
            if min(penetration) <= 0:
                continue
            axis = min(range(3), key=lambda i: penetration[i])
            direction = 1.0 if obj.position[axis] >= other.position[axis] else -1.0
            obj.position[axis] += direction * (penetration[axis] + 1e-7)
            velocity = self.velocity.setdefault(obj.id, [0.0, 0.0, 0.0])
            if velocity[axis] * direction < 0:
                velocity[axis] = 0.0
            if axis == 1 and direction > 0:
                supported = True
        return supported

    def _prune_inactive(self, active_ids):
        for mapping in (self.velocity, self.previous_position, self.previous_dt,
                        self.last_position, self._reported_velocity, self.forces):
            for oid in list(mapping):
                if oid not in active_ids:
                    mapping.pop(oid, None)
        self.grounded.intersection_update(active_ids)

    def step(self, dt):
        try:
            dt = float(dt)
        except (TypeError, ValueError, OverflowError):
            return
        if not math.isfinite(dt) or dt <= 0:
            return
        dt = min(dt, 0.1)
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
        # Forces are one-step accumulators, not permanent accelerations.
        self.forces.clear()
