import unittest

from engine.scene import SceneObject
from engine.collision import obb_contact, obb_intersects, obb_manifold, sweep_obb


class OrientedBoxCollisionTests(unittest.TestCase):
    def test_parallel_rotated_rods_do_not_collide_when_only_aabbs_overlap(self):
        a = SceneObject(position=[0, 0, 0], size=[4, .2, .2], rotation=[0, 0, 45])
        b = SceneObject(position=[-.848528, .848528, 0], size=[4, .2, .2], rotation=[0, 0, 45])
        self.assertFalse(obb_intersects(a, b))

    def test_rotated_boxes_report_normal_and_penetration(self):
        a = SceneObject(position=[0, 0, 0], size=[2, 2, 2], rotation=[0, 0, 45])
        b = SceneObject(position=[1.2, 0, 0], size=[2, 2, 2], rotation=[0, 0, -20])
        contact = obb_contact(a, b)
        self.assertIsNotNone(contact)
        normal, depth, point = contact
        self.assertAlmostEqual(sum(v*v for v in normal), 1.0, places=6)
        self.assertGreater(depth, 0)
        self.assertEqual(len(point), 3)

    def test_swept_obb_detects_fast_translating_rotated_thin_wall(self):
        body = SceneObject(position=[0, 0, 0], size=[.2, .2, .2], rotation=[0, 0, 30])
        wall = SceneObject(position=[5, 0, 0], size=[.15, 8, 8], rotation=[0, 0, 20])
        hit = sweep_obb(body, wall, [100, 0, 0])
        self.assertIsNotNone(hit)
        self.assertGreaterEqual(hit[0], 0)
        self.assertLess(hit[0], .1)


    def test_face_overlap_produces_multiple_contact_points(self):
        floor = SceneObject(position=[-.7, -.5, 0], size=[1, 1, 10])
        body = SceneObject(position=[0, .45, 0], size=[2, 2, 2])
        manifold = obb_manifold(floor, body)
        self.assertIsNotNone(manifold)
        self.assertGreaterEqual(len(manifold[2]), 2)
        self.assertLessEqual(len(manifold[2]), 4)

    def test_sweep_misses_parallel_separated_boxes(self):
        body = SceneObject(position=[0, 0, 0], size=[4, .2, .2], rotation=[0, 0, 45])
        wall = SceneObject(position=[0, 2, 0], size=[4, .2, .2], rotation=[0, 0, 45])
        self.assertIsNone(sweep_obb(body, wall, [7.0710678, 7.0710678, 0]))


if __name__ == "__main__":
    unittest.main()
