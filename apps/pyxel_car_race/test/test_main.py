import math
import os
import random
import tempfile
import unittest
from unittest.mock import MagicMock, call as mock_call, patch
from src.save_store import SaveStore, to_save_data
from src.main import (
    App,
    PyxelView,
    COM_DROP_BY_RANK,
    DROP_PER_TIRE_LEVEL,
    DROP_RATIO,
    PLAYER_DROP_BASE,
    IView,
    GameCore,
    SCREEN_W,
    SCREEN_H,
    TOP_TIER,
    MIDDLE_TIER,
    BOTTOM_TIER,
    LANE_COUNT,
    LANE_H,
    LANE_TOP,
    CAR_H,
    STRIPE_W,
    STRIPE_H,
    COL_RED,
    COL_LINE,
    COL_DISABLED,
    GOAL_CAR_X,
    PART_LABELS,
    PART_LABEL_X,
    PLAYER_LANE,
    PLAYER_SCREEN_X,
    COURSE_LENGTH,
    CAR_W,
    CAR_IMAGE,
    CAR_IMAGE_GREY,
    COL_COM,
    COL_PLAYER,
    CAR_PERFORMANCES,
    CarPerformance,
    EXIT_CAR_X,
    INITIAL_MONEY,
    ENTRY_FEES,
    entry_fee,
    RESULT_POPUP,
    RESET_BUTTON,
    RESET_IMAGE,
    CONFIRM_POPUP,
    CONFIRM_YES,
    CONFIRM_NO,
    ordinal,
    RANKS,
    prize_for_rank,
    MARKER_SIZE,
    OVERVIEW_RIGHT,
    OVERVIEW_Y,
    course_to_screen_x,
    course_to_overview_x,
    STATE_WAITING,
    STATE_START,
    STATE_RACING,
    STATE_RESULT,
    SIGNAL_INTERVAL,
    SIGNAL_COUNT,
    SIGNAL_XS,
    SIGNAL_BOX,
    RANK_TROPHY,
    STAR_IMAGE,
    RANK_TROPHY_COLORS,
    RANK_POPUP,
    COL_SIGNAL_RED,
    COL_SIGNAL_GREEN,
    join_button,
    JOIN_ARROW,
    RANK_FEE_X,
    RANK_TROPHY_X,
    RANK_ROW_TOP,
    RANK_ROW_H,
    PART_ENGINE,
    PART_BODY,
    PART_TIRE,
    MAX_LEVEL,
    UPGRADE_BASE_COST,
    COST_EXPONENT,
    EFFECT_EXPONENT,
    LEVEL_STEP_SCALE,
    effect_steps,
    upgrade_cost_for_level,
    lvup_button,
    ACCEL_PER_LEVEL,
    MAX_SPEED_PER_LEVEL,
    JITTER_PER_LEVEL,
    PART_IMAGE_SIZE,
    PART_ROW_TOP,
    PART_ROW_H,
    PART_LEVEL_X,
    PART_COST_X,
    CHAR_W,
    MONEY_COIN,
    MONEY_COIN_DY,
    MONEY_COIN_X,
    NUMBER_RIGHT_X,
    right_aligned_x,
    MONEY_Y,
    BUTTON_X,
    BUTTON_DY,
    LVUP_ARROW,
    BUTTON_W,
    BUTTON_H,
)

# 6 台とも同じ性能（加速が最大速度に等しく、最初のフレームから SPEED で進み、ぶれない）。描画の確認用
SPEED = 5
UNIFORM = (CarPerformance(accel=SPEED, max_speed=SPEED, jitter=0),) * LANE_COUNT


def steady(accel, max_speed, jitter=0):
    """ぶれのない（jitter=0 の）6 台分の性能の表。引数の性能を全レーンに使う"""
    return (CarPerformance(accel, max_speed, jitter),) * LANE_COUNT


def fixed_ranks():
    """COM の性能の幅を、倍率 1.0 の 1 点に絞ったランクの表（COM の性能が、基準のまま固定される）"""
    return tuple(rank._replace(com_range=(1.0, 1.0)) for rank in RANKS)


RACING_RANK = 1  # racing_core が参加するランク（INTERMEDIATE。fixed_ranks なので COM の倍率は 1.0）


def racing_core(**kwargs):
    """参加してスタートのシグナルを経た、レース中の GameCore（車はスタートに並んだまま）。
    PyxelView.create を差し替えた中で呼ぶ。COM の性能のばらつきは、指定しなければ無し（幅の中央に固定）"""
    kwargs.setdefault("ranks", fixed_ranks())
    kwargs.setdefault("drop_scale", 0)  # 速度の低下は、指定しなければ無し
    kwargs.setdefault(
        "shuffle_bases", False
    )  # COM の基準の性能は、指定しなければレーン固定
    core = GameCore(**kwargs)
    core.money += entry_fee(
        RACING_RANK
    )  # 参加費を払っても、所持金が元のままになるようにする
    core.join(RACING_RANK)
    for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT):  # 3 つ目の点灯でレース中になる
        core.update()
    return core


def join_paying(core, rank):
    """参加費を払える所持金を足して参加する（参加後の所持金は、参加前のまま）"""
    core.money += entry_fee(rank)
    return core.join(rank)


class TestView(IView):
    def __init__(self):
        self.call_params = []
        self.colors = []  # call_params と同じ順に、図形の色（文字は None）
        self.click = None  # 次の mouse_click() が返すクリックの位置

    def _add(self, call, col=None):
        self.call_params.append(call)
        self.colors.append(col)

    def draw_rect(self, x, y, w, h, col):
        self._add(("draw_rect", x, y, w, h), col)

    def draw_rectb(self, x, y, w, h, col):
        self._add(("draw_rectb", x, y, w, h), col)

    def draw_circ(self, x, y, r, col):
        self._add(("draw_circ", x, y, r), col)

    def draw_circb(self, x, y, r, col):
        self._add(("draw_circb", x, y, r), col)

    def draw_line(self, x1, y1, x2, y2, col):
        self._add(("draw_line", x1, y1, x2, y2), col)

    def draw_text(self, x, y, text, col=COL_LINE):
        self._add(("draw_text", x, y, text), col)

    def draw_image(self, x, y, u, v, w, h, recolor=None):
        self._add(("draw_image", x, y, u, v, w, h), recolor)

    def mouse_click(self):
        click, self.click = self.click, None  # 1 回のクリックは 1 フレームだけ
        return click

    def get_call_params(self):
        return self.call_params

    def calls(self, name):
        """name の描画呼び出しの引数（名前を除く）を順に返す"""
        return [c[1:] for c in self.call_params if c[0] == name]

    def calls_with_color(self, name):
        """name の描画呼び出しの (引数, 色) を順に返す"""
        return [
            (c[1:], col)
            for c, col in zip(self.call_params, self.colors)
            if c[0] == name
        ]


def bounding_box(call):
    """描画呼び出し 1 件の外接矩形 (x0, y0, x1, y1) を返す（両端を含む）"""
    name = call[0]
    if name == "draw_circb":
        _, x, y, r = call
        return (x - r, y - r, x + r, y + r)
    if name in ("draw_rect", "draw_rectb"):
        _, x, y, w, h = call
        return (x, y, x + w - 1, y + h - 1)
    if name == "draw_image":
        _, x, y, _, _, w, h = call
        return (x, y, x + w - 1, y + h - 1)
    if name == "draw_line":
        _, x1, y1, x2, y2 = call
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    _, x, y, text = call
    return (x, y, x + 4 * len(text) - 1, y + 4)  # Pyxel の文字は 4x5 px


def car_images(view):
    """描画された車の画像（CAR_IMAGE）の ((x, y, w, h), 置き換えた色) を、描いた順に返す"""
    u, v, w, h = CAR_IMAGE
    return [
        ((x, y, w, h), recolor[1] if recolor else None)
        for (x, y, cu, cv, cw, ch), recolor in view.calls_with_color("draw_image")
        if (cu, cv, cw, ch) == (u, v, w, h)
    ]


class TestParent(unittest.TestCase):
    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.mock_view = self.patcher_view.start()
        GameCore().draw()

    def tearDown(self):
        self.patcher_view.stop()


