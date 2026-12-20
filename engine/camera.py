"""Shared Y-up first-person camera basis used by movement, rendering and held items."""
import math


def camera_forward(yaw_degrees, pitch_degrees=0.0):
    yaw=math.radians(float(yaw_degrees))
    pitch=math.radians(float(pitch_degrees))
    cp=math.cos(pitch)
    return (math.sin(yaw)*cp, math.sin(pitch), -math.cos(yaw)*cp)


def camera_right(yaw_degrees):
    yaw=math.radians(float(yaw_degrees))
    return (math.cos(yaw), 0.0, math.sin(yaw))


def camera_up(yaw_degrees, pitch_degrees=0.0):
    right=camera_right(yaw_degrees)
    forward=camera_forward(yaw_degrees,pitch_degrees)
    return (
        right[1]*forward[2]-right[2]*forward[1],
        right[2]*forward[0]-right[0]*forward[2],
        right[0]*forward[1]-right[1]*forward[0],
    )


def camera_relative_position(position, yaw_degrees, pitch_degrees=0.0,
                             distance=1.35, right_offset=0.38,
                             up_offset=-0.28, eye_height=1.15):
    """Return a camera-relative held-item position in world XYZ coordinates."""
    origin=tuple(float(v) for v in position)
    if len(origin)!=3:
        raise ValueError("Position must contain three coordinates")
    forward=camera_forward(yaw_degrees,pitch_degrees)
    right=camera_right(yaw_degrees)
    up=camera_up(yaw_degrees,pitch_degrees)
    return tuple(origin[i]+(eye_height if i==1 else 0.0)
                 +forward[i]*distance+right[i]*right_offset+up[i]*up_offset
                 for i in range(3))
