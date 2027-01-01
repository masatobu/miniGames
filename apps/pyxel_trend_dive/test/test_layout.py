"""力学モデルによるノードの配置"""

import unittest
from itertools import combinations
from math import dist, log2, sqrt
from unittest.mock import patch

from src import layout as module
from src.layout import (
    EDGE_CLEARANCE,
    MIN_DISTANCE,
    ForceLayout,
    segment_offset,
    springs,
)


def finish(edges):
    """配置を最後まで進める"""
    layout = ForceLayout(edges)
    while not layout.done:
        layout.step(10)
    return layout.positions


class TestSprings(unittest.TestCase):
    def test_more_articles_make_a_shorter_and_stronger_spring(self):
        """目標距離とバネの強さは、共起記事数の対数の位置から別々に決める"""
        edges = [("A", "B", 4), ("C", "D", 16), ("E", "F", 64)]
        low, high = log2(1 + 4), log2(1 + 64)
        t = ((log2(1 + 16) - low) / (high - low)) ** 0.6
        expected = [
            (160.0, 0.05),
            (160.0 - (160.0 - 40.0) * t, 0.05 + (0.5 - 0.05) * t),
            (40.0, 0.5),
        ]
        for (length, stiffness), spring in zip(expected, springs(edges)):
            self.assertAlmostEqual(length, spring[2])
            self.assertAlmostEqual(stiffness, spring[3])

    def test_the_same_articles_on_every_edge_take_the_middle(self):
        """すべて同じ共起記事数でも、0 で割らない"""
        spring = springs([("A", "B", 9), ("B", "C", 9)])[0]
        self.assertAlmostEqual((160 + 40) / 2, spring[2])
        self.assertAlmostEqual((0.05 + 0.5) / 2, spring[3])

    def test_no_edges_have_no_springs(self):
        self.assertEqual([], springs([]))


class TestForceLayout(unittest.TestCase):
    def test_only_the_words_on_edges_are_placed(self):
        positions = finish([("CUBA", "TRUMP", 12), ("TRUMP", "US", 7)])
        self.assertEqual({"CUBA", "TRUMP", "US"}, set(positions))

    def test_more_articles_make_the_nodes_closer(self):
        """共起記事数が多いエッジほど短い"""
        positions = finish([("A", "B", 4), ("A", "C", 60)])
        self.assertLess(
            dist(positions["A"], positions["C"]), dist(positions["A"], positions["B"])
        )

    def test_two_nodes_settle_where_the_forces_balance(self):
        """バネの力と中心への力の和が、反発力とつり合う距離で止まる"""
        # エッジ 1 本（すべて同じ共起記事数）は、t = 0.5 で L = 100、k = 0.275
        length, stiffness, gravity, repulsion = 100.0, 0.275, 0.3, 250.0
        # 1 つのノードで: k*(d - L) + 中心への力 g*d/2 = 反発力 R/d
        a = stiffness + gravity / 2
        b = stiffness * length
        balanced = (b + sqrt(b * b + 4 * a * repulsion)) / (2 * a)
        positions = finish([("A", "B", 4)])
        self.assertAlmostEqual(balanced, dist(*positions.values()), delta=1.0)

    def test_repulsion_does_not_reach_beyond_its_range(self):
        length, stiffness, gravity = 100.0, 0.275, 0.3
        with patch.object(module, "REPULSION_RANGE", 0.0):
            positions = finish([("A", "B", 4)])
        # 反発力が無いので、k*(d - L) + g*d/2 = 0
        balanced = stiffness * length / (stiffness + gravity / 2)
        self.assertAlmostEqual(balanced, dist(*positions.values()), delta=1.0)

    def test_separate_groups_do_not_drift_apart(self):
        """つながりの無い固まりは、中心への引力で近くにとどまる"""
        edges = [(f"A{i}", f"B{i}", 10) for i in range(10)]
        positions = finish(edges)
        widest = max(dist(p, q) for p, q in combinations(positions.values(), 2))
        self.assertLess(widest, 20 * MIN_DISTANCE)

    def test_nodes_keep_the_minimum_distance(self):
        """全部がつながった密な固まりでも、ノードは重ならない"""
        words = [f"W{i:02}" for i in range(30)]
        edges = [(a, b, 60) for a, b in combinations(words, 2)][:200]
        positions = finish(edges)
        nearest = min(dist(p, q) for p, q in combinations(positions.values(), 2))
        self.assertGreaterEqual(nearest, MIN_DISTANCE - 0.01)

    def test_a_node_is_moved_off_an_unrelated_edge(self):
        """エッジの上のノードは、近すぎが減る位置へずらす"""
        layout = ForceLayout([("A", "B", 5), ("C", "D", 5)])
        layout.positions.update(
            {"A": (-60.0, 0.0), "B": (60.0, 0.0), "C": (0.0, 0.0), "D": (0.0, 90.0)}
        )
        layout.nudge("C")
        away, _ = segment_offset(
            layout.positions["C"], layout.positions["A"], layout.positions["B"]
        )
        self.assertGreaterEqual(away, EDGE_CLEARANCE)
        nearest = min(
            dist(layout.positions["C"], layout.positions[word]) for word in "ABD"
        )
        self.assertGreaterEqual(nearest, MIN_DISTANCE)

    def test_a_node_clear_of_the_edges_stays(self):
        layout = ForceLayout([("A", "B", 5), ("C", "D", 5)])
        placed = {"A": (-60.0, 0.0), "B": (60.0, 0.0), "C": (0.0, 40.0)}
        layout.positions.update(placed | {"D": (0.0, 90.0)})
        layout.nudge("C")
        self.assertEqual((0.0, 40.0), layout.positions["C"])

    def test_forces_stop_early_once_the_nodes_are_still(self):
        """上限の回数より前に終わり、進み具合は 100% になる"""
        layout = ForceLayout([("A", "B", 4)])
        layout.step(module.MAX_ITERATIONS // 2)
        self.assertEqual((True, 100), (layout.done, layout.progress))

    def test_forces_end_at_the_limit_without_settling(self):
        with patch.object(module, "SETTLED_MOVE", 0.0):
            layout = ForceLayout([("A", "B", 4)])
            layout.step(module.MAX_ITERATIONS - 1)
            self.assertFalse(layout.done)
            layout.step(20)
        self.assertEqual((True, 100), (layout.done, layout.progress))

    def test_no_edges_is_done_without_nodes(self):
        layout = ForceLayout([])
        self.assertEqual(
            (True, 100, {}), (layout.done, layout.progress, layout.positions)
        )

    def test_the_same_edges_give_the_same_positions(self):
        edges = [("A", "B", 4), ("B", "C", 9), ("D", "E", 5)]
        self.assertEqual(finish(edges), finish(edges))

    def test_the_layout_advances_in_steps_up_to_100_percent(self):
        layout = ForceLayout([("A", "B", 4)])
        self.assertEqual((False, 0), (layout.done, layout.progress))
        layout.step(1)
        self.assertFalse(layout.done)
        seen = []
        while not layout.done:
            layout.step(50)
            seen.append(layout.progress)
        self.assertEqual(sorted(seen), seen)
        self.assertEqual(100, seen[-1])


if __name__ == "__main__":
    unittest.main()
