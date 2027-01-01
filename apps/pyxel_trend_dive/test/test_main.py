import sys
import unittest
from unittest.mock import MagicMock, call, patch
from src.main import IView, GameCore, App, PyxelView


class TestView(IView):
    def __init__(self):
        self.call_params = []
        self.clicked = False
        self.pointed = (0, 0)

    def draw_text(self, x, y, text):
        self.call_params.append(("draw_text", x, y, text))

    def draw_start_text(self, x, y, text):
        self.call_params.append(("draw_start_text", x, y, text))

    def draw_data_text(self, x, y, text):
        self.call_params.append(("draw_data_text", x, y, text))

    def draw_line(self, x1, y1, x2, y2):
        self.call_params.append(("draw_line", x1, y1, x2, y2))

    def draw_current_line(self, x1, y1, x2, y2):
        self.call_params.append(("draw_current_line", x1, y1, x2, y2))

    def draw_invalid_line(self, x1, y1, x2, y2):
        self.call_params.append(("draw_invalid_line", x1, y1, x2, y2))

    def draw_button(self, x, y, width, height):
        self.call_params.append(("draw_button", x, y, width, height))

    def draw_frame(self, x, y, width, height):
        self.call_params.append(("draw_frame", x, y, width, height))

    def draw_popup(self, x, y, width, height):
        self.call_params.append(("draw_popup", x, y, width, height))

    def draw_return_line(self, x1, y1, x2, y2):
        self.call_params.append(("draw_return_line", x1, y1, x2, y2))

    def draw_mark(self, x, y, *, visited=False):
        name = "draw_visited_mark" if visited else "draw_mark"
        self.call_params.append((name, x, y))

    def draw_other(self, x, y, radius):
        self.call_params.append(("draw_other", x, y, radius))

    def draw_faded_text(self, x, y, text):
        self.call_params.append(("draw_faded_text", x, y, text))

    def draw_circle(self, x, y, radius):
        self.call_params.append(("draw_circle", x, y, radius))

    def draw_current(self, x, y, radius):
        self.call_params.append(("draw_current", x, y, radius))

    def draw_visited(self, x, y, radius):
        self.call_params.append(("draw_visited", x, y, radius))

    def draw_visited_text(self, x, y, text):
        self.call_params.append(("draw_visited_text", x, y, text))

    def is_clicked(self):
        return self.clicked

    def pointer(self):
        return self.pointed

    def get_call_params(self):
        return self.call_params


class FakeRanking:
    """NewsRanking の代わり。状態と結果をテストから決める"""

    def __init__(self):
        self.state = "loading"
        self.progress = 0
        self.nodes = []
        self.edges = []
        self.link_progress = 0
        self.map_progress = 0
        self.positions = {}
        self.titles = 0
        self.name_progress = 0
        self.oldest = ""
        self.newest = ""
        self.error = None
        self.calls = []

    def start(self):
        self.calls.append("start")

    def update(self):
        self.calls.append("update")


class TestParent(unittest.TestCase):
    def setUp(self):
        self.test_view = TestView()
        self.news = FakeRanking()
        patchers = (
            patch("src.main.PyxelView.create", return_value=self.test_view),
            patch("src.main.NewsRanking.create", return_value=self.news),
        )
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def draw_screen(self, **news):
        """タイトル画面を描く"""
        self.news.__dict__.update(news)
        GameCore().draw()
        return [call[1:] for call in self.test_view.get_call_params()]

    def draw_game_screen(self, **news):
        """GAME MODE を押した後の画面の、描画の呼び出し"""
        self.news.__dict__.update(news, state="done")
        core = start_game(self.test_view)
        core.draw()
        return self.test_view.get_call_params()


def start_game(view):
    """GAME MODE のボタンを押して始める。指の位置は元に戻す"""
    core = GameCore()
    pointed = view.pointed
    view.clicked, view.pointed = True, GAME_MODE
    core.update()
    view.pointed = pointed
    return core


def settle(view, core):
    """クリックを止めて、移動が終わるまで（移動時間の上限の 60 フレーム）進める"""
    view.clicked = False
    for _ in range(60):
        core.update()


def click_and_draw(view, core, point):
    """point をクリックして、移動が終わった後の画面の、描画の呼び出し"""
    view.clicked, view.pointed = True, point
    core.update()
    settle(view, core)
    view.call_params.clear()
    core.draw()
    return view.get_call_params()


def shapes(calls, name):
    """描画の呼び出しのうち、name のものの引数"""
    return [call[1:] for call in calls if call[0] == name]