class TestSignal(TestParent):
    def test_three_unlit_circles_top_right(self):
        """FR1.1 上段の右側に、消灯（輪郭のみ）の丸が 3 つあること"""
        circles = self.test_view.calls("draw_circb")
        self.assertEqual(3, len(circles), circles)
        for x, y, r in circles:
            self.assertGreater(x, SCREEN_W // 2, "右側にあること")
            self.assertTrue(
                TOP_TIER[0] <= y - r and y + r <= TOP_TIER[1], "上段に収まること"
            )
        self.assertEqual(3, len({x for x, _, _ in circles}), "横に並ぶこと")
        self.assertEqual([], self.test_view.calls("draw_circ"), "点灯していない")

    def test_gaps_between_circles_and_frame_are_equal_left_and_right(self):
        """FR3 丸と枠の空きは、左端と右端で同じ幅（上下も同じ幅）"""
        frames = [
            args
            for args in self.test_view.calls("draw_rectb")
            if in_tier(TOP_TIER, args[1], args[1] + args[3] - 1)
            and args != RESET_BUTTON  # 左上のリセットボタンの枠は別
        ]
        self.assertEqual([SIGNAL_BOX], frames)
        fx, fy, fw, fh = frames[0]
        boxes = [
            bounding_box(("draw_circb", x, y, r))
            for x, y, r in self.test_view.calls("draw_circb")
        ]
        left = min(b[0] for b in boxes) - (fx + 1)  # 枠の線の内側から丸まで
        right = (fx + fw - 2) - max(b[2] for b in boxes)
        top = min(b[1] for b in boxes) - (fy + 1)
        bottom = (fy + fh - 2) - max(b[3] for b in boxes)
        self.assertEqual(left, right, (left, right))
        self.assertEqual(top, bottom, (top, bottom))


def in_tier(tier, y0, y1):
    return tier[0] <= y0 and y1 <= tier[1]


def lane_of(y):
    """車の y（上端）から、レーン番号を返す"""
    return (y - LANE_TOP) // LANE_H


class TestOverview(TestParent):
    def overview_lines(self):
        """上段の横線（俯瞰図のコース）"""
        return [
            (x1, y1, x2, y2)
            for x1, y1, x2, y2 in self.test_view.calls("draw_line")
            if y1 == y2 and in_tier(TOP_TIER, y1, y2)
        ]

    def markers(self):
        """上段の塗りつぶしの小さな印（車の位置）と色"""
        return [
            (args, col)
            for args, col in self.test_view.calls_with_color("draw_rect")
            if in_tier(TOP_TIER, args[1], args[1] + args[3] - 1)
        ]

    def test_course_line_spans_screen(self):
        """FR1.1 上段に、スタートからゴールまでを表す横線が画面幅の 3/4 以上にわたって引かれること"""
        lines = self.overview_lines()
        self.assertEqual(1, len(lines), lines)
        x1, _, x2, _ = lines[0]
        self.assertGreaterEqual(abs(x2 - x1), SCREEN_W * 3 // 4)

    def test_overview_maps_start_and_goal_to_line_ends(self):
        """FR1.1 俯瞰図では、スタートが線の左端、ゴールが右端に対応すること"""
        x1, _, x2, _ = self.overview_lines()[0]
        self.assertEqual(min(x1, x2), course_to_overview_x(0))
        self.assertEqual(max(x1, x2), course_to_overview_x(COURSE_LENGTH))
        # 中間点は線の中央（整数に丸める）
        self.assertEqual((x1 + x2) // 2, course_to_overview_x(COURSE_LENGTH // 2))

    def test_six_markers_at_start_on_the_line(self):
        """FR1.1 待機中は 6 台の印がスタート（線の左端）にあり、線に接していること"""
        markers = self.markers()
        self.assertEqual(LANE_COUNT, len(markers), markers)
        _, y, _, _ = self.overview_lines()[0]
        for (mx, my, mw, mh), _ in markers:
            self.assertTrue(mx <= course_to_overview_x(0) < mx + mw, (mx, mw))
            self.assertEqual(y, my + mh, "印の下端が線に接すること")

    def test_player_marker_is_distinguished(self):
        """FR1.1 プレイヤーの印だけ色が違い、ほかの車の印より後に描かれる（重なっても見える）こと"""
        colors = [col for _, col in self.markers()]
        self.assertEqual(1, colors.count(colors[-1]), colors)
        self.assertEqual(1, len(set(colors[:-1])), colors)


class TestCourse(TestParent):
    def cars(self):
        """中段の車（x, y, w, h）と置き換えた色（FR1.1, FR1.3）"""
        return car_images(self.test_view)

    def verticals(self):
        """中段の高さいっぱいの縦線"""
        return [
            x1
            for x1, y1, x2, y2 in self.test_view.calls("draw_line")
            if x1 == x2 and (y1, y2) == MIDDLE_TIER
        ]

    def test_six_cars_one_per_lane(self):
        """FR1.2 中段に 6 台の車が、1 レーンに 1 台ずつ縦に並ぶこと"""
        cars = self.cars()
        self.assertEqual(LANE_COUNT, len(cars), cars)
        lanes = sorted(lane_of(y) for (_, y, _, _), _ in cars)
        self.assertEqual(list(range(LANE_COUNT)), lanes)

    def test_cars_line_up_at_player_position(self):
        """FR1.2 待機中は全車が同じ位置（プレイヤーの車の画面上の位置）に並ぶこと"""
        xs = {x for (x, _, _, _), _ in self.cars()}
        self.assertEqual({PLAYER_SCREEN_X}, xs)

    def test_player_car_is_distinguished(self):
        """FR1.2 プレイヤーのレーンの車だけ色が違うこと"""
        player = [col for (_, y, _, _), col in self.cars() if lane_of(y) == PLAYER_LANE]
        others = [col for (_, y, _, _), col in self.cars() if lane_of(y) != PLAYER_LANE]
        self.assertEqual(1, len(player))
        self.assertNotIn(player[0], others)
        self.assertEqual(1, len(set(others)), others)

    def test_cars_are_images_not_rects(self):
        """FR1.1, FR1.2 車は矩形ではなく画像（灰色 13 を車の色に置き換える）で描くこと"""
        rect_cars = [
            args
            for args in self.test_view.calls("draw_rect")
            if args[2:] == (CAR_W, CAR_H)
        ]
        self.assertEqual([], rect_cars)
        recolors = {
            (CAR_IMAGE_GREY, colour) for _, colour in car_images(self.test_view)
        }
        self.assertEqual(
            {(CAR_IMAGE_GREY, COL_PLAYER), (CAR_IMAGE_GREY, COL_COM)}, recolors
        )

    def test_cars_use_the_current_colors(self):
        """FR1.3 車の色は現在の色を引き継ぐ（プレイヤー、COM）こと"""
        cars = self.cars()
        player = [col for (_, y, _, _), col in cars if lane_of(y) == PLAYER_LANE]
        others = {col for (_, y, _, _), col in cars if lane_of(y) != PLAYER_LANE}
        self.assertEqual([COL_PLAYER], player)
        self.assertEqual({COL_COM}, others)

    def test_start_line_in_front_of_cars_and_no_goal(self):
        """FR1.2 拡大図では、スタートライン（2 本線）が車の前（右）にあり、ゴールは見えないこと"""
        car_front = max(x + w for (x, _, w, _), _ in self.cars())
        lines = self.verticals()
        self.assertEqual(2, len(lines), lines)
        for x in lines:
            self.assertGreaterEqual(x, car_front)
            self.assertLess(x, SCREEN_W // 2, "左半分にある（ゴールではない）")

    def horizontal_lines_at(self, y):
        return [
            (x1, x2)
            for x1, y1, x2, y2 in self.test_view.calls("draw_line")
            if y1 == y2 == y
        ]

    def test_course_top_edge_separates_top_tier(self):
        """FR1.2 コースの上端（中段の最上行）に、画面幅いっぱいの横罫線があること"""
        self.assertEqual([(0, SCREEN_W - 1)], self.horizontal_lines_at(MIDDLE_TIER[0]))

    def test_course_bottom_edge_separates_bottom_tier(self):
        """FR1.2 コースの下端（中段の最下行）に、画面幅いっぱいの横罫線があること"""
        self.assertEqual([(0, SCREEN_W - 1)], self.horizontal_lines_at(MIDDLE_TIER[1]))

    def test_camera_keeps_player_at_same_screen_x(self):
        """FR1.2 表示範囲はプレイヤーに追従し、プレイヤーの位置はどこでも同じ画面位置になること"""
        for player_x in (0, COURSE_LENGTH // 2, COURSE_LENGTH):
            self.assertEqual(PLAYER_SCREEN_X, course_to_screen_x(player_x, player_x))

    def test_whole_course_does_not_fit_in_view(self):
        """FR1.2 拡大図なので、スタートにいるときゴールは画面の外にあること"""
        self.assertGreaterEqual(course_to_screen_x(COURSE_LENGTH, 0), SCREEN_W)


class TestUpgradePanel(TestParent):
    def texts(self):
        return {(x, y): t for x, y, t in self.test_view.calls("draw_text")}

    def text_y(self, text):
        return [y for _, y, t in self.test_view.calls("draw_text") if t == text]

    def test_money_shown(self):
        """FR1.3 4.1 下段に残金の初期値 1000 があり、その左にドルコインの画像（88, 32, 15x15）が 1 つあり、MONEY の文字は描かない"""
        self.assertEqual([MONEY_Y], self.text_y("1000"))
        self.assertEqual([], self.text_y("MONEY"))
        self.assertEqual((88, 32, 15, 15), MONEY_COIN)
        coins = [
            c for c in self.test_view.calls("draw_image") if tuple(c[2:6]) == MONEY_COIN
        ]
        self.assertEqual(1, len(coins), coins)
        x, y = coins[0][0], coins[0][1]
        self.assertEqual((MONEY_COIN_X, MONEY_Y + MONEY_COIN_DY), (x, y))
        bx = lvup_button(0)[0]
        self.assertEqual(
            bx, x, "「↑」の画像と左端が揃う（幅 16 と 15 で、中央は 0.5 ずれる）"
        )
        self.assertLessEqual(
            x + MONEY_COIN[2], right_aligned_x(str(INITIAL_MONEY)), "金額と重ならない"
        )
        self.assertGreaterEqual(y, BOTTOM_TIER[0])
        self.assertLessEqual(y + MONEY_COIN[3], PART_ROW_TOP - PART_IMAGE_SIZE // 2)

    def test_numbers_are_right_aligned(self):
        """4.1 所持金と費用の数字は、同じ右端（NUMBER_RIGHT_X）に右詰めで描き、桁が増えた分だけ左に寄る"""
        core = GameCore()
        for money in (5, 1000, 123456):
            core.money = money
            self.test_view.call_params.clear()
            core.draw()
            ends = {
                x + len(t) * CHAR_W
                for x, y, t in self.test_view.calls("draw_text")
                if y == MONEY_Y and t == str(money)
            }
            self.assertEqual({NUMBER_RIGHT_X}, ends, money)
        for text in ("-90", "-2820", "MAX"):
            self.assertEqual(
                NUMBER_RIGHT_X, right_aligned_x(text) + len(text) * CHAR_W, text
            )
        self.assertGreater(right_aligned_x("-90"), right_aligned_x("-2820"))

    def test_side_margins_are_equal(self):
        """4.1 部品の画像の左端と画面左端の空きと、数字の右端と画面右端の空きは、同じ幅"""
        self.assertEqual(PART_LABEL_X, SCREEN_W - NUMBER_RIGHT_X)

    def test_part_rows(self):
        """FR5 ENGINE/BODY/TIRE の各行に Lv1、lv up ボタン、Lv1 の費用が揃うこと"""
        cost = f"-{upgrade_cost_for_level(1)}"
        for part, label in enumerate(PART_LABELS):
            ys = [PART_ROW_TOP + part * PART_ROW_H]
            self.assertIn(ys[0], self.text_y("Lv1"), label)
            self.assertIn(ys[0], self.text_y(cost), label)
        self.assertEqual(3, len(self.text_y("Lv1")))
        self.assertEqual(3, len(self.text_y(cost)))
        self.assertEqual([], self.text_y("lv up"), "lv up の文字は描かない")

    def test_part_names_are_images_not_text(self):
        """4.1 部品の名前は文字でなく画像（Engine (9,1)・Body (41,1)・Tire (25,1)、14x14）で、行ごとに 1 つ描くこと"""
        for label in PART_LABELS:
            self.assertEqual([], self.text_y(label), label)
        drawn = [
            (x, y, u, v, w, h)
            for x, y, u, v, w, h in self.test_view.calls("draw_image")
            if (u, v) in {(9, 1), (41, 1), (25, 1)}
        ]
        self.assertEqual(3, len(drawn), drawn)
        for part, (u, v) in enumerate(((9, 1), (41, 1), (25, 1))):
            row_y = PART_ROW_TOP + part * PART_ROW_H
            matches = [d for d in drawn if (d[2], d[3]) == (u, v)]
            self.assertEqual(1, len(matches), (u, v))
            x, y, _, _, w, h = matches[0]
            self.assertEqual((14, 14), (w, h))
            self.assertEqual(PART_LABEL_X, x)
            self.assertLessEqual(y, row_y)
            self.assertGreater(y + h, row_y)

    def test_part_images_inside_bottom_tier(self):
        """4.1 部品の画像が、下段と画面の内側に収まること"""
        for _, y, u, v, _, h in self.test_view.calls("draw_image"):
            if (u, v) in {(9, 1), (41, 1), (25, 1)}:
                self.assertGreaterEqual(y, BOTTOM_TIER[0])
                self.assertLessEqual(y + h, SCREEN_H)

    def test_level_text_is_centred_between_icon_and_button(self):
        """4.1 Lv の文字は、最大の Lv99 の幅で、部品の画像の右端と lv up ボタンの左端の真ん中にある（左右の空きの差は 1 以内）"""
        icon_right = PART_LABEL_X + PART_IMAGE_SIZE
        level_right = PART_LEVEL_X + len(f"Lv{MAX_LEVEL}") * CHAR_W
        for part in range(len(PART_LABELS)):
            bx = lvup_button(part)[0]
            left_gap, right_gap = PART_LEVEL_X - icon_right, bx - level_right
            self.assertGreater(left_gap, 0)
            self.assertLessEqual(abs(left_gap - right_gap), 1)

    def test_lv_up_button_is_square_matching_the_arrow(self):
        """4.1 lv up ボタンの枠は、「↑」の画像と同じ大きさの正方形（16x16）で、隣の行の枠と重ならない"""
        for part in range(len(PART_LABELS)):
            _, _, w, h = lvup_button(part)
            self.assertEqual((LVUP_ARROW[2], LVUP_ARROW[3]), (w, h))
            self.assertEqual(w, h)
        for part in range(len(PART_LABELS) - 1):
            _, y0, _, h0 = lvup_button(part)
            self.assertLess(y0 + h0, lvup_button(part + 1)[1])

    def test_lv_up_button_frames(self):
        """4.1 lv up の「↑」の画像（16x16）が、下段内のボタンの枠の中央に 1 つずつ収まっていること"""
        frames = [
            (x, y, w, h)
            for x, y, w, h in self.test_view.calls("draw_rectb")
            if y >= BOTTOM_TIER[0]
        ]
        self.assertEqual(3, len(frames), frames)
        arrows = [
            (x, y, w, h)
            for x, y, u, v, w, h in self.test_view.calls("draw_image")
            if (u, v, w, h) == LVUP_ARROW
        ]
        self.assertEqual(3, len(arrows), arrows)
        self.assertEqual((40, 32, 16, 16), LVUP_ARROW)
        for part, (x, y, w, h) in enumerate(arrows):
            self.assertEqual((16, 16), (w, h))
            bx, by, bw, bh = lvup_button(part)
            self.assertIn((bx, by, bw, bh), frames)
            self.assertEqual((bx + (bw - w) // 2, by + (bh - h) // 2), (x, y))


class TestLayoutBounds(TestParent):
    def test_screen_is_3_to_4_and_height_at_most_320(self):
        """FR1 画面は幅:高さ = 3:4 で、高さは 320 以下（240x320）であること"""
        self.assertEqual(SCREEN_W * 4, SCREEN_H * 3)
        self.assertLessEqual(SCREEN_H, 320)
        self.assertEqual((240, 320), (SCREEN_W, SCREEN_H))

    def test_tiers_fill_the_screen_height(self):
        """FR1 3 段が隙間なく画面の高さを埋めること"""
        self.assertEqual(0, TOP_TIER[0])
        self.assertEqual(TOP_TIER[1] + 1, MIDDLE_TIER[0])
        self.assertEqual(MIDDLE_TIER[1] + 1, BOTTOM_TIER[0])
        self.assertEqual(SCREEN_H - 1, BOTTOM_TIER[1])

    def test_everything_inside_screen_and_one_tier(self):
        """FR1 すべての描画が画面（SCREEN_W x SCREEN_H）に収まり、ちょうど 1 つの段に収まる（段は重ならない）"""
        tiers = [TOP_TIER, MIDDLE_TIER, BOTTOM_TIER]
        calls = self.test_view.get_call_params()
        self.assertTrue(calls)
        for call in calls:
            x0, y0, x1, y1 = bounding_box(call)
            self.assertTrue(0 <= x0 and x1 < SCREEN_W, call)
            self.assertTrue(0 <= y0 and y1 < SCREEN_H, call)
            inside = [t for t in tiers if t[0] <= y0 and y1 <= t[1]]
            self.assertEqual(1, len(inside), call)

    def test_each_tier_is_used(self):
        """FR1 上・中・下の 3 段すべてに描画があること"""
        ys = [bounding_box(c)[1] for c in self.test_view.get_call_params()]
        for lo, hi in (TOP_TIER, MIDDLE_TIER, BOTTOM_TIER):
            self.assertTrue(any(lo <= y <= hi for y in ys), (lo, hi))

    def test_all_text_is_ascii(self):
        """NFR1 描画する文字がすべて ASCII であること"""
        texts = [t for _, _, t in self.test_view.calls("draw_text")]
        self.assertTrue(texts)
        for text in texts:
            self.assertTrue(text.isascii(), text)
            self.assertNotEqual("Hello, Pyxel!", text, "旧テンプレートの表示は不要")


class TestCourseDecor(unittest.TestCase):
    """車を中央に寄せることと、コースの上端・下端の赤白の帯（スクロールする）"""

    @staticmethod
    def draw_after(updates):
        view = TestView()
        with patch("src.main.PyxelView.create", return_value=view):
            core = racing_core(rng=random.Random(0), performances=UNIFORM)
            for _ in range(updates):
                core.update()
            core.draw()
            return view, core.car_x(PLAYER_LANE)

    @staticmethod
    def stripes(view, edge):
        """edge（top / bottom）側の帯 (x, y, w, h, 色)。高さが STRIPE_H の塗りつぶし"""
        rows = [
            args + (col,)
            for args, col in view.calls_with_color("draw_rect")
            if args[3] == STRIPE_H
            and in_tier(MIDDLE_TIER, args[1], args[1] + args[3] - 1)
        ]
        mid = (MIDDLE_TIER[0] + MIDDLE_TIER[1]) // 2
        return sorted(r for r in rows if (r[1] < mid) == (edge == "top"))

    def test_cars_are_gathered_at_vertical_center(self):
        """6 台の車のかたまりが、コースの上下の中央に寄る（上の余白と下の余白が等しい）"""
        view, _ = self.draw_after(0)
        cars = [args for args, _ in car_images(view)]
        top = min(y for _, y, _, _ in cars)
        bottom = max(y + h - 1 for _, y, _, h in cars)
        self.assertEqual(top - MIDDLE_TIER[0], MIDDLE_TIER[1] - bottom)
        # 以前（レーンがコース全体を埋める）より、車の間隔が詰まっている
        self.assertLess(LANE_H * LANE_COUNT, MIDDLE_TIER[1] - MIDDLE_TIER[0] + 1)

    def test_gaps_between_cars_match_gaps_to_the_stripes(self):
        """各車の間隔と、帯（内側）から車までの空きが同じ（割り切れない分の 1px 以内）で、上下対称"""
        view, _ = self.draw_after(0)
        tops = sorted(args[1] for args, _ in car_images(view))
        self.assertEqual(LANE_COUNT, len(tops))
        free_top = MIDDLE_TIER[0] + 1 + STRIPE_H  # 上の帯の内側の最初の行
        free_bottom = MIDDLE_TIER[1] - STRIPE_H  # 下の帯の最初の行（空きに含まない）
        gaps = [tops[0] - free_top]
        gaps += [b - (a + CAR_H) for a, b in zip(tops, tops[1:])]
        gaps.append(free_bottom - (tops[-1] + CAR_H))
        self.assertLessEqual(max(gaps) - min(gaps), 1, gaps)
        self.assertEqual(gaps, gaps[::-1], "上下対称")
        # 空きの合計は、帯の内側の高さから車 6 台分を引いたもの
        self.assertEqual(free_bottom - free_top - LANE_COUNT * CAR_H, sum(gaps))

    def test_stripes_hug_top_and_bottom_edges(self):
        """上端・下端の罫線の内側に接して、帯が画面の幅いっぱいに並ぶ"""
        view, _ = self.draw_after(0)
        top = self.stripes(view, "top")
        bottom = self.stripes(view, "bottom")
        for row in top:
            self.assertEqual(MIDDLE_TIER[0] + 1, row[1])
        for row in bottom:
            self.assertEqual(MIDDLE_TIER[1] - 1, row[1] + row[3] - 1)
        for rows in (top, bottom):
            self.assertEqual(0, rows[0][0])
            self.assertEqual(SCREEN_W, rows[-1][0] + rows[-1][2])

    def test_each_stripe_is_four_times_the_original_width(self):
        """帯 1 本の幅は、当初（12）の 4 倍。画面の端で切られていない帯は、その幅で描かれる"""
        self.assertEqual(12 * 4, STRIPE_W)
        view, _ = self.draw_after(0)
        full = [
            row
            for row in self.stripes(view, "top")
            if 0 < row[0] and row[0] + row[2] < SCREEN_W
        ]
        self.assertTrue(full)
        for row in full:
            self.assertEqual(STRIPE_W, row[2])

    def test_stripes_alternate_red_and_white(self):
        """帯は、赤と白が交互に並ぶ"""
        view, _ = self.draw_after(0)
        for edge in ("top", "bottom"):
            colors = [row[4] for row in self.stripes(view, edge)]
            self.assertEqual({COL_RED, COL_LINE}, set(colors))
            for a, b in zip(colors, colors[1:]):
                self.assertNotEqual(a, b)

    def test_stripes_scroll_with_the_course(self):
        """帯はコースの上に固定され（ワールド座標の STRIPE_W ごとに赤白）、スクロールで動く"""
        positions = []
        for updates in (0, 7, 40, 100, 400):
            view, car_x = self.draw_after(updates)
            camera = min(car_x, GOAL_CAR_X)
            for edge in ("top", "bottom"):
                for x, _, w, _, col in self.stripes(view, edge):
                    # 画面の左端で切られた帯は、右端で位置を決める
                    world = (
                        (x if x > 0 else x + w - STRIPE_W) + camera - PLAYER_SCREEN_X
                    )
                    self.assertEqual(0, world % STRIPE_W, (updates, x))
                    self.assertEqual(
                        COL_RED if (world // STRIPE_W) % 2 == 0 else COL_LINE, col
                    )
            positions.append([row[0] for row in self.stripes(view, "top")])
        for before, after in zip(positions, positions[1:]):
            self.assertNotEqual(before, after, "スクロールで帯の位置が動く")

    def test_stripes_stop_when_scroll_stops(self):
        """ゴールでスクロールが止まったら、帯も止まる"""
        goal_frames = -(-GOAL_CAR_X // SPEED)
        at_goal, _ = self.draw_after(goal_frames)
        later, _ = self.draw_after(goal_frames + 30)
        for edge in ("top", "bottom"):
            self.assertTrue(self.stripes(at_goal, edge))
            self.assertEqual(self.stripes(at_goal, edge), self.stripes(later, edge))


class TestRun(unittest.TestCase):
    """u1: 車ごとの性能（加速・最大速度・ぶれ）で走る（描画は TestParent 側で確認する）"""

    def setUp(self):
        self.patcher_view = patch("src.main.PyxelView.create", return_value=TestView())
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    def core(self, performances, seed=0):
        return racing_core(rng=random.Random(seed), performances=performances)

    def test_speed_starts_at_zero_and_grows_by_accel_each_frame(self):
        """FR1.1 速度は 0 から始まり、毎フレーム accel ずつ上がる。n フレーム後の位置は accel*(1+2+...+n)"""
        accel, n = 0.5, 4
        core = self.core(steady(accel, max_speed=5))
        for _ in range(n):
            core.update()
        self.assertAlmostEqual(accel * n * (n + 1) / 2, core.car_x(PLAYER_LANE))

    def test_speed_is_capped_at_max_speed(self):
        """FR1.2 最大速度に達したら、それ以上速くならない（毎フレームの進みが max_speed）"""
        accel, max_speed = 0.5, 3.0
        core = self.core(steady(accel, max_speed))
        for _ in range(int(max_speed / accel) + 5):  # 最大速度に達した後まで走る
            core.update()
        before = core.car_x(PLAYER_LANE)
        core.update()
        self.assertAlmostEqual(max_speed, core.car_x(PLAYER_LANE) - before)

    def test_higher_max_speed_runs_further_without_jitter(self):
        """FR1.2 ぶれがなければ、最大速度の高い車ほど遠くまで進む"""
        slow, fast = CarPerformance(0.5, 4.0, 0), CarPerformance(0.5, 6.0, 0)
        core = self.core((slow,) * (LANE_COUNT - 1) + (fast,))
        for _ in range(100):
            core.update()
        self.assertGreater(core.car_x(PLAYER_LANE), core.car_x(0))

    def test_higher_accel_pulls_ahead_early(self):
        """FR1.1 最大速度が同じなら、加速の高い車が序盤で先に出る"""
        weak, strong = CarPerformance(0.2, 5.0, 0), CarPerformance(1.0, 5.0, 0)
        core = self.core((weak,) * (LANE_COUNT - 1) + (strong,))
        for _ in range(5):
            core.update()
        self.assertGreater(core.car_x(PLAYER_LANE), core.car_x(0))

    def test_jitter_stays_within_its_size_around_max_speed(self):
        """FR1.3 最大速度に達した後の進みは、max_speed ± jitter の範囲に入り、ばらつく"""
        max_speed, jitter = 5.0, 2.0
        core = self.core(steady(max_speed, max_speed, jitter))
        steps = []
        for _ in range(50):
            before = core.car_x(PLAYER_LANE)
            core.update()
            steps.append(core.car_x(PLAYER_LANE) - before)
        self.assertTrue(
            all(max_speed - jitter <= s <= max_speed + jitter for s in steps)
        )
        self.assertGreater(
            len(set(steps)), 1, "ぶれがあれば、毎フレームの進みは一定にならない"
        )

    def test_jitter_never_moves_a_car_backwards(self):
        """FR1.3 ぶれが速度より大きくても、進みは 0 未満にならない（後ろへ戻らない）"""
        core = self.core(steady(1.0, 1.0, jitter=10.0))
        previous = 0
        for _ in range(100):
            core.update()
            self.assertGreaterEqual(core.car_x(PLAYER_LANE), previous)
            previous = core.car_x(PLAYER_LANE)

    def test_same_seed_gives_same_positions_and_other_seed_differs(self):
        """FR2 同じ種の乱数なら同じ位置になり、種が違えば（ぶれがあれば）位置が違う"""
        a, b, c = (self.core(CAR_PERFORMANCES, seed) for seed in (7, 7, 8))
        for _ in range(60):
            for core in (a, b, c):
                core.update()
        for lane in range(LANE_COUNT):
            self.assertEqual(a.car_x(lane), b.car_x(lane))
        self.assertNotEqual(
            [a.car_x(i) for i in range(LANE_COUNT)],
            [c.car_x(i) for i in range(LANE_COUNT)],
        )

    def test_default_rng_is_not_fixed(self):
        """FR2 乱数の元を渡さないときも走る（実行ごとに違う乱数を使う）"""
        core = racing_core()
        for _ in range(10):
            core.update()
        self.assertGreater(core.car_x(PLAYER_LANE), 0)

    def test_all_cars_stop_at_exit_and_stay(self):
        """ID-003 の規則の維持: 全車がゴールを越えて走り続け、画面の外（EXIT_CAR_X）で止まって動かない"""
        core = self.core(CAR_PERFORMANCES)
        for _ in range(1500):  # 最も遅い車でも画面の外に出る十分なフレーム数
            core.update()
        for lane in range(LANE_COUNT):
            self.assertEqual(EXIT_CAR_X, core.car_x(lane))

    def test_initial_table_has_six_cars_with_player_in_the_middle(self):
        """FR5 初期の性能の表は 6 台分で、プレイヤーより遅い車も速い車もいる（プレイヤーは中程度）"""
        self.assertEqual(LANE_COUNT, len(CAR_PERFORMANCES))
        player = CAR_PERFORMANCES[PLAYER_LANE].max_speed
        below = [p for p in CAR_PERFORMANCES if p.max_speed < player]
        above = [p for p in CAR_PERFORMANCES if p.max_speed > player]
        self.assertTrue(below and above, "プレイヤーより遅い車も速い車もいる")

    def test_fastest_car_reaches_goal_in_300_to_600_frames(self):
        """NFR2 最速の車（ぶれなし）が、300〜600 フレーム（30fps で 10〜20 秒）でゴールに着く"""
        fastest = max(CAR_PERFORMANCES, key=lambda p: p.max_speed)
        core = self.core(steady(fastest.accel, fastest.max_speed))
        frames = 0
        while core.car_x(PLAYER_LANE) < GOAL_CAR_X:
            core.update()
            frames += 1
        self.assertTrue(300 <= frames <= 600, frames)


class TestRunDraw(unittest.TestCase):
    """u2: 走行後の拡大図のスクロールと俯瞰図の印（update を繰り返してから draw する）"""

    def draw_after(self, updates, performances=UNIFORM):
        """updates 回 update した後の描画呼び出しを記録した TestView を返す"""
        view = TestView()
        with patch("src.main.PyxelView.create", return_value=view):
            core = racing_core(rng=random.Random(0), performances=performances)
            for _ in range(updates):
                core.update()
            core.draw()
        return view

    @staticmethod
    def frames_to_goal():
        """先頭がゴールの線に着く（x が goal_x 以上になる）update 回数"""
        return -(-(COURSE_LENGTH - CAR_W) // SPEED)  # 切り上げ除算

    @classmethod
    def frames_to_exit(cls):
        """車が画面の外に出て止まるまでの update 回数"""
        exit_x = COURSE_LENGTH - CAR_W + SCREEN_W - PLAYER_SCREEN_X
        return -(-exit_x // SPEED)

    def player_screen_x(self, view):
        return [x for (x, y, _, _), _ in self.cars(view) if lane_of(y) == PLAYER_LANE][
            0
        ]

    @staticmethod
    def cars(view):
        """中段の車（x, y, w, h）と置き換えた色"""
        return car_images(view)

    @staticmethod
    def verticals(view):
        """中段の高さいっぱいの縦線の x"""
        return [
            x1
            for x1, y1, x2, y2 in view.calls("draw_line")
            if x1 == x2 and (y1, y2) == MIDDLE_TIER
        ]

    @staticmethod
    def player_marker_x(view):
        """上段の印のうち、最後に描かれるもの（プレイヤー）の x"""
        markers = [
            args
            for args in view.calls("draw_rect")
            if in_tier(TOP_TIER, args[1], args[1] + args[3] - 1)
        ]
        return markers[-1][0]

    def test_player_stays_and_start_line_scrolls_away(self):
        """FR3 走行中もプレイヤーの車は同じ画面位置にあり、スタートラインは左へ消える"""
        view = self.draw_after(40)
        player = [x for (x, y, _, _), _ in self.cars(view) if lane_of(y) == PLAYER_LANE]
        self.assertEqual([PLAYER_SCREEN_X], player)
        self.assertEqual([], self.verticals(view))  # スタートラインは画面の左外

    def test_scroll_stops_at_goal_line(self):
        """FR3 ゴールの線に着いたらスクロールが止まり、ゴールの線は同じ画面 x にとどまる"""
        at_goal = self.draw_after(self.frames_to_goal())
        later = self.draw_after(self.frames_to_goal() + 30)
        # 着いた瞬間のゴールの線は、車の先頭の位置（左端 + CAR_W）に見える
        self.assertEqual([PLAYER_SCREEN_X + CAR_W], self.verticals(at_goal))
        self.assertEqual(self.verticals(at_goal), self.verticals(later))

    def test_car_runs_ahead_after_goal_until_off_screen(self):
        """FR3 ゴールのあと、車は画面の右へ走り、最後は画面の外（左端が画面の右端）で止まる"""
        at_goal = self.player_screen_x(self.draw_after(self.frames_to_goal()))
        later = self.player_screen_x(self.draw_after(self.frames_to_goal() + 30))
        end = self.player_screen_x(self.draw_after(self.frames_to_exit()))
        self.assertGreater(later, at_goal)
        self.assertEqual(SCREEN_W, end)

    def test_com_cars_run_alongside_the_player(self):
        """FR3 COM の車は、プレイヤーと同じ速度で走るので、プレイヤーと同じ画面 x に並び続ける"""
        for updates in (0, 40, self.frames_to_goal(), self.frames_to_exit()):
            view = self.draw_after(updates)
            xs = {x for (x, _, _, _), _ in self.cars(view)}
            self.assertEqual({self.player_screen_x(view)}, xs)

    def test_overview_player_marker_moves_right_and_stays_on_line(self):
        """FR4 俯瞰図のプレイヤーの印は右へ動き、止まっても線の範囲内にある"""
        start = self.player_marker_x(self.draw_after(0))
        middle = self.player_marker_x(self.draw_after(self.frames_to_goal() // 2))
        end = self.player_marker_x(self.draw_after(self.frames_to_goal()))
        beyond = self.player_marker_x(self.draw_after(self.frames_to_exit()))
        self.assertLess(start, middle)
        self.assertLess(middle, end)
        self.assertEqual(end, beyond, "ゴールを越えても、印は線の右端にとどまる")
        # 印は後端の x を中心に描く（既存の描画と同じ式）
        goal_x = COURSE_LENGTH - CAR_W
        self.assertEqual(course_to_overview_x(goal_x) - MARKER_SIZE // 2, end)
        self.assertLessEqual(end + MARKER_SIZE - 1, OVERVIEW_RIGHT)

    def test_faster_car_is_ahead_on_screen_and_overview(self):
        """FR4 速度が違う車は、速い車が拡大図で右、俯瞰図でも右に描かれる（基準はプレイヤーの車のまま）"""
        slow, fast = CarPerformance(5, 5, 0), CarPerformance(5, 6, 0)
        performances = (fast,) + (slow,) * (LANE_COUNT - 1)
        view = self.draw_after(40, performances)
        screen_xs = {lane_of(y): x for (x, y, _, _), _ in self.cars(view)}
        self.assertEqual(PLAYER_SCREEN_X, screen_xs[PLAYER_LANE])
        self.assertGreater(screen_xs[0], screen_xs[PLAYER_LANE])
        markers = [
            args
            for args in view.calls("draw_rect")
            if in_tier(TOP_TIER, args[1], args[1] + args[3] - 1)
        ]
        # 俯瞰図の印は車のレーン順（プレイヤーは最後に描く）。レーン 0 の印がプレイヤーの印より右
        self.assertGreater(markers[0][0], markers[-1][0])

    def test_scroll_stops_when_player_reaches_goal_even_if_com_is_faster(self):
        """FR4 プレイヤーが遅くても、先頭がゴールの線に着いたらスクロールが止まり、速い COM は先に画面の外へ出る"""
        slow, fast = CarPerformance(5, 5, 0), CarPerformance(5, 8, 0)
        performances = (fast,) + (slow,) * (LANE_COUNT - 1)
        at_goal = self.draw_after(self.frames_to_goal(), performances)
        later = self.draw_after(self.frames_to_goal() + 30, performances)
        self.assertEqual(self.verticals(at_goal), self.verticals(later))
        xs = {lane_of(y): x for (x, y, _, _), _ in self.cars(later)}
        self.assertGreater(xs[0], xs[PLAYER_LANE])

    def test_overview_com_markers_move_with_the_cars(self):
        """FR4 俯瞰図の COM の印も、プレイヤーの印と同じ位置に動き、線の範囲内にとどまる"""
        for updates in (0, self.frames_to_goal() // 2, self.frames_to_exit()):
            view = self.draw_after(updates)
            markers = [
                args
                for args in view.calls("draw_rect")
                if in_tier(TOP_TIER, args[1], args[1] + args[3] - 1)
            ]
            xs = [m[0] for m in markers]
            self.assertEqual([xs[-1]] * LANE_COUNT, xs)
            self.assertLessEqual(xs[-1] + MARKER_SIZE - 1, OVERVIEW_RIGHT)


class TestRanking(unittest.TestCase):
    """u2: ゴールの線に着いた順に順位が決まり、全車ゴールでレースが終わる"""

    def setUp(self):
        self.patcher_view = patch("src.main.PyxelView.create", return_value=TestView())
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def run_until_finished(core, limit=3000):
        """全車ゴールまで update する。ゴールした update 回数を返す（limit を超えたら止める）"""
        frames = 0
        while not core.is_finished() and frames < limit:
            core.update()
            frames += 1
        return frames

    @staticmethod
    def speeds(*max_speeds):
        """最初のフレームから最大速度で走る、ぶれのない性能の表（レーン順）"""
        return tuple(CarPerformance(m, m, 0) for m in max_speeds)

    def test_no_ranking_before_all_cars_finish(self):
        """FR3.3 全車がゴールするまでは、順位は未確定（None）で、終了していない"""
        core = racing_core(performances=self.speeds(5, 5, 5, 5, 5, 5))
        self.assertIsNone(core.ranking())
        self.assertFalse(core.is_finished())
        for _ in range(10):
            core.update()
        self.assertIsNone(core.ranking())
        self.assertFalse(core.is_finished())

    def test_faster_cars_finish_first(self):
        """FR3.1 FR3.3 ゴールの線に先に着いた車が上位。速い順に並ぶ（ぶれなし）"""
        # レーン 3, 0, 5, 1, 4, 2 の順に速い
        core = racing_core(performances=self.speeds(9, 7, 3, 10, 5, 8))
        self.run_until_finished(core)
        self.assertTrue(core.is_finished())
        self.assertEqual([3, 0, 5, 1, 4, 2], core.ranking())

    def test_partial_arrivals_do_not_fix_ranking(self):
        """FR3.3 先頭の車がゴールしても、残りがゴールするまでは順位を返さない"""
        core = racing_core(performances=self.speeds(10, 2, 2, 2, 2, 2))
        while core.car_x(0) < GOAL_CAR_X:
            core.update()
        self.assertFalse(core.is_finished())
        self.assertIsNone(core.ranking())

    def test_same_frame_larger_overshoot_ranks_higher(self):
        """FR3.2 同じフレームにゴールした車は、ゴールの線を越えた距離が大きい方が上"""
        # 両車とも 1 フレームでゴールを越える。越えた距離: レーン 4 が 20、レーン 1 が 10
        goal_jump = GOAL_CAR_X
        core = racing_core(
            performances=self.speeds(
                goal_jump,
                goal_jump + 10,
                goal_jump,
                goal_jump,
                goal_jump + 20,
                goal_jump,
            )
        )
        core.update()
        self.assertTrue(core.is_finished())
        # 越えた距離: レーン 4 (20) > レーン 1 (10) > 0 のレーン（0, 2, 3, 5）はレーン番号順
        self.assertEqual([4, 1, 0, 2, 3, 5], core.ranking())

    def test_same_frame_same_overshoot_ranks_by_lane(self):
        """FR3.2 同じフレームで越えた距離も同じなら、レーン番号の小さい方が上"""
        core = racing_core(performances=self.speeds(*[GOAL_CAR_X] * LANE_COUNT))
        core.update()
        self.assertEqual(list(range(LANE_COUNT)), core.ranking())

    def test_ranking_is_fixed_after_finish(self):
        """FR3.3 終了後に update を続けても、順位は変わらない"""
        core = racing_core(performances=self.speeds(9, 7, 3, 10, 5, 8))
        self.run_until_finished(core)
        fixed = core.ranking()
        for _ in range(200):
            core.update()
        self.assertEqual(fixed, core.ranking())

    def test_ranking_lists_every_lane_once(self):
        """FR3.3 初期の性能・ぶれありでも、順位は 6 レーンを 1 回ずつ含む"""
        core = racing_core(rng=random.Random(3))
        self.run_until_finished(core)
        self.assertEqual(list(range(LANE_COUNT)), sorted(core.ranking()))


class TestPrizeMoney(unittest.TestCase):
    """u1: プレイヤーの順位に応じた賞金が、全車ゴールで所持金に 1 回だけ加算される"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def finished_core(player_speed, other_speed=5, fast_lane_speed=None):
        """プレイヤーだけ player_speed、ほかは other_speed のぶれない車で、全車ゴールまで走らせる。
        fast_lane_speed を渡すと、レーン 0 をそれで走らせる（プレイヤーより上位にする用）"""
        speeds = [other_speed] * LANE_COUNT
        speeds[PLAYER_LANE] = player_speed
        if fast_lane_speed is not None:
            speeds[0] = fast_lane_speed
        core = racing_core(performances=tuple(CarPerformance(m, m, 0) for m in speeds))
        while not core.is_finished():
            core.update()
        return core

    def test_prize_for_rank_table(self):
        """FR5.1 ランクごとに、1 位・2 位・3 位の賞金が決まり、4 位以下は 0"""
        expected = {
            0: [600, 300, 150, 50, 20, 10],  # 初級は 6 位まで賞金（参加賞を含む）
            1: [3600, 2400, 1800, 0, 0, 0],
            2: [13500, 9000, 6600, 0, 0, 0],
        }
        for rank, prizes in expected.items():
            self.assertEqual(
                prizes, [prize_for_rank(place, rank) for place in range(1, 7)], rank
            )

    def test_third_place_beats_first_place_one_rank_below_plus_fee(self):
        """要件 3.4 上位のランクの 3 位の賞金は、1 つ下のランクの 1 位の賞金 + そのランクの参加費以上"""
        for rank in (1, 2):
            self.assertGreaterEqual(
                prize_for_rank(3, rank),
                prize_for_rank(1, rank - 1) + entry_fee(rank),
                rank,
            )

    def test_higher_rank_pays_more(self):
        """FR5.1 同じ順位でも、ランクが高いほど賞金が高い。どのランクも上位ほど高い"""
        for place in (1, 2, 3):
            self.assertTrue(
                prize_for_rank(place, 0)
                < prize_for_rank(place, 1)
                < prize_for_rank(place, 2)
            )
        for rank in range(3):
            self.assertTrue(
                prize_for_rank(1, rank)
                > prize_for_rank(2, rank)
                > prize_for_rank(3, rank)
                > 0
            )
        beginner = [prize_for_rank(place, 0) for place in range(1, 7)]
        self.assertEqual(sorted(beginner, reverse=True), beginner)
        self.assertTrue(all(prize > 0 for prize in beginner))  # 最下位でも賞金を得る

    def test_initial_money(self):
        """FR1.1 所持金の初期値は 1000"""
        self.assertEqual(1000, INITIAL_MONEY)
        self.assertEqual(INITIAL_MONEY, GameCore().money)

    def test_nothing_before_finish(self):
        """FR3 全車ゴールまでは、所持金は変わらず、順位と賞金は未確定（None）"""
        core = racing_core(performances=steady(5, 5))
        for _ in range(10):
            core.update()
        self.assertEqual(INITIAL_MONEY, core.money)
        self.assertIsNone(core.player_rank())
        self.assertIsNone(core.prize())

    def test_second_place_adds_prize(self):
        """FR3 FR2.1 プレイヤーが 2 位なら、2 位の賞金が加算される"""
        core = self.finished_core(player_speed=9, fast_lane_speed=10)
        self.assertEqual(2, core.player_rank())
        self.assertEqual(prize_for_rank(2, RACING_RANK), core.prize())
        self.assertEqual(INITIAL_MONEY + prize_for_rank(2, RACING_RANK), core.money)

    def test_first_place_adds_prize(self):
        """FR3 FR2.1 プレイヤーが 1 位なら、1 位の賞金が加算される"""
        core = self.finished_core(player_speed=10)
        self.assertEqual(1, core.player_rank())
        self.assertEqual(INITIAL_MONEY + prize_for_rank(1, RACING_RANK), core.money)

    def test_last_place_adds_nothing(self):
        """FR3 FR2.1 プレイヤーが 4 位以下なら、賞金は 0 で所持金は変わらない"""
        core = self.finished_core(player_speed=2, other_speed=5)
        self.assertEqual(LANE_COUNT, core.player_rank())
        self.assertEqual(0, core.prize())
        self.assertEqual(INITIAL_MONEY, core.money)

    def test_prize_added_only_once(self):
        """FR3 全車ゴール後に update を続けても、賞金は二重に加算されない"""
        core = self.finished_core(player_speed=10)
        after_finish = core.money
        for _ in range(200):
            core.update()
        self.assertEqual(after_finish, core.money)

    def test_money_text_follows_money(self):
        """FR1.2 下段の MONEY の値の文字が、所持金の現在の値になる（加算後は変わる）"""
        core = self.finished_core(player_speed=10)
        core.draw()
        texts = [t for _, _, t in self.test_view.calls("draw_text")]
        self.assertIn(str(INITIAL_MONEY + prize_for_rank(1, RACING_RANK)), texts)
        self.assertNotIn(str(INITIAL_MONEY), texts)


class TestResultPopup(unittest.TestCase):
    """u2: 全車ゴールで結果のポップアップが出て、クリックで閉じる"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def finished_core():
        """プレイヤーが 2 位（レーン 0 が 1 位）で全車ゴールした GameCore"""
        speeds = [5] * LANE_COUNT
        speeds[PLAYER_LANE] = 9
        speeds[0] = 10
        core = racing_core(performances=tuple(CarPerformance(m, m, 0) for m in speeds))
        while not core.is_finished():
            core.update()
        return core

    def texts(self, core):
        """core を描いたときの文字列（描画の呼び出しを空にしてから描く）"""
        self.test_view.call_params.clear()
        core.draw()
        return [t for _, _, t in self.test_view.calls("draw_text")]

    @staticmethod
    def inside():
        x, y, w, h = RESULT_POPUP
        return (x + w // 2, y + h // 2)

    @staticmethod
    def outside():
        x, y, _, _ = RESULT_POPUP
        return (x - 1, y - 1)

    def test_ordinal(self):
        """FR4.1 順位の文字列は ASCII の序数"""
        self.assertEqual(
            ["1ST", "2ND", "3RD", "4TH", "5TH", "6TH"],
            [ordinal(r) for r in range(1, 7)],
        )

    def test_hidden_before_finish(self):
        """FR4 全車ゴールまでは、ポップアップを表示しない"""
        core = racing_core(performances=steady(5, 5))
        core.update()
        self.assertFalse(core.is_result_visible())
        self.assertFalse([t for t in self.texts(core) if t.startswith("PRIZE")])

    def test_shown_after_finish_with_rank_and_prize(self):
        """FR4.1 全車ゴール後、プレイヤーの順位と獲得した賞金を表示する"""
        core = self.finished_core()
        self.assertTrue(core.is_result_visible())
        texts = self.texts(core)
        self.assertIn("2ND", texts)
        self.assertIn(f"PRIZE +{prize_for_rank(2, RACING_RANK)}", texts)

    def test_rank_text_color_by_place(self):
        """要件 3.3 順位の文字は、1 位＝黄色、2 位＝灰色、3 位＝茶色、4 位以下＝青。賞金の文字は白"""
        expected = {1: 10, 2: 13, 3: 4, 4: 12, 5: 12, 6: 12}
        for place, color in expected.items():
            speeds = [5] * LANE_COUNT
            speeds[PLAYER_LANE] = 5
            others = [i for i in range(LANE_COUNT) if i != PLAYER_LANE]
            for i, lane in enumerate(others):
                speeds[lane] = 10 + i if i < place - 1 else 1
            core = racing_core(
                performances=tuple(CarPerformance(m, m, 0) for m in speeds)
            )
            while not core.is_finished():
                core.update()
            self.assertEqual(place, core.player_rank(), place)
            self.test_view.call_params.clear()
            self.test_view.colors.clear()
            core.draw()
            colors = {
                t: c for (_, _, t), c in self.test_view.calls_with_color("draw_text")
            }
            self.assertEqual(color, colors[ordinal(place)], place)
            self.assertEqual(COL_LINE, colors[f"PRIZE +{core.prize()}"], place)

    def test_frame_inside_middle_tier_and_holds_text(self):
        """FR4.2 枠は中段に収まり、順位と賞金の文字は枠の中に入る"""
        core = self.finished_core()
        self.texts(core)
        x, y, w, h = RESULT_POPUP
        self.assertTrue(in_tier(MIDDLE_TIER, y, y + h - 1))
        self.assertTrue(0 <= x and x + w <= SCREEN_W)
        self.assertIn(("draw_rectb", x, y, w, h), self.test_view.call_params)
        for tx, ty, t in self.test_view.calls("draw_text"):
            if t == "2ND" or t.startswith("PRIZE"):
                x0, y0, x1, y1 = bounding_box(("draw_text", tx, ty, t))
                self.assertTrue(x < x0 and x1 < x + w and y < y0 and y1 < y + h, t)

    def test_click_inside_closes(self):
        """FR5 枠の中のクリックで閉じ、閉じた後は描かない"""
        core = self.finished_core()
        core.click(*self.inside())
        self.assertFalse(core.is_result_visible())
        self.assertFalse([t for t in self.texts(core) if t.startswith("PRIZE")])

    def test_click_outside_keeps_open(self):
        """FR5 枠の外のクリックでは閉じない"""
        core = self.finished_core()
        core.click(*self.outside())
        self.assertTrue(core.is_result_visible())

    def test_click_before_finish_does_nothing(self):
        """FR5 全車ゴール前のクリックは何も起こさず、ゴール後にポップアップが出る"""
        core = racing_core(performances=steady(5, 5))
        core.click(*self.inside())
        while not core.is_finished():
            core.update()
        self.assertTrue(core.is_result_visible())

    def test_close_keeps_money(self):
        """FR5 閉じても、加算済みの所持金は変わらない"""
        core = self.finished_core()
        money = core.money
        self.assertEqual(INITIAL_MONEY + prize_for_rank(2, RACING_RANK), money)
        core.click(*self.inside())
        self.assertEqual(money, core.money)

    def test_update_passes_view_click(self):
        """FR5 update が、IView のクリックを受け取って閉じる"""
        core = self.finished_core()
        self.assertTrue(core.is_result_visible())
        self.test_view.click = self.inside()
        core.update()
        self.assertFalse(core.is_result_visible())


class TestGameState(unittest.TestCase):
    """ID-006 u1: 待機 → スタート → レース中 → 結果 → 待機の状態の遷移"""

    START_FRAMES = (
        SIGNAL_INTERVAL * SIGNAL_COUNT
    )  # 参加からレース中になるまでのフレーム数
    OFF = [None] * SIGNAL_COUNT
    GREEN = [COL_SIGNAL_GREEN] * SIGNAL_COUNT

    @staticmethod
    def reds(count):
        """左から count 個が赤で、残りは消灯のシグナル"""
        return [COL_SIGNAL_RED] * count + [None] * (SIGNAL_COUNT - count)

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def xs(core):
        return [core.car_x(lane) for lane in range(LANE_COUNT)]

    @staticmethod
    def updates(core, count):
        for _ in range(count):
            core.update()

    @staticmethod
    def finished_core():
        """プレイヤーが 2 位（レーン 0 が 1 位）で全車ゴールし、結果を表示している GameCore"""
        speeds = [5] * LANE_COUNT
        speeds[PLAYER_LANE] = 9
        speeds[0] = 10
        core = racing_core(performances=tuple(CarPerformance(m, m, 0) for m in speeds))
        while not core.is_finished():
            core.update()
        return core

    @staticmethod
    def inside_result():
        x, y, w, h = RESULT_POPUP
        return (x + w // 2, y + h // 2)

    def test_starts_waiting_and_cars_stay(self):
        """FR1.1 作った直後は待機で、update しても車はスタートから動かない"""
        core = GameCore(performances=steady(5, 5))
        self.assertEqual(STATE_WAITING, core.state)
        self.updates(core, 100)
        self.assertEqual(STATE_WAITING, core.state)
        self.assertEqual([0] * LANE_COUNT, self.xs(core))
        self.assertEqual(self.OFF, core.signal_lights())

    def test_join_goes_to_start_with_three_reds(self):
        """FR1.2 FR3.2 待機中に参加すると、スタートになり、赤 3 つが点灯する"""
        core = GameCore(performances=steady(5, 5))
        core.join(0)
        self.assertEqual(STATE_START, core.state)
        self.assertEqual(self.reds(3), core.signal_lights())

    def test_signal_counts_down_red_then_turns_green(self):
        """FR3.2 赤 3 つ → 赤 2 つ → 赤 1 つ（30 フレーム = 1 秒ごと。右の丸から消える）→ 緑 3 つ"""
        self.assertEqual(30, SIGNAL_INTERVAL)
        self.assertEqual(3, SIGNAL_COUNT)
        core = GameCore(performances=steady(5, 5))
        core.join(0)
        for frame in range(self.START_FRAMES):
            # frame フレーム目の赤の数は SIGNAL_COUNT - frame // SIGNAL_INTERVAL（3, 2, 1）
            expected = self.reds(SIGNAL_COUNT - frame // SIGNAL_INTERVAL)
            self.assertEqual(expected, core.signal_lights(), frame)
            core.update()
        self.assertEqual(self.GREEN, core.signal_lights())

    def test_race_starts_when_signal_turns_green(self):
        """FR1.3 緑 3 つになったフレームでレース中になる。それまで車は動かず、次の update から走る"""
        core = GameCore(performances=steady(5, 5), ranks=fixed_ranks(), drop_scale=0)
        join_paying(core, RACING_RANK)
        self.updates(core, self.START_FRAMES - 1)
        self.assertEqual(STATE_START, core.state)
        self.assertEqual([0] * LANE_COUNT, self.xs(core), "スタート中は動かない")
        core.update()
        self.assertEqual(STATE_RACING, core.state)
        self.assertEqual(self.GREEN, core.signal_lights())
        self.assertEqual([0] * LANE_COUNT, self.xs(core))
        core.update()
        self.assertEqual([5] * LANE_COUNT, self.xs(core), "最初の 1 フレームで速度 5")

    def test_all_cars_finish_goes_to_result(self):
        """FR1.4 FR3.3 全車がゴールすると結果になり、シグナルは緑 3 つのまま"""
        core = self.finished_core()
        self.assertEqual(STATE_RESULT, core.state)
        self.assertTrue(core.is_result_visible())
        self.assertEqual(self.GREEN, core.signal_lights())

    def test_closing_result_returns_to_waiting_and_resets_race(self):
        """FR1.5 結果のクリックで待機に戻り、車・点灯・順位を初期化する。所持金は残る"""
        core = self.finished_core()
        money = core.money
        self.assertEqual(INITIAL_MONEY + prize_for_rank(2, RACING_RANK), money)
        core.click(*self.inside_result())
        self.assertEqual(STATE_WAITING, core.state)
        self.assertFalse(core.is_result_visible())
        self.assertEqual([0] * LANE_COUNT, self.xs(core))
        self.assertEqual(self.OFF, core.signal_lights())
        self.assertFalse(core.is_finished())
        self.assertIsNone(core.ranking())
        self.assertEqual(money, core.money)

    def test_second_race_pays_prize_again(self):
        """FR1.5 待機に戻った後にもう一度参加すると、同じように走り、賞金がもう一度加算される"""
        core = self.finished_core()
        core.click(*self.inside_result())
        join_paying(core, RACING_RANK)
        self.updates(core, self.START_FRAMES)
        self.assertEqual(STATE_RACING, core.state)
        while not core.is_finished():
            core.update()
        self.assertEqual(2, core.player_rank())
        self.assertEqual(INITIAL_MONEY + 2 * prize_for_rank(2, RACING_RANK), core.money)

    def test_join_is_ignored_outside_waiting(self):
        """FR6 スタート中・レース中の参加は無視する（シグナルの時間もやり直さない）"""
        core = GameCore(performances=steady(5, 5))
        core.join(0)
        self.updates(core, SIGNAL_INTERVAL)
        core.join(2)
        self.assertEqual(self.reds(2), core.signal_lights())
        self.updates(core, self.START_FRAMES - SIGNAL_INTERVAL)
        self.assertEqual(STATE_RACING, core.state)
        core.join(0)
        self.assertEqual(STATE_RACING, core.state)

    def test_clicks_during_start_and_race_are_ignored(self):
        """FR6 スタート中とレース中のクリックは何もしない"""
        core = GameCore(performances=steady(5, 5))
        core.join(0)
        core.click(*self.inside_result())
        self.assertEqual(STATE_START, core.state)
        self.updates(core, self.START_FRAMES + 10)
        before = self.xs(core)
        core.click(*self.inside_result())
        self.assertEqual(STATE_RACING, core.state)
        self.assertEqual(before, self.xs(core))


class TestRankPopup(unittest.TestCase):  # pylint: disable=too-many-public-methods
    """ID-006 u2: 待機中のランク選択のポップアップと、シグナルの点灯の描画"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    def texts(self, core):
        """core を描いたときの文字列と位置（描画の呼び出しを空にしてから描く）"""
        self.test_view.call_params.clear()
        self.test_view.colors.clear()
        core.draw()
        return list(self.test_view.calls("draw_text"))

    @staticmethod
    def centre(rank):
        x, y, w, h = join_button(rank)
        return (x + w // 2, y + h // 2)

    @staticmethod
    def started_core(frames):
        """参加して、frames フレーム経った（スタート中の）GameCore"""
        core = GameCore(performances=steady(5, 5))
        core.join(0)
        for _ in range(frames):
            core.update()
        return core

    def test_shown_only_while_waiting(self):
        """FR2 待機中だけ表示し、スタート・レース中・結果の表示中は表示しない"""
        core = GameCore(performances=steady(5, 5))
        self.assertTrue(core.is_rank_popup_visible())
        core.join(0)
        self.assertFalse(core.is_rank_popup_visible())
        for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT):
            core.update()
        self.assertEqual(STATE_RACING, core.state)
        self.assertFalse(core.is_rank_popup_visible())
        while not core.is_finished():
            core.update()
        self.assertEqual(STATE_RESULT, core.state)
        self.assertFalse(core.is_rank_popup_visible())
        self.texts(core)
        self.assertEqual([], self.trophies())

    def trophies(self):
        """直近に描いたトロフィーの画像の (x, y, 置き換えた色) を、描いた順に返す"""
        u, v, w, h = RANK_TROPHY
        return [
            (x, y, recolor)
            for (x, y, cu, cv, cw, ch), recolor in self.test_view.calls_with_color(
                "draw_image"
            )
            if (cu, cv, cw, ch) == (u, v, w, h)
        ]

    def test_trophy_image_source_and_recolor_per_rank(self):
        """FR1.1 FR1.2 画像 0 の (8, 32) の 16x16 を、灰色 13 から 初級＝銅（9）・中級＝銀（13）・上級＝金（10）に置き換えて描く"""
        self.assertEqual((8, 32, 16, 16), RANK_TROPHY)
        self.assertEqual((9, 13, 10), RANK_TROPHY_COLORS)
        self.texts(GameCore(performances=steady(5, 5)))
        shown = self.trophies()
        self.assertEqual(len(RANKS), len(shown), "ランクごとに 1 つ")
        for (_, _, recolor), colour in zip(shown, RANK_TROPHY_COLORS):
            self.assertEqual((CAR_IMAGE_GREY, colour), recolor)

    def test_trophy_replaces_the_rank_names(self):
        """FR1.4 名前の文字は描かない"""
        texts = [t for _, _, t in self.texts(GameCore(performances=steady(5, 5)))]
        for name in ("BEGINNER", "INTERMEDIATE", "ADVANCED"):
            self.assertNotIn(name, texts)

    def test_trophies_equally_spaced_from_popup_top_and_bottom(self):
        """FR1.3 最上部のトロフィーの上端と枠の上端の間隔は、最下部のトロフィーの下端と枠の下端の間隔と同じ"""
        _, py, _, ph = RANK_POPUP
        self.texts(GameCore(performances=steady(5, 5)))
        shown = self.trophies()
        top_gap = shown[0][1] - py
        bottom = shown[-1][1] + RANK_TROPHY[3]  # 最下部のトロフィーの下端の次の行
        bottom_gap = py + ph - bottom
        self.assertEqual(top_gap, bottom_gap)

    @staticmethod
    def fees(texts):
        """参加費の文字（`-` と金額）だけを返す。下段の費用と区別するため、参加費の列（RANK_FEE_X）で絞る"""
        return [c for c in texts if c[0] == RANK_POPUP[0] + RANK_FEE_X]

    def test_trophy_gap_to_popup_left_equals_gap_to_fee(self):
        """FR1.3 枠の左端からトロフィーの左端までの間隔は、トロフィーの右端から参加費の文字の左端までの間隔と同じ"""
        px = RANK_POPUP[0]
        self.assertEqual(76, RANK_FEE_X, "参加費の文字の位置は変えない")
        texts = self.texts(GameCore(performances=steady(5, 5)))
        trophies = self.trophies()
        fees = self.fees(texts)
        self.assertTrue(fees)
        for rank, (fx, _, _) in enumerate(fees):
            tx = trophies[rank + 1][0]  # 参加費があるのは 2 行目以降
            left_gap = tx - px
            right_gap = fx - (tx + RANK_TROPHY[2])
            self.assertEqual(left_gap, right_gap)

    def test_trophy_in_its_row_left_of_fee_and_join(
        self,
    ):  # pylint: disable=too-many-locals
        """FR1.3 トロフィーは、行ごとに枠の左端から RANK_TROPHY_X の位置にあり、枠・参加費・JOIN と重ならない"""
        core = GameCore(performances=steady(5, 5))
        texts = self.texts(core)
        px, py, pw, ph = RANK_POPUP
        self.assertEqual(len(RANKS), len(self.trophies()))
        for rank, (x, y, _) in enumerate(self.trophies()):
            self.assertEqual(px + RANK_TROPHY_X, x)
            box = bounding_box(("draw_image", x, y, 0, 0, 16, 16))
            self.assertTrue(px < box[0] and box[2] < px + pw)
            self.assertTrue(py < box[1] and box[3] < py + ph)
            bx = join_button(rank)[0]
            self.assertLess(box[2], bx, "JOIN の左")
            text_y = py + RANK_ROW_TOP + rank * RANK_ROW_H  # 行の文字の上端
            self.assertEqual(
                text_y + 2, y + 8, "行の文字と縦の中央が揃う（文字は 5 px）"
            )
            fee = [c for c in self.fees(texts) if c[1] == text_y]
            for fx, fy, ft in fee:
                self.assertLess(box[2], bounding_box(("draw_text", fx, fy, ft))[0])

    def arrows(self):
        """直近に描いた「→」の画像の (x, y, 置き換えた色) を、描いた順に返す"""
        return [
            (x, y, recolor)
            for (x, y, cu, cv, cw, ch), recolor in self.test_view.calls_with_color(
                "draw_image"
            )
            if (cu, cv, cw, ch) == JOIN_ARROW
        ]

    def test_arrow_image_source(self):
        """FR1 「→」の画像は、画像 0 の (24, 32) の 16x16"""
        self.assertEqual((24, 32, 16, 16), JOIN_ARROW)

    def test_three_ranks_with_join_arrows_and_no_join_text(self):
        """FR1 3 つのランクの、行ごとの枠付きの参加ボタンに「→」の画像を描き、JOIN の文字は描かない"""
        core = GameCore(performances=steady(5, 5))
        texts = self.texts(core)
        self.assertNotIn("JOIN", [t for _, _, t in texts])
        self.assertEqual(len(RANKS), len(self.arrows()))
        frames = self.test_view.calls("draw_rectb")
        for rank in range(len(RANKS)):
            self.assertIn(join_button(rank), frames)

    def test_popup_and_buttons_inside_middle_tier(self):
        """FR2.2 枠とボタンは中段に収まり、ボタンは縦に並んで重ならない"""
        px, py, pw, ph = RANK_POPUP
        self.assertTrue(in_tier(MIDDLE_TIER, py, py + ph - 1))
        self.assertTrue(0 <= px and px + pw <= SCREEN_W)
        buttons = [join_button(r) for r in range(len(RANKS))]
        for x, y, w, h in buttons:
            self.assertTrue(px < x and x + w < px + pw and py < y and y + h < py + ph)
        for (_, y0, _, h0), (_, y1, _, _) in zip(buttons, buttons[1:]):
            self.assertLess(y0 + h0, y1, "ボタンは重ならない")

    def test_arrow_centred_in_its_button_and_button_aligned_to_trophy(self):
        """FR1.1 NFR3 「→」は枠（32x16）の水平・垂直の中央にあり、枠の上端は同じ行のトロフィーの上端と同じ。枠の内側に収まる"""
        self.texts(GameCore(performances=steady(5, 5)))
        arrows, trophies = self.arrows(), self.trophies()
        self.assertEqual(len(RANKS), len(arrows))
        for rank, ((ax, ay, _), (_, ty, _)) in enumerate(zip(arrows, trophies)):
            bx, by, bw, bh = join_button(rank)
            self.assertEqual((32, 16), (bw, bh))
            self.assertEqual(by, ty, "枠の上端はトロフィーの上端と同じ")
            self.assertEqual(
                (bx + (bw - JOIN_ARROW[2]) // 2, by + (bh - JOIN_ARROW[3]) // 2),
                (ax, ay),
            )
            self.assertTrue(bx <= ax and ax + JOIN_ARROW[2] <= bx + bw)
            self.assertTrue(by <= ay and ay + JOIN_ARROW[3] <= by + bh)

    def join_colors(self, core, rank):
        """core を描いたときの、rank 行の参加ボタンの枠の色と、「→」の画像の置き換え（それぞれ 1 件）"""
        self.texts(core)
        frame = [
            col
            for args, col in self.test_view.calls_with_color("draw_rectb")
            if args == join_button(rank)
        ]
        join = [recolor for _, _, recolor in self.arrows()][rank : rank + 1]
        return frame, join

    def test_fee_shown_for_paid_ranks_only(self):
        """FR1 FR1.1 参加費のあるランクは行に `-金額` を描き（FEE の文字は描かない）、初級（参加費 0）は描かない"""
        texts = self.texts(GameCore(performances=steady(5, 5)))
        fees = [t for _, _, t in self.fees(texts)]
        expected = [f"-{fee}" for fee in ENTRY_FEES if fee > 0]
        self.assertEqual(expected, fees)
        self.assertFalse([t for _, _, t in texts if "FEE" in t])
        self.assertEqual(0, entry_fee(0))

    def test_fee_text_fits_between_trophy_and_join(self):
        """FR1.2 NFR1 参加費の文字は、同じ行のトロフィーと JOIN ボタンの間に収まり、ASCII"""
        texts = self.texts(GameCore(performances=steady(5, 5)))
        trophies = self.trophies()
        for rank in range(len(RANKS)):
            if entry_fee(rank) == 0:
                continue
            text = f"-{entry_fee(rank)}"
            x, y, _ = [c for c in self.fees(texts) if c[2] == text][0]
            x0, _, x1, _ = bounding_box(("draw_text", x, y, text))
            tx, ty, _ = trophies[rank]
            trophy_x1 = bounding_box(("draw_image", tx, ty, 0, 0, 16, 16))[2]
            bx = join_button(rank)[0]
            self.assertTrue(text.isascii())
            self.assertEqual(
                RANK_POPUP[1] + RANK_ROW_TOP + rank * RANK_ROW_H, y, "同じ行"
            )
            self.assertLess(trophy_x1, x0)
            self.assertLess(x1, bx)

    def test_join_is_dim_only_while_the_fee_is_unaffordable(self):
        """FR1.2 参加費に 1 足りないランクは、枠が暗い色で「→」は色の置き換えなし（暗いまま）、足りれば枠は通常色で「→」の輪郭を通常色に置き換える"""
        for rank, fee in enumerate(ENTRY_FEES):
            core = GameCore(performances=steady(5, 5))
            if fee > 0:  # 参加費 0 は足りないことがない
                core.money = fee - 1  # 1 足りない
                self.assertEqual(([COL_DISABLED], [None]), self.join_colors(core, rank))
            core.money = fee  # ちょうど足りる
            self.assertEqual(
                ([COL_LINE], [(CAR_IMAGE_GREY, COL_LINE)]),
                self.join_colors(core, rank),
            )

    def test_click_on_a_join_button_joins_that_rank(self):
        """FR2.3 JOIN ボタンの枠の中のクリックで、その行のランクに参加する（スタートになる）"""
        for rank in range(len(RANKS)):
            core = GameCore(performances=steady(5, 5))
            core.money = entry_fee(rank)  # 参加費を払える所持金
            core.click(*self.centre(rank))
            self.assertEqual(STATE_START, core.state)
            self.assertEqual(rank, core.rank)

    def test_click_outside_the_buttons_does_not_join(self):
        """FR2.3 ボタンの外（行の名前・枠の外・ボタンのすぐ外）のクリックでは参加しない"""
        core = GameCore(performances=steady(5, 5))
        px, py, _, _ = RANK_POPUP
        x, y, _, h = join_button(0)
        for position in ((px + 12, y + 1), (px - 1, py - 1), (x - 1, y), (x, y + h)):
            core.click(*position)
            self.assertEqual(STATE_WAITING, core.state, position)

    def test_popup_returns_after_the_result_is_closed(self):
        """FR1.5 FR2 結果を閉じて待機に戻ると、ランク選択のポップアップが再び出る"""
        speeds = [5] * LANE_COUNT
        speeds[PLAYER_LANE] = 9
        core = GameCore(performances=tuple(CarPerformance(m, m, 0) for m in speeds))
        core.money = entry_fee(1)  # 参加費を払える所持金
        core.click(*self.centre(1))
        for _ in range(3000):  # 参加できなかったときに止まらなくなるのを防ぐ
            if core.state == STATE_RESULT:
                break
            core.update()
        self.assertEqual(STATE_RESULT, core.state)
        core.click(*TestGameState.inside_result())
        self.assertEqual(STATE_WAITING, core.state)
        self.assertTrue(core.is_rank_popup_visible())

    def test_signal_circles_are_unlit_while_waiting(self):
        """FR3.1 待機中は、3 つとも消灯（輪郭だけ）"""
        self.texts(GameCore(performances=steady(5, 5)))
        self.assertEqual([], self.test_view.calls("draw_circ"))
        self.assertEqual(3, len(self.test_view.calls("draw_circb")))

    def test_signal_draws_reds_from_the_left_then_green(self):
        """FR3.2 赤は左から塗りつぶしの丸で描き、消えた丸は輪郭だけを描く。最後は緑 3 つ"""
        xs = sorted(SIGNAL_XS)
        for reds in range(SIGNAL_COUNT, 0, -1):
            frames = SIGNAL_INTERVAL * (SIGNAL_COUNT - reds)
            self.test_view.call_params.clear()
            self.test_view.colors.clear()
            self.started_core(frames).draw()
            filled = self.test_view.calls_with_color("draw_circ")
            outline = self.test_view.calls("draw_circb")
            self.assertEqual(xs[:reds], [x for (x, _, _), _ in filled], reds)
            self.assertTrue(all(col == COL_SIGNAL_RED for _, col in filled), reds)
            self.assertEqual(xs[reds:], [x for x, _, _ in outline], reds)

    def test_signal_draws_three_greens_during_race_and_result(self):
        """FR3.2 FR3.3 緑 3 つになったら（レース中・結果の表示中も）、3 つとも緑の塗りつぶし"""
        for core in (
            self.started_core(SIGNAL_INTERVAL * SIGNAL_COUNT),
            TestGameState.finished_core(),
        ):
            self.test_view.call_params.clear()
            self.test_view.colors.clear()
            core.draw()
            filled = self.test_view.calls_with_color("draw_circ")
            self.assertEqual(sorted(SIGNAL_XS), [x for (x, _, _), _ in filled])
            self.assertTrue(all(col == COL_SIGNAL_GREEN for _, col in filled))
            self.assertEqual([], self.test_view.calls("draw_circb"))


class TestRankEffects(unittest.TestCase):
    """ID-006 u3: 参加したランクで、COM の性能と賞金が変わる"""

    BASE = (
        CarPerformance(0.5, 4.0, 1.0),
    ) * LANE_COUNT  # 加速 0.5・最大速度 4.0・ぶれ 1.0

    def setUp(self):
        self.patcher_view = patch("src.main.PyxelView.create", return_value=TestView())
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @classmethod
    def core(cls, rank, performances=None, com_rng=None, ranks=RANKS):
        """ランク rank で参加して、スタートのシグナルを経た（レース中の）GameCore"""
        core = GameCore(
            performances=performances or cls.BASE,
            com_rng=com_rng,
            ranks=ranks,
            drop_scale=0,
        )
        join_paying(core, rank)
        for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT):
            core.update()
        return core

    @staticmethod
    def com_lanes():
        return [lane for lane in range(LANE_COUNT) if lane != PLAYER_LANE]

    def test_ranks_table(self):
        """FR1.1 FR1.2 ランクごとの性能の幅は、初級 1.07〜1.42・中級 1.465〜1.665・上級 1.99〜2.14。中央は初級 < 中級 < 上級"""
        self.assertEqual(
            [(1.07, 1.42), (1.465, 1.665), (1.99, 2.14)],
            [r.com_range for r in RANKS],
        )
        centers = [sum(r.com_range) / 2 for r in RANKS]
        self.assertTrue(centers[0] < centers[1] < centers[2])

    def test_com_performance_is_within_the_rank_range(self):
        """FR2 COM の加速と最大速度は、基準 × そのランクの幅の中。ぶれは変わらない"""
        for rank, rank_def in enumerate(RANKS):
            low, high = rank_def.com_range
            for seed in range(20):
                core = self.core(rank, com_rng=random.Random(seed))
                for lane in self.com_lanes():
                    perf = core.performance(lane)
                    for value, base in ((perf.accel, 0.5), (perf.max_speed, 4.0)):
                        self.assertGreaterEqual(value, base * low - 1e-9)
                        self.assertLessEqual(value, base * high + 1e-9)
                    self.assertEqual(1.0, perf.jitter)

    def test_com_performance_uses_the_whole_range(self):
        """FR2 幅の下限・上限の近くまで、実際に値が散らばる（幅を無視した固定値ではない）"""
        low, high = RANKS[1].com_range
        values = []
        for seed in range(40):
            core = self.core(1, com_rng=random.Random(seed))
            values += [
                core.performance(lane).max_speed / 4.0 for lane in self.com_lanes()
            ]
        margin = 0.2 * (high - low)  # 幅の両端の 20% 以内まで散らばる
        self.assertLess(min(values), low + margin)
        self.assertGreater(max(values), high - margin)

    def test_degenerate_range_gives_exactly_the_base_times_range(self):
        """FR2 幅が 1 点なら、COM の性能は基準 × その値に一致する"""
        factors = (0.8, 1.0, 1.2)  # ランクごとに、幅を 1 点に絞った倍率
        ranks = tuple(
            rank._replace(com_range=(f, f)) for rank, f in zip(RANKS, factors)
        )
        for rank in range(len(RANKS)):
            core = GameCore(performances=self.BASE, ranks=ranks)
            join_paying(core, rank)
            factor = factors[rank]
            for lane in self.com_lanes():
                self.assertEqual(
                    CarPerformance(0.5 * factor, 4.0 * factor, 1.0),
                    core.performance(lane),
                )

    def test_com_performance_differs_per_car_and_per_value(self):
        """FR1.1 COM の車ごと、加速と最大速度ごとに、別々の倍率が決まる"""
        core = self.core(1, com_rng=random.Random(0))
        perfs = [core.performance(lane) for lane in self.com_lanes()]
        self.assertGreater(len({p.accel for p in perfs}), 1)
        self.assertGreater(len({p.max_speed for p in perfs}), 1)
        ratios = {round(p.accel / 0.5 - p.max_speed / 4.0, 9) for p in perfs}
        self.assertGreater(len(ratios), 1)  # 加速と最大速度は同じ倍率ではない

    def test_com_base_performances_are_shuffled_among_com_lanes(self):
        """FR5 COM の基準の性能は、参加のたびに COM のレーンの間でランダムに入れ替わる。
        顔ぶれ（基準の性能の集まり）は変わらず、プレイヤーのレーンは入れ替わらない"""
        table = tuple(CarPerformance(1.0 + i, 10.0 + i, 0) for i in range(LANE_COUNT))
        ranks = fixed_ranks()  # 倍率 1.0 なので、COM の性能は基準のまま
        orders = set()
        for seed in range(30):
            core = GameCore(
                performances=table, ranks=ranks, com_rng=random.Random(seed)
            )
            core.join(0)
            bases = [core.performance(lane).max_speed for lane in self.com_lanes()]
            self.assertEqual(
                sorted(table[lane].max_speed for lane in self.com_lanes()),
                sorted(bases),
            )
            self.assertEqual(
                table[PLAYER_LANE].max_speed, core.performance(PLAYER_LANE).max_speed
            )
            orders.add(tuple(bases))
        self.assertGreater(len(orders), 1)

    def test_com_performance_is_fixed_during_a_race(self):
        """FR1.3 倍率は、そのレースの間は変わらない"""
        core = self.core(1, com_rng=random.Random(0))
        before = [core.performance(lane) for lane in self.com_lanes()]
        for _ in range(50):
            core.update()
        self.assertEqual(before, [core.performance(lane) for lane in self.com_lanes()])

    def test_com_performance_is_redrawn_every_race(self):
        """FR1.3 次のレースでは、倍率を決め直す"""
        core = self.core(1, com_rng=random.Random(0))
        first = [core.performance(lane) for lane in self.com_lanes()]
        while not core.is_finished():
            core.update()
        core.click(*TestGameState.inside_result())
        join_paying(core, 1)
        second = [core.performance(lane) for lane in self.com_lanes()]
        self.assertNotEqual(first, second)

    def test_com_rng_is_independent_of_jitter_rng(self):
        """FR4 倍率は com_rng から決め、ぶれの rng は消費しない"""
        same = [
            self.core(1, com_rng=random.Random(5)).performance(lane)
            for lane in self.com_lanes()
        ]
        core = GameCore(
            rng=random.Random(1), performances=self.BASE, com_rng=random.Random(5)
        )
        join_paying(core, 1)
        self.assertEqual(same, [core.performance(lane) for lane in self.com_lanes()])

    def test_average_strength_follows_the_rank(self):
        """FR2 ランクごとの COM の性能の平均は、初級 < 中級 < 上級"""
        means = []
        for rank in range(len(RANKS)):
            total = 0.0
            count = 0
            for seed in range(30):
                core = self.core(rank, com_rng=random.Random(seed))
                for lane in self.com_lanes():
                    total += core.performance(lane).max_speed
                    count += 1
            means.append(total / count)
        self.assertTrue(means[0] < means[1] < means[2])

    def test_player_performance_does_not_change(self):
        """FR4.2 プレイヤーの車の性能は、ランクによらず基準のまま"""
        for rank in range(len(RANKS)):
            self.assertEqual(
                self.BASE[PLAYER_LANE], self.core(rank).performance(PLAYER_LANE)
            )

    def test_higher_rank_com_runs_further(self):
        """FR4.1 ぶれがなければ、上位ランクの COM ほど遠くへ進み、プレイヤーの位置は同じ"""
        still = (CarPerformance(0.5, 4.0, 0),) * LANE_COUNT
        xs = []
        for rank in range(len(RANKS)):
            core = self.core(rank, still)
            for _ in range(100):
                core.update()
            xs.append((core.car_x(0), core.car_x(PLAYER_LANE)))
        self.assertTrue(xs[0][0] < xs[1][0] < xs[2][0])
        self.assertEqual(1, len({player for _, player in xs}))

    def test_result_and_money_use_the_joined_rank(self):
        """FR5.2 参加したランクの表で、結果の賞金と所持金の加算が決まる（プレイヤー 2 位）"""
        speeds = [5] * LANE_COUNT
        speeds[PLAYER_LANE] = 7  # COM は 5・10（倍率 1.0 に固定）。どのランクでも 2 位
        speeds[0] = 10
        still = tuple(CarPerformance(m, m, 0) for m in speeds)
        for rank, rank_def in enumerate(RANKS):
            core = self.core(rank, still, ranks=fixed_ranks())
            while not core.is_finished():
                core.update()
            self.assertEqual(2, core.player_rank())
            self.assertEqual(rank_def.prizes[1], core.prize())
            self.assertEqual(INITIAL_MONEY + rank_def.prizes[1], core.money)

    def test_next_race_uses_the_newly_joined_rank(self):
        """FR5.2 結果を閉じて別のランクに参加すると、そのランクの表を使う"""
        speeds = [5] * LANE_COUNT
        speeds[PLAYER_LANE] = 10
        still = tuple(CarPerformance(m, m, 0) for m in speeds)
        core = self.core(0, still, ranks=fixed_ranks())
        while not core.is_finished():
            core.update()
        core.click(*TestGameState.inside_result())
        join_paying(core, 2)
        for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT):
            core.update()
        while not core.is_finished():
            core.update()
        self.assertEqual(
            INITIAL_MONEY + RANKS[0].prizes[0] + RANKS[2].prizes[0], core.money
        )


class TestPartModel(unittest.TestCase):
    """ID-007 u1: 部品の Lv と、所持金を支払う改造"""

    PARTS = (PART_ENGINE, PART_BODY, PART_TIRE)

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    def test_cost_follows_stretched_curve_and_none_at_max(self):
        """FR4・FR1 費用は、250 × (4÷98) × (段の中央の m + 0.5) の 3.75 乗を 10 の位に丸めた値（最低 10）。Lv99 は改造できない"""
        for level in range(1, MAX_LEVEL):
            mid = (level - 1 + 0.5) * LEVEL_STEP_SCALE  # この 1 段の中央の m
            raw = UPGRADE_BASE_COST * LEVEL_STEP_SCALE * (mid + 0.5) ** COST_EXPONENT
            self.assertEqual(max(10, round(raw, -1)), upgrade_cost_for_level(level))
        self.assertEqual(250, UPGRADE_BASE_COST)
        self.assertAlmostEqual(3.75, COST_EXPONENT)
        self.assertEqual(10, upgrade_cost_for_level(1))
        self.assertIsNone(upgrade_cost_for_level(MAX_LEVEL))

    def test_cost_increases_with_level(self):
        """FR4 費用は、段階が上がるほど（同じか）増え、最後の段は最初の段より大きい"""
        costs = [upgrade_cost_for_level(level) for level in range(1, MAX_LEVEL)]
        self.assertEqual(sorted(costs), costs)
        self.assertGreater(costs[-1], costs[0])
        self.assertGreater(upgrade_cost_for_level(MAX_LEVEL - 1), 2500)

    def test_cost_to_max_is_about_400_beginner_wins(self):
        """FR4 3 つの部品を Lv99 にする費用の合計は、初級の 1 位の賞金（600）の約 330 回分（200,000 ± 2%）。
        上級の 1 位の賞金（13500）なら約 15 回分"""
        per_part = sum(upgrade_cost_for_level(lv) for lv in range(1, MAX_LEVEL))
        total = 3 * per_part
        beginner_first = prize_for_rank(1, 0)
        self.assertEqual(600, beginner_first)
        self.assertLessEqual(abs(total - 200000), 0.02 * 200000, total)
        self.assertLessEqual(abs(total / beginner_first - 330), 0.02 * 330)

    def test_early_cost_is_about_three_beginner_wins(self):
        """FR4 序盤の費用: 3 つの部品を Lv26（従来の Lv2 の性能）にするまでの合計は、初級の 1 位の約 2 回分（1 位の賞金 600 の 2 倍 = 1200 に対し、費用の合計 1350 が 150 以内の差）。
        初期の所持金 1000 で、2 つの部品を Lv26 にできる"""
        to_lv26 = sum(upgrade_cost_for_level(lv) for lv in range(1, 26))
        self.assertLessEqual(abs(3 * to_lv26 - 2 * prize_for_rank(1, 0)), 150)
        self.assertLessEqual(2 * to_lv26, INITIAL_MONEY)

    def test_max_level_is_99_and_steps_scale_to_old_lv5(self):
        """FR1・FR2.4 上限は Lv99。Lv99 の段数 m は 4（従来の Lv5 と同じ）、Lv1 は 0"""
        self.assertEqual(99, MAX_LEVEL)
        self.assertAlmostEqual(0.0, effect_steps(1))
        self.assertAlmostEqual(4.0, effect_steps(MAX_LEVEL))
        self.assertAlmostEqual(2.0, effect_steps(50))

    def test_all_parts_start_at_level_1(self):
        """FR1.1 作った直後は、エンジン・車体・タイヤとも Lv1。次の費用は Lv1 の費用（10）"""
        core = GameCore()
        self.assertEqual([1, 1, 1], core.part_levels)
        for part in self.PARTS:
            self.assertEqual(upgrade_cost_for_level(1), core.upgrade_cost(part))

    def test_upgrade_raises_level_and_pays_cost(self):
        """FR2.1 待機中の改造で、Lv が 1 上がり、所持金が費用分減る"""
        core = GameCore()
        self.assertTrue(core.upgrade(PART_BODY))
        self.assertEqual(2, core.part_levels[PART_BODY])
        self.assertEqual(INITIAL_MONEY - upgrade_cost_for_level(1), core.money)
        self.assertEqual(upgrade_cost_for_level(2), core.upgrade_cost(PART_BODY))

    def test_other_parts_do_not_change(self):
        """FR2.1 1 つの部品を改造しても、ほかの部品の Lv は変わらない"""
        core = GameCore()
        core.upgrade(PART_TIRE)
        self.assertEqual([1, 1, 2], core.part_levels)

    def test_exact_money_takes_one_part_to_max(self):
        """FR1・FR4 費用の合計ちょうどの所持金で、1 つの部品を Lv99 まで上げられ、所持金は 0 になる
        （最後はちょうどの所持金で改造できる）"""
        core = GameCore()
        core.money = sum(upgrade_cost_for_level(level) for level in range(1, MAX_LEVEL))
        for _ in range(MAX_LEVEL - 1):
            self.assertTrue(core.upgrade(PART_ENGINE))
        self.assertEqual(MAX_LEVEL, core.part_levels[PART_ENGINE])
        self.assertEqual(0, core.money)

    def test_not_enough_money_changes_nothing(self):
        """FR2.2 所持金が費用より少ないときは、Lv も所持金も変わらない"""
        core = GameCore()
        cost = upgrade_cost_for_level(1)
        core.money = cost - 1
        self.assertFalse(core.upgrade(PART_ENGINE))
        self.assertEqual(1, core.part_levels[PART_ENGINE])
        self.assertEqual(cost - 1, core.money)

    def test_max_level_changes_nothing(self):
        """FR1 Lv99 の部品は、所持金があっても改造されない。費用は None"""
        core = GameCore()
        core.money = 10**6
        for _ in range(MAX_LEVEL - 1):
            core.upgrade(PART_ENGINE)
        core.money = 10**6
        self.assertFalse(core.upgrade(PART_ENGINE))
        self.assertEqual(MAX_LEVEL, core.part_levels[PART_ENGINE])
        self.assertEqual(10**6, core.money)
        self.assertIsNone(core.upgrade_cost(PART_ENGINE))

    def test_no_upgrade_except_while_waiting(self):
        """FR2.4 スタート・レース中・結果の表示中は、改造されない"""
        start = GameCore(performances=steady(10, 10))
        start.join(0)
        racing = racing_core(performances=steady(10, 10))
        result = racing_core(performances=steady(10, 10))
        while not result.is_finished():
            result.update()
        for core in (start, racing, result):
            money = core.money
            self.assertFalse(core.upgrade(PART_ENGINE))
            self.assertEqual(1, core.part_levels[PART_ENGINE])
            self.assertEqual(money, core.money)

    def test_upgrade_again_after_returning_to_waiting(self):
        """FR2.1・FR2.4 結果を閉じて待機に戻ると、また改造でき、Lv はレースをまたいで残る"""
        core = GameCore(performances=steady(10, 10), drop_scale=0)
        core.upgrade(PART_ENGINE)
        core.join(0)
        for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT):
            core.update()
        while not core.is_finished():
            core.update()
        core.click(*TestGameState.inside_result())
        self.assertEqual(2, core.part_levels[PART_ENGINE])
        core.money = upgrade_cost_for_level(
            2
        )  # 賞金の有無に関わらず、費用ちょうどで改造できる
        self.assertTrue(core.upgrade(PART_ENGINE))
        self.assertEqual(3, core.part_levels[PART_ENGINE])


class TestPartPerformance(unittest.TestCase):
    """ID-007 u3: 部品の Lv がプレイヤーの車の性能に反映される"""

    BASE = CAR_PERFORMANCES[
        PLAYER_LANE
    ]  # Lv1 のプレイヤーの性能（加速 0.45・最大速度 5.0・ぶれ 1.0）

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def upgraded(part, times):
        core = GameCore(ranks=fixed_ranks(), shuffle_bases=False)
        core.money = 10**6  # 費用は気にせず、Lv だけを上げる
        for _ in range(times):
            core.upgrade(part)
        return core

    def assert_perf(self, core, accel, max_speed, jitter):
        perf = core.performance(PLAYER_LANE)
        self.assertAlmostEqual(accel, perf.accel)
        self.assertAlmostEqual(max_speed, perf.max_speed)
        self.assertAlmostEqual(jitter, perf.jitter)

    def test_level_1_keeps_base_performance(self):
        """FR3 Lv1（改造なし）のプレイヤーの性能は、基準の性能のまま"""
        self.assertEqual(self.BASE, GameCore().performance(PLAYER_LANE))

    def test_engine_level_raises_only_accel(self):
        """FR2.1 エンジンを Lv1 から n 段上げると、加速が ACCEL_PER_LEVEL（0.005）× m の 1.4 乗増える（m = n × 4 ÷ 98）"""
        core = self.upgraded(PART_ENGINE, 49)  # Lv50（m = 2）
        self.assert_perf(
            core,
            self.BASE.accel + ACCEL_PER_LEVEL * 2**EFFECT_EXPONENT,
            self.BASE.max_speed,
            self.BASE.jitter,
        )
        self.assertAlmostEqual(0.005, ACCEL_PER_LEVEL)
        self.assertAlmostEqual(1.4, EFFECT_EXPONENT)

    def test_body_level_raises_only_max_speed(self):
        """FR2.2 車体を Lv1 から n 段上げると、最大速度が MAX_SPEED_PER_LEVEL（1.4）× m の 1.4 乗増える"""
        core = self.upgraded(PART_BODY, 49)  # Lv50（m = 2）
        self.assert_perf(
            core,
            self.BASE.accel,
            self.BASE.max_speed + MAX_SPEED_PER_LEVEL * 2**EFFECT_EXPONENT,
            self.BASE.jitter,
        )
        self.assertAlmostEqual(1.4, MAX_SPEED_PER_LEVEL)

    def test_tire_level_lowers_only_jitter(self):
        """FR2.3 タイヤを Lv1 から n 段上げると、ぶれが JITTER_PER_LEVEL（0.2）× m 減る"""
        core = self.upgraded(PART_TIRE, 49)  # Lv50（m = 2）
        self.assert_perf(
            core,
            self.BASE.accel,
            self.BASE.max_speed,
            self.BASE.jitter - JITTER_PER_LEVEL * 2,
        )
        self.assertAlmostEqual(0.2, JITTER_PER_LEVEL)

    def test_all_parts_at_max_level(self):
        """FR2.4 全部品が Lv99（m = 4。従来の Lv5 と同じ）のとき、加速は基準 + 4 段分・最大速度は基準 + 4 段分・ぶれ 0.2
        （最大速度は、上級の最速の COM の中央 6.0 × 1.95 = 11.7 に届く）"""
        core = GameCore()
        core.money = 10**6
        for part in (PART_ENGINE, PART_BODY, PART_TIRE):
            for _ in range(MAX_LEVEL - 1):
                core.upgrade(part)
        self.assert_perf(
            core,
            self.BASE.accel + ACCEL_PER_LEVEL * 4**EFFECT_EXPONENT,
            self.BASE.max_speed + MAX_SPEED_PER_LEVEL * 4**EFFECT_EXPONENT,
            0.2,
        )
        fastest_com = (
            max(p.max_speed for p in CAR_PERFORMANCES) * sum(RANKS[-1].com_range) / 2
        )
        self.assertGreater(core.performance(PLAYER_LANE).max_speed, 0.95 * fastest_com)

    def test_com_performance_ignores_part_levels(self):
        """FR3.4 COM の性能は、部品の Lv で変わらない（ランクの倍率だけで決まる）"""
        plain = GameCore(ranks=fixed_ranks(), shuffle_bases=False)
        join_paying(plain, 2)
        maxed = self.upgraded(PART_ENGINE, MAX_LEVEL - 1)
        maxed.upgrade(PART_BODY)
        join_paying(maxed, 2)
        for lane in range(LANE_COUNT):
            if lane != PLAYER_LANE:
                self.assertEqual(plain.performance(lane), maxed.performance(lane))

    def test_upgraded_car_runs_further_in_next_race(self):
        """FR3.5 改造した車は、次のレースで、ぶれがなければより遠くへ進む"""
        table = steady(0.45, 5.0, 0)
        base = racing_core(performances=table)
        upgraded = GameCore(performances=table, ranks=fixed_ranks(), drop_scale=0)
        upgraded.upgrade(PART_BODY)  # 待機中に改造
        join_paying(upgraded, RACING_RANK)
        for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT):
            upgraded.update()
        for _ in range(100):
            base.update()
            upgraded.update()
        self.assertGreater(upgraded.car_x(PLAYER_LANE), base.car_x(PLAYER_LANE))
        self.assertEqual(base.car_x(0), upgraded.car_x(0))  # COM は同じ


class TestUpgradeControls(unittest.TestCase):
    """ID-007 u2: 下段の lv up ボタンのクリックと、Lv・費用の表示"""

    PARTS = (PART_ENGINE, PART_BODY, PART_TIRE)

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def center(box):
        x, y, w, h = box
        return (x + w // 2, y + h // 2)

    def drawn_texts(self, core):
        self.test_view.call_params.clear()
        self.test_view.colors.clear()
        core.draw()
        return {(x, y): t for x, y, t in self.test_view.calls("draw_text")}

    def test_button_matches_drawn_frame_in_bottom_tier(self):
        """FR2.5・NFR2 lv up の枠は、行の y から BUTTON_DY ずれた、描かれている枠と同じで、下段の内側"""
        for part in self.PARTS:
            row_y = PART_ROW_TOP + part * PART_ROW_H
            box = (BUTTON_X, row_y + BUTTON_DY, BUTTON_W, BUTTON_H)
            self.assertEqual(box, lvup_button(part))
            _, y, _, h = box
            self.assertTrue(BOTTOM_TIER[0] <= y and y + h - 1 <= BOTTOM_TIER[1])
        core = GameCore()
        self.drawn_texts(core)
        frames = self.test_view.calls("draw_rectb")
        for part in self.PARTS:
            self.assertIn(lvup_button(part), frames)

    def test_click_inside_button_upgrades_that_part(self):
        """FR2.5 待機中に、各部品の lv up の枠の中をクリックすると、その部品が改造される"""
        for part in self.PARTS:
            core = GameCore()
            core.click(*self.center(lvup_button(part)))
            expected = [1, 1, 1]
            expected[part] = 2
            self.assertEqual(expected, core.part_levels)
            self.assertEqual(INITIAL_MONEY - upgrade_cost_for_level(1), core.money)

    def test_click_through_update_upgrades(self):
        """FR2.5 マウスのクリック（update 経由）でも改造される"""
        core = GameCore()
        self.test_view.click = self.center(lvup_button(PART_BODY))
        core.update()
        self.assertEqual(2, core.part_levels[PART_BODY])

    def test_click_outside_button_does_not_upgrade(self):
        """FR2.5 枠のすぐ外（左・右・上）のクリックでは改造されない"""
        core = GameCore()
        x, y, w, _ = lvup_button(PART_ENGINE)
        for point in ((x - 1, y + 1), (x + w, y + 1), (x + 1, y - 1)):
            core.click(*point)
        self.assertEqual([1, 1, 1], core.part_levels)
        self.assertEqual(INITIAL_MONEY, core.money)

    def test_click_while_starting_does_not_upgrade(self):
        """FR2.4 スタート中に lv up の枠をクリックしても、改造されない"""
        core = GameCore()
        core.join(0)
        core.click(*self.center(lvup_button(PART_ENGINE)))
        self.assertEqual([1, 1, 1], core.part_levels)

    def test_level_cost_and_money_follow_upgrade(self):
        """FR5 改造すると、その行が Lv2・次の費用になり、所持金の表示が減る"""
        core = GameCore()
        core.upgrade(PART_BODY)
        texts = self.drawn_texts(core)
        for part in self.PARTS:
            row_y = PART_ROW_TOP + part * PART_ROW_H
            level = core.part_levels[part]
            self.assertEqual(f"Lv{level}", texts[(PART_LEVEL_X, row_y)])
            cost = f"-{upgrade_cost_for_level(level)}"
            self.assertEqual(cost, texts[(right_aligned_x(cost), row_y)])
        money = str(INITIAL_MONEY - upgrade_cost_for_level(1))
        self.assertEqual(money, texts[(right_aligned_x(money), MONEY_Y)])

    def test_level_text_fits_before_button(self):
        """FR5 最大の桁数の Lv（Lv99）の文字は、lv up のボタンの手前に収まる。費用の最大（-180）は画面内に収まる"""
        self.assertLessEqual(PART_LEVEL_X + len(f"Lv{MAX_LEVEL}") * CHAR_W, BUTTON_X)
        widest_cost = max(
            len(f"-{upgrade_cost_for_level(level)}") for level in range(1, MAX_LEVEL)
        )
        self.assertEqual(PART_COST_X + widest_cost * CHAR_W, NUMBER_RIGHT_X)
        self.assertLessEqual(NUMBER_RIGHT_X, SCREEN_W)

    def test_max_level_shows_max(self):
        """FR5・FR1 Lv99 の行は、Lv99 と、費用の代わりに MAX を表示する"""
        core = GameCore()
        core.money = 10**6  # Lv99 までの費用がある
        for _ in range(MAX_LEVEL - 1):
            core.upgrade(PART_TIRE)
        texts = self.drawn_texts(core)
        row_y = PART_ROW_TOP + PART_TIRE * PART_ROW_H
        self.assertEqual(f"Lv{MAX_LEVEL}", texts[(PART_LEVEL_X, row_y)])
        self.assertEqual("MAX", texts[(right_aligned_x("MAX"), row_y)])

    def lvup_colors(self, core, part):
        """core を描いたときの、part 行の lv up の枠の色と、「↑」の画像の色の置き換え（それぞれ 1 件。通常は白に置き換え、無効は置き換えなし＝灰色の画像のまま）"""
        self.drawn_texts(core)
        frame = [
            col
            for args, col in self.test_view.calls_with_color("draw_rectb")
            if args == lvup_button(part)
        ]
        bx, by, bw, bh = lvup_button(part)
        label = [
            recolor
            for (x, y, *src), recolor in self.test_view.calls_with_color("draw_image")
            if (x, y) == (bx + (bw - 16) // 2, by + (bh - 16) // 2)
            and tuple(src) == LVUP_ARROW
        ]
        return frame, label

    def test_lvup_is_dim_only_while_the_cost_is_unaffordable(self):
        """FR1.1・FR1.2 所持金が費用に 1 足りない部品の lv up は暗い色、ちょうど足りれば通常の色に戻る"""
        for part in self.PARTS:
            core = GameCore()
            cost = core.upgrade_cost(part)
            core.money = cost - 1  # 1 足りない
            self.assertEqual(([COL_DISABLED], [None]), self.lvup_colors(core, part))
            core.money = cost  # ちょうど足りる
            self.assertEqual(
                ([COL_LINE], [(CAR_IMAGE_GREY, COL_LINE)]), self.lvup_colors(core, part)
            )

    def test_lvup_is_dim_per_part(self):
        """FR1.1 足りない部品だけが暗い色になる（他の部品は通常の色のまま）"""
        core = GameCore()
        core.part_levels = [1, 1, 1]
        core.money = core.upgrade_cost(
            PART_ENGINE
        )  # 全部品の Lv が同じなので費用も同じ
        core.part_levels[PART_BODY] = 50  # 車体だけ費用が高い（所持金では足りない）
        self.assertGreater(core.upgrade_cost(PART_BODY), core.money)
        self.assertEqual(
            ([COL_LINE], [(CAR_IMAGE_GREY, COL_LINE)]),
            self.lvup_colors(core, PART_ENGINE),
        )
        self.assertEqual(([COL_DISABLED], [None]), self.lvup_colors(core, PART_BODY))

    def test_lvup_is_dim_at_max_level_even_with_plenty_of_money(self):
        """FR1.3 Lv99（MAX）の部品の lv up は、所持金が多くても暗い色"""
        core = GameCore()
        core.money = 10**6
        for _ in range(MAX_LEVEL - 1):
            core.upgrade(PART_TIRE)
        core.money = 10**6
        self.assertEqual(([COL_DISABLED], [None]), self.lvup_colors(core, PART_TIRE))

    def test_lvup_is_dim_unless_waiting_even_with_plenty_of_money(self):
        """ID-031 待機中以外（スタート・レース中・結果）は、所持金が十分でも lv up は暗い色（要件 3.5）"""
        for state in (STATE_START, STATE_RACING, STATE_RESULT):
            for part in self.PARTS:
                core = GameCore()
                core.money = 10**6
                core.state = state
                self.assertEqual(
                    ([COL_DISABLED], [None]),
                    self.lvup_colors(core, part),
                    f"{state} {part}",
                )

    def test_lvup_is_normal_again_when_back_to_waiting(self):
        """ID-031 待機に戻り、所持金が足りていれば、通常の色に戻る"""
        core = GameCore()
        core.join(0)  # 初級は参加費 0（スタート中になる）
        self.assertNotEqual(STATE_WAITING, core.state)
        core.money = core.upgrade_cost(PART_ENGINE)
        self.assertEqual(([COL_DISABLED], [None]), self.lvup_colors(core, PART_ENGINE))
        core.state = STATE_WAITING
        self.assertEqual(
            ([COL_LINE], [(CAR_IMAGE_GREY, COL_LINE)]),
            self.lvup_colors(core, PART_ENGINE),
        )


class TestEntryFee(unittest.TestCase):
    """ID-015 u1: 参加費（FR1.1〜FR1.4、FR3.1、NFR3）"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    def test_fee_table_has_a_fee_per_rank(self):
        """FR1.1 参加費は初級が無料で、ランクが上がるほど高い"""
        self.assertEqual(len(RANKS), len(ENTRY_FEES))
        self.assertEqual(0, entry_fee(0))
        self.assertLess(0, entry_fee(1))
        self.assertLess(entry_fee(1), entry_fee(2))

    def test_initial_money_cannot_join_intermediate_or_advanced(self):
        """FR1.1 初期の所持金では、初級だけ参加でき、中級・上級は参加できない"""
        self.assertLess(INITIAL_MONEY, entry_fee(1))
        self.assertLess(INITIAL_MONEY, entry_fee(2))
        core = GameCore(store=FakeStore())
        self.assertTrue(core.can_join(0))
        self.assertFalse(core.can_join(1))
        self.assertFalse(core.can_join(2))
        self.assertFalse(core.join(1))
        self.assertFalse(core.join(2))
        self.assertEqual(STATE_WAITING, core.state)

    def test_beginner_is_free(self):
        """FR1.1 初級は参加費が 0 で、所持金が 0 でも参加でき、所持金は変わらない"""
        core = GameCore(store=FakeStore())
        core.money = 0
        self.assertTrue(core.join(0))
        self.assertEqual(STATE_START, core.state)
        self.assertEqual(0, core.money)

    def test_join_deducts_the_fee(self):
        """FR1.2 参加できたら、そのランクの参加費が所持金から引かれる"""
        for rank in range(len(RANKS)):
            core = GameCore(store=FakeStore())
            core.money = 10**6
            self.assertTrue(core.join(rank))
            self.assertEqual(STATE_START, core.state)
            self.assertEqual(rank, core.rank)
            self.assertEqual(10**6 - entry_fee(rank), core.money)

    def test_boundary_money_equal_to_fee_joins(self):
        """FR1.2 所持金がちょうど参加費なら参加でき、所持金は 0 になる"""
        for rank in range(len(RANKS)):
            core = GameCore(store=FakeStore())
            core.money = entry_fee(rank)
            self.assertTrue(core.can_join(rank))
            self.assertTrue(core.join(rank))
            self.assertEqual(0, core.money)

    def test_boundary_money_one_short_does_not_join(self):
        """FR1.2 所持金が参加費より 1 少ないと、参加できない"""
        for rank in (1, 2):
            core = GameCore(store=FakeStore())
            core.money = entry_fee(rank) - 1
            self.assertFalse(core.can_join(rank))
            self.assertFalse(core.join(rank))

    def test_failed_join_changes_nothing(self):
        """FR1.3 NFR3 足りないときは、状態・ランク・所持金・COM の乱数・保存が変わらない"""
        store = FakeStore()
        com_rng = random.Random(7)
        core = GameCore(store=store, com_rng=com_rng)
        core.money = entry_fee(2) - 1
        rng_state = com_rng.getstate()
        scales = list(core._com_scales)  # pylint: disable=W0212
        self.assertFalse(core.join(2))
        self.assertEqual(STATE_WAITING, core.state)
        self.assertIsNone(core.rank)
        self.assertEqual(entry_fee(2) - 1, core.money)
        self.assertEqual(rng_state, com_rng.getstate())
        self.assertEqual(scales, core._com_scales)  # pylint: disable=W0212
        self.assertEqual([], store.saved)

    def test_join_outside_waiting_is_false_and_charges_nothing(self):
        """FR1.3 待機以外では、参加できず、参加費も引かれない"""
        core = GameCore(store=FakeStore())
        core.money = 10**6
        core.join(0)
        self.assertFalse(core.join(1))
        self.assertEqual(10**6, core.money)

    def test_join_saves_after_deducting_the_fee(self):
        """FR3.1 参加できたとき、参加費を引いた後の所持金を 1 回保存する"""
        store = FakeStore()
        core = GameCore(store=store)
        core.money = entry_fee(1) + 50
        self.assertTrue(core.join(1))
        self.assertEqual([to_save_data(50, [1, 1, 1], NO_FIRST)], store.saved)

    def test_prize_is_added_without_refunding_the_fee(self):
        """FR1.4 賞金は従来どおり加算され、参加費は返らない"""
        core = racing_core(store=FakeStore())
        core.money = 0
        while not core.is_finished():
            core.update()
        self.assertEqual(prize_for_rank(core.player_rank(), RACING_RANK), core.money)

    def test_click_on_join_button_respects_the_fee(self):
        """FR1.3 クリックでも、足りなければ参加せず、足りれば参加費を払って参加する"""
        core = GameCore(store=FakeStore())
        x, y, w, h = join_button(1)
        core.click(x + w // 2, y + h // 2)
        self.assertEqual(STATE_WAITING, core.state)
        core.money = entry_fee(1)
        core.click(x + w // 2, y + h // 2)
        self.assertEqual(STATE_START, core.state)
        self.assertEqual(0, core.money)


NO_FIRST = [False, False, False]  # 1 位の記録なし（ランクの数）


class FakeStore:
    """GameCore に渡す、保存の入出力のテスト用の差し替え。
    load が返す値を指定でき、save の引数を記録する（save_result は save の戻り値）"""

    def __init__(self, loaded=None, save_result=True):
        self.loaded = loaded
        self.save_result = save_result
        self.saved = []
        self.cleared = 0  # clear が呼ばれた回数

    def load(self):
        return self.loaded

    def clear(self):
        self.cleared += 1

    def save(self, data):
        self.saved.append(data)
        return self.save_result


class TestSaveRestore(unittest.TestCase):
    """ID-009 u1: 起動時の復元と、レース終了時・改造成功時の保存"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()

    @staticmethod
    def finish_race(core):
        while not core.is_finished():
            core.update()

    def test_no_saved_data_starts_with_initial_values(self):
        """FR1.2 保存データが無い（load が None）とき、初期値で始まる"""
        core = GameCore(store=FakeStore(None))
        self.assertEqual(INITIAL_MONEY, core.money)
        self.assertEqual([1] * len(PART_LABELS), core.part_levels)

    def test_valid_saved_data_is_restored(self):
        """FR1.1 有効な保存データの所持金と部品の段階で始まる"""
        saved = to_save_data(1234, [3, 2, 5], [True, False, True])
        core = GameCore(store=FakeStore(saved))
        self.assertEqual(1234, core.money)
        self.assertEqual([3, 2, 5], core.part_levels)
        self.assertEqual(
            [True, False, True], [core.has_first_place(r) for r in range(3)]
        )

    @staticmethod
    def winning_performances():
        """プレイヤーが必ず 1 位になる性能（COM は遅い）"""
        slow = [CarPerformance(1, 1, 0)] * LANE_COUNT
        slow[PLAYER_LANE] = CarPerformance(20, 20, 0)
        return tuple(slow)

    def test_first_place_is_saved_at_race_end(self):
        """ID-030 1 位になった結果の表示に入るとき、その 1 位の記録を含めて保存する"""
        store = FakeStore()
        core = racing_core(store=store, performances=self.winning_performances())
        store.saved.clear()
        self.finish_race(core)
        self.assertEqual(1, core.player_rank())
        self.assertEqual(
            [i == RACING_RANK for i in range(3)], store.saved[-1]["first_places"]
        )

    def test_first_place_record_survives_restart(self):
        """ID-030 保存したデータで GameCore を作り直すと、星の記録が復元される"""
        store = FakeStore()
        core = racing_core(store=store, performances=self.winning_performances())
        self.finish_race(core)
        restarted = GameCore(store=FakeStore(store.saved[-1]))
        self.assertTrue(restarted.has_first_place(RACING_RANK))
        self.assertFalse(restarted.has_first_place(RACING_RANK + 1))

    def test_old_format_saved_data_is_initialized(self):
        """ID-030 1 位の記録が無い古い形式の保存データは、初期値で始める（星なし）"""
        core = GameCore(store=FakeStore({"money": 5000, "part_levels": [3, 3, 3]}))
        self.assertEqual(INITIAL_MONEY, core.money)
        self.assertEqual([1] * len(PART_LABELS), core.part_levels)
        self.assertEqual(NO_FIRST, [core.has_first_place(r) for r in range(3)])

    def test_restored_levels_affect_performance(self):
        """FR1.3 復元した部品の段階は、改造したときと同じ性能になる"""
        restored = GameCore(store=FakeStore(to_save_data(0, [2, 1, 1], NO_FIRST)))
        upgraded = GameCore(store=FakeStore(None))
        upgraded.upgrade(PART_ENGINE)
        join_paying(restored, RACING_RANK)
        join_paying(upgraded, RACING_RANK)
        self.assertEqual(
            upgraded.performance(PLAYER_LANE), restored.performance(PLAYER_LANE)
        )

    def test_invalid_saved_data_starts_with_initial_values(self):
        """FR1.2 不正な保存データ（所持金が負、段階が範囲外、個数違い、辞書でない）は初期値で始まる"""
        invalid = [
            {"money": -1, "part_levels": [1, 1, 1], "first_places": NO_FIRST},
            {
                "money": 100,
                "part_levels": [1, MAX_LEVEL + 1, 1],
                "first_places": NO_FIRST,
            },
            {"money": 100, "part_levels": [1, 1], "first_places": NO_FIRST},
            {"money": 100, "part_levels": [1, 1, 1]},  # 1 位の記録が無い古い形式
            {"part_levels": [1, 1, 1], "first_places": NO_FIRST},
            "broken",
        ]
        for data in invalid:
            with self.subTest(data=data):
                core = GameCore(store=FakeStore(data))
                self.assertEqual(INITIAL_MONEY, core.money)
                self.assertEqual([1] * len(PART_LABELS), core.part_levels)

    def test_nothing_is_saved_at_startup(self):
        """起動しただけでは保存しない"""
        store = FakeStore(to_save_data(500, [2, 2, 2], NO_FIRST))
        GameCore(store=store)
        self.assertEqual([], store.saved)

    def test_race_end_saves_once_with_prize_added(self):
        """FR2 全車ゴールで賞金を加算した直後に 1 回保存し、結果の表示中は再保存しない"""
        store = FakeStore()
        core = racing_core(store=store)
        store.saved.clear()  # 参加時の保存（FR3.1）は、ここでは数えない
        self.finish_race(core)
        expected = to_save_data(
            core.money,
            core.part_levels,
            [core.has_first_place(r) for r in range(len(RANKS))],
        )
        self.assertEqual([expected], store.saved)
        self.assertEqual(
            INITIAL_MONEY + prize_for_rank(core.player_rank(), RACING_RANK),
            store.saved[0]["money"],
        )
        for _ in range(10):  # 結果の表示中のフレーム
            core.update()
        self.assertEqual([expected], store.saved)

    def test_upgrade_success_saves(self):
        """FR3 改造に成功したとき、改造後の所持金と段階を保存する"""
        store = FakeStore()
        core = GameCore(store=store)
        self.assertTrue(core.upgrade(PART_BODY))
        expected_money = INITIAL_MONEY - upgrade_cost_for_level(1)
        self.assertEqual(
            [to_save_data(expected_money, [1, 2, 1], NO_FIRST)], store.saved
        )

    def test_upgrade_failure_does_not_save(self):
        """FR3 改造できないとき（所持金の不足、上限、待機以外）は保存しない"""
        store = FakeStore()
        poor = GameCore(store=store)
        poor.money = 0
        self.assertFalse(poor.upgrade(PART_ENGINE))
        maxed = GameCore(store=store)
        maxed.money = 10**6
        maxed.part_levels[PART_ENGINE] = MAX_LEVEL
        self.assertFalse(maxed.upgrade(PART_ENGINE))
        racing = racing_core(store=store)
        store.saved.clear()  # 参加時の保存は、ここでは数えない
        self.assertFalse(racing.upgrade(PART_ENGINE))
        self.assertEqual([], store.saved)

    def test_save_failure_is_ignored_and_retried_next_time(self):
        """FR4 保存が False を返しても続き、次の保存のタイミングで再び保存する"""
        store = FakeStore(save_result=False)
        core = GameCore(store=store)
        core.money = 10**6  # 2 回分の費用がある
        self.assertTrue(core.upgrade(PART_ENGINE))
        self.assertTrue(core.upgrade(PART_ENGINE))
        self.assertEqual(2, len(store.saved))
        self.assertEqual([3, 1, 1], core.part_levels)

    def test_default_store_does_nothing_on_native(self):
        """NFR1 store を渡さない（ネイティブ実行）と、ファイルを読まず書かない"""
        with patch("builtins.open", side_effect=AssertionError("file access")):
            core = GameCore()
            self.assertTrue(core.upgrade(PART_ENGINE))
            racing = racing_core()
            self.finish_race(racing)
        self.assertEqual(INITIAL_MONEY, core.money + upgrade_cost_for_level(1))

    def test_round_trip_with_real_save_store(self):
        """保存したゲームを、新しい GameCore が実ファイルから復元する"""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "save.txt")
            first = GameCore(store=SaveStore(path, path, enabled=True))
            first.money = 10**6  # 2 回分の費用がある
            first.upgrade(PART_TIRE)
            first.upgrade(PART_TIRE)
            second = GameCore(store=SaveStore(path, path, enabled=True))
            self.assertEqual(first.money, second.money)
            self.assertEqual([1, 1, 3], second.part_levels)


class SequenceRng:
    """random() が、決めた値を順に返す（尽きたら最後の値を返し続ける）"""

    def __init__(self, *values):
        self.values = list(values)
        self.calls = 0

    def random(self):
        value = self.values[min(self.calls, len(self.values) - 1)]
        self.calls += 1
        return value


class TestSpeedDrop(unittest.TestCase):
    """ID-011 一定の確率で車の速度が落ちる（FR1〜FR4）"""

    def setUp(self):
        patcher = patch("src.main.PyxelView.create", return_value=TestView())
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_player_probability_falls_with_tire_level(self):
        """FR3 プレイヤーの確率は、タイヤ Lv1 で基準値、m（従来の Lv が 1 上がる段数）が 1 上がるごとに一定量下がる。Lv99 でも 0 にならない"""
        core = GameCore()
        for level in range(1, MAX_LEVEL + 1):
            core.part_levels = [1, 1, level]
            expected = PLAYER_DROP_BASE - DROP_PER_TIRE_LEVEL * effect_steps(
                level
            )  # Lv1 → 基準値、Lv99（m = 4）→ 基準値 - 4 段分（0.003）
            self.assertAlmostEqual(expected, core.drop_probability(PLAYER_LANE))
        self.assertAlmostEqual(0.003, core.drop_probability(PLAYER_LANE))

    def test_com_probability_depends_on_rank_not_on_tire(self):
        """FR3 COM の確率は、ランクごとの定数で、プレイヤーのタイヤ Lv で変わらない"""
        core = GameCore()
        for rank, expected in enumerate(COM_DROP_BY_RANK):
            core.rank = rank
            core.part_levels = [1, 1, 1]
            low = core.drop_probability(0)
            core.part_levels = [1, 1, MAX_LEVEL]
            self.assertEqual(expected, low)
            self.assertEqual(expected, core.drop_probability(0))

    def test_hit_scales_speed_by_ratio(self):
        """FR1.1 判定に当たると、現在の速度が DROP_RATIO 倍になる"""
        # 1 フレーム目は当たらず（0.99）、速度 1 に。2 フレーム目で当たり、加速 1 のあと × DROP_RATIO
        rng = SequenceRng(0.99, 0.0)
        core = racing_core(performances=steady(1, 10), drop_rng=rng, drop_scale=1)
        core.update()
        self.assertEqual(1, core.speed(0))
        core.update()
        self.assertAlmostEqual((1 + 1) * DROP_RATIO, core.speed(0))

    def test_miss_keeps_speed(self):
        """FR1.1 判定に当たらなければ、速度は加速のとおりに増える"""
        core = racing_core(
            performances=steady(1, 10), drop_rng=SequenceRng(0.99), drop_scale=1
        )
        for _ in range(3):
            core.update()
        self.assertEqual(3, core.speed(0))

    def test_speed_recovers_by_acceleration(self):
        """FR1.2 落ちた後は、加速に従って最高速度へ戻る"""
        top = 4
        # 1 フレームに 6 台分（レーン 0 から順）の乱数を使う。5 フレーム目のレーン 0 だけが当たる
        values = [0.99] * (LANE_COUNT * 4) + [0.0] + [0.99] * (LANE_COUNT - 1)
        core = racing_core(
            performances=steady(1, top), drop_rng=SequenceRng(*values), drop_scale=1
        )
        for _ in range(4):
            core.update()
        self.assertEqual(top, core.speed(0))
        core.update()  # 当たる。加速で最高速度のまま、その後 DROP_RATIO 倍になる
        dropped = top * DROP_RATIO
        self.assertAlmostEqual(dropped, core.speed(0))
        core.update()  # 次のフレームから、加速（1）ずつ戻る
        self.assertAlmostEqual(dropped + 1, core.speed(0))
        for _ in range(top):
            core.update()
        self.assertEqual(top, core.speed(0))

    def test_recovery_from_a_drop_takes_about_one_second(self):
        """FR1.2 最高速度から落ちた車が最高速度へ戻るまで、初期の性能の全車で約 0.6 秒（18 フレーム。
        落ち方 DROP_RATIO 0.7 は、元の 0.5 より小さい落ち方なので、戻りも短い）"""
        fps = 30
        for perf in CAR_PERFORMANCES:
            lost = perf.max_speed * (1 - DROP_RATIO)  # 落ちて失う速度
            frames = lost / perf.accel  # 加速で取り戻すまでのフレーム数
            self.assertGreaterEqual(frames, 0.5 * fps)
            self.assertLessEqual(frames, 0.7 * fps)

    def test_default_drops_two_to_three_times_per_race(self):
        """FR2・FR3 初期の状態（タイヤ Lv1 のプレイヤーと全ランクの COM）で、1 レース（約 450 フレーム）に平均 2〜3 回落ちる"""
        race_frames = (
            450  # 1 台がゴールするまでの、おおよそのフレーム数（ランクで 390〜530）
        )
        core = GameCore()
        expected = [core.drop_probability(PLAYER_LANE) * race_frames]
        for rank in range(len(RANKS)):
            core.rank = rank
            expected.append(core.drop_probability(0) * race_frames)
        for count in expected:  # 確率 × フレーム数 = 1 レースでの平均回数
            self.assertGreaterEqual(count, 2)
            self.assertLessEqual(count, 3)

    def test_no_check_before_racing(self):
        """FR1.3 スタート前（待機・スタート中）は判定しない"""
        rng = SequenceRng(0.0)
        core = GameCore(drop_rng=rng, drop_scale=1)
        join_paying(core, RACING_RANK)
        for _ in range(SIGNAL_INTERVAL * SIGNAL_COUNT - 1):
            core.update()
        self.assertEqual(0, rng.calls)

    def test_scale_zero_disables_drop(self):
        """FR4.1 drop_scale=0 なら、どんな乱数でも速度は落ちない"""
        core = racing_core(
            performances=steady(1, 10), drop_rng=SequenceRng(0.0), drop_scale=0
        )
        for _ in range(3):
            core.update()
        self.assertEqual(3, core.speed(0))

    def test_run_rng_sequence_is_unchanged(self):
        """NFR1 走行の乱数 rng の消費は、速度の低下の判定の結果に影響されない"""
        states = []
        for drop_value in (0.0, 0.99):  # 毎回当たる／毎回外れる
            run_rng = random.Random(7)
            core = racing_core(
                rng=run_rng,
                performances=steady(1, 10, 0.5),
                drop_rng=SequenceRng(drop_value),
                drop_scale=1,
            )
            for _ in range(5):
                core.update()
            states.append(run_rng.getstate())
        # ぶれの乱数は、速度が落ちたかどうかに依らず、同じ回数だけ消費される
        self.assertEqual(states[0], states[1])


def center(box):
    """枠 x, y, w, h の中央の位置"""
    x, y, w, h = box
    return (x + w // 2, y + h // 2)


class TestResetLogic(unittest.TestCase):
    """ID-028 u1: 待機中ならいつでもできるリセットと確認（要件 3.12）"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()
        self.addCleanup(self.patcher_view.stop)

    @staticmethod
    def waiting_core(store=None):
        """待機中（ランク選択のポップアップの表示中）の GameCore"""
        return GameCore(
            ranks=fixed_ranks(),
            shuffle_bases=False,
            store=store if store is not None else FakeStore(),
        )

    @staticmethod
    def result_core(rank, store=None):
        """rank で参加し、全車ゴールして結果を表示中の GameCore"""
        core = TestResetLogic.waiting_core(store)
        join_paying(core, rank)
        while not core.is_finished():
            core.update()
        return core

    def test_can_reset_whenever_waiting(self):
        """待機中は、所持金・段階にかかわらずリセットできる"""
        core = self.waiting_core()
        self.assertTrue(core.can_reset())
        core.money = 0
        self.assertTrue(core.can_reset())

    def test_cannot_reset_outside_waiting(self):
        """スタート・レース中・結果の表示中は、リセットできない（上級で 1 位でも）"""
        core = self.waiting_core()
        join_paying(core, 2)
        self.assertEqual(STATE_START, core.state)
        self.assertFalse(core.can_reset())
        while core.state != STATE_RACING:
            core.update()
        self.assertFalse(core.can_reset())
        while not core.is_finished():
            core.update()
        self.assertTrue(core.is_result_visible())
        self.assertFalse(core.can_reset())

    def test_reset_button_ignored_outside_waiting(self):
        """待機以外では、リセットボタンの位置を押しても確認は出ない"""
        core = self.waiting_core()
        join_paying(core, 0)
        core.click(*center(RESET_BUTTON))
        self.assertFalse(core.is_confirm_visible())
        self.assertEqual(STATE_START, core.state)
        while not core.is_finished():
            core.update()
        core.click(*center(RESET_BUTTON))
        self.assertFalse(core.is_confirm_visible())

    def test_reset_button_opens_confirm_while_waiting(self):
        """待機中のリセットボタンの押下で確認が出る。待機のままで、参加はしない"""
        core = self.waiting_core()
        self.assertFalse(core.is_confirm_visible())
        core.click(*center(RESET_BUTTON))
        self.assertTrue(core.is_confirm_visible())
        self.assertEqual(STATE_WAITING, core.state)

    def test_whole_image_rectangle_is_the_hit_area(self):
        """判定は、画像の大きさ（16x16）の四角形の内側全体（左上を含み、右下は含まない）"""
        x, y, w, h = RESET_BUTTON
        self.assertEqual((16, 16), (w, h))
        for pos in ((x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)):
            core = self.waiting_core()
            core.click(*pos)
            self.assertTrue(core.is_confirm_visible(), pos)
        for pos in ((x - 1, y), (x + w, y), (x, y - 1), (x, y + h)):
            core = self.waiting_core()
            core.click(*pos)
            self.assertFalse(core.is_confirm_visible(), pos)

    def test_yes_resets_to_initial_state_and_clears_store(self):
        """Yes で、初期状態に戻り、保存データを消去する"""
        store = FakeStore()
        core = self.waiting_core(store=store)
        core.money = 12345
        core.part_levels = [7] * len(PART_LABELS)
        core.click(*center(RESET_BUTTON))
        core.click(*center(CONFIRM_YES))
        self.assertEqual(INITIAL_MONEY, core.money)
        self.assertEqual([1] * len(PART_LABELS), core.part_levels)
        self.assertIsNone(core.rank)
        self.assertEqual(STATE_WAITING, core.state)
        self.assertFalse(core.is_confirm_visible())
        self.assertEqual(1, store.cleared)
        # ブラウザ版の保存先（localStorage）に古いデータを残さないよう、初期状態を保存し直す
        self.assertEqual(
            to_save_data(INITIAL_MONEY, [1] * len(PART_LABELS), NO_FIRST),
            store.saved[-1],
        )

    def test_no_closes_confirm_and_changes_nothing(self):
        """No で確認を閉じ、待機に戻る。状態も保存も変わらない"""
        store = FakeStore()
        core = self.waiting_core(store=store)
        core.money = 500
        money, levels = core.money, list(core.part_levels)
        saved = len(store.saved)
        core.click(*center(RESET_BUTTON))
        core.click(*center(CONFIRM_NO))
        self.assertFalse(core.is_confirm_visible())
        self.assertEqual(STATE_WAITING, core.state)
        self.assertEqual((money, levels), (core.money, core.part_levels))
        self.assertEqual(saved, len(store.saved))
        self.assertEqual(0, store.cleared)

    def test_confirm_ignores_other_taps(self):
        """確認の表示中は、参加ボタン・lv up ボタン・外側のタップでは何も起きない"""
        store = FakeStore()
        core = self.waiting_core(store=store)
        core.money = 100000
        core.click(*center(RESET_BUTTON))
        for pos in (
            (0, 0),
            center(join_button(0)),
            center(join_button(1)),
            center(lvup_button(0)),
            center(RESET_BUTTON),
        ):
            core.click(*pos)
            self.assertTrue(core.is_confirm_visible(), pos)
            self.assertEqual(STATE_WAITING, core.state, pos)
        self.assertEqual(100000, core.money)
        self.assertEqual(0, store.cleared)

    def test_confirm_buttons_inside_popup(self):
        """確認の枠は中段の内側にあり、Yes・No はその中で重ならない"""
        cx, cy, cw, ch = CONFIRM_POPUP
        self.assertTrue(MIDDLE_TIER[0] <= cy and cy + ch <= MIDDLE_TIER[1])
        for bx, by, bw, bh in (CONFIRM_YES, CONFIRM_NO):
            self.assertTrue(cx <= bx and bx + bw <= cx + cw)
            self.assertTrue(cy <= by and by + bh <= cy + ch)
        self.assertLessEqual(CONFIRM_YES[0] + CONFIRM_YES[2], CONFIRM_NO[0])

    def test_result_popup_has_no_reset_button(self):
        """上級で 1 位の結果でも、結果のポップアップの下側のボタンは廃止された（押すと待機に戻るだけ）"""
        core = self.result_core(2)
        core.click(RESULT_POPUP[0] + RESULT_POPUP[2] // 2, RESULT_POPUP[1] + 70)
        self.assertFalse(core.is_confirm_visible())
        self.assertEqual(STATE_WAITING, core.state)


class TestResetView(unittest.TestCase):
    """ID-028 u2: 左上の「×」の画像のリセットボタンと確認ポップアップの描画（要件 3.12、4.1）"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()
        self.addCleanup(self.patcher_view.stop)

    def draw(self, core):
        """core を描いたときの描画の呼び出しを空にしてから描く"""
        self.test_view.call_params.clear()
        self.test_view.colors.clear()
        core.draw()

    def texts(self, core):
        self.draw(core)
        return self.test_view.calls("draw_text")

    def test_reset_image_constants(self):
        """「×」の画像は 16x16、(56, 32) 起点。ボタンの枠は画像と同じ大きさ"""
        self.assertEqual((56, 32, 16, 16), RESET_IMAGE)
        self.assertEqual(RESET_IMAGE[2:], RESET_BUTTON[2:])

    def test_reset_image_drawn_in_every_state(self):
        """「×」の画像は、待機・スタート・レース中・結果のどの状態でも、ボタンの位置に描かれる"""
        core = TestResetLogic.waiting_core()
        bx, by = RESET_BUTTON[:2]
        expected = ("draw_image", bx, by, *RESET_IMAGE)
        self.draw(core)
        self.assertIn(expected[1:], self.test_view.calls("draw_image"))
        join_paying(core, 0)
        self.draw(core)
        self.assertIn(expected[1:], self.test_view.calls("draw_image"))
        while core.state != STATE_RACING:
            core.update()
        self.draw(core)
        self.assertIn(expected[1:], self.test_view.calls("draw_image"))
        while not core.is_finished():
            core.update()
        self.draw(core)
        self.assertIn(expected[1:], self.test_view.calls("draw_image"))

    def test_no_reset_text_anymore(self):
        """文字の「RESET」は、待機でも結果でも描かれない"""
        core = TestResetLogic.waiting_core()
        self.assertNotIn("RESET", [t for _, _, t in self.texts(core)])
        core = TestResetLogic.result_core(2)
        self.assertNotIn("RESET", [t for _, _, t in self.texts(core)])

    def test_reset_button_in_top_left_above_overview(self):
        """ボタンは画面の左上にあり、俯瞰図の上に収まり、シグナルの枠と重ならない"""
        bx, by, bw, bh = RESET_BUTTON
        self.assertTrue(0 <= bx and 0 <= by)
        self.assertLess(by + bh, OVERVIEW_Y - MARKER_SIZE)
        sx = SIGNAL_BOX[0]
        self.assertLess(bx + bw, sx)

    def test_reset_button_dim_unless_waiting(self):
        """押せるのは待機中だけなので、待機以外は枠を暗い色で描く"""
        core = TestResetLogic.waiting_core()
        self.draw(core)
        colors = {
            c[1:]: col
            for c, col in zip(self.test_view.call_params, self.test_view.colors)
            if c[0] == "draw_rectb"
        }
        self.assertEqual(COL_LINE, colors[RESET_BUTTON])
        join_paying(core, 0)
        self.draw(core)
        colors = {
            c[1:]: col
            for c, col in zip(self.test_view.call_params, self.test_view.colors)
            if c[0] == "draw_rectb"
        }
        self.assertEqual(COL_DISABLED, colors[RESET_BUTTON])

    def test_confirm_drawn_only_while_confirming(self):
        """確認の表示中だけ、really?・YES・NO が描かれる。No で閉じると消える"""
        core = TestResetLogic.waiting_core()

        def shown():
            return [t for _, _, t in self.texts(core)]

        for word in ("really?", "YES", "NO"):
            self.assertNotIn(word, shown())
        core.click(*center(RESET_BUTTON))
        for word in ("really?", "YES", "NO"):
            self.assertIn(word, shown())
        core.click(*center(CONFIRM_NO))
        for word in ("really?", "YES", "NO"):
            self.assertNotIn(word, shown())

    def test_confirm_frames_drawn_over_the_rank_popup(self):
        """確認の枠と Yes・No の枠は、ランク選択のポップアップの後に重ねて描かれる"""
        core = TestResetLogic.waiting_core()
        core.click(*center(RESET_BUTTON))
        self.draw(core)
        frames = self.test_view.calls("draw_rectb")
        last_rank = max(i for i, f in enumerate(frames) if f == RANK_POPUP)
        for box in (CONFIRM_POPUP, CONFIRM_YES, CONFIRM_NO):
            self.assertGreater(frames.index(box), last_rank, box)

    def test_confirm_text_inside_frames_and_ascii(self):
        """確認の文字は ASCII で、確認の枠・ボタンの枠の中に収まり、中段に入る"""
        core = TestResetLogic.waiting_core()
        core.click(*center(RESET_BUTTON))
        texts = {t: (x, y) for x, y, t in self.texts(core)}
        for word, box in (
            ("really?", CONFIRM_POPUP),
            ("YES", CONFIRM_YES),
            ("NO", CONFIRM_NO),
        ):
            self.assertTrue(word.isascii())
            x, y = texts[word]
            x0, y0, x1, y1 = bounding_box(("draw_text", x, y, word))
            bx, by, bw, bh = box
            self.assertTrue(bx < x0 and x1 < bx + bw and by < y0 and y1 < by + bh, word)
            self.assertTrue(MIDDLE_TIER[0] <= y0 and y1 <= MIDDLE_TIER[1], word)


class TestTroubleState(unittest.TestCase):
    """ID-018 U1 車ごとの「速度が落ちた状態」（FR1.1〜FR1.3）"""

    def setUp(self):
        patcher = patch("src.main.PyxelView.create", return_value=TestView())
        patcher.start()
        self.addCleanup(patcher.stop)

    def hit_at(self, frame, top):
        """frame フレーム目（1 から数える）に、レーン 0 だけが当たる乱数の列を作る"""
        # 1 フレームに LANE_COUNT 台分（レーン 0 から順）の乱数を使う
        values = [0.99] * (LANE_COUNT * (frame - 1)) + [0.0] + [0.99] * (LANE_COUNT - 1)
        return racing_core(
            performances=steady(1, top),
            drop_rng=SequenceRng(*values),
            drop_scale=1,
        )

    def test_no_car_is_in_trouble_at_start(self):
        """FR1.1 判定に当たらない間は、加速中でも、どの車も落ちた状態ではない"""
        core = racing_core(performances=steady(1, 10))
        for _ in range(3):  # 最高速度に届く前の加速中
            core.update()
        for lane in range(LANE_COUNT):
            self.assertFalse(core.is_in_trouble(lane))

    def test_hit_starts_trouble_for_that_car_only(self):
        """FR1.1 判定に当たった車だけが、落ちた状態になる"""
        top = 4
        core = self.hit_at(5, top)
        for _ in range(5):
            core.update()
        self.assertTrue(core.is_in_trouble(0))
        for lane in range(1, LANE_COUNT):
            self.assertFalse(core.is_in_trouble(lane))

    def test_trouble_ends_when_speed_returns_to_top(self):
        """FR1.1 加速して最高速度へ戻ったフレームで、落ちた状態が終わる"""
        top = 4
        core = self.hit_at(5, top)
        for _ in range(5):
            core.update()
        dropped = top * DROP_RATIO
        frames = math.ceil(top - dropped)  # 加速 1 で最高速度まで戻るフレーム数
        for _ in range(frames - 1):
            core.update()
            self.assertTrue(core.is_in_trouble(0))
        core.update()
        self.assertEqual(top, core.speed(0))
        self.assertFalse(core.is_in_trouble(0))

    def test_reset_race_clears_trouble(self):
        """FR1.2 新しいレースの初期化で、全車の状態が落ちていないに戻る"""
        core = self.hit_at(5, 4)
        for _ in range(5):
            core.update()
        self.assertTrue(core.is_in_trouble(0))
        core._reset_race()  # pylint: disable=protected-access
        for lane in range(LANE_COUNT):
            self.assertFalse(core.is_in_trouble(lane))

    def test_draw_count_of_drop_rng_is_unchanged(self):
        """FR1.3 抽選は、1 フレームに 1 台 1 回のまま（旗の追加で増減しない）"""
        rng = SequenceRng(0.0)  # 毎回当たる
        core = racing_core(performances=steady(1, 10), drop_rng=rng, drop_scale=1)
        frames = 4
        for _ in range(frames):
            core.update()
        self.assertEqual(LANE_COUNT * frames, rng.calls)


class TestTroubleIcon(unittest.TestCase):
    """ID-018 U2 速度が落ちた車の上のトラブルアイコン（FR2.1〜FR2.4、FR3.1、NFR1、NFR3）"""

    ICON_SOURCE = (40, 16, 16, 16)  # images.pyxres の画像 0 の (u, v, w, h)（3.13）
    ICON_ANCHOR = (7, 15)  # アイコンの中の、車体の中央に重ねる点（3.13）

    def setUp(self):
        self.view = TestView()
        patcher = patch("src.main.PyxelView.create", return_value=self.view)
        patcher.start()
        self.addCleanup(patcher.stop)

    def core_in_trouble(self):
        """5 フレーム目に、レーン 0 だけが速度が落ちた状態になった、レース中の GameCore"""
        values = [0.99] * (LANE_COUNT * 4) + [0.0] + [0.99] * (LANE_COUNT - 1)
        core = racing_core(
            performances=steady(1, 4), drop_rng=SequenceRng(*values), drop_scale=1
        )
        for _ in range(5):
            core.update()
        return core

    def car_rects(self):
        """描画された車（CAR_W x CAR_H の矩形）の (x, y) を、レーン 0 から順に返す"""
        return [(x, y) for (x, y, _, _), _ in car_images(self.view)]

    def icon_images(self):
        """描画されたトラブルのアイコン（ICON_SOURCE）の (x, y, u, v, w, h)"""
        return [
            args
            for args in self.view.calls("draw_image")
            if args[2:] == self.ICON_SOURCE[0:4]
        ]

    def draw(self, core):
        self.view.call_params.clear()
        self.view.colors.clear()
        core.draw()

    def test_icon_drawn_over_car_in_trouble(self):
        """FR2.1, FR2.2 速度が落ちた車の上に、アイコンの (7, 15) が車体の中央に重なる位置で描く"""
        core = self.core_in_trouble()
        self.draw(core)
        car_x, car_y = self.car_rects()[0]
        center_x, center_y = car_x + CAR_W // 2, car_y + CAR_H // 2  # 車体の中央
        anchor_x, anchor_y = self.ICON_ANCHOR
        expected = (center_x - anchor_x, center_y - anchor_y) + self.ICON_SOURCE
        self.assertEqual([expected], self.icon_images())

    def test_icon_drawn_after_car_image(self):
        """FR2 アイコンは、車の画像より後に描く（車に隠れない）"""
        core = self.core_in_trouble()
        self.draw(core)
        kinds = [
            "icon" if c[3:] == self.ICON_SOURCE else "car"
            for c in self.view.call_params
            if c[0] == "draw_image" and c[3:] in (self.ICON_SOURCE, CAR_IMAGE)
        ]
        self.assertEqual("icon", kinds[-1])
        self.assertEqual(LANE_COUNT, kinds.count("car"))

    def test_no_icon_when_no_car_in_trouble(self):
        """FR2.3 どの車も落ちていなければ、アイコンは描かない"""
        core = racing_core(performances=steady(1, 4))
        core.update()
        self.draw(core)
        self.assertEqual([], self.icon_images())

    def test_icon_disappears_when_trouble_ends(self):
        """FR2.3 状態が終わったフレームから、アイコンを描かない"""
        core = self.core_in_trouble()
        while core.is_in_trouble(0):
            core.update()
        self.draw(core)
        self.assertEqual([], self.icon_images())

    def test_icon_drawn_in_result_state(self):
        """FR2.4 結果の表示中も、状態が続いている車にはアイコンを描く"""
        core = self.core_in_trouble()
        core.state = STATE_RESULT
        self.draw(core)
        self.assertEqual(1, len(self.icon_images()))

    def test_icon_stays_inside_middle_tier_for_every_lane(self):
        """NFR3 どのレーンの車でも、アイコンは中段に収まる"""
        core = racing_core(performances=steady(1, 4))
        core._in_trouble = [True] * LANE_COUNT  # pylint: disable=protected-access
        self.draw(core)
        images = [
            c
            for c in self.view.call_params
            if c[0] == "draw_image" and c[3:] == (40, 16, 16, 16)
        ]
        self.assertEqual(LANE_COUNT, len(images))
        for drawn in images:
            _, y0, _, y1 = bounding_box(drawn)
            self.assertTrue(MIDDLE_TIER[0] <= y0 and y1 <= MIDDLE_TIER[1], drawn)

    def test_pyxel_view_draws_image_with_blt(self):
        """FR3.1 PyxelView は、画像 0 を、黒（0）を透明色にして blt で描く"""
        fake_pyxel = MagicMock()
        with patch.dict("sys.modules", {"pyxel": fake_pyxel}):
            PyxelView().draw_image(10, 20, 40, 16, 16, 16)
        fake_pyxel.blt.assert_called_once_with(10, 20, 0, 40, 16, 16, 16, 0)

    def test_app_loads_images_resource(self):
        """FR3.1 App の初期化で、images.pyxres を読み込む"""
        fake_pyxel = MagicMock()
        with patch.dict("sys.modules", {"pyxel": fake_pyxel}):
            App()
        fake_pyxel.load.assert_called_once_with("images.pyxres")

    def test_app_shows_mouse_cursor(self):
        """PC でプレイしたときにマウスカーソルが見えるよう、App の初期化で、init の後、run の前に、マウスを有効にする"""
        fake_pyxel = MagicMock()
        with patch.dict("sys.modules", {"pyxel": fake_pyxel}):
            App()
        fake_pyxel.mouse.assert_called_once_with(True)
        names = [c[0] for c in fake_pyxel.method_calls]
        self.assertLess(names.index("init"), names.index("mouse"))
        self.assertLess(names.index("mouse"), names.index("run"))


class TestRecolorImage(unittest.TestCase):
    """u1-recolor-image: 画像の灰色を、指定した色に置き換えて描く"""

    def draw_with_fake_pyxel(self, *args, **kwargs):
        fake_pyxel = MagicMock()
        with patch.dict("sys.modules", {"pyxel": fake_pyxel}):
            PyxelView().draw_image(*args, **kwargs)
        return fake_pyxel

    def test_car_image_constants(self):
        """FR1.1, FR1.2 車の画像は (12, 17) の 24x14 で、置き換える灰色は 13"""
        self.assertEqual((12, 17, CAR_W, CAR_H), CAR_IMAGE)
        self.assertEqual(13, CAR_IMAGE_GREY)

    def test_no_palette_change_without_recolor(self):
        """FR1.2 recolor がなければ、色の置き換えをしない"""
        fake_pyxel = self.draw_with_fake_pyxel(10, 20, 40, 16, 16, 16)
        fake_pyxel.pal.assert_not_called()

    def test_recolor_swaps_color_around_blt(self):
        """FR1.2, FR1.4 recolor があれば、pal(前, 後) → blt → pal() の順に呼ぶ"""
        fake_pyxel = self.draw_with_fake_pyxel(
            10, 20, 12, 17, 24, 14, recolor=(CAR_IMAGE_GREY, 8)
        )
        self.assertEqual(
            [
                mock_call.pal(CAR_IMAGE_GREY, 8),
                mock_call.blt(10, 20, 0, 12, 17, 24, 14, 0),
                mock_call.pal(),
            ],
            fake_pyxel.method_calls,
        )

    def test_test_view_records_recolor(self):
        """NFR1 TestView は、recolor を色の欄に記録する"""
        view = TestView()
        view.draw_image(1, 2, 3, 4, 5, 6, recolor=(13, 8))
        view.draw_image(1, 2, 3, 4, 5, 6)
        self.assertEqual(
            [((1, 2, 3, 4, 5, 6), (13, 8)), ((1, 2, 3, 4, 5, 6), None)],
            view.calls_with_color("draw_image"),
        )

    def test_null_view_accepts_recolor(self):
        """NFR1 balance_sim の _NullView は、recolor つきの呼び出しでも動く"""
        # pylint: disable-next=import-outside-toplevel,protected-access
        from tools.balance_sim import _NullView

        _NullView().draw_image(1, 2, 3, 4, 5, 6, recolor=(13, 8))


if __name__ == "__main__":
    unittest.main()


class TestStarForFirstPlace(unittest.TestCase):
    """ID-029: 各ランクで 1 位を獲得したら、ランク選択のポップアップのトロフィーの左横に星を表示する（要件 3.14）"""

    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.patcher_view.start()
        self.addCleanup(self.patcher_view.stop)

    @staticmethod
    def core_with(player_speed):
        """プレイヤー（レーン PLAYER_LANE）の最高速度が player_speed で、COM は全車 5 の GameCore"""
        speeds = [5] * LANE_COUNT
        speeds[PLAYER_LANE] = player_speed
        return GameCore(
            ranks=fixed_ranks(),
            shuffle_bases=False,
            drop_scale=0,
            store=FakeStore(),
            performances=tuple(CarPerformance(m, m, 0) for m in speeds),
        )

    @staticmethod
    def race(core, rank):
        """rank に参加し、全車ゴールして待機に戻る"""
        join_paying(core, rank)
        while not core.is_finished():
            core.update()
        core.click(*center(RESULT_POPUP))
        assert core.state == STATE_WAITING

    def stars(self, core):
        """待機中の描画で、星の画像を描いた (x, y) を描いた順に返す"""
        self.test_view.call_params.clear()
        core.draw()
        return [
            (x, y)
            for x, y, u, v, w, h in self.test_view.calls("draw_image")
            if (u, v, w, h) == STAR_IMAGE
        ]

    def test_star_image_source(self):
        """星は、画像 0 の (72, 32) の 16x16"""
        self.assertEqual((72, 32, 16, 16), STAR_IMAGE)

    def test_no_star_at_start(self):
        """記録の無いうちは、星を表示しない"""
        self.assertEqual([], self.stars(self.core_with(1)))

    def test_star_left_of_trophy_after_first_place(self):
        """初級で 1 位になると、初級の行のトロフィーの左横に、隙間なく星が付く（他のランクには付かない）"""
        core = self.core_with(9)
        self.race(core, 0)
        self.assertTrue(core.has_first_place(0))
        px = RANK_POPUP[0]
        by = join_button(0)[1]
        self.assertEqual([(px + RANK_TROPHY_X - STAR_IMAGE[2], by)], self.stars(core))

    def test_stars_are_independent_per_rank(self):
        """ランクごとに独立している（中級だけ 1 位なら、中級の行にだけ付く）"""
        core = self.core_with(9)
        self.race(core, 1)
        self.assertEqual(
            [False, True, False], [core.has_first_place(r) for r in range(3)]
        )
        self.assertEqual([join_button(1)[1]], [y for _, y in self.stars(core)])

    def test_star_stays_after_a_loss(self):
        """同じランクで次に 1 位以外になっても、星は消えない"""
        core = self.core_with(9)
        self.race(core, 0)
        fast = [CarPerformance(20, 20, 0)] * LANE_COUNT
        fast[PLAYER_LANE] = CarPerformance(1, 1, 0)
        core._performances = tuple(fast)  # pylint: disable=protected-access
        self.race(core, 0)
        self.assertTrue(core.has_first_place(0))
        self.assertEqual(1, len(self.stars(core)))

    def test_no_star_without_first_place(self):
        """1 位以外では記録されない"""
        core = self.core_with(1)
        self.race(core, 0)
        self.assertFalse(core.has_first_place(0))
        self.assertEqual([], self.stars(core))

    def test_reset_clears_stars(self):
        """リセットで星が消える"""
        core = self.core_with(9)
        self.race(core, 0)
        core.click(*center(RESET_BUTTON))
        core.click(*center(CONFIRM_YES))
        self.assertEqual([False] * 3, [core.has_first_place(r) for r in range(3)])
        self.assertEqual([], self.stars(core))
