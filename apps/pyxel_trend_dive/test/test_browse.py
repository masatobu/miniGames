"""開始画面のモード選択と、閲覧モード（要件 §2.1、§2.7、§5）"""

import sys
import unittest
from unittest.mock import MagicMock, patch

from test.test_main import (
    BROWSE_MODE,
    CUBA_TITLE,
    TestGameScreen,
    TestParent,
    centered,
    click_and_draw,
    settle,
    shapes,
)

from src.main import GameCore, PyxelView
from src.play import Play


class TestModeButtons(TestParent):
    """開始画面のボタン"""

    def start_screen(self):
        return self.draw_screen(state="done", edges=[("CUBA", "US", 7)])

    def test_the_two_buttons_are_drawn_apart(self):
        calls = self.start_screen()
        self.assertEqual([(39, 104, 72, 14), (39, 122, 72, 14)], calls[1:4:2])
        self.assertEqual(
            [centered("GAME MODE", 104 + 4), centered("BROWSE MODE", 122 + 4)],
            calls[2:5:2],
        )
        self.assertNotIn(centered("CLICK TO START"), calls)

    def clicked_at(self, point):
        """point をクリックした後に、ゲーム画面になったか"""
        self.news.__dict__.update(TestGameScreen.NETWORK, state="done")
        core = GameCore()
        self.test_view.clicked, self.test_view.pointed = True, point
        core.update()
        self.test_view.call_params.clear()
        core.draw()
        return bool(shapes(self.test_view.get_call_params(), "draw_frame"))

    def test_only_a_click_inside_a_button_starts(self):
        inside = [(39, 104), (110, 117), (39, 122), (110, 135)]
        outside = [(38, 110), (111, 110), (75, 103), (75, 118), (75, 121), (75, 136)]
        for point in inside:
            with self.subTest(point=point):
                self.assertTrue(self.clicked_at(point))
        for point in outside:
            with self.subTest(point=point):
                self.assertFalse(self.clicked_at(point))


class TestBrowseStart(TestParent):
    """閲覧モードの開始と表示"""

    def start(self):
        self.news.__dict__.update(TestGameScreen.NETWORK, state="done")
        core = GameCore()
        self.test_view.clicked, self.test_view.pointed = True, BROWSE_MODE
        core.update()
        return core

    def status(self, core):
        self.test_view.call_params.clear()
        core.draw()
        texts = shapes(self.test_view.get_call_params(), "draw_text")
        return [call[2] for call in texts[:2]]

    def test_the_count_is_shown_instead_of_the_goal(self):
        """CUBA、TRUMP、US の 3 語のうち、スタート地点の 1 語に到達している"""
        with patch("src.main.choose_goal") as choose:
            core = self.start()
        choose.assert_not_called()
        self.assertEqual([CUBA_TITLE[2], "REACHED: 1/3"], self.status(core))
        self.assertEqual([], self.news.calls)  # 通信しない

    def test_a_move_adds_to_the_reached_words(self):
        core = self.start()
        self.test_view.pointed = TestGameScreen.TRUMP
        core.update()
        settle(self.test_view, core)
        self.assertEqual(["NOW: TRUMP", "REACHED: 2/3"], self.status(core))


class TestBrowsePlay(unittest.TestCase):
    """閲覧モードの移動のルール（ゴールなし）"""

    # CUBA の先に、行き止まりの TRUMP と US。PARIS は届かない
    EDGES = [("CUBA", "TRUMP", 3), ("CUBA", "US", 2), ("PARIS", "LONDON", 1)]

    def test_a_visited_word_can_be_moved_to_again(self):
        play = Play("CUBA", self.EDGES, None)
        play.move("TRUMP")
        self.assertEqual({"CUBA"}, play.candidates())
        self.assertFalse(play.is_over())
        self.assertTrue(play.move("CUBA"))
        self.assertEqual({"CUBA", "TRUMP"}, play.visited)

    def test_it_is_complete_when_every_linked_word_is_reached(self):
        play = Play("CUBA", self.EDGES, None)
        for word in ("TRUMP", "CUBA"):
            play.move(word)
            self.assertFalse(play.is_complete())
        play.move("US")
        self.assertTrue(play.is_complete())
        self.assertFalse(play.is_over())
        self.assertFalse(play.is_clear())

    def test_the_game_mode_is_never_complete(self):
        play = Play("CUBA", [("CUBA", "US", 2)], "US")
        play.move("US")
        self.assertFalse(play.is_complete())


