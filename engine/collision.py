"""Oriented-box collision detection using the full 15-axis Separating Axis Theorem.

Scene rotations use intrinsic X, then Y, then Z Euler rotations, matching the
viewport and the physics attachment transform. Contact points are estimated
from opposing support points; the SAT normal and penetration are exact for OBBs.
"""
import math

_EPS = 1e-8


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _cross(a, b):
    return [a[1]*b[2]-a[2]*b[1],
            a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0]]


def _unit(v):
    length = math.sqrt(_dot(v, v))
    return [x / length for x in v] if length > _EPS else None


def rotation_axes(rotation):
    """Return the world-space local X/Y/Z basis for X-then-Y-then-Z Euler."""
    x, y, z = (math.radians(float(v)) for v in rotation)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    # R = Rz * Ry * Rx; columns are the rotated local basis vectors.
    return [
        [cz*cy, sz*cy, -sy],
        [cz*sy*sx-sz*cx, sz*sy*sx+cz*cx, cy*sx],
        [cz*sy*cx+sz*sx, sz*sy*cx-cz*sx, cy*cx],
    ]


def _support(center, axes, half, direction):
    point = [float(v) for v in center]
    for i in range(3):
        sign = 1.0 if _dot(axes[i], direction) >= 0 else -1.0
        for j in range(3):
            point[j] += axes[i][j] * half[i] * sign
    return point


def obb_contact(a, b, tolerance=1e-7):
    """Return (normal A->B, penetration, approximate contact point), or None.

    Tests the three face normals from each box and all nine edge cross-products.
    The minimum-overlap SAT axis is the contact normal.
    """
    aa = rotation_axes(a.rotation)
    ba = rotation_axes(b.rotation)
    ah = [max(.01, float(v)) * .5 for v in a.size]
    bh = [max(.01, float(v)) * .5 for v in b.size]
    delta = [float(b.position[i]) - float(a.position[i]) for i in range(3)]
    candidates = aa + ba
    candidates.extend(_cross(aa[i], ba[j]) for i in range(3) for j in range(3))
    best_overlap = float("inf")
    best_axis = None
    for raw in candidates:
        axis = _unit(raw)
        if axis is None:
            continue
        ra = sum(ah[i] * abs(_dot(aa[i], axis)) for i in range(3))
        rb = sum(bh[i] * abs(_dot(ba[i], axis)) for i in range(3))
        signed_distance = _dot(delta, axis)
        overlap = ra + rb - abs(signed_distance)
        if overlap <= tolerance:
            return None
        if overlap < best_overlap:
            best_overlap = overlap
            best_axis = axis if signed_distance >= 0 else [-v for v in axis]
    if best_axis is None:
        return None
    pa = _support(a.position, aa, ah, best_axis)
    pb = _support(b.position, ba, bh, [-v for v in best_axis])
    point = [(pa[i] + pb[i]) * .5 for i in range(3)]
    return best_axis, best_overlap, point


def obb_intersects(a, b):
    return obb_contact(a, b) is not None

def sweep_obb(a, b, displacement):
    """Continuous SAT for a translating OBB against a stationary OBB.

    Returns the earliest impact fraction and a normal from A toward B. Rotation
    is held constant over this short translational sweep; angular motion is
    resolved by the physics substeps.
    """
    aa = rotation_axes(a.rotation)
    ba = rotation_axes(b.rotation)
    ah = [max(.01, float(v)) * .5 for v in a.size]
    bh = [max(.01, float(v)) * .5 for v in b.size]
    delta = [float(b.position[i]) - float(a.position[i]) for i in range(3)]
    velocity = [float(v) for v in displacement]
    candidates = aa + ba
    candidates.extend(_cross(aa[i], ba[j]) for i in range(3) for j in range(3))
    entry, exit_time = 0.0, 1.0
    hit_normal = None
    for raw in candidates:
        axis = _unit(raw)
        if axis is None:
            continue
        radius = (sum(ah[i] * abs(_dot(aa[i], axis)) for i in range(3)) +
                  sum(bh[i] * abs(_dot(ba[i], axis)) for i in range(3)))
        distance = _dot(delta, axis)
        speed = _dot(velocity, axis)
        if abs(speed) < _EPS:
            if abs(distance) > radius:
                return None
            continue
        t0 = (-radius - distance) / speed
        t1 = (radius - distance) / speed
        axis_entry, axis_exit = min(t0, t1), max(t0, t1)
        if axis_entry > entry or (hit_normal is None and axis_entry >= -_EPS):
            entry = max(entry, axis_entry)
            signed = distance + speed * entry
            hit_normal = axis if signed >= 0 else [-v for v in axis]
        exit_time = min(exit_time, axis_exit)
        if entry - exit_time > 1e-9:
            return None
    if hit_normal is None or entry < -1e-9 or entry > 1.0 or exit_time < 0.0:
        return None
    return max(0.0, entry), hit_normal


def _inside_obb(point, center, axes, half, tolerance=1e-6):
    relative = [point[i] - center[i] for i in range(3)]
    return all(abs(_dot(relative, axes[i])) <= half[i] + tolerance for i in range(3))


def _corners(center, axes, half):
    result = []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                signs = (sx, sy, sz)
                result.append([center[k] + sum(axes[i][k] * half[i] * signs[i] for i in range(3))
                               for k in range(3)])
    return result


def obb_manifold(a, b, tolerance=1e-6):
    """Return (normal A->B, penetration, contact_points).

    SAT determines the exact overlap and normal. A clipped-feature approximation
    gathers all corners lying inside the opposite OBB and close to the contact
    plane. This gives stable multi-point patches for face/edge contacts without
    introducing duplicate corner contacts.
    """
    contact = obb_contact(a, b)
    if contact is None:
        return None
    normal, penetration, fallback = contact
    aa, ba = rotation_axes(a.rotation), rotation_axes(b.rotation)
    ah = [max(.01, float(v)) * .5 for v in a.size]
    bh = [max(.01, float(v)) * .5 for v in b.size]
    center_a, center_b = list(a.position), list(b.position)
    # Mid-plane between the two support faces along the collision normal.
    support_a = _support(center_a, aa, ah, normal)
    support_b = _support(center_b, ba, bh, [-v for v in normal])
    plane = [(support_a[i] + support_b[i]) * .5 for i in range(3)]
    points = []
    for point in _corners(center_a, aa, ah):
        if _inside_obb(point, center_b, ba, bh):
            if abs(_dot([point[i]-plane[i] for i in range(3)], normal)) <= penetration + tolerance:
                points.append(point)
    for point in _corners(center_b, ba, bh):
        if _inside_obb(point, center_a, aa, ah):
            if abs(_dot([point[i]-plane[i] for i in range(3)], normal)) <= penetration + tolerance:
                points.append(point)
    unique = []
    for point in points:
        if not any(math.dist(point, old) < 1e-5 for old in unique):
            unique.append(point)
    if not unique:
        unique = [fallback]
    # Keep a bounded patch; spread points across the face rather than clustering.
    if len(unique) > 4:
        chosen = [unique[0]]
        while len(chosen) < 4:
            candidate = max((p for p in unique if p not in chosen),
                            key=lambda p: min(sum((p[i]-q[i])**2 for i in range(3)) for q in chosen))
            chosen.append(candidate)
        unique = chosen
    return normal, penetration, unique