GAME_TITLE = ((150 - 16 * 4) // 2, 60, "PYXEL TREND DIVE")  # 16 文字を中央に
CUBA_TITLE = (8, 4, "NOW: CUBA")
# 開始画面のボタンの中央
GAME_MODE, BROWSE_MODE = (75, 111), (75, 129)
# ボタンの枠と文字。準備ができた開始画面に、この順で描く
BUTTONS = [
    (39, 104, 72, 14),
    ((150 - 9 * 4) // 2, 108, "GAME MODE"),
    (39, 122, 72, 14),
    ((150 - 11 * 4) // 2, 126, "BROWSE MODE"),
]


def centered(text, y=120):
    """画面の中央にそろえた行。省くと状態の行"""
    return ((150 - len(text) * 4) // 2, y, text)


class TestTitleScreen(TestParent):
    """タイトル画面の表示と開始"""

    def assert_title_screen(self, status, **news):
        self.assertEqual([GAME_TITLE, centered(status)], self.draw_screen(**news))

    def test_the_data_is_started_and_advanced_by_the_update(self):
        """更新で取得を始め、集計を進める"""
        GameCore().update()
        self.assertEqual(["start", "update"], self.news.calls)

    def test_the_download_progress_is_shown(self):
        """取得中は、進み具合をパーセントで表示する"""
        self.assert_title_screen("DOWNLOADING... 98%", state="loading", progress=98)

    def test_building_the_dictionary_is_shown(self):
        self.assert_title_screen("BUILDING DICTIONARY...", state="counting")

    def test_finding_names_is_shown(self):
        self.assert_title_screen(
            "FINDING NAMES... 40%", state="extracting", name_progress=40
        )

    def test_linking_is_shown(self):
        self.assert_title_screen("LINKING... 40%", state="linking", link_progress=40)

    def test_mapping_is_shown(self):
        self.assert_title_screen("MAPPING... 40%", state="mapping", map_progress=40)

    def test_the_mode_buttons_are_shown_when_the_dictionary_is_ready(self):
        calls = self.draw_screen(state="done", edges=[("CUBA", "US", 7)])
        self.assertEqual([GAME_TITLE, *BUTTONS], calls[:5])

    def assert_data_info(self, period, count, **news):
        """ボタンの下に、期間とノード数を中央にそろえて出す"""
        self.assertEqual(
            [
                GAME_TITLE,
                *BUTTONS,
                centered(period, 150),
                centered(count, 160),
            ],
            self.draw_screen(state="done", edges=[("CUBA", "US", 7)], **news),
        )

    def test_the_data_period_and_the_node_count_are_shown_with_the_buttons(self):
        """ノード数は、配置した語（positions）の数。エッジの無い語は数えない"""
        self.assert_data_info(
            "12-30 02:02 - 12-30 02:31 UTC",
            "NODES: 2",
            oldest="12-30 02:02",
            newest="12-30 02:31",
            nodes=[("CUBA", 9), ("US", 3), ("PARIS", 2)],
            positions={"CUBA": (0.0, 0.0), "US": (30.0, 40.0)},
        )

    def test_the_buttons_stand_out_from_the_data_info(self):
        """ボタンは強調し、期間とノード数は控えめにする"""
        self.draw_screen(state="done", edges=[("CUBA", "US", 7)])
        self.assertEqual(
            ["draw_text"]
            + ["draw_button", "draw_start_text"] * 2
            + ["draw_data_text"] * 2,
            [call[0] for call in self.test_view.get_call_params()],
        )

    def test_a_missing_date_is_said_to_be_unknown(self):
        self.assert_data_info("DATE UNKNOWN", "NODES: 0")

    def test_an_error_is_shown_with_its_kind(self):
        """取り直せない失敗は、エラーだけを表示する"""
        self.assert_title_screen("ERROR: NLTK", state="error", error="NLTK")

    def test_outside_the_browser_it_says_so(self):
        self.assert_title_screen("NEWS: BROWSER VERSION ONLY", state="unavailable")

    def test_a_click_starts_the_game_and_the_data_is_left_alone(self):
        """辞書ができた後のクリックで始め、以後は取得の処理を呼ばない"""
        self.news.__dict__.update(TestGameScreen.NETWORK, state="done")
        core = start_game(self.test_view)
        core.update()
        core.draw()
        self.assertEqual([], self.news.calls)
        self.assertEqual(CUBA_TITLE, self.test_view.get_call_params()[0][1:])

    def test_a_click_before_the_dictionary_is_ready_does_not_start(self):
        """ボタンを表示する前の操作では始めない"""
        for state in (
            "idle",
            "loading",
            "counting",
            "extracting",
            "linking",
            "mapping",
            "error",
            "unavailable",
        ):
            with self.subTest(state=state):
                self.news.state = state
                self.test_view.call_params.clear()
                core = start_game(self.test_view)
                self.test_view.clicked = False
                self.news.state = "done"
                core.draw()
                self.assertEqual(GAME_TITLE, self.test_view.get_call_params()[0][1:])

    def test_the_screen_stays_without_a_click(self):
        self.news.state = "done"
        core = GameCore()
        core.update()
        core.draw()
        self.assertEqual(GAME_TITLE, self.test_view.get_call_params()[0][1:])


class TestRetry(TestParent):
    """データ取得に失敗したときの、1 回だけの自動の再試行"""

    def update_with_failures(self, error, clicked=False):
        """取得が 2 回続けて失敗するまで進めて、(core, 再試行の取得, 作り直し) を返す"""
        self.news.__dict__.update(state="error", error=error)
        fresh = FakeRanking()
        core = GameCore()
        self.test_view.clicked, self.test_view.pointed = clicked, GAME_MODE
        with patch("src.main.NewsRanking.create", return_value=fresh) as create:
            core.update()
            core.update()
            fresh.__dict__.update(state="error", error=error)
            core.update()
            core.update()
        return core, fresh, create

    def test_a_download_failure_is_retried_once_without_a_click(self):
        for error in ("NO DATA", "FORMAT"):
            with self.subTest(error=error):
                _, fresh, create = self.update_with_failures(error)
                create.assert_called_once_with()
                self.assertIn("start", fresh.calls)

    def test_a_second_failure_stays_on_load_failed(self):
        """クリックしても、取り直さず、ゲームも始めない"""
        core, _, create = self.update_with_failures("NO DATA", clicked=True)
        core.draw()
        create.assert_called_once_with()
        self.assertEqual(
            [GAME_TITLE, centered("LOAD FAILED")],
            [call[1:] for call in self.test_view.get_call_params()],
        )

    def test_the_failure_to_be_retried_is_not_shown(self):
        self.assertEqual(
            [GAME_TITLE, centered("DOWNLOADING... 0%")],
            self.draw_screen(state="error", error="NO DATA"),
        )

    def test_other_states_are_not_retried(self):
        for state, error in (("error", "NLTK"), ("loading", None)):
            with self.subTest(state=state, error=error):
                self.news.__dict__.update(state=state, error=error)
                with patch("src.main.NewsRanking.create") as create:
                    core = GameCore()
                    create.reset_mock()
                    core.update()
                create.assert_not_called()


class TestNoEdges(TestParent):
    """エッジが 1 本も無いマップ"""

    def test_the_title_screen_stays_on_no_data(self):
        """クリックしても、ゲームを始めず、取り直さない"""
        self.news.state = "done"
        core = GameCore()
        self.test_view.clicked, self.test_view.pointed = True, GAME_MODE
        with patch("src.main.NewsRanking.create") as create:
            core.update()
            core.update()
        core.draw()
        create.assert_not_called()
        self.assertEqual(
            [GAME_TITLE, centered("NO DATA")],
            [call[1:] for call in self.test_view.get_call_params()],
        )


class TestGameScreen(TestParent):
    """開始後の、現在地を中心にした枠の視界"""

    # 現在地は CUBA。画面の (75, 106) に置き、枠は横 4〜146、縦 22〜190
    NETWORK = {
        "nodes": [("CUBA", 9), ("TRUMP", 5), ("US", 3), ("PARIS", 2)],
        "positions": {
            "CUBA": (10.0, 10.0),
            "TRUMP": (40.0, 50.0),  # 視界の中
            "US": (310.0, 50.0),  # 右の外
            "PARIS": (10.0, -20.0),  # 視界の中
        },
        "edges": [("CUBA", "TRUMP", 12), ("CUBA", "US", 7), ("TRUMP", "US", 6)],
    }
    CUBA, TRUMP, PARIS = (75, 106), (105, 146), (75, 76)
    EXIT = (146, round(106 + 40 * 71 / 300))  # CUBA から US へ。右の辺で切る
    OTHER_EXIT = (146, 146)  # TRUMP から US へ。水平に右の辺まで
    MARK = (146 - 4, EXIT[1])  # ? は枠の少し内側に置く
    # PARIS を TRUMP につなぐ。スタートから届くが、現在地とは直接つながらない
    LINKED_PARIS = {**NETWORK, "edges": NETWORK["edges"] + [("TRUMP", "PARIS", 5)]}

    def test_the_current_word_and_the_goal_are_shown(self):
        """ゴールは、記事数が最も少ない US（PARIS は届かない）"""
        calls = self.draw_game_screen(**self.NETWORK)
        self.assertEqual(
            [CUBA_TITLE, (8, 12, "GOAL: US")], shapes(calls, "draw_text")[:2]
        )

    def test_long_words_are_cut_to_the_screen_width(self):
        """見出しを含めて (150 - 8) // 4 = 35 文字まで"""
        words = ["A" * 60, "B" * 60]
        calls = self.draw_game_screen(
            nodes=[(words[0], 2), (words[1], 1)],
            positions=dict(zip(words, [(0, 0), (30, 40)])),
            edges=[(words[0], words[1], 5)],
        )
        self.assertEqual(
            ["NOW: " + "A" * (35 - 5), "GOAL: " + "B" * (35 - 6)],
            [call[2] for call in shapes(calls, "draw_text")[:2]],
        )

    def test_the_frame_is_drawn_around_the_view(self):
        calls = self.draw_game_screen(**self.NETWORK)
        self.assertEqual([(4, 22, 143, 169)], shapes(calls, "draw_frame"))

    def test_the_current_node_is_in_the_middle_with_its_own_color(self):
        calls = self.draw_game_screen(**self.NETWORK)
        self.assertEqual([(*self.CUBA, 2)], shapes(calls, "draw_current"))
        self.assertEqual([(*self.TRUMP, 2)], shapes(calls, "draw_circle"))

    def test_the_words_not_linked_to_the_current_one_are_gray(self):
        """PARIS は現在地とつながっていないので、円も名前も灰色"""
        calls = self.draw_game_screen(**self.LINKED_PARIS)
        x, y = self.PARIS
        self.assertEqual([(x, y, 2)], shapes(calls, "draw_other"))
        self.assertEqual(
            [(x - 5 * 4 // 2, y + 4, "PARIS")], shapes(calls, "draw_faded_text")
        )

    def test_the_words_not_reachable_from_the_start_are_not_drawn(self):
        """ROME と OSLO は互いにつながるが、CUBA から届かない。枠の中でも描かない"""
        expected = list(self.draw_game_screen(**self.NETWORK))
        self.test_view.call_params.clear()
        calls = self.draw_game_screen(
            nodes=self.NETWORK["nodes"] + [("ROME", 2), ("OSLO", 2)],
            positions={
                **self.NETWORK["positions"],
                "ROME": (-20.0, 10.0),
                "OSLO": (-20.0, 40.0),
            },
            edges=self.NETWORK["edges"] + [("ROME", "OSLO", 8)],
        )
        self.assertEqual(expected, calls)

    def test_the_lines_of_the_current_node_are_bright_and_the_others_dim(self):
        calls = self.draw_game_screen(**self.NETWORK)
        self.assertEqual(
            [self.CUBA + self.TRUMP, self.CUBA + self.EXIT],
            shapes(calls, "draw_current_line"),
        )
        self.assertEqual([self.TRUMP + self.OTHER_EXIT], shapes(calls, "draw_line"))

    def test_only_the_current_ways_out_are_marked_and_name_nothing_outside(self):
        """? は現在地の出口だけ。名前は中央にそろえて下に置く"""
        calls = self.draw_game_screen(**self.NETWORK)
        self.assertEqual([self.MARK], shapes(calls, "draw_mark"))
        self.assertEqual(
            [
                (x - len(word) * 4 // 2, y + 4, word)
                for word, (x, y) in (("CUBA", self.CUBA), ("TRUMP", self.TRUMP))
            ],
            shapes(calls, "draw_text")[2:],
        )

    def test_the_current_ones_are_drawn_over_the_others(self):
        names = [call[0] for call in self.draw_game_screen(**self.LINKED_PARIS)[2:]]
        self.assertEqual(
            ["draw_frame"]
            + ["draw_line"] * 2
            + ["draw_current_line"] * 2
            + ["draw_mark", "draw_other", "draw_current", "draw_circle"]
            + ["draw_faded_text"]
            + ["draw_text"] * 2,
            names,
        )

    def test_marks_stay_inside_the_frame_on_every_side(self):
        words = ["HERE", "UP", "DOWN", "LEFT"]
        calls = self.draw_game_screen(
            nodes=[(word, 1) for word in words],
            positions=dict(zip(words, [(0, 0), (0, -900), (0, 900), (-900, 0)])),
            edges=[("HERE", word, 5) for word in words[1:]],
        )
        self.assertEqual(
            [(75, 22 + 4), (75, 190 - 4), (4 + 4, 106)], shapes(calls, "draw_mark")
        )

    def test_names_at_the_sides_of_the_frame_stay_on_the_screen(self):
        """枠の端のノードの名前は、画面の内側へ寄せる。名前は 8 文字まで"""
        words = ["A" * 60, "B" * 60, "C" * 60]
        calls = self.draw_game_screen(
            nodes=[(word, 1) for word in words],
            positions=dict(zip(words, [(0, 0), (-71, 0), (71, 84)])),
            edges=[(words[0], word, 5) for word in words[1:]],
        )
        names = shapes(calls, "draw_text")[2:]
        self.assertEqual(
            [(59, 110, "A" * 8), (0, 110, "B" * 8), (118, 194, "C" * 8)], names
        )

    def test_the_view_follows_the_current_node(self):
        """現在地の語が変われば、表示も変わる"""
        calls = self.draw_game_screen(
            **{**self.NETWORK, "nodes": [("US", 20)] + self.NETWORK["nodes"]}
        )
        self.assertEqual(
            [(75 - 2 * 4 // 2, 106 + 4, "US")], shapes(calls, "draw_text")[2:]
        )
        self.assertEqual([], shapes(calls, "draw_line"))
        self.assertEqual(2, len(shapes(calls, "draw_current_line")))


class TestMoving(TestParent):
    """クリックやタップでの移動（要件 §2.3、§2.4）"""

    NETWORK = TestGameScreen.NETWORK
    CUBA, TRUMP, MARK = TestGameScreen.CUBA, TestGameScreen.TRUMP, TestGameScreen.MARK

    def start(self):
        self.news.__dict__.update(self.NETWORK, state="done")
        return start_game(self.test_view)

    def click(self, core, point):
        """point をクリックして、移動が終わった後の画面"""
        return click_and_draw(self.test_view, core, point)

    def status(self, calls):
        return [call[2] for call in shapes(calls, "draw_text")[:2]]

    def test_a_click_near_a_linked_node_moves_there(self):
        x, y = self.TRUMP
        calls = self.click(self.start(), (x + 10, y))
        self.assertEqual(["NOW: TRUMP", "GOAL: US"], self.status(calls))
        self.assertEqual([(75, 106, 2)], shapes(calls, "draw_current"))

    def test_a_click_on_the_mark_moves_out_of_the_view(self):
        calls = self.click(self.start(), self.MARK)
        self.assertEqual(["NOW: US", "GOAL: US"], self.status(calls))

    def test_clicks_elsewhere_or_on_unlinked_nodes_do_nothing(self):
        core = self.start()
        for point in ((self.TRUMP[0] + 11, self.TRUMP[1]), (75, 76), self.CUBA):
            with self.subTest(point=point):
                calls = self.click(core, point)
                self.assertEqual(["NOW: CUBA", "GOAL: US"], self.status(calls))

    def test_the_click_that_starts_the_game_does_not_move(self):
        self.test_view.pointed = self.TRUMP
        core = self.start()
        core.draw()
        self.assertEqual(
            ["NOW: CUBA", "GOAL: US"], self.status(self.test_view.get_call_params())
        )

    def test_the_visited_node_has_its_own_color_and_is_not_returned_to(self):
        core = self.start()
        calls = self.click(core, self.TRUMP)  # CUBA は (45, 66) に残る
        self.assertEqual([(45, 66, 2)], shapes(calls, "draw_visited"))
        self.assertEqual(
            [(45 - 4 * 4 // 2, 66 + 4, "CUBA")], shapes(calls, "draw_visited_text")
        )
        calls = self.click(core, (45, 66))
        self.assertEqual(["NOW: TRUMP", "GOAL: US"], self.status(calls))

    def test_a_visited_node_outside_has_no_mark(self):
        """US へ移動すると CUBA は左の外になる。? は TRUMP の分だけ"""
        calls = self.click(self.start(), self.MARK)
        # US(310, 50) から TRUMP(40, 50) は水平に左の外
        self.assertEqual([(4 + 4, 106)], shapes(calls, "draw_mark"))


class TestInvalidRoads(TestParent):
    """移動済みの語につながる、無効な道の色分け（要件 §2.4）"""

    NETWORK = TestGameScreen.NETWORK
    TRUMP = TestGameScreen.TRUMP

    def move_to_trump(self):
        """CUBA から TRUMP へ移動した後の画面。CUBA は (45, 66) に残る"""
        self.news.__dict__.update(self.NETWORK, state="done")
        core = start_game(self.test_view)
        return click_and_draw(self.test_view, core, self.TRUMP)

    def test_there_is_no_invalid_road_before_the_first_move(self):
        calls = self.draw_game_screen(**self.NETWORK)
        self.assertEqual([], shapes(calls, "draw_invalid_line"))

    def test_the_roads_to_the_visited_node_are_invalid_inside_and_outside(self):
        """CUBA-TRUMP と、CUBA から視界の外の US への道。TRUMP-US は移動できる道"""
        calls = self.move_to_trump()
        invalid = shapes(calls, "draw_invalid_line")
        self.assertEqual([(45, 66, 75, 106), (45, 66)], [invalid[0], invalid[1][:2]])
        self.assertEqual(1, len(shapes(calls, "draw_current_line")))
        self.assertEqual([], shapes(calls, "draw_line"))

    def test_the_invalid_roads_are_drawn_under_the_others(self):
        names = [call[0] for call in self.move_to_trump()]
        lines = [name for name in names if name.endswith("line")]
        self.assertEqual(["draw_invalid_line"] * 2 + ["draw_current_line"], lines)


class TestScrolling(TestParent):
    """移動中のスクロール（要件 §2.3）"""

    NETWORK = TestGameScreen.NETWORK
    CUBA, TRUMP, MARK = TestGameScreen.CUBA, TestGameScreen.TRUMP, TestGameScreen.MARK
    TRUMP_FRAMES = 13  # CUBA から TRUMP は距離 50。50 / 4 を切り上げる

    def click(self, point, **news):
        """開始して point をクリックした直後の core"""
        self.news.__dict__.update(news or self.NETWORK, state="done")
        core = start_game(self.test_view)
        self.test_view.pointed = point
        core.update()
        self.test_view.clicked = False
        return core

    def screen_after(self, core, frames):
        for _ in range(frames):
            core.update()
        self.test_view.call_params.clear()
        core.draw()
        return self.test_view.get_call_params()

    def status(self, calls):
        return [call[2] for call in shapes(calls, "draw_text")[:2]]

    def test_the_map_scrolls_toward_the_destination(self):
        """(30, 40) を 13 フレーム。1 フレーム目は (2, 3) ずれ、現在地は出発地のまま"""
        calls = self.screen_after(self.click(self.TRUMP), 1)
        x, y = self.CUBA
        self.assertEqual([(x - 2, y - 3, 2)], shapes(calls, "draw_current"))
        self.assertEqual(["NOW: CUBA", "GOAL: US"], self.status(calls))
        self.assertEqual([], shapes(calls, "draw_visited"))

    def test_the_move_takes_a_time_that_depends_on_the_distance(self):
        for point, frames, word in (
            (self.TRUMP, self.TRUMP_FRAMES, "TRUMP"),
            (self.MARK, 60, "US"),  # 視界の外は距離が上限を超える
        ):
            with self.subTest(word=word):
                core = self.click(point)
                calls = self.screen_after(core, frames - 1)
                self.assertEqual("NOW: CUBA", self.status(calls)[0])
                calls = self.screen_after(core, 1)
                self.assertEqual(f"NOW: {word}", self.status(calls)[0])
                self.assertEqual([(75, 106, 2)], shapes(calls, "draw_current"))

    def test_no_marks_are_drawn_while_moving(self):
        calls = self.screen_after(self.click(self.TRUMP), 1)
        self.assertEqual([], shapes(calls, "draw_mark"))

    def test_clicks_while_moving_are_ignored(self):
        core = self.click(self.TRUMP)
        self.test_view.clicked, self.test_view.pointed = True, self.MARK
        core.update()
        self.test_view.clicked = False
        calls = self.screen_after(core, self.TRUMP_FRAMES - 1)
        self.assertEqual("NOW: TRUMP", self.status(calls)[0])

    def test_the_game_is_judged_after_the_arrival(self):
        """行き止まりの TRUMP へ。着くまでポップアップを出さない"""
        core = self.click(TestGameOver.TRUMP, **TestGameOver.DEAD_END)
        calls = self.screen_after(core, self.TRUMP_FRAMES - 1)
        self.assertEqual([], shapes(calls, "draw_popup"))
        self.assertEqual(1, len(shapes(self.screen_after(core, 1), "draw_popup")))


class TestGameOver(TestParent):
    """ゲームオーバー、開始画面への復帰と再プレイ（要件 §2.5、§2.6）"""

    # ゴールは記事数が最も少ない US。TRUMP へ移動すると行き止まり
    DEAD_END = {
        "nodes": [("CUBA", 9), ("TRUMP", 5), ("US", 3)],
        "positions": {"CUBA": (0.0, 0.0), "TRUMP": (30.0, 40.0), "US": (-30.0, 40.0)},
        "edges": [("CUBA", "TRUMP", 12), ("CUBA", "US", 7)],
    }
    TRUMP = (75 + 30, 106 + 40)
    US = (75 - 30, 106 + 40)

    def move_from_start(self, point):
        """開始して、point の語へ移動する"""
        self.news.__dict__.update(self.DEAD_END, state="done")
        core = start_game(self.test_view)
        self.test_view.pointed = point
        core.update()
        settle(self.test_view, core)
        return core

    def reach_dead_end(self):
        return self.move_from_start(self.TRUMP)

    def assert_popup(self, title, calls):
        """ポップアップは、現在地の名前より下に置き、マップの後に重ねて描く"""
        texts = [
            ("draw_text", (150 - len(text) * 4) // 2, y, text)
            for y, text in ((136, title), (150, "CLICK TO TITLE"))
        ]
        self.assertEqual([("draw_popup", 33, 128, 84, 36), *texts], calls[-3:])

    def screen(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return self.test_view.get_call_params()

    def test_a_dead_end_shows_a_popup_over_the_last_position(self):
        core = self.reach_dead_end()
        core.update()  # クリックしなければ、そのまま
        calls = self.screen(core)
        self.assertEqual([(75, 106, 2)], shapes(calls, "draw_current"))  # 最後の位置
        self.assert_popup("GAME OVER", calls)

    def test_reaching_the_goal_shows_the_clear_popup(self):
        """US も行き止まりだが、ゴールなのでクリアになる"""
        core = self.move_from_start(self.US)
        calls = self.screen(core)
        self.assertEqual([(75, 106, 2)], shapes(calls, "draw_current"))
        self.assert_popup("GAME CLEAR", calls)

    def click(self, core):
        """今の画面をクリックする（指の位置はそのまま）"""
        self.test_view.clicked = True
        core.update()
        self.test_view.clicked = False

    def click_game_mode(self, core):
        self.test_view.pointed = GAME_MODE
        self.click(core)

    def test_a_click_on_the_result_returns_to_the_title_without_starting(self):
        core = self.reach_dead_end()
        self.click(core)
        core.update()  # クリックしなければ、開始画面のまま
        calls = self.screen(core)
        self.assertEqual(
            [
                ("draw_text", *GAME_TITLE),
                ("draw_button", *BUTTONS[0]),
                ("draw_start_text", *BUTTONS[1]),
            ],
            calls[:3],
        )
        self.assertEqual([], shapes(calls, "draw_popup"))
        self.assertEqual([], shapes(calls, "draw_current"))

    def test_the_next_play_after_the_clear_chooses_the_goal_again(self):
        with patch("src.main.choose_goal", side_effect=["US", "TRUMP"]):
            core = self.move_from_start(self.US)
            self.click(core)  # 開始画面へ
            self.click_game_mode(core)
        calls = self.screen(core)
        self.assertEqual(
            ["NOW: CUBA", "GOAL: TRUMP"],
            [call[2] for call in shapes(calls, "draw_text")[:2]],
        )
        self.assertEqual([], shapes(calls, "draw_popup"))

    def test_the_next_play_uses_the_same_map_from_the_same_start(self):
        core = self.reach_dead_end()
        calls_before = list(self.news.calls)
        self.click(core)  # 開始画面へ
        self.click_game_mode(core)
        calls = self.screen(core)
        self.assertEqual(
            ["NOW: CUBA", "GOAL: US"],
            [call[2] for call in shapes(calls, "draw_text")[:2]],
        )
        self.assertEqual([], shapes(calls, "draw_visited"))
        self.assertEqual(
            [(*self.TRUMP, 2), (*self.US, 2)], shapes(calls, "draw_circle")
        )
        self.assertEqual(calls_before, self.news.calls)  # 通信しない

    def test_a_candidate_outside_the_view_keeps_the_game_going(self):
        self.news.__dict__.update(
            self.DEAD_END,
            positions={
                "CUBA": (0.0, 0.0),
                "TRUMP": (900.0, 0.0),
                "US": (-900.0, 0.0),
            },
            state="done",
        )
        core = start_game(self.test_view)
        self.assertEqual("NOW: CUBA", self.screen(core)[0][3])


class TestPyxelView(unittest.TestCase):
    """Pyxel への描画"""

    def test_draw_text_draws_in_white(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_text(8, 8, "A")
        pyxel.text.assert_called_once_with(8, 8, "A", 7)


class TestPyxelViewShapes(unittest.TestCase):
    """線と円の描画"""

    def test_a_line_and_a_filled_circle_are_drawn(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            view = PyxelView()
            view.draw_line(1, 2, 3, 4)
            view.draw_circle(5, 6, 2)
        pyxel.line.assert_called_once_with(1, 2, 3, 4, 1)
        pyxel.circ.assert_called_once_with(5, 6, 2, 10)

    def test_the_current_lines_are_bright_and_the_others_dim(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            view = PyxelView()
            view.draw_current_line(1, 2, 3, 4)
        pyxel.line.assert_called_once_with(1, 2, 3, 4, 12)

    def test_the_invalid_roads_are_dark_purple(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_invalid_line(1, 2, 3, 4)
        pyxel.line.assert_called_once_with(1, 2, 3, 4, 2)

    def test_the_start_text_is_yellow_and_the_data_text_is_blue(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            view = PyxelView()
            view.draw_start_text(1, 2, "A")
            view.draw_data_text(3, 4, "B")
        self.assertEqual(
            [call(1, 2, "A", 10), call(3, 4, "B", 5)], pyxel.text.call_args_list
        )

    def test_the_frame_is_an_outline(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_frame(4, 22, 143, 169)
        pyxel.rectb.assert_called_once_with(4, 22, 143, 169, 5)

    def test_the_mark_is_a_centered_yellow_question(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_mark(142, 115)
        pyxel.text.assert_called_once_with(140, 112, "?", 10)

    def test_the_others_are_gray(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            view = PyxelView()
            view.draw_other(5, 6, 2)
            view.draw_faded_text(1, 2, "A")
        pyxel.circ.assert_called_once_with(5, 6, 2, 13)
        pyxel.text.assert_called_once_with(1, 2, "A", 13)

    def test_the_current_node_is_red(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_current(5, 6, 2)
        pyxel.circ.assert_called_once_with(5, 6, 2, 8)


class TestPyxelViewVisited(unittest.TestCase):
    """移動済みの色と、押した位置"""

    def test_the_visited_ones_are_drawn_in_their_color(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            view = PyxelView()
            view.draw_visited(5, 6, 2)
            view.draw_visited_text(1, 2, "A")
        pyxel.circ.assert_called_once_with(5, 6, 2, 3)
        pyxel.text.assert_called_once_with(1, 2, "A", 3)

    def test_the_pointer_is_the_mouse_position(self):
        pyxel = MagicMock(mouse_x=12, mouse_y=34)
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            self.assertEqual((12, 34), PyxelView().pointer())


class TestPyxelViewPopup(unittest.TestCase):
    """ゲームオーバーのポップアップ"""

    def test_the_popup_is_a_filled_box_with_a_frame(self):
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}):
            PyxelView().draw_popup(1, 2, 3, 4)
        pyxel.rect.assert_called_once_with(1, 2, 3, 4, 0)
        pyxel.rectb.assert_called_once_with(1, 2, 3, 4, 7)


class TestPyxelViewClick(unittest.TestCase):
    """クリックとタップ（Pyxel はタップを左ボタンとして扱う）"""

    def test_the_left_button_press_is_a_click(self):
        for pressed in (True, False):
            pyxel = MagicMock()
            pyxel.btnp.return_value = pressed
            with patch.dict(sys.modules, {"pyxel": pyxel}):
                self.assertIs(pressed, PyxelView().is_clicked())
            pyxel.btnp.assert_called_once_with(pyxel.MOUSE_BUTTON_LEFT)


class TestApp(unittest.TestCase):
    """起動の準備"""

    def test_the_mouse_cursor_is_shown(self):
        """PC で画面を操作できるように、カーソルを表示する"""
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}), patch("src.main.GameCore"):
            App()
        pyxel.mouse.assert_called_once_with(True)

    def test_the_screen_is_portrait_150_by_200(self):
        """画面は幅 150、高さ 200"""
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}), patch("src.main.GameCore"):
            App()
        pyxel.init.assert_called_once_with(150, 200, title="pyxel trend dive")