class TestBrowseExplore(TestParent):
    """閲覧モードの画面の移動と、全ノード到達"""

    CUBA_AFTER_TRUMP = (45, 66)  # TRUMP にいるときの CUBA の位置
    US_FROM_TRUMP = (146 - 4, 106)  # TRUMP にいるときの、視界の外の US の「?」

    def start(self):
        self.news.__dict__.update(TestGameScreen.NETWORK, state="done")
        core = GameCore()
        self.test_view.clicked, self.test_view.pointed = True, BROWSE_MODE
        core.update()
        return core

    def move(self, core, point):
        return click_and_draw(self.test_view, core, point)

    def status(self, calls):
        return [call[2] for call in shapes(calls, "draw_text")[:2]]

    def reach_all(self):
        core = self.start()
        self.move(core, TestGameScreen.TRUMP)
        return core, self.move(core, self.US_FROM_TRUMP)

    def test_going_back_does_not_add_to_the_reached_words(self):
        core = self.start()
        self.move(core, TestGameScreen.TRUMP)
        calls = self.move(core, self.CUBA_AFTER_TRUMP)
        self.assertEqual(["NOW: CUBA", "REACHED: 2/3"], self.status(calls))
        self.assertEqual([(105, 146, 2)], shapes(calls, "draw_visited"))

    def test_a_road_to_an_unvisited_word_stays_blue(self):
        """CUBA-TRUMP は戻れる道（薄い赤）。TRUMP-US は US が未移動なので暗い青"""
        core = self.start()
        self.move(core, TestGameScreen.TRUMP)
        calls = self.move(core, self.CUBA_AFTER_TRUMP)
        self.assertEqual([(75, 106, 105, 146)], shapes(calls, "draw_return_line"))
        self.assertEqual([], shapes(calls, "draw_invalid_line"))
        self.assertEqual([(105, 146)], [li[:2] for li in shapes(calls, "draw_line")])

    def test_only_the_roads_between_visited_words_are_red(self):
        """CUBA、TRUMP、US を巡って TRUMP に戻る。PARIS だけが未移動"""
        self.news.__dict__.update(TestGameScreen.LINKED_PARIS, state="done")
        core = GameCore()
        self.test_view.clicked, self.test_view.pointed = True, BROWSE_MODE
        core.update()
        self.move(core, TestGameScreen.TRUMP)
        self.move(core, self.US_FROM_TRUMP)
        calls = self.move(core, (8, 106))  # US の左の ? から TRUMP へ
        # CUBA-US は、現在地を通らない移動済みの 2 語の道。濃い赤は 1 本だけ
        self.assertEqual(
            [(45, 66)], [li[:2] for li in shapes(calls, "draw_invalid_line")]
        )
        self.assertEqual(2, len(shapes(calls, "draw_return_line")))
        # TRUMP から未移動の PARIS へは、明るい青
        self.assertEqual([(75, 106, 45, 36)], shapes(calls, "draw_current_line"))

    def test_a_visited_word_outside_has_a_mark(self):
        """US へ移動すると、CUBA も TRUMP も左の外。どちらにも緑の ? が出る"""
        core = self.start()
        self.move(core, TestGameScreen.TRUMP)
        self.move(core, self.CUBA_AFTER_TRUMP)
        calls = self.move(core, TestGameScreen.MARK)
        self.assertEqual(2, len(shapes(calls, "draw_visited_mark")))
        self.assertEqual([], shapes(calls, "draw_mark"))

    def test_reaching_every_word_shows_the_popup(self):
        _, calls = self.reach_all()
        self.assertEqual("REACHED: 3/3", self.status(calls)[1])
        self.assertEqual(
            [
                ("draw_popup", 33, 128, 84, 36),
                ("draw_text", *centered("ALL WORDS REACHED", 136)),
                ("draw_text", *centered("CLICK TO TITLE", 150)),
            ],
            calls[-3:],
        )

    def test_a_click_on_the_popup_returns_to_the_title(self):
        core, _ = self.reach_all()
        calls = self.move(core, BROWSE_MODE)  # 戻るクリックでは始めない
        self.assertEqual([], shapes(calls, "draw_frame"))
        self.assertEqual(2, len(shapes(calls, "draw_button")))


class TestPyxelViewButton(unittest.TestCase):
    """ボタンの枠と、戻れる行き先の描画"""

    def test_the_road_back_is_light_red_and_its_mark_is_green(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            view = PyxelView()
            view.draw_return_line(1, 2, 3, 4)
            view.draw_mark(142, 115, visited=True)
        pyxel.line.assert_called_once_with(1, 2, 3, 4, 14)
        pyxel.text.assert_called_once_with(140, 112, "?", 11)

    def test_the_button_is_a_yellow_outline(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_button(39, 104, 72, 14)
        pyxel.rectb.assert_called_once_with(39, 104, 72, 14, 10)


if __name__ == "__main__":
    unittest.main()
