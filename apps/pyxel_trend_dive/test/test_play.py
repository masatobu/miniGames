import unittest

from src.play import Play, choose_goal, nearest

EDGES = [("A", "B", 9), ("C", "A", 5), ("B", "C", 4), ("B", "D", 4)]


class TestPlay(unittest.TestCase):
    """プレイの状態と移動のルール（要件 §2.2、§2.3）"""

    def test_it_starts_at_the_start(self):
        play = Play("A", EDGES, "D")
        self.assertEqual(("A", {"A"}), (play.current, play.visited))

    def test_the_candidates_are_the_linked_words_not_visited(self):
        self.assertEqual({"B", "C"}, Play("A", EDGES, "D").candidates())

    def test_a_move_changes_the_current_word(self):
        play = Play("A", EDGES, "D")
        self.assertTrue(play.move("B"))
        self.assertEqual(("B", {"A", "B"}), (play.current, play.visited))
        self.assertEqual({"C", "D"}, play.candidates())  # A には戻れない

    def test_reaching_the_goal_clears_even_at_a_dead_end(self):
        play = Play("A", EDGES, "D")
        play.move("B")
        self.assertEqual((False, False), (play.is_clear(), play.is_over()))
        play.move("D")  # D は行き止まり
        self.assertEqual((True, False), (play.is_clear(), play.is_over()))

    def test_a_dead_end_short_of_the_goal_is_over(self):
        play = Play("A", EDGES, "C")
        play.move("B")
        play.move("D")
        self.assertEqual((False, True), (play.is_clear(), play.is_over()))

    def test_no_move_is_made_after_the_goal(self):
        play = Play("A", EDGES, "B")
        play.move("B")
        self.assertFalse(play.move("C"))
        self.assertEqual("B", play.current)

    def test_a_visited_or_unlinked_word_is_refused(self):
        play = Play("A", EDGES, "D")
        play.move("B")
        for word in ("A", "B", "Z"):
            with self.subTest(word=word):
                self.assertFalse(play.move(word))
        self.assertEqual("B", play.current)

    def test_a_dead_end_has_no_candidates(self):
        play = Play("A", EDGES, "D")
        play.move("B")
        play.move("D")
        self.assertEqual(set(), play.candidates())


class TestChooseGoal(unittest.TestCase):
    """ゴールの語の選定（要件 §2.2）"""

    # S とつながるのは A と B。C と D は 2 回の移動で届き、X と Y は届かない
    EDGES = [("S", "A", 5), ("B", "S", 5), ("A", "C", 5), ("B", "D", 5), ("X", "Y", 5)]

    def candidates(self, **counts):
        """pick に渡る候補。counts はタイトルの記事数"""
        given = []
        nodes = list(counts.items())
        choose_goal("S", nodes, self.EDGES, lambda words: given.extend(words) or "S")
        return sorted(given)

    def test_the_fewest_titled_reachable_word_is_chosen(self):
        """届かない X と、開始の S は、少なくても対象にしない"""
        self.assertEqual(["C"], self.candidates(S=0, A=3, B=3, C=2, D=3, X=1, Y=1))

    def test_words_one_move_away_are_left_out(self):
        self.assertEqual(["C", "D"], self.candidates(S=9, A=1, B=2, C=1, D=1))

    def test_they_are_kept_when_nothing_else_is_left(self):
        self.assertEqual(["A", "B"], self.candidates(S=9, A=1, B=1, C=2, D=2))

    def test_one_of_the_candidates_is_returned(self):
        nodes = [("S", 9), ("A", 3), ("B", 3), ("C", 1), ("D", 1)]
        self.assertIn(choose_goal("S", nodes, self.EDGES), {"C", "D"})

    def test_the_goal_is_kept_by_the_play(self):
        self.assertEqual("D", Play("A", EDGES, "D").goal)


class TestNearest(unittest.TestCase):
    """押した点に近い対象の選択"""

    TARGETS = {"B": (20, 10), "C": (10, 16), "A": (30, 10)}

    def test_the_closest_target_in_the_radius_is_chosen(self):
        self.assertEqual("C", nearest(self.TARGETS, (11, 12), 10))

    def test_the_radius_is_inclusive_and_nothing_farther_is_chosen(self):
        self.assertEqual("B", nearest({"B": (20, 10)}, (10, 10), 10))
        self.assertIsNone(nearest({"B": (20, 10)}, (9, 10), 10))
        self.assertIsNone(nearest({}, (0, 0), 10))

    def test_equal_distances_are_decided_by_the_word_order(self):
        self.assertEqual("A", nearest(self.TARGETS, (25, 10), 10))  # A と B が 5


if __name__ == "__main__":
    unittest.main()
