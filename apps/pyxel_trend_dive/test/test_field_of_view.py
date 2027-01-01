import unittest

from src.field_of_view import look, neighbors, start_node


class TestStartNode(unittest.TestCase):
    """移動の実装までの現在地（要件 §2.2 のスタート地点）"""

    NODES = [("PARIS", 9), ("CUBA", 5), ("TRUMP", 5)]  # 記事数の多い順、同数は語の順

    def test_the_word_with_an_edge_and_the_most_titles_is_chosen(self):
        """記事数が最多でも、エッジが無い語は選ばない。同数は語の順"""
        self.assertEqual("CUBA", start_node(self.NODES, [("CUBA", "TRUMP", 4)]))

    def test_without_edges_there_is_no_start(self):
        self.assertIsNone(start_node(self.NODES, []))


class TestNeighbors(unittest.TestCase):
    """現在地と直接つながる語"""

    def test_the_words_on_the_edges_of_the_current_one_are_returned(self):
        edges = [("A", "B", 9), ("C", "A", 5), ("B", "D", 4)]
        self.assertEqual({"B", "C"}, neighbors(edges, "A"))


class TestLook(unittest.TestCase):
    """現在地を原点にした、枠の中の視界（横は ±30、縦は ±40）"""

    POSITIONS = {
        "HERE": (100.0, 100.0),
        "NEAR": (130.0, 140.0),  # 枠の角。ちょうどは中
        "SIDE": (100.0, 70.0),
        "FAR": (400.0, 500.0),  # (300, 400)
        "EAST": (190.0, 70.0),  # (90, -30)
    }

    def look(self, *edges, current="HERE", visited=()):
        return look(
            self.POSITIONS,
            [(*edge, 5) for edge in edges],
            current,
            30,
            40,
            visited=set(visited),
        )

    def test_the_nodes_in_the_frame_are_placed_around_the_current_one(self):
        """外の語の名前は、結果に含めない"""
        self.assertEqual(
            {"HERE": (0.0, 0.0), "NEAR": (30.0, 40.0), "SIDE": (0.0, -30.0)},
            self.look().points,
        )

    def test_lines_between_visible_nodes_tell_whether_they_are_the_current_ones(self):
        view = self.look(("HERE", "NEAR"), ("NEAR", "SIDE"))
        self.assertEqual(
            [
                ((0.0, 0.0), (30.0, 40.0), "open"),
                ((30.0, 40.0), (0.0, -30.0), "other"),
            ],
            view.lines,
        )
        self.assertEqual([], view.exits)

    def test_an_edge_to_the_outside_is_cut_at_the_frame(self):
        """縦の辺で切れる場合と、横の辺で切れる場合"""
        ((start, end, kind),) = self.look(("FAR", "HERE")).exits
        self.assertEqual(((0.0, 0.0), "open"), (start, kind))
        self.assertAlmostEqual(30.0, end[0])  # (300, 400) の向きは 3:4。角に当たる
        self.assertAlmostEqual(40.0, end[1])
        ((_, end, _),) = self.look(("HERE", "EAST")).exits
        self.assertAlmostEqual(30.0, end[0])  # 3 分の 1 で右の辺に当たる
        self.assertAlmostEqual(-10.0, end[1])

    def test_an_edge_from_another_visible_node_is_cut_too(self):
        """視界の中のノードから外へのエッジ。起点はそのノードで、現在地のものではない"""
        ((start, end, kind),) = self.look(("EAST", "SIDE")).exits
        self.assertEqual(((0.0, -30.0), "other"), (start, kind))
        self.assertEqual((30.0, -30.0), end)

    def test_an_edge_between_outside_nodes_is_not_shown(self):
        view = self.look(("FAR", "EAST"))
        self.assertEqual(([], []), (view.lines, view.exits))

    def test_the_view_follows_the_current_node(self):
        view = self.look(("FAR", "HERE"), current="FAR")
        self.assertEqual({"FAR": (0.0, 0.0)}, view.points)
        self.assertEqual(1, len(view.exits))

    def test_the_view_can_be_centered_off_the_current_node(self):
        """スクロール中。中心は指定した座標で、現在地のエッジかは current で決める"""
        view = look(
            {"HERE": (0.0, 0.0), "NEAR": (30.0, 40.0)},
            [("HERE", "NEAR", 1)],
            "HERE",
            30,
            40,
            center=(10.0, 0.0),
        )
        self.assertEqual({"HERE": (-10.0, 0.0), "NEAR": (20.0, 40.0)}, view.points)
        self.assertEqual([((-10.0, 0.0), (20.0, 40.0), "open")], view.lines)

    def test_the_edges_of_a_visited_node_are_invalid(self):
        """移動済みが片方の端にあれば、現在地との間の線も無効な道"""
        view = self.look(("HERE", "NEAR"), ("NEAR", "SIDE"), visited=["HERE", "NEAR"])
        self.assertEqual(["invalid", "invalid"], [kind for *_, kind in view.lines])

    def test_the_cut_edges_are_told_apart_in_the_same_way(self):
        """視界の外が移動済みでも無効な道"""
        view = self.look(("HERE", "FAR"), ("SIDE", "EAST"), visited=["HERE", "FAR"])
        self.assertEqual(["invalid", "other"], [kind for *_, kind in view.exits])


if __name__ == "__main__":
    unittest.main()
