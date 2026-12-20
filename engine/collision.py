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
        t0 = (distance - radius) / speed
        t1 = (distance + radius) / speed
        axis_entry, axis_exit = min(t0, t1), max(t0, t1)
        if axis_entry > entry or (hit_normal is None and axis_entry >= -_EPS):
            entry = max(entry, axis_entry)
            signed = distance - speed * entry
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


def _clip_polygon(poly, normal, offset, keep_less=True):
    """Clip a convex polygon against normal·point <= offset (or >=)."""
    if not poly:
        return []
    output = []
    previous = poly[-1]
    previous_distance = _dot(normal, previous) - offset
    previous_inside = previous_distance <= 1e-8 if keep_less else previous_distance >= -1e-8
    for current in poly:
        current_distance = _dot(normal, current) - offset
        current_inside = current_distance <= 1e-8 if keep_less else current_distance >= -1e-8
        if current_inside != previous_inside:
            denominator = previous_distance-current_distance
            if abs(denominator) > 1e-12:
                fraction = previous_distance/denominator
                output.append([previous[i]+(current[i]-previous[i])*fraction for i in range(3)])
        if current_inside:
            output.append(current)
        previous, previous_distance, previous_inside = current, current_distance, current_inside
    return output


def _face_manifold(reference, incident, reference_normal, reference_axis, tolerance):
    ref_axes = rotation_axes(reference.rotation)
    inc_axes = rotation_axes(incident.rotation)
    ref_half = [max(.01,float(v))*.5 for v in reference.size]
    inc_half = [max(.01,float(v))*.5 for v in incident.size]
    sign = 1.0 if _dot(ref_axes[reference_axis],reference_normal) >= 0 else -1.0
    ref_normal = [v*sign for v in ref_axes[reference_axis]]
    ref_center = [reference.position[k]+ref_normal[k]*ref_half[reference_axis] for k in range(3)]

    # Select the incident face whose outward normal points most directly
    # against the reference face normal.
    incident_axis = max(range(3),key=lambda i:abs(_dot(inc_axes[i],ref_normal)))
    incident_sign = -1.0 if _dot(inc_axes[incident_axis],ref_normal)>0 else 1.0
    incident_center = [incident.position[k]+inc_axes[incident_axis][k]*inc_half[incident_axis]*incident_sign for k in range(3)]
    side_indices = [i for i in range(3) if i!=incident_axis]
    polygon=[]
    for first,second in ((-1.,-1.),(1.,-1.),(1.,1.),(-1.,1.)):
        signs={side_indices[0]:first,side_indices[1]:second}
        point=[incident_center[k]+sum(inc_axes[i][k]*inc_half[i]*signs.get(i,0.) for i in side_indices) for k in range(3)]
        polygon.append(point)

    ref_sides=[i for i in range(3) if i!=reference_axis]
    for side in ref_sides:
        axis=ref_axes[side]
        center_projection=_dot(axis,ref_center)
        polygon=_clip_polygon(polygon,axis,center_projection+ref_half[side],True)
        polygon=_clip_polygon(polygon,axis,center_projection-ref_half[side],False)
        if not polygon:
            return []
    points=[]
    for point in polygon:
        separation=_dot([point[i]-ref_center[i] for i in range(3)],ref_normal)
        if separation <= tolerance and separation >= -max(ref_half[reference_axis]+inc_half[incident_axis],tolerance):
            # Midpoint between the incident vertex and its projection onto
            # the reference face reduces bias for finite penetration.
            contact=[point[i]-ref_normal[i]*separation*.5 for i in range(3)]
            if not any(math.dist(contact,old)<1e-5 for old in points):
                points.append(contact)
    return points[:4]


def obb_manifold(a, b, tolerance=1e-6):
    """Return (normal A->B, penetration, contact_points).

    SAT gives the exact penetration and normal. Face contacts use Sutherland-
    Hodgman clipping of the incident face against the four reference-face side
    planes. Edge-edge contacts fall back to the midpoint of opposing support
    features, which is the appropriate single-point manifold for that feature.
    """
    contact=obb_contact(a,b)
    if contact is None:
        return None
    normal,penetration,fallback=contact
    aa,ba=rotation_axes(a.rotation),rotation_axes(b.rotation)
    align_a=[abs(_dot(axis,normal)) for axis in aa]
    align_b=[abs(_dot(axis,normal)) for axis in ba]
    best_a=max(range(3),key=lambda i:align_a[i])
    best_b=max(range(3),key=lambda i:align_b[i])
    if align_a[best_a] > 1.0-1e-6:
        points=_face_manifold(a,b,normal,best_a,tolerance)
    elif align_b[best_b] > 1.0-1e-6:
        points=_face_manifold(b,a,[-v for v in normal],best_b,tolerance)
    else:
        points=[]
    if not points:
        points=[fallback]
    return normal,penetration,points[:4]
