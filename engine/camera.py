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
