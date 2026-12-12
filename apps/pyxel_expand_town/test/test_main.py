import math
import sys
import unittest
from fractions import Fraction
from unittest.mock import MagicMock, patch
from src import main as game
from src.main import IView, GameCore


class TestView(IView):
    def __init__(self):
        self.call_params = []
        self.pressed = False
        self.position = (0, 0)

    def mouse_pressed(self):
        return self.pressed

    def mouse_position(self):
        return self.position

    def draw_frame(self, x, y, w, h, color):
        self.call_params.append(("draw_frame", x, y, w, h, color))

    def draw_glyph(self, x, y, u, v, ink=None):
        # 色を指定したときだけ、末尾に色を記録する（指定しない呼び出しの形は変えない）
        self.call_params.append(
            ("draw_glyph", x, y, u, v, *(() if ink is None else (ink,)))
        )

    def draw_icon(self, x, y, u, v, ink=None):
        self.call_params.append(
            ("draw_icon", x, y, u, v, *(() if ink is None else (ink,)))
        )

    def draw_image(self, x, y, u, v, ink=None):
        # 色を指定したときだけ、末尾に色を記録する（指定しない呼び出しの形は変えない）
        self.call_params.append(
            ("draw_image", x, y, u, v, *(() if ink is None else (ink,)))
        )

    def draw_rect(self, x, y, w, h, color):
        self.call_params.append(("draw_rect", x, y, w, h, color))

    def get_call_params(self):
        return self.call_params

    def images_at(self, x, y):
        """指定した画面座標に描かれた画像の (u, v) の一覧"""
        return [
            (c[3], c[4])
            for c in self.call_params
            if c[0] in ("draw_image", "draw_icon") and (c[1], c[2]) == (x, y)
        ]

    def background_at(self, x, y):
        """指定した画面座標のマスに塗られた背景色（無ければ None）"""
        colors = [
            c[5]
            for c in self.call_params
            if c[0] == "draw_rect" and (c[1], c[2]) == (x, y)
        ]
        return colors[-1] if colors else None


def supply(core, stars=None, power=None):
    """テストの前提として、残高を指定の値にする"""
    if stars is not None:
        core._stars = stars  # pylint: disable=W0212
    if power is not None:
        core._power = power  # pylint: disable=W0212


class TestParent(unittest.TestCase):
    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.mock_view = self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()


class TestGameCore(TestParent):
    def draw_all(self):
        core = GameCore(choice=first_choice)
        core.draw()
        return self.test_view

    def test_draw_map_cells(self):
        """マップの全マスを、フィールドの原点から 16 ごとに描くこと（FR2.1, FR3.1, FR3.2）"""
        view = self.draw_all()
        for row in range(game.ROWS):
            for col in range(game.COLS):
                x = game.FIELD_X + col * game.CELL  # 6 + col * 16
                y = game.TOP_BAR + row * game.CELL  # 28 + row * 16
                if (col, row) == (4, 4):
                    expected = []  # 中央は空き地（画像を描かず、背景色だけ）
                else:
                    expected = [game.FOREST_IMAGES[0]]
                self.assertEqual(expected, view.images_at(x, y), (col, row))

    def test_field_background_colors(self):
        """森も空き地も紺（パレットの 1）の背景で統一し、森は背景を画像より先に塗ること"""
        view = self.draw_all()
        forest = (game.FIELD_X, game.TOP_BAR)  # (0, 0) のマス
        empty = (game.FIELD_X + 4 * game.CELL, game.TOP_BAR + 4 * game.CELL)  # 中央
        self.assertEqual(1, view.background_at(*forest))  # 紺
        self.assertEqual(1, view.background_at(*empty))  # 紺（森と同じ）
        calls = view.get_call_params()
        for x, y in (forest,):
            rect = next(i for i, c in enumerate(calls) if c[:3] == ("draw_rect", x, y))
            image = next(
                i for i, c in enumerate(calls) if c[:3] == ("draw_image", x, y)
            )
            self.assertLess(rect, image)

    def test_draw_is_inside_screen(self):
        """描く画像が全て画面（150 x 200）に収まること（FR2.2）"""
        view = self.draw_all()
        for name, x, y, *_ in view.get_call_params():
            if name == "draw_image":
                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)
                self.assertLessEqual(x + game.CELL, game.SCREEN_W)
                self.assertLessEqual(y + game.CELL, game.SCREEN_H)

    def test_draw_stars_and_power(self):
        """上端の帯に、星と力のアイコンと整数の値を描くこと（FR4.1, FR4.2）"""
        view = self.draw_all()
        calls = view.get_call_params()
        star_x = game.HUD_X
        power_x = game.HUD_X + game.HUD_BLOCK_W
        self.assertIn(("draw_icon", star_x, 4, 80, 200), calls)  # 星のアイコン
        self.assertIn(
            ("draw_icon", power_x, 4, 96, 200), calls
        )  # 力（ハート）のアイコン
        # 数字は images.pyxres の文字（80 + (code % 16) * 8, 32 + ((code - 0x20) // 16) * 8）
        zero = (80 + (0x30 % 16) * 8, 32 + (0x30 - 0x20) // 16 * 8)  # (80, 40)
        self.assertEqual((80, 40), zero)
        self.assertEqual(1, game.INITIAL_POWER)
        star_digit_x = star_x + game.HUD_NUMBER_DX
        power_digit_x = power_x + game.HUD_NUMBER_DX
        self.assertIn(("draw_glyph", star_digit_x, 9, zero[0], zero[1]), calls)  # 星 0
        self.assertIn(
            ("draw_glyph", power_digit_x, 9, zero[0] + 8, zero[1]), calls
        )  # 力 1
        self.assertEqual([], [c for c in calls if c[0] == "draw_text"])

    def test_star_and_power_blocks_have_same_width(self):
        """星の横と力の横の数字の空間を同じ幅にすること（ブロックの幅 64 で並べる）"""
        view = self.draw_all()
        icons = [c for c in view.get_call_params() if c[0] == "draw_icon" and c[2] == 4]
        digits = [c for c in view.get_call_params() if c[0] == "draw_glyph"]
        star_x, power_x = icons[0][1], icons[1][1]
        star_digit_x, power_digit_x = digits[0][1], digits[1][1]
        self.assertEqual(power_x - star_x, 64)  # ブロックの幅
        self.assertEqual(
            star_digit_x - star_x, power_digit_x - power_x
        )  # アイコンから数字まで
        # 数字の空間（アイコンの右から次のブロックの左まで）も、同じ幅
        self.assertEqual(power_x - (star_x + game.CELL), 64 - game.CELL)

    def test_draw_buttons(self):
        """下端の帯に、伐採・家・店のボタンをアイコンだけで横に並べること（FR5.1, FR5.2）"""
        view = self.draw_all()
        calls = view.get_call_params()
        y = game.TOP_BAR + game.ROWS * game.CELL + 8  # 下端の帯の上端 + 8 = 176
        slot = game.SCREEN_W // 3  # 50
        icons = [(144, 200), (112, 200), (128, 200)]  # 斧、家、店
        for index, (u, v) in enumerate(icons):
            x = slot * index + (slot - game.CELL) // 2  # 17, 67, 117
            self.assertIn(("draw_icon", x, y, u, v), calls)
            self.assertEqual([(u, v)], view.images_at(x, y))
        self.assertEqual(
            [],
            [
                c
                for c in calls
                if c[0] == "draw_text" and c[2] >= game.SCREEN_H - game.BOTTOM_BAR
            ],
        )


class TestPyxelView(unittest.TestCase):
    def test_draw_image_uses_color_1_as_transparent(self):
        """画像の透過色は 0 ではなく 1 であること"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_image(10, 20, 80, 200)
        # blt(x, y, img, u, v, w, h, colkey)
        fake.blt.assert_called_once_with(10, 20, 0, 80, 200, 16, 16, 1)


class TestImageRecolor(unittest.TestCase):
    def test_draw_image_with_ink_recolors_white_and_restores(self):
        """色を指定した画像は、白（7）をその色に置き換えて描き、描いた後に元へ戻すこと（FR1、FR3）"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_image(10, 20, 80, 184, 12)
        self.assertEqual(
            [
                ("pal", (7, 12)),  # 店の画像の白（7）を薄い青（12）にする
                ("blt", (10, 20, 0, 80, 184, 16, 16, 1)),
                ("pal", ()),  # 置き換えを元に戻す
            ],
            [(c[0], c[1]) for c in fake.method_calls],
        )

    def test_draw_image_without_ink_does_not_touch_palette(self):
        """色を指定しない画像（家・森）は、色を置き換えずに描くこと（FR2）"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_image(10, 20, 80, 168)
        self.assertEqual(["blt"], [c[0] for c in fake.method_calls])

    def test_shop_is_drawn_light_blue_and_house_and_forest_are_not(self):
        """店のマスだけ、画像を薄い青（12）で描くこと。家と森は色を指定しない（FR1、FR2）"""
        test_view = TestView()
        with patch("src.main.PyxelView.create", return_value=test_view):
            core = GameCore(choice=first_choice)
            game_map = core._map  # pylint: disable=W0212
            for col in (3, 5):  # 建設先は空き地でなければならないため、先に伐採する
                game_map.clear(col, 4)
            game_map.build(3, 4, "house")
            game_map.build(5, 4, "shop")
            core.draw()
        calls = test_view.get_call_params()
        house_x = game.FIELD_X + 3 * game.CELL
        shop_x = game.FIELD_X + 5 * game.CELL
        y = game.TOP_BAR + 4 * game.CELL
        forest_xy = (game.FIELD_X, game.TOP_BAR)
        self.assertIn(("draw_image", shop_x, y, *game.SHOP_IMAGES[0], 12), calls)
        self.assertIn(("draw_image", house_x, y, *game.HOUSE_IMAGES[0]), calls)
        self.assertIn(("draw_image", *forest_xy, *game.FOREST_IMAGES[0]), calls)


class TestGlyph(unittest.TestCase):
    def test_draw_glyph(self):
        """文字は 8 x 8 の画像として、透過色 1、黒の文字を紺に置き換えて描くこと"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_glyph(24, 8, 88, 40)
        self.assertEqual(
            [
                ("pal", (0, 1)),  # 文字は黒（0）で描かれているため、紺（1）にする
                ("blt", (24, 8, 0, 88, 40, 8, 8, 1)),
                ("pal", ()),  # 置き換えを元に戻す
            ],
            [(c[0], c[1]) for c in fake.method_calls],
        )

    def test_draw_number_with_multiple_digits(self):
        """複数桁の数字は、8 ごとに横へ並べること"""
        test_view = TestView()
        with patch("src.main.PyxelView.create", return_value=test_view):
            core = GameCore(choice=first_choice)
            core.draw_number(10, 20, 12)
        glyphs = test_view.get_call_params()
        self.assertEqual(
            [("draw_glyph", 10, 20, 88, 40), ("draw_glyph", 18, 20, 96, 40)], glyphs
        )


class TestIcon(unittest.TestCase):
    def test_draw_icon_recolors_white_to_navy(self):
        """UI のアイコンは、白（7）を紺（1）に置き換えて、透過色 1 で描くこと"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_icon(4, 4, 80, 200)
        self.assertEqual(
            [
                ("pal", (7, 1)),
                ("blt", (4, 4, 0, 80, 200, 16, 16, 1)),
                ("pal", ()),
            ],
            [(c[0], c[1]) for c in fake.method_calls],
        )


class TestPyxelViewRect(unittest.TestCase):
    def test_draw_rect(self):
        """draw_rect は pyxel.rect を呼ぶこと"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_rect(1, 2, 16, 16, 15)
        fake.rect.assert_called_once_with(1, 2, 16, 16, 15)


class TestAppDraw(unittest.TestCase):
    def test_screen_background_is_gray(self):
        """画面の背景を、パレットの 13（灰色）で塗ること"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            with patch("src.main.PyxelView.create", return_value=TestView()):
                game.App()
                draw = fake.run.call_args[0][1]
                draw()
        fake.cls.assert_called_once_with(13)


class TestApp(unittest.TestCase):
    def test_init_screen_and_images(self):
        """画面を 150 x 200 で初期化し、画像を読み込むこと（FR1.1, FR1.2）"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.App()
        args = fake.init.call_args[0]
        self.assertEqual((150, 200), args[:2])
        fake.mouse.assert_called_once_with(True)  # マウスカーソルを有効にする
        self.assertEqual(1, fake.load.call_count)
        self.assertTrue(fake.load.call_args[0][0].endswith("images.pyxres"))


class TestButtonActivation(TestParent):
    """下端のボタンの活性化（FR1.1 から FR1.4、FR5.1）"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)

    def press(self, x, y):
        """マウスの左ボタンを (x, y) で 1 回押して、1 フレーム進める"""
        self.test_view.pressed = True
        self.test_view.position = (x, y)
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def press_button(self, index):
        x, y, w, h = self.core.button_rect(index)
        self.press(x + w // 2, y + h // 2)

    def frames(self):
        self.test_view.call_params.clear()
        self.core.draw()
        return [c for c in self.test_view.get_call_params() if c[0] == "draw_frame"]

    def test_no_button_is_active_at_start(self):
        """最初は、どのボタンも活性ではなく、枠も描かない"""
        self.assertIsNone(self.core.active_button)
        self.assertEqual([], self.frames())

    def test_button_rect_surrounds_icon(self):
        """ボタンの領域は、アイコン（16 x 16）の周囲に余白 4 を取った矩形であること（FR1.4）"""
        y = game.TOP_BAR + game.ROWS * game.CELL + 8  # 176（アイコンの上端）
        slot = game.SCREEN_W // 3  # 50
        for index in range(3):
            icon_x = slot * index + (slot - game.CELL) // 2  # 17, 67, 117
            size = game.CELL + 2 * 4  # 24
            self.assertEqual(
                (icon_x - 4, y - 4, size, size), self.core.button_rect(index)
            )

    def test_press_button_activates_it(self):
        """ボタンを押すと、そのボタンが活性化すること（FR1.1）"""
        for index in range(3):
            core = GameCore(choice=first_choice)
            self.core = core
            self.press_button(index)
            self.assertEqual(index, core.active_button)

    def test_press_active_button_deactivates_it(self):
        """活性なボタンをもう一度押すと、解除されること（FR1.2）"""
        self.press_button(0)
        self.press_button(0)
        self.assertIsNone(self.core.active_button)

    def test_press_other_button_switches(self):
        """別のボタンを押すと、そちらに切り替わること（FR1.2）"""
        self.press_button(0)
        self.press_button(2)
        self.assertEqual(2, self.core.active_button)

    def test_press_outside_buttons_keeps_state(self):
        """ボタンの外（フィールド、上端の帯）を押しても、状態は変わらないこと（FR1.1）"""
        self.press_button(1)
        self.press(game.FIELD_X + 5, game.TOP_BAR + 5)  # フィールド
        self.press(10, 5)  # 上端の帯
        self.assertEqual(1, self.core.active_button)

    def test_button_rect_edges(self):
        """領域の左上の端は反応し、右の端の外（x + w）は反応しないこと（FR1.1）"""
        x, y, w, _ = self.core.button_rect(0)
        self.press(x + w, y)  # 外
        self.assertIsNone(self.core.active_button)
        self.press(x, y)  # 内（左上の端）
        self.assertEqual(0, self.core.active_button)

    def test_held_without_press_does_nothing(self):
        """押下が検出されないフレームでは、座標がボタンの上でも活性化しないこと（FR5.1）"""
        x, y, _, _ = self.core.button_rect(0)
        self.test_view.position = (x + 1, y + 1)
        self.core.update()
        self.assertIsNone(self.core.active_button)

    def test_active_button_has_red_frame(self):
        """活性なボタンだけ、領域を囲む白（7）の枠を描くこと（FR1.3）"""
        self.press_button(1)
        self.assertEqual([("draw_frame", *self.core.button_rect(1), 7)], self.frames())
        self.press_button(1)
        self.assertEqual([], self.frames())


class TestPyxelViewInput(unittest.TestCase):
    def test_mouse_pressed_uses_left_button(self):
        """押下は、マウスの左ボタンを押した瞬間（btnp）で取ること（FR5.1）"""
        fake = MagicMock()
        fake.btnp.return_value = True
        with patch.dict(sys.modules, {"pyxel": fake}):
            self.assertTrue(game.PyxelView().mouse_pressed())
        fake.btnp.assert_called_once_with(fake.MOUSE_BUTTON_LEFT)

    def test_mouse_position(self):
        """座標は、マウスの位置であること（FR5.1）"""
        fake = MagicMock()
        fake.mouse_x, fake.mouse_y = 12, 34
        with patch.dict(sys.modules, {"pyxel": fake}):
            self.assertEqual((12, 34), game.PyxelView().mouse_position())

    def test_draw_frame_draws_outline(self):
        """枠は、塗りつぶさない矩形の輪郭（rectb）で描くこと（FR1.3）"""
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_frame(1, 2, 24, 24, 8)
        fake.rectb.assert_called_once_with(1, 2, 24, 24, 8)


class TestCellSelection(TestParent):
    """マスの選択と選択枠（FR2.1 から FR2.3、FR4.1）"""

    SELECT_COLOR = 7  # 白

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)

    def press(self, x, y):
        self.test_view.pressed = True
        self.test_view.position = (x, y)
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def cell_origin(self, col, row):
        return (game.FIELD_X + col * game.CELL, game.TOP_BAR + row * game.CELL)

    def press_cell(self, col, row):
        x, y = self.cell_origin(col, row)
        self.press(x + game.CELL // 2, y + game.CELL // 2)

    def frames(self):
        """選択枠（白、マスの大きさ）だけ。ポップアップの枠（紺）と、活性なボタンの枠は含めない"""
        self.test_view.call_params.clear()
        self.core.draw()
        return [
            c
            for c in self.test_view.get_call_params()
            if c[0] == "draw_frame"
            and c[5] == game.SELECT_FRAME
            and (c[3], c[4]) == (game.CELL, game.CELL)
        ]

    def test_cell_at_maps_pixels_to_cells(self):
        """マスの左上と右下のピクセルは、同じマスになり、隣へ移るのは 16 ごとであること"""
        for col, row in ((0, 0), (4, 4), (8, 8), (3, 5)):
            x, y = self.cell_origin(col, row)
            self.assertEqual((col, row), self.core.cell_at(x, y))
            self.assertEqual(
                (col, row), self.core.cell_at(x + game.CELL - 1, y + game.CELL - 1)
            )
        x, y = self.cell_origin(3, 5)
        self.assertEqual((4, 5), self.core.cell_at(x + game.CELL, y))
        self.assertEqual((3, 6), self.core.cell_at(x, y + game.CELL))

    def test_cell_at_outside_field_is_none(self):
        """フィールドの外（左右の余白、上端の帯、下端の帯）は None であること（FR2.3）"""
        left, top = self.cell_origin(0, 0)
        right = game.FIELD_X + game.COLS * game.CELL
        bottom = game.TOP_BAR + game.ROWS * game.CELL
        for x, y in (
            (left - 1, top),
            (right, top),
            (left, top - 1),
            (left, bottom),
        ):
            self.assertIsNone(self.core.cell_at(x, y), (x, y))

    def test_nothing_is_selected_at_start(self):
        """最初は選択がなく、選択枠も描かないこと"""
        self.assertIsNone(self.core.selected_cell)
        self.assertEqual([], self.frames())

    def test_press_cell_selects_it_with_white_frame(self):
        """マスを押すと選択され、マスを囲む白（7）の枠を描くこと（FR2.1）"""
        for col, row in ((3, 4), (5, 4), (4, 3)):  # 家に隣接する、伐採できる森
            core = GameCore(choice=first_choice)
            core.active_button = 0  # 伐採ボタン（ボタンが活性でないと選べない）
            self.core = core
            self.press_cell(col, row)
            self.assertEqual((col, row), core.selected_cell)
            expected = ("draw_frame", *self.cell_origin(col, row), 16, 16, 7)
            self.assertEqual([expected], self.frames())

    def test_press_other_cell_moves_frame(self):
        """選択中に別のマスを押すと、枠はそのマスに移ること（FR2.2）"""
        self.core.active_button = 0
        self.press_cell(3, 4)
        self.press_cell(4, 3)
        self.assertEqual((4, 3), self.core.selected_cell)
        self.assertEqual(
            [("draw_frame", *self.cell_origin(4, 3), 16, 16, 7)], self.frames()
        )

    def test_press_outside_field_keeps_selection(self):
        """フィールドの外（上端の帯）を押しても、選択は変わらないこと（FR2.3）"""
        self.core.active_button = 0
        self.press_cell(3, 4)
        self.press(10, 5)  # 上端の帯
        self.assertEqual((3, 4), self.core.selected_cell)

    def test_press_button_clears_selection(self):
        """ボタンを押すと、活性化、解除、切り替えのどれでも、選択が解除されること（FR1.1）"""
        for presses in ((0,), (0, 0), (0, 1)):  # 活性化、活性化して解除、切り替え
            core = GameCore(choice=first_choice)
            self.core = core
            cell_frame = ("draw_frame", *self.cell_origin(3, 4), 16, 16, 7)
            for index in presses:
                core.active_button = 0  # 伐採ボタン（選べる状態にする）
                self.press_cell(3, 4)  # 選択（し直し）
                self.assertIn(cell_frame, self.frames())
                x, y, w, h = core.button_rect(index)
                self.press(x + w // 2, y + h // 2)
                self.assertIsNone(core.selected_cell, presses)
                self.assertNotIn(cell_frame, self.frames())  # マスの枠は消える

    def test_no_cell_can_be_selected_without_active_button(self):
        """ボタンが活性でないときは、どのマスも選択できないこと（FR1）"""
        for row in range(game.ROWS):
            for col in range(game.COLS):
                self.assertFalse(self.core.can_select(col, row))

    def test_can_select_decides_selection(self):
        """選択できるかは can_select の 1 か所で決まること（FR4.1）"""
        with patch.object(self.core, "can_select", return_value=False):
            self.press_cell(2, 2)
        self.assertIsNone(self.core.selected_cell)
        self.assertEqual([], self.frames())


class TestOperationCommit(TestParent):
    """2 回目の選択による操作の成立（FR3.1 から FR3.4）"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.empty = (4, 5)  # 伐採で空き地にしたマス（建設ボタンで選べる）
        self.press_button(0)
        self.press_cell(*self.empty)
        self.press_cell(*self.empty)
        self.assertEqual("empty", self.core.kind_at(*self.empty))
        self.core.active_button = (
            None  # 操作の後も活性のままなので、各テストの前に解除する
        )
        self.operations = []
        self.core.on_operation = lambda *args: self.operations.append(args)

    def press(self, x, y):
        self.test_view.pressed = True
        self.test_view.position = (x, y)
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def press_button(self, index):
        x, y, w, h = self.core.button_rect(index)
        self.press(x + w // 2, y + h // 2)

    def press_cell(self, col, row):
        x = game.FIELD_X + col * game.CELL + game.CELL // 2
        y = game.TOP_BAR + row * game.CELL + game.CELL // 2
        self.press(x, y)

    def frames(self):
        self.test_view.call_params.clear()
        self.core.draw()
        return [c for c in self.test_view.get_call_params() if c[0] == "draw_frame"]

    def test_second_press_commits_operation(self):
        """ボタンの活性中に同じマスを 2 回押すと、操作が 1 回成立すること（FR3.1）"""
        self.press_button(0)
        self.press_cell(3, 4)
        self.assertEqual([], self.operations)  # 1 回目は、選択だけ
        self.press_cell(3, 4)
        self.assertEqual([(0, 3, 4)], self.operations)  # ボタン 0、マス (3, 4)

    def test_operation_reports_active_button(self):
        """成立の通知には、活性なボタンの種類が入ること（FR3.1）"""
        cells = {0: (3, 4), 1: self.empty, 2: self.empty}  # ボタンごとに選べるマス
        for index, (col, row) in cells.items():
            self.operations.clear()
            self.core.active_button = index
            self.core.selected_cell = None
            self.press_cell(col, row)
            self.press_cell(col, row)
            self.assertEqual([(index, col, row)], self.operations)

    def test_commit_clears_selection_and_keeps_button_active(self):
        """成立したら選択枠だけを消し、ボタンの活性化は維持すること（ID-015 FR1）"""
        self.press_button(1)
        self.press_cell(*self.empty)
        self.press_cell(*self.empty)
        self.assertIsNone(self.core.selected_cell)
        self.assertEqual(1, self.core.active_button)
        self.assertEqual(1, len(self.frames()))  # ボタンの枠だけを描く

    def test_same_operation_can_repeat_without_pressing_button_again(self):
        """操作の後、ボタンを押し直さずに、続けて同じ操作ができること（ID-015 FR1）"""
        self.press_button(1)
        for _ in range(2):
            self.press_cell(*self.empty)
            self.press_cell(*self.empty)
        self.assertEqual([(1, *self.empty)] * 2, self.operations)

    def test_same_cell_without_active_button_does_nothing(self):
        """ボタンが活性でないときは、同じマスを何度押しても、選択も操作も起こらないこと（FR1.1）"""
        for _ in range(2):
            self.press_cell(3, 3)
            self.assertIsNone(self.core.selected_cell)
        self.assertEqual([], self.operations)

    def test_different_cell_does_not_commit(self):
        """別のマスを押したときは成立せず、枠がそのマスに移ること（FR3.1）"""
        self.press_button(0)
        self.press_cell(3, 4)
        self.press_cell(4, 3)
        self.assertEqual([], self.operations)
        self.assertEqual((4, 3), self.core.selected_cell)

    def test_selection_before_button_must_be_redone(self):
        """マスを選んだ後にボタンを押したら選択は解除され、選び直して 2 回目で成立すること（FR1.1、FR3.1）"""
        self.press_cell(3, 4)  # ボタンの前に選ぶ
        self.press_button(0)
        self.press_cell(3, 4)  # 選び直し（1 回目の選択）
        self.assertEqual([], self.operations)
        self.press_cell(3, 4)  # 2 回目で成立
        self.assertEqual([(0, 3, 4)], self.operations)

    def test_press_after_commit_starts_new_selection(self):
        """成立の直後に同じマスを押すと、新しい 1 回目の選択になること（FR3.2）"""
        self.press_button(0)
        self.press_cell(5, 4)
        self.press_cell(5, 4)
        self.assertIsNone(self.core.selected_cell)  # 成立で選択枠は消える
        self.press_cell(5, 4)
        self.assertEqual([(0, 5, 4)], self.operations)  # 重複して成立しない
        self.assertEqual(
            (5, 4), self.core.selected_cell
        )  # ボタンは活性のままなので、新しい 1 回目の選択になる

    def test_operation_callback_can_be_injected(self):
        """成立の通知は、GameCore の生成時に差し替えられること（NFR1）"""
        received = []
        core = GameCore(choice=first_choice, on_operation=lambda *a: received.append(a))
        core.active_button = 0
        self.core = core
        self.press_cell(3, 4)
        self.press_cell(3, 4)
        self.assertEqual([(0, 3, 4)], received)

    def test_default_operation_changes_nothing(self):
        """既定の通知は何もせず、画面の力と星の数字は変わらないこと（FR3.4）"""
        core = GameCore(choice=first_choice)
        self.core = core
        self.core.draw()
        before = [c for c in self.test_view.get_call_params() if c[0] == "draw_glyph"]
        core.active_button = 0
        self.press_cell(2, 2)
        self.press_cell(2, 2)
        self.test_view.call_params.clear()
        core.draw()
        after = [c for c in self.test_view.get_call_params() if c[0] == "draw_glyph"]
        self.assertEqual(before, after)


class TestForestAdjacency(TestParent):
    """森の隣接の判定と、伐採ボタン活性化中の選択の可否（FR1.1 から FR1.3）"""

    CHOP = 0  # 伐採ボタンの番号

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.map = game.GameMap(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)

    def press_cell(self, col, row):
        self.test_view.position = (
            game.FIELD_X + col * game.CELL + game.CELL // 2,
            game.TOP_BAR + row * game.CELL + game.CELL // 2,
        )
        self.test_view.pressed = True
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def test_only_forests_next_to_the_house_are_clearable_at_start(self):
        """初期は、中央の家に上下左右で隣接する 4 マスの森だけが伐採できること（FR1.1）"""
        col, row = self.center
        expected = {(col, row - 1), (col - 1, row), (col + 1, row), (col, row + 1)}
        clearable = {
            (c, r)
            for r in range(game.ROWS)
            for c in range(game.COLS)
            if self.map.is_clearable(c, r)
        }
        self.assertEqual(expected, clearable)  # 斜めと家そのものは含まない

    def test_empty_land_and_shop_make_neighbor_forest_clearable(self):
        """空き地・店に隣接する森も伐採でき、マップの端でも範囲外を参照しないこと（FR1.1）"""
        self.assertFalse(self.map.is_clearable(0, 0))  # 端の森。範囲外を参照しない
        self.map.cell(0, 1).kind = "empty"  # 空き地に隣接
        self.assertTrue(self.map.is_clearable(0, 0))
        self.map.cell(game.COLS - 1, game.ROWS - 2).kind = "shop"  # 店に隣接
        self.assertTrue(self.map.is_clearable(game.COLS - 1, game.ROWS - 1))
        self.assertFalse(self.map.is_clearable(0, 1))  # 空き地そのものは森ではない

    def test_chop_button_rejects_forest_not_next_to_buildings(self):
        """伐採ボタンの活性化中は、隣接していない森を押しても選択状態にならないこと（FR1.2）"""
        self.core.active_button = self.CHOP
        self.press_cell(1, 1)
        self.assertIsNone(self.core.selected_cell)
        self.core.selected_cell = (4, 3)  # 既に選択中のマスは、無効な押下で変わらない
        self.press_cell(1, 1)
        self.assertEqual((4, 3), self.core.selected_cell)

    def test_chop_button_accepts_forest_next_to_the_house(self):
        """伐採ボタンの活性化中でも、隣接する森は選択できること（FR1.2）"""
        self.core.active_button = self.CHOP
        col, row = self.center
        self.press_cell(col - 1, row)
        self.assertEqual((col - 1, row), self.core.selected_cell)

    def test_chop_button_rejects_non_forest(self):
        """伐採ボタンの活性化中は、伐採の対象でない家・空き地・店も選択できないこと（FR1.2）"""
        self.core.active_button = self.CHOP
        self.press_cell(*self.center)  # 家
        self.assertIsNone(self.core.selected_cell)
        col, row = self.center[0] - 1, self.center[1]
        self.core.on_operation(self.CHOP, col, row)  # 伐採して空き地にする
        self.press_cell(col, row)  # 空き地
        self.assertIsNone(self.core.selected_cell)
        self.core.on_operation(self.CHOP, col, row)  # 空き地への伐採は何も起こらない
        self.assertEqual(game.INITIAL_STARS + 1 + 1, self.core.stars)  # 距離 1 の獲得量

    def test_no_cell_is_selectable_without_active_button(self):
        """ボタン未活性のときは、どのマスも選択できないこと（FR1）"""
        self.core.active_button = None
        for r in range(game.ROWS):
            for c in range(game.COLS):
                self.assertFalse(self.core.can_select(c, r), (c, r))


class TestForestClear(TestParent):
    """伐採の実行（空き地化、星 +1）と空き地の描画（FR2.1 から FR2.4、FR3.1、FR3.2）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)

    def press_cell(self, col, row):
        self.test_view.position = (
            game.FIELD_X + col * game.CELL + game.CELL // 2,
            game.TOP_BAR + row * game.CELL + game.CELL // 2,
        )
        self.test_view.pressed = True
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def operate(self, button, col, row):
        """ボタンを活性化し、同じマスを 2 回押して、操作を成立させる"""
        self.core.active_button = button
        self.press_cell(col, row)
        self.press_cell(col, row)

    def kind(self, col, row):
        return self.core.kind_at(col, row)

    def test_clear_turns_forest_into_empty_land_without_image(self):
        """clear は森を空き地に変え、画像を持たないこと（FR2.1、FR3.1）"""
        game_map = game.GameMap(choice=first_choice)
        game_map.clear(0, 0)
        self.assertEqual("empty", game_map.cell(0, 0).kind)
        self.assertIsNone(game_map.cell(0, 0).image)

    def test_chop_clearable_forest_pays_power_and_gives_stars(self):
        """隣接する森を伐採すると、空き地になり、力が距離だけ減り、星が距離 + 1 増えること（FR2.1、FR2.2）"""
        col, row = self.center[0] - 1, self.center[1]
        distance = 1  # 家の左隣
        self.operate(self.CHOP, col, row)
        self.assertEqual("empty", self.kind(col, row))
        # 星 = 初期の星 + (距離 + 1)、力 = 初期の力 - 距離
        self.assertEqual(game.INITIAL_STARS + distance + 1, self.core.stars)
        self.assertEqual(game.INITIAL_POWER - distance, self.core.power)

    def test_cleared_cell_makes_next_forest_clearable(self):
        """伐採した空き地に隣接する森が、新たに伐採できること（FR3.2）"""
        col, row = self.center[0] - 1, self.center[1]
        self.operate(self.CHOP, col, row)
        cost = self.core._map.clear_cost(col - 1, row)  # pylint: disable=W0212
        supply(self.core, power=cost)
        stars = self.core.stars
        self.operate(self.CHOP, col - 1, row)  # 空き地の隣の森
        self.assertEqual("empty", self.kind(col - 1, row))
        self.assertEqual(stars + 2 + 1, self.core.stars)  # 距離 2 の獲得量 = 距離 + 1

    def test_chop_does_nothing_to_house(self):
        """家に対する伐採の成立では、マスも星も変わらないこと（FR2.2）"""
        self.core._map.build(*self.center, "house")  # pylint: disable=W0212
        self.operate(self.CHOP, *self.center)
        self.assertEqual("house", self.kind(*self.center))
        self.assertEqual(game.INITIAL_STARS, self.core.stars)

    def test_operation_on_unreachable_forest_changes_nothing(self):
        """隣接していない森への成立の通知では、マスも星も変わらないこと（FR2.2）"""
        self.core.on_operation(self.CHOP, 1, 1)
        self.assertEqual("forest", self.kind(1, 1))
        self.assertEqual(game.INITIAL_STARS, self.core.stars)

    def test_other_buttons_do_not_chop(self):
        """家・店のボタンの操作の成立では、マスも星も変わらないこと（FR2.4）"""
        col, row = self.center[0], self.center[1] - 1
        for button in (self.HOUSE_BUTTON, self.SHOP_BUTTON):
            self.operate(button, col, row)
            self.assertEqual("forest", self.kind(col, row), button)
            self.assertEqual(game.INITIAL_STARS, self.core.stars, button)

    def test_cleared_cell_is_drawn_as_background_only(self):
        """空き地のマスは、画像を描かず、背景色（1）の矩形だけを描くこと（FR3.1）"""
        col, row = self.center[0] + 1, self.center[1]
        x = game.FIELD_X + col * game.CELL
        y = game.TOP_BAR + row * game.CELL
        self.core.draw()
        self.assertEqual(1, len(self.test_view.images_at(x, y)))  # 伐採前は森の画像
        self.operate(self.CHOP, col, row)
        self.test_view.call_params.clear()
        self.core.draw()
        self.assertEqual([], self.test_view.images_at(x, y))
        self.assertEqual(game.FIELD_BG, self.test_view.background_at(x, y))

    def test_star_count_shown_on_screen_increases(self):
        """伐採の後、上端の星の数字が獲得量（距離 1 + 1 = 2）に変わって描かれること（FR2.3）"""
        col, row = self.center[0], self.center[1] + 1
        self.operate(self.CHOP, col, row)
        self.test_view.call_params.clear()
        self.core.draw()
        code = ord(str(game.INITIAL_STARS + 1 + 1))
        glyph = (
            "draw_glyph",
            game.HUD_X + game.HUD_NUMBER_DX,
            9,
            game.FONT_U + (code % 16) * game.GLYPH,
            game.FONT_V + (code - 0x20) // 16 * game.GLYPH,
        )
        self.assertIn(glyph, self.test_view.get_call_params())


class TestClearCost(TestParent):
    """最初の地点からの距離と、伐採コストの計算（FR4.1 から FR4.3）"""

    def setUp(self):
        super().setUp()
        self.map = game.GameMap(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)

    def test_distance_counts_steps_from_the_start_point(self):
        """距離は、中央からの上下左右の移動数（斜めは 2 マス分）であること（FR4.1）"""
        col, row = self.center
        self.assertEqual(0, self.map.distance(col, row))
        self.assertEqual(1, self.map.distance(col + 1, row))
        self.assertEqual(1, self.map.distance(col, row - 1))
        self.assertEqual(2, self.map.distance(col - 1, row + 1))  # 1 + 1
        self.assertEqual(8, self.map.distance(0, 0))  # |0 - 4| + |0 - 4|

    def test_clear_cost_equals_distance(self):
        """伐採の力の消費量 = 距離であること（FR2.1、NFR1）"""
        col, row = self.center
        for distance in range(1, game.COLS // 2 + 1):
            self.assertEqual(distance, self.map.clear_cost(col + distance, row))
        self.assertEqual(8, self.map.clear_cost(0, 0))  # 要件の表の最大の距離

    def test_clear_gain_is_distance_plus_one(self):
        """伐採の星の獲得量 = 距離 + 1 であること（FR2.2、NFR1）"""
        col, row = self.center
        for distance in range(1, game.COLS // 2 + 1):
            self.assertEqual(distance + 1, self.map.clear_gain(col + distance, row))
        self.assertEqual(9, self.map.clear_gain(0, 0))

    def test_nearest_cost_equals_initial_power(self):
        """距離 1 の消費量は、初期の力と一致すること（最初にできる操作が伐採だけであるため）"""
        col, row = self.center
        self.assertEqual(game.INITIAL_POWER, self.map.clear_cost(col + 1, row))

    def test_chopping_by_clicks_reduces_power_by_cost(self):
        """画面の操作（2 回の選択）で伐採すると、力が伐採コストだけ減ること（ID-006 FR1.1）"""
        core = GameCore(choice=first_choice)
        core.active_button = 0
        col, row = self.center[0] + 1, self.center[1]
        for _ in range(2):  # 2 回押して伐採を成立させる
            self.test_view.position = (
                game.FIELD_X + col * game.CELL + 1,
                game.TOP_BAR + row * game.CELL + 1,
            )
            self.test_view.pressed = True
            core.update()
            self.test_view.pressed = False
            core.update()
        self.assertEqual("empty", core.kind_at(col, row))
        cost = self.map.clear_cost(col, row)
        self.assertEqual(game.INITIAL_POWER - cost, core.power)


class TestBuildingPlacement(TestParent):
    """空き地への建物の配置と、ランダムな画像の保持（FR1.2、FR1.4、FR2.1、FR2.2）"""

    def setUp(self):
        super().setUp()
        self.map = game.GameMap(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.target = (self.center[0] + 1, self.center[1])  # 中央の家の右隣
        self.map.build(*self.center, "house")  # 中央は開始時は空き地。家を建てておく
        self.map.clear(*self.target)

    def test_shop_images_are_image_icons_3_7(self):
        """店の画像は 3.7（店・建物・白）の 16 種で、y = 184 であること（FR2.1）"""
        self.assertEqual(16, len(game.SHOP_IMAGES))  # 3.7: x = 0..240
        self.assertEqual({184}, {y for _, y in game.SHOP_IMAGES})
        self.assertEqual(
            list(range(0, 256, game.CELL)), [x for x, _ in game.SHOP_IMAGES]
        )

    def test_build_house_on_empty_land(self):
        """空き地に家を建てると、そのマスが家になり、家の画像を持つこと（FR2.1）"""
        self.map.build(*self.target, "house")
        cell = self.map.cell(*self.target)
        self.assertEqual("house", cell.kind)
        self.assertIn(cell.image, game.HOUSE_IMAGES)

    def test_build_shop_on_empty_land(self):
        """空き地に店を建てると、そのマスが店になり、店の画像を持つこと（FR2.1）"""
        self.map.build(*self.target, "shop")
        cell = self.map.cell(*self.target)
        self.assertEqual("shop", cell.kind)
        self.assertIn(cell.image, game.SHOP_IMAGES)

    def test_image_is_chosen_when_built_and_kept(self):
        """画像は置いたときに選び、その後は変わらないこと（FR2.2）"""
        last = game.GameMap(choice=last_choice)
        last.clear(*self.target)
        last.build(*self.target, "shop")
        self.assertEqual(game.SHOP_IMAGES[-1], last.cell(*self.target).image)
        self.assertEqual(last.cell(*self.target).image, last.cell(*self.target).image)
        self.map.build(*self.target, "house")
        self.assertEqual(game.HOUSE_IMAGES[0], self.map.cell(*self.target).image)

    def test_build_does_nothing_unless_empty_land(self):
        """空き地以外（森・家・店）には建てず、マスを変えないこと（FR1.2）"""
        forest = (0, 0)
        before = self.map.cell(*forest)
        self.map.build(*forest, "house")
        self.assertIs(before, self.map.cell(*forest))
        self.assertEqual("forest", self.map.cell(*forest).kind)
        house = self.map.cell(*self.center)
        self.map.build(*self.center, "shop")
        self.assertIs(house, self.map.cell(*self.center))
        self.assertEqual("house", self.map.cell(*self.center).kind)
        self.map.build(*self.target, "shop")
        shop = self.map.cell(*self.target)
        self.map.build(*self.target, "house")
        self.assertIs(shop, self.map.cell(*self.target))

    def test_building_makes_neighbor_forest_clearable(self):
        """建物は、隣の森を伐採できる起点になること（FR1.4）"""
        neighbor = (self.target[0] + 1, self.target[1])  # 建てたマスの右隣
        self.map.build(*self.target, "shop")
        self.assertEqual("shop", self.map.cell(*self.target).kind)
        self.assertTrue(self.map.is_clearable(*neighbor))

    def test_built_image_is_drawn_over_background(self):
        """建てたマスは、背景の上に保持した画像で描かれ、描画のたびに変わらないこと（FR2.1、FR2.2）"""
        self.map.build(*self.target, "shop")
        core = GameCore(choice=first_choice)
        core._map = self.map  # pylint: disable=protected-access
        core.draw()
        core.draw()
        x = game.FIELD_X + self.target[0] * game.CELL
        y = game.TOP_BAR + self.target[1] * game.CELL
        self.assertEqual(
            [self.map.cell(*self.target).image] * 2, self.test_view.images_at(x, y)
        )
        self.assertEqual(game.FIELD_BG, self.test_view.background_at(x, y))


class TestBuildOperation(TestParent):
    """建設ボタンの操作の成立と、活性化中の選択の可否（FR1.1 から FR1.3、FR2.3、FR3.3、FR4.1、FR4.2）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.land = (self.center[0] + 1, self.center[1])  # 中央の家の右隣
        self.left = (self.center[0] - 1, self.center[1])  # 中央の家の左隣
        self.core._map.build(*self.center, "house")  # pylint: disable=W0212
        self.clear_land()
        # 資源が足りる前提にする: 家（星を消費）と店（力を消費）を 1 軒ずつ建てられ、左隣を伐採できる
        game_map = self.core._map  # pylint: disable=W0212
        supply(
            self.core,
            stars=game_map.build_cost("house"),
            power=game_map.build_cost_at("shop", *self.land)
            + game_map.clear_cost(*self.left),
        )

    def press_cell(self, col, row):
        self.test_view.position = (
            game.FIELD_X + col * game.CELL + game.CELL // 2,
            game.TOP_BAR + row * game.CELL + game.CELL // 2,
        )
        self.test_view.pressed = True
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def operate(self, button, col, row):
        """ボタンを活性化し、同じマスを 2 回押して、操作を成立させる"""
        self.core.active_button = button
        self.press_cell(col, row)
        self.press_cell(col, row)

    def clear_land(self):
        """伐採で、中央の家の右隣を空き地にする（初期の力を使い切る）"""
        self.operate(self.CHOP, *self.land)
        self.assertEqual("empty", self.core.kind_at(*self.land))

    def test_house_button_builds_house_on_empty_land(self):
        """家ボタンの操作の成立で、空き地が家になること（FR1.1）"""
        self.operate(self.HOUSE_BUTTON, *self.land)
        self.assertEqual("house", self.core.kind_at(*self.land))

    def test_shop_button_builds_shop_on_empty_land(self):
        """店ボタンの操作の成立で、空き地が店になること（FR1.1）"""
        self.operate(self.SHOP_BUTTON, *self.land)
        self.assertEqual("shop", self.core.kind_at(*self.land))

    def test_build_does_nothing_unless_empty_land(self):
        """建てる対象が空き地でないとき（森・家・店）は、マスを変えないこと（FR1.2）"""
        forest = (0, 0)
        self.core.active_button = self.HOUSE_BUTTON
        self.assertFalse(self.core.can_select(*forest))
        self.core.on_operation(self.HOUSE_BUTTON, *forest)
        self.assertEqual("forest", self.core.kind_at(*forest))
        self.core.on_operation(self.SHOP_BUTTON, *self.center)
        self.assertEqual("house", self.core.kind_at(*self.center))
        self.operate(self.SHOP_BUTTON, *self.land)
        self.core.on_operation(self.HOUSE_BUTTON, *self.land)
        self.assertEqual("shop", self.core.kind_at(*self.land))

    def test_house_pays_stars_and_gives_power(self):
        """家の建設は、星を消費し、力を獲得すること（FR3）"""
        stars, power = self.core.stars, self.core.power
        houses = 1  # 中央に建てた家（初期配置の家はない）
        self.operate(self.HOUSE_BUTTON, *self.land)
        # 星の消費量 = 家の数 + 1、力の獲得量 = 星の消費量 + 1
        cost = houses + 1
        self.assertEqual(
            (stars - cost, power + cost + 1),
            (self.core.stars, self.core.power),
        )

    def test_shop_pays_power_and_gives_stars(self):
        """店の建設は、力を消費し、星を獲得すること（FR4）"""
        stars, power = self.core.stars, self.core.power
        shops = 0
        self.operate(self.SHOP_BUTTON, *self.land)
        # 力の消費量 = 店の数 x 2 + 2、星の獲得量 = 店の数 x 2 + 3
        self.assertEqual(
            (stars + shops * 2 + 3, power - (shops * 2 + 2)),
            (self.core.stars, self.core.power),
        )

    def test_chop_gives_stars_by_distance(self):
        """伐採の成立の挙動は、距離に応じた増減であること（FR2）"""
        stars, power = self.core.stars, self.core.power
        self.operate(self.CHOP, self.center[0] - 1, self.center[1])
        self.assertEqual((stars + 1 + 1, power - 1), (self.core.stars, self.core.power))

    def test_build_buttons_accept_only_empty_land_selection(self):
        """家・店のボタンの活性化中は、空き地だけを選択でき、森・家・店は選択できないこと（FR4.1）"""
        self.operate(self.SHOP_BUTTON, *self.land)  # 店ができる（活性化は解除）
        self.operate(self.CHOP, self.center[0] - 1, self.center[1])  # 左隣が空き地
        supply(self.core, stars=10, power=10)
        left = (self.center[0] - 1, self.center[1])
        for button in (self.HOUSE_BUTTON, self.SHOP_BUTTON):
            self.core.active_button = button
            self.assertTrue(self.core.can_select(*left))
            self.assertFalse(self.core.can_select(*self.land))  # 店
            self.assertFalse(self.core.can_select(*self.center))  # 家
            self.assertFalse(self.core.can_select(0, 0))  # 森
        self.core.active_button = self.HOUSE_BUTTON
        self.core.selected_cell = None
        self.press_cell(*self.center)
        self.assertIsNone(self.core.selected_cell)  # 枠は付かない
        self.press_cell(*left)
        self.assertEqual(left, self.core.selected_cell)

    def test_chop_button_selection_is_unchanged(self):
        """伐採ボタンの活性化中は、伐採できる森だけ選択でき、これまでどおりであること（FR4.2）"""
        self.core.active_button = self.CHOP
        near = (self.center[0], self.center[1] + 1)
        self.assertTrue(self.core.can_select(*near))
        self.assertFalse(self.core.can_select(0, 0))
        self.assertFalse(self.core.can_select(*self.land))  # 空き地

    def test_built_cell_is_drawn_with_its_kept_image(self):
        """建てたマスは、背景の上に保持した画像で描かれること（FR2.3）"""
        self.operate(self.SHOP_BUTTON, *self.land)
        self.test_view.call_params.clear()
        self.core.draw()
        x = game.FIELD_X + self.land[0] * game.CELL
        y = game.TOP_BAR + self.land[1] * game.CELL
        self.assertEqual([game.SHOP_IMAGES[0]], self.test_view.images_at(x, y))
        self.assertEqual(game.FIELD_BG, self.test_view.background_at(x, y))


class TestBuildCost(TestParent):
    """種類ごとの建物の数と、建設コストの計算（FR3.1、FR3.2）"""

    def setUp(self):
        super().setUp()
        self.map = game.GameMap(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)

    def build_on_new_land(self, kind):
        """まだ森のマスのうち、先頭の 1 マスを空き地にして、建てる"""
        col, row = next(
            (col, row)
            for row in range(game.ROWS)
            for col in range(game.COLS)
            if self.map.cell(col, row).kind == "forest"
        )
        self.map.clear(col, row)
        self.map.build(col, row, kind)

    def test_count_starts_at_zero_without_starting_house(self):
        """初期配置の建物はないため、家も店も 0 で、中央の 1 マスだけが空き地であること（FR1、FR2）"""
        self.assertEqual(0, self.map.count("house"))
        self.assertEqual(0, self.map.count("shop"))
        self.assertEqual(1, self.map.count("empty"))
        self.assertEqual(game.COLS * game.ROWS - 1, self.map.count("forest"))

    def test_count_rises_when_built(self):
        """建てると、その種類の数だけが増えること（FR3.1）"""
        self.build_on_new_land("house")
        self.build_on_new_land("shop")
        self.build_on_new_land("shop")
        self.assertEqual(1, self.map.count("house"))  # 初期配置の家はない
        self.assertEqual(2, self.map.count("shop"))

    def test_house_cost_and_gain_follow_the_house_count(self):
        """家: 星の消費量 = 家の数 + 1、力の獲得量 = 消費量 + 1（初期の家はなく 0 から数える。FR1、FR2）"""
        for houses in (0, 1, 2, 3, 5):
            while self.map.count("house") < houses:
                self.build_on_new_land("house")
            cost = houses + 1
            self.assertEqual(cost, self.map.build_cost("house"))
            self.assertEqual(cost + 1, self.map.build_gain("house"))

    def test_shop_cost_and_gain_follow_the_shop_count(self):
        """店: 力の消費量 = 店の数 x 2 + 2、星の獲得量 = 店の数 x 2 + 3（初期は 0 軒。FR4.1、FR4.2、NFR1）"""
        for shops in (0, 1, 2, 4, 10):
            while self.map.count("shop") < shops:
                self.build_on_new_land("shop")
            self.assertEqual(shops * 2 + 2, self.map.build_cost("shop"))
            self.assertEqual(shops * 2 + 3, self.map.build_gain("shop"))

    def test_house_and_shop_costs_are_separate(self):
        """家を建てても店のコストは変わらず、店を建てても家のコストは変わらないこと"""
        shop_before = self.map.build_cost("shop")
        self.build_on_new_land("house")
        self.assertEqual(shop_before, self.map.build_cost("shop"))
        house_before = self.map.build_cost("house")
        self.build_on_new_land("shop")
        self.assertEqual(house_before, self.map.build_cost("house"))

    def test_consumed_resource_depends_on_the_kind(self):
        """家は星を、店は力を消費し、獲得する資源はその逆であること（FR3、FR4）"""
        self.assertEqual(("stars", "power"), game.BUILD_RESOURCES["house"])
        self.assertEqual(("power", "stars"), game.BUILD_RESOURCES["shop"])


def first_choice(candidates):
    """乱数の供給元を固定する（先頭を選ぶ）"""
    return candidates[0]


def last_choice(candidates):
    """乱数の供給元を固定する（末尾を選ぶ）"""
    return candidates[-1]


class TestShopLocationCost(TestParent):
    """店の立地コスト: 基本コスト x 立地係数を四捨五入（FR1、FR1.1、FR1.2、FR2、FR3）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2
    CORNER = (0, 0)

    def setUp(self):
        super().setUp()
        self.map = game.GameMap(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.max_distance = game.COLS // 2 + game.ROWS // 2  # 隅の距離 = 8

    def expected_cost(self, shops, col, row):
        """基本コスト x (0.6 + 1.4 x d / dmax) を、有理数で正確に求めて四捨五入（0.5 は切り上げ）、最小 1"""
        base = shops * 2 + 2
        distance = abs(col - self.center[0]) + abs(row - self.center[1])
        factor = Fraction(3, 5) + Fraction(7, 5) * Fraction(distance, self.max_distance)
        return max(1, math.floor(base * factor + Fraction(1, 2)))

    def add_shops(self, count):
        """マップの店の数を count にする（建てる位置は立地の検証に関係しない）"""
        cells = [
            (col, row)
            for row in range(game.ROWS)
            for col in range(game.COLS)
            if self.map.cell(col, row).kind == "forest" and (col, row) != self.CORNER
        ]
        for col, row in cells[:count]:
            self.map.clear(col, row)
            self.map.build(col, row, "shop")

    def test_location_factor_is_0_6_at_center_and_2_0_at_corners(self):
        """立地係数は、中央が 0.6、隅が 2.0（FR1.1）"""
        self.assertAlmostEqual(0.6, self.map.location_factor(*self.center))
        for col, row in ((0, 0), (8, 0), (0, 8), (8, 8)):
            self.assertAlmostEqual(2.0, self.map.location_factor(col, row))

    def test_location_factor_grows_linearly_with_distance(self):
        """立地係数 = 0.6 + 1.4 x d / dmax（FR1.1）"""
        for distance in range(self.max_distance + 1):
            along_col = min(distance, game.COLS // 2)  # 横に進める分
            col = self.center[0] + along_col
            row = self.center[1] + distance - along_col  # 残りは縦に進める
            expected = 0.6 + 1.4 * distance / self.max_distance
            self.assertAlmostEqual(expected, self.map.location_factor(col, row))

    def test_shop_cost_is_base_cost_times_factor_rounded(self):
        """店の力の消費量 = 四捨五入（基本コスト x 立地係数）。全マス・店 0 から 14 軒で一致（FR1）"""
        for shops in range(15):
            self.map = game.GameMap(choice=first_choice)
            self.add_shops(shops)
            self.assertEqual(shops, self.map.count("shop"))
            for row in range(game.ROWS):
                for col in range(game.COLS):
                    self.assertEqual(
                        self.expected_cost(shops, col, row),
                        self.map.build_cost_at("shop", col, row),
                        (shops, col, row),
                    )

    def test_shop_cost_rounds_half_up(self):
        """0.5 は切り上げる: 店 1 軒（基本コスト 4）、距離 3 の 4.5 は 5 になる（FR1.2）"""
        self.add_shops(1)
        col, row = self.center[0] + 3, self.center[1]  # d = 3
        # 基本コスト 4 x (0.6 + 1.4 x 3 / 8 = 1.125) = 4.5。Python の round は 4（偶数丸め）、四捨五入は 5
        self.assertEqual(5, self.map.build_cost_at("shop", col, row))

    def test_shop_cost_is_at_least_one(self):
        """中央・店 0 軒は 2 x 0.6 = 1.2 で 1 になり、1 未満にはならない（FR1）"""
        self.assertEqual(1, self.map.build_cost_at("shop", *self.center))

    def test_shop_gain_has_no_location_factor(self):
        """店の星の獲得量 = 店の数 x 2 + 3 のまま。立地係数を掛けない（FR3）"""
        self.assertEqual(3, self.map.build_gain("shop"))
        self.add_shops(2)
        self.assertEqual(2 * 2 + 3, self.map.build_gain("shop"))

    def test_house_cost_has_no_location_factor(self):
        """家の星の消費量は、場所によらず家の数 + 1（FR1、FR3）"""
        for cell in (self.center, self.CORNER):
            self.assertEqual(
                self.map.count("house") + 1, self.map.build_cost_at("house", *cell)
            )

    def test_clear_cost_has_no_location_factor(self):
        """伐採コストは、立地係数を掛けず、距離のまま（FR3）"""
        self.assertEqual(self.max_distance, self.map.clear_cost(*self.CORNER))


class TestShopLocationOperation(TestParent):
    """店の建設で実際に減る力と、ポップアップの表示値は、立地係数を掛けた最終コスト（FR1、FR2、FR3）"""

    SHOP_BUTTON, HOUSE_BUTTON = 2, 1
    CORNER = (0, 0)

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.core._map.clear(*self.CORNER)  # pylint: disable=W0212
        supply(self.core, stars=0, power=10)

    def test_shop_at_corner_consumes_the_final_cost(self):
        """隅に店を建てると、力が最終コスト（2 x 2.0 = 4）だけ減り、星は 3 増えること（FR1、FR3）"""
        self.core.on_operation(self.SHOP_BUTTON, *self.CORNER)
        self.assertEqual(10 - 4, self.core.power)
        self.assertEqual(3, self.core.stars)

    def test_popup_shows_the_final_cost_and_matches_the_consumption(self):
        """ポップアップの表示値は、実際に消費する力と同じ最終コスト（FR2）"""
        self.core.active_button = self.SHOP_BUTTON
        self.core.selected_cell = self.CORNER
        icon, value = self.core.popup_content()
        self.assertEqual(("power", -4), (icon, value))
        before = self.core.power
        self.core.on_operation(self.SHOP_BUTTON, *self.CORNER)
        self.assertEqual(value, self.core.power - before)

    def test_house_consumes_stars_without_location_factor(self):
        """隅に家を建てても、星の消費量は家の数 + 1 のまま（FR1、FR3）"""
        supply(self.core, stars=5, power=0)
        self.core.on_operation(self.HOUSE_BUTTON, *self.CORNER)
        self.assertEqual(
            5 - (0 + 1), self.core.stars
        )  # 最初の家は星 1 消費（家の数 0 + 1）


class TestNoAutoProduction(TestParent):
    """時間経過で資源は増えない（FR1、FR1.1、FR1.2）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)  # 中央は空き地
        self.land = (self.center[0] + 1, self.center[1])  # 中央の家の右隣

    def tick(self, frames):
        for _ in range(frames):
            self.core.update()

    def test_resources_do_not_change_over_time(self):
        """10 秒（300 フレーム）経っても、資源が変わらないこと（FR1）"""
        self.tick(300)
        self.assertEqual(game.INITIAL_STARS, self.core.stars)
        self.assertEqual(game.INITIAL_POWER, self.core.power)

    def test_buildings_do_not_produce_resources(self):
        """家と店を建てた後も、時間経過で資源が変わらないこと（FR1.1）"""
        supply(self.core, stars=10, power=10)
        self.core.on_operation(self.CHOP, *self.land)
        self.core.on_operation(self.SHOP_BUTTON, *self.land)
        before = (self.core.stars, self.core.power)
        self.tick(300)
        self.assertEqual(before, (self.core.stars, self.core.power))

    def test_resources_are_integers_and_drawn_as_integers(self):
        """操作の後も資源は整数で、画面にも整数で描かれること（FR1.2）"""
        self.core.on_operation(self.CHOP, *self.land)
        self.assertIsInstance(self.core.stars, int)
        self.assertIsInstance(self.core.power, int)
        with patch.object(self.core, "draw_number") as draw_number:
            self.core.draw()
        values = [call.args[2] for call in draw_number.call_args_list]
        self.assertEqual([self.core.stars, self.core.power], values)
        self.assertTrue(all(isinstance(value, int) for value in values))


class TestResourceCost(TestParent):
    """操作時の資源の増減（FR2、FR3、FR4）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.land = (self.center[0] + 1, self.center[1])  # 中央の家の右隣

    def clear_land(self):
        self.core.on_operation(self.CHOP, *self.land)

    def test_chop_pays_power_by_distance_and_gives_stars(self):
        """伐採すると、力が距離だけ減り、星が距離 + 1 増えること（FR2.1、FR2.2）"""
        stars, power = self.core.stars, self.core.power
        distance = 1
        self.clear_land()
        self.assertEqual(
            (stars + distance + 1, power - distance),
            (self.core.stars, self.core.power),
        )

    def test_chop_of_unclearable_cell_keeps_resources(self):
        """伐採できないマス（隣接しない森）では、資源が変わらないこと"""
        before = (self.core.stars, self.core.power)
        self.core.on_operation(self.CHOP, 0, 0)
        self.assertEqual(before, (self.core.stars, self.core.power))

    def test_far_chop_uses_its_own_distance(self):
        """遠いマスの伐採は、そのマスの距離で増減すること（FR2.1、FR2.2）"""
        other = (self.center[0] + 2, self.center[1])
        self.clear_land()
        supply(self.core, power=2)
        stars = self.core.stars
        self.core.on_operation(self.CHOP, *other)  # 距離 2
        self.assertEqual((stars + 2 + 1, 2 - 2), (self.core.stars, self.core.power))

    def test_house_pays_stars_and_gives_power_before_building(self):
        """家を建てると、星が建てる前の家の数 + 1 だけ減り、力がその消費量 + 1 だけ増えること（FR1、FR2）"""
        self.clear_land()
        supply(self.core, stars=5, power=0)
        houses = 0  # 初期配置の家はない。最初の家の建設前の家の数は 0
        self.core.on_operation(self.HOUSE_BUTTON, *self.land)
        self.assertEqual("house", self.core.kind_at(*self.land))
        self.assertEqual(
            (5 - (houses + 1), 0 + (houses + 1) + 1),
            (self.core.stars, self.core.power),
        )

    def test_shop_pays_power_and_gives_stars_before_building(self):
        """店を建てると、力が建てる前の店の数 x 2 + 2 だけ減り、星が店の数 x 2 + 3 増えること（FR4.1、FR4.2）"""
        self.clear_land()
        supply(self.core, stars=0, power=5)
        shops = 0
        self.core.on_operation(self.SHOP_BUTTON, *self.land)
        self.assertEqual("shop", self.core.kind_at(*self.land))
        self.assertEqual(
            (0 + shops * 2 + 3, 5 - (shops * 2 + 2)), (self.core.stars, self.core.power)
        )

    def test_second_house_costs_more_after_first(self):
        """家を続けて建てると、2 軒目は建てた数に応じた消費量・獲得量になること（FR3.1、FR3.2）"""
        other = (self.center[0] - 1, self.center[1])
        self.clear_land()
        supply(self.core, power=1)
        self.core.on_operation(self.CHOP, *other)
        supply(self.core, stars=10, power=0)
        self.core.on_operation(self.HOUSE_BUTTON, *self.land)  # 1 軒目: 星 -1、力 +2
        self.assertEqual((10 - 1, 2), (self.core.stars, self.core.power))
        self.core.on_operation(self.HOUSE_BUTTON, *other)  # 2 軒目: 星 -2、力 +3
        self.assertEqual((10 - 1 - 2, 2 + 3), (self.core.stars, self.core.power))

    def test_second_shop_costs_more_after_first(self):
        """店を続けて建てると、2 軒目は建てた数に応じた消費量・獲得量になること（FR4.1、FR4.2）"""
        other = (self.center[0] - 1, self.center[1])
        self.clear_land()
        supply(self.core, power=1)
        self.core.on_operation(self.CHOP, *other)
        supply(self.core, stars=0, power=10)
        # 家の隣（距離 1）は立地係数 0.6 + 1.4 x 1 / 8 = 0.775
        self.core.on_operation(
            self.SHOP_BUTTON, *self.land
        )  # 1 軒目: 力 -2（2 x 0.775 = 1.55）、星 +3
        self.assertEqual((3, 8), (self.core.stars, self.core.power))
        self.core.on_operation(
            self.SHOP_BUTTON, *other
        )  # 2 軒目: 力 -3（4 x 0.775 = 3.1）、星 +5
        self.assertEqual((8, 5), (self.core.stars, self.core.power))

    def test_build_on_non_empty_cell_keeps_resources(self):
        """空き地以外では建物が建たず、資源が変わらないこと"""
        supply(self.core, stars=5, power=5)
        for button in (self.HOUSE_BUTTON, self.SHOP_BUTTON):
            self.core.on_operation(button, *self.land)  # 森のまま
            self.assertEqual("forest", self.core.kind_at(*self.land))
            self.assertEqual((5, 5), (self.core.stars, self.core.power))


class TestResourceFloor(TestParent):
    """資源に下限はなく、不足していても操作を行う（ID-018 FR1、FR2、FR4）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.map = self.core._map  # pylint: disable=W0212
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.forest = (self.center[0] + 1, self.center[1])  # 伐採できる森
        self.land = (self.center[0] - 1, self.center[1])  # 建てる空き地
        self.map.clear(*self.land)
        self.far = (self.center[0] - 2, self.center[1])  # 空き地に隣接する距離 2 の森

    def press_cell(self, col, row):
        self.test_view.position = (
            game.FIELD_X + col * game.CELL + game.CELL // 2,
            game.TOP_BAR + row * game.CELL + game.CELL // 2,
        )
        self.test_view.pressed = True
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def snapshot(self):
        return (self.core.stars, self.core.power, self.core.kind_at(*self.far))

    def test_chop_with_insufficient_power_still_succeeds(self):
        """力が伐採の消費量に足りなくても伐採され、力はマイナス、星は獲得量だけ増えること（FR1、FR2）"""
        cost = self.map.clear_cost(*self.far)
        self.assertGreater(cost, game.INITIAL_POWER)  # 前提: 初期の力では不足
        supply(self.core, power=cost - 1)
        self.core.on_operation(self.CHOP, *self.far)
        self.assertEqual("empty", self.core.kind_at(*self.far))
        self.assertEqual(-1, self.core.power)  # (cost - 1) - cost
        self.assertEqual(game.INITIAL_STARS + cost + 1, self.core.stars)

    def test_chop_with_power_equal_to_cost_succeeds(self):
        """力が消費量と等しいとき、伐採でき、力は 0 になること（FR2.3）"""
        cost = self.map.clear_cost(*self.far)
        supply(self.core, power=cost)
        self.core.on_operation(self.CHOP, *self.far)
        self.assertEqual("empty", self.core.kind_at(*self.far))
        self.assertEqual(cost - cost, self.core.power)
        self.assertEqual(game.INITIAL_STARS + cost + 1, self.core.stars)

    def test_build_with_insufficient_resource_still_succeeds(self):
        """消費する資源（家は星、店は力）が足りなくても建てられ、その資源がマイナスになること（FR1、FR2）"""
        for button, kind in game.BUILD_BUTTONS.items():
            core = GameCore(choice=first_choice)
            core._map.clear(*self.land)  # pylint: disable=W0212
            spend = game.BUILD_RESOURCES[kind][0]
            cost = core._map.build_cost_at(kind, *self.land)  # pylint: disable=W0212
            supply(core, stars=0, power=0)
            supply(core, **{spend: cost - 1})
            core.on_operation(button, *self.land)
            self.assertEqual(kind, core.kind_at(*self.land), button)
            self.assertEqual(-1, getattr(core, spend), button)  # (cost - 1) - cost

    def test_build_with_resource_equal_to_cost_succeeds(self):
        """消費する資源が消費量と等しいとき、建てられ、その資源は 0 になること（FR3.3、FR4.3）"""
        for button, kind in game.BUILD_BUTTONS.items():
            core = GameCore(choice=first_choice)
            core._map.clear(*self.land)  # pylint: disable=W0212
            spend = game.BUILD_RESOURCES[kind][0]
            cost = core._map.build_cost_at(kind, *self.land)  # pylint: disable=W0212
            supply(core, stars=0, power=0)
            supply(core, **{spend: cost})
            core.on_operation(button, *self.land)
            self.assertEqual(kind, core.kind_at(*self.land))
            self.assertEqual(0, getattr(core, spend))

    def test_balances_can_go_below_zero_without_limit(self):
        """残高が 0 でも操作でき、続けて資源が下限なくマイナスになること（FR1）"""
        supply(self.core, stars=0, power=0)
        cost = self.map.clear_cost(*self.forest)  # 伐採の前に求める
        self.core.on_operation(self.CHOP, *self.forest)
        self.assertEqual(-cost, self.core.power)
        shop = self.map.build_cost_at(
            "shop", *self.land
        )  # 建てる前の店の数と場所で決まる
        self.core.on_operation(self.SHOP_BUTTON, *self.land)
        self.assertEqual(-cost - shop, self.core.power)

    def test_insufficient_second_press_operates_and_keeps_button(self):
        """不足のときも、2 回目の選択で操作が行われ、枠が消え、ボタンは活性のままであること（FR1、FR4）"""
        supply(self.core, power=0)
        self.core.active_button = self.CHOP
        self.press_cell(*self.forest)
        self.assertEqual(self.forest, self.core.selected_cell)
        self.press_cell(*self.forest)
        self.assertIsNone(self.core.selected_cell)
        self.assertEqual(self.CHOP, self.core.active_button)
        self.assertEqual("empty", self.core.kind_at(*self.forest))
        self.assertLess(self.core.power, 0)


def game_map_center():
    return (game.COLS // 2, game.ROWS // 2)


class TestGameMap(unittest.TestCase):
    def test_initial_map_is_forest_with_empty_land_at_center(self):
        """初期マップは全マス森で、中央のマスだけが空き地であること。家は 0 軒（FR1）"""
        game_map = game.GameMap(choice=first_choice)
        center = (game.COLS // 2, game.ROWS // 2)  # 9 // 2 = 4, 9 // 2 = 4
        self.assertEqual((4, 4), center)
        kinds = {
            (col, row): game_map.cell(col, row).kind
            for row in range(game.ROWS)
            for col in range(game.COLS)
        }
        self.assertEqual(game.COLS * game.ROWS, len(kinds))
        self.assertEqual("empty", kinds[center])
        others = [kind for pos, kind in kinds.items() if pos != center]
        self.assertEqual({"forest"}, set(others))
        self.assertEqual(0, game_map.count("house"))
        self.assertIsNone(game_map.cell(*center).image)  # 空き地は画像を持たない

    def test_first_house_costs_1_star_and_gains_2_power(self):
        """最初の家は、星 1 消費・力 +2 であること（家の数 0 から数える。FR1.1、FR2）"""
        game_map = game.GameMap(choice=first_choice)
        houses = game_map.count("house")  # 初期配置の家はない
        self.assertEqual(1, game_map.build_cost("house"))
        self.assertEqual(houses + 1, game_map.build_cost("house"))
        self.assertEqual(houses + 2, game_map.build_gain("house"))

    def test_second_house_costs_2_stars_and_gains_3_power(self):
        """家を 1 軒建てた後の消費量と獲得量は、家の数 1 で決まること（FR1、FR2）"""
        game_map = game.GameMap(choice=first_choice)
        game_map.build(*game_map_center(), "house")
        self.assertEqual(1, game_map.count("house"))
        self.assertEqual(1 + 1, game_map.build_cost("house"))
        self.assertEqual(1 + 2, game_map.build_gain("house"))

    def test_map_with_empty_land_is_not_full(self):
        """空き地が 1 マスでも残っていれば、全マスが建物ではないこと（FR3）"""
        game_map = game.GameMap(choice=first_choice)
        for row in range(game.ROWS):
            for col in range(game.COLS):
                if game_map.cell(col, row).kind == "forest":
                    game_map.clear(col, row)
                    game_map.build(col, row, "house")
        self.assertFalse(game_map.is_full())  # 中央だけが空き地
        game_map.build(*game_map_center(), "shop")
        self.assertTrue(game_map.is_full())

    def test_cell_image_is_chosen_from_candidates(self):
        """森は 3.1、家は 3.6（白）の候補から、建てるときに画像を選ぶこと（FR3.3, FR3.4）"""
        game_map = game.GameMap(choice=first_choice)
        game_map.build(4, 4, "house")
        self.assertIn(game_map.cell(0, 0).image, game.FOREST_IMAGES)
        self.assertIn(game_map.cell(4, 4).image, game.HOUSE_IMAGES)
        self.assertEqual(16, len(game.FOREST_IMAGES))  # x = 0..240 の 16 種
        self.assertEqual(13, len(game.HOUSE_IMAGES))  # 3.6: x = 0..192 の 13 種
        self.assertEqual({88}, {y for _, y in game.FOREST_IMAGES})
        self.assertEqual({168}, {y for _, y in game.HOUSE_IMAGES})  # 3.6（家・白）

    def test_choice_is_injectable_and_kept(self):
        """乱数の供給元を差し替えられ、選んだ画像は取り出しても変わらないこと（NFR2）"""
        first = game.GameMap(choice=first_choice)
        last = game.GameMap(choice=last_choice)
        last.build(4, 4, "house")
        self.assertEqual(game.FOREST_IMAGES[0], first.cell(3, 4).image)
        self.assertEqual(game.FOREST_IMAGES[-1], last.cell(3, 4).image)
        self.assertEqual(game.HOUSE_IMAGES[-1], last.cell(4, 4).image)
        self.assertEqual(first.cell(3, 4).image, first.cell(3, 4).image)


class TestLayout(unittest.TestCase):
    def test_screen_size(self):
        """画面は 150 x 200 であること（FR1.1）"""
        self.assertEqual((150, 200), (game.SCREEN_W, game.SCREEN_H))

    def test_field_fits_in_screen(self):
        """フィールドが上下の帯の間に収まること（FR2.1, FR2.2）"""
        field_w = game.COLS * game.CELL  # 9 * 16 = 144
        field_h = game.ROWS * game.CELL  # 9 * 16 = 144
        self.assertEqual(game.SCREEN_H, game.TOP_BAR + field_h + game.BOTTOM_BAR)
        self.assertGreaterEqual(game.FIELD_X, 0)
        self.assertLessEqual(game.FIELD_X + field_w, game.SCREEN_W)
        self.assertEqual(
            game.SCREEN_W, game.FIELD_X * 2 + field_w
        )  # 左右の余白は等しい

    def test_initial_resources(self):
        """星は 0、力は伐採 1 回分の定数であること（FR4.2, FR4.3）"""
        self.assertEqual(0, game.INITIAL_STARS)
        self.assertGreater(game.INITIAL_POWER, 0)


class TestPopupContent(TestParent):
    """ポップアップの内容の決定（FR1.1 から FR1.7）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.forest = (self.center[0] - 1, self.center[1])  # 家に隣接する森
        self.far_forest = (0, 0)  # 伐採できない森
        self.empty = (self.center[0] + 1, self.center[1])
        self.core.on_operation(self.CHOP, *self.empty)  # 伐採して空き地にする

    def select(self, cell, button=None):
        self.core.active_button = button
        self.core.selected_cell = cell

    def test_no_selection_has_no_popup(self):
        """選択がないときは、何も出さないこと（FR1.7）"""
        self.assertIsNone(self.core.popup_content())

    def test_forest_shows_nothing_without_button(self):
        """ボタン未押下の森は、何も出さないこと（ボタン活性時だけ表示する。FR2）"""
        self.select(self.forest)
        self.assertIsNone(self.core.popup_content())

    def test_unclearable_forest_shows_nothing_without_button(self):
        """ボタン未押下の伐採できない森も、何も出さないこと（FR2）"""
        self.select(self.far_forest)
        self.assertIsNone(self.core.popup_content())

    def test_house_and_shop_show_nothing_without_button(self):
        """ボタン未押下の家・店は、何も出さないこと（時間あたりの増加量は廃止）"""
        self.select(self.center)
        self.assertIsNone(self.core.popup_content())
        supply(self.core, power=100)
        self.core.on_operation(self.SHOP_BUTTON, *self.empty)
        self.select(self.empty)
        self.assertIsNone(self.core.popup_content())

    def test_empty_land_shows_nothing_without_button(self):
        """ボタン未押下の空き地は、何も出さないこと（FR1.4）"""
        self.select(self.empty)
        self.assertIsNone(self.core.popup_content())

    def test_chop_button_shows_clear_cost_of_selectable_forest(self):
        """伐採ボタン押下中の森は、伐採の消費量を力のアイコンで出すこと（FR1.5）"""
        self.select(self.forest, self.CHOP)
        self.assertEqual(("power", -1), self.core.popup_content())

    def test_chop_button_shows_nothing_for_other_cells(self):
        """伐採ボタン押下中の空き地・家・店は、何も出さないこと（FR1.5）"""
        self.select(self.empty, self.CHOP)
        self.assertIsNone(self.core.popup_content())
        self.select(self.center, self.CHOP)
        self.assertIsNone(self.core.popup_content())

    def test_build_buttons_show_consumed_resource(self):
        """家ボタンは消費する星（家の数 + 1）、店ボタンは消費する力（立地係数を掛けた最終コスト）を出すこと"""
        self.select(self.empty, self.HOUSE_BUTTON)
        houses = 0  # 初期配置の家はない
        self.assertEqual(("star", -(houses + 1)), self.core.popup_content())
        self.select(self.empty, self.SHOP_BUTTON)
        base = 0 * 2 + 2  # 店の数 0
        factor = 0.6 + 1.4 * 1 / 8  # 中央の隣（距離 1）
        self.assertEqual(("power", -round(base * factor)), self.core.popup_content())

    def test_build_buttons_show_nothing_for_other_cells(self):
        """家／店ボタン押下中の森・家は、何も出さないこと（FR1.6）"""
        self.select(self.forest, self.HOUSE_BUTTON)
        self.assertIsNone(self.core.popup_content())
        self.core._map.build(*self.center, "house")  # pylint: disable=W0212
        self.select(self.center, self.SHOP_BUTTON)
        self.assertIsNone(self.core.popup_content())

    def test_popup_content_does_not_change_state(self):
        """内容の決定は、資源・マス・選択を変えないこと（NFR2）"""
        self.select(self.forest, self.CHOP)
        before = (self.core.stars, self.core.power, self.core.kind_at(*self.forest))
        self.core.popup_content()
        after = (self.core.stars, self.core.power, self.core.kind_at(*self.forest))
        self.assertEqual(before, after)
        self.assertEqual(self.forest, self.core.selected_cell)


class TestInactiveButtonTap(TestParent):
    """ボタンが活性でないときのフィールドのタップ（FR1、FR1.1）"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)

    def tap(self, col, row):
        x = game.FIELD_X + col * game.CELL + game.CELL // 2
        y = game.TOP_BAR + row * game.CELL + game.CELL // 2
        self.test_view.pressed = True
        self.test_view.position = (x, y)
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def test_tap_without_active_button_selects_nothing_in_any_cell(self):
        """ボタンが活性でないとき、どの種類のマスをタップしても選択されず、ポップアップも出ないこと（FR1）"""
        center = (game.COLS // 2, game.ROWS // 2)
        forest_near, forest_far = (center[0] - 1, center[1]), (0, 0)
        for cell in (center, forest_near, forest_far):
            self.assertFalse(self.core.can_select(*cell), cell)
            self.tap(*cell)
            self.assertIsNone(self.core.selected_cell, cell)
            self.assertIsNone(self.core.popup_content(), cell)

    def test_two_taps_without_active_button_change_nothing(self):
        """ボタンが活性でないとき、同じマスを 2 回タップしても、何も起こらないこと（FR1.1）"""
        cell = (game.COLS // 2 - 1, game.ROWS // 2)
        before = (self.core.stars, self.core.power, self.core.kind_at(*cell))
        self.tap(*cell)
        self.tap(*cell)
        after = (self.core.stars, self.core.power, self.core.kind_at(*cell))
        self.assertEqual(before, after)
        self.assertIsNone(self.core.selected_cell)


class TestPopupLayout(unittest.TestCase):
    """ポップアップの位置の計算（FR1 から FR4）"""

    W, H = 40, 20  # ポップアップの大きさ（アイコン 16 + 数字 + 余白）

    def cell_rect(self, col, row):
        return (
            game.FIELD_X + col * game.CELL,
            game.TOP_BAR + row * game.CELL,
            game.CELL,
            game.CELL,
        )

    def overlaps(self, a, b):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah

    def test_center_cell_popup_is_right_above_the_cell_and_centered(self):
        """中央のマスは、マスの真上に、マスの中央に揃えて置くこと（FR1、FR4）"""
        col, row = game.COLS // 2, game.ROWS // 2
        cx, cy, cw, _ = self.cell_rect(col, row)
        x, y, w, h = game.popup_rect(col, row, self.W, self.H)
        self.assertEqual((self.W, self.H), (w, h))
        self.assertEqual(cy, y + h)  # ポップアップの下端がマスの上端
        self.assertEqual(cx + cw // 2, x + w // 2)  # 横の中央が一致

    def test_every_row_popup_is_above_the_cell(self):
        """全ての段で、ポップアップの下端がマスの上端に接すること。最下段も最上段も下には置かない（FR1、FR2）"""
        for row in range(game.ROWS):
            _, cy, _, _ = self.cell_rect(game.COLS // 2, row)
            _, y, _, h = game.popup_rect(game.COLS // 2, row, self.W, self.H)
            self.assertEqual(cy, y + h, row)

    def test_top_row_popup_may_overlap_the_top_bar_but_not_leave_the_screen(self):
        """最上段のポップアップは、上端の星と力の表示に重なってよいが、画面の上端を越えないこと（FR2、FR3）"""
        _, y, _, _ = game.popup_rect(game.COLS // 2, 0, self.W, self.H)
        self.assertLess(y, game.TOP_BAR)  # 上端の表示の領域に重なる
        self.assertGreaterEqual(y, 0)

    def test_popup_taller_than_the_space_above_is_kept_at_the_screen_top(self):
        """マスの上の空きより高いポップアップは、画面の上端（y = 0）に収めること（FR3）"""
        tall = game.TOP_BAR + game.CELL  # 最上段のマスの上の空き（TOP_BAR）より高い
        _, y, _, h = game.popup_rect(game.COLS // 2, 0, self.W, tall)
        self.assertEqual(0, y)
        self.assertEqual(tall, h)

    def test_left_and_right_edge_popups_stay_inside_the_screen(self):
        """左端・右端のマスは、画面の内側に収まる位置までずらすこと（FR4）"""
        x, _, _, _ = game.popup_rect(0, 4, self.W, self.H)
        self.assertEqual(0, x)
        x, _, w, _ = game.popup_rect(game.COLS - 1, 4, self.W, self.H)
        self.assertEqual(game.SCREEN_W, x + w)

    def test_every_cell_popup_is_inside_the_screen_and_clear_of_the_cell(self):
        """全てのマスで、画面内に収まり、選んだマスと重ならないこと（FR1、FR3、FR4）"""
        for row in range(game.ROWS):
            for col in range(game.COLS):
                rect = game.popup_rect(col, row, self.W, self.H)
                x, y, w, h = rect
                self.assertTrue(0 <= x and x + w <= game.SCREEN_W, (col, row))
                self.assertTrue(0 <= y and y + h <= game.SCREEN_H, (col, row))
                self.assertFalse(self.overlaps(rect, self.cell_rect(col, row)))

    def test_popup_does_not_cover_the_bottom_buttons(self):
        """下端のボタンの帯を隠さないこと（フィールドの内側に収める）"""
        field_bottom = game.TOP_BAR + game.ROWS * game.CELL
        for row in range(game.ROWS):
            for col in range(game.COLS):
                _, y, _, h = game.popup_rect(col, row, self.W, self.H)
                self.assertLessEqual(y + h, field_bottom, (col, row))


class TestPopupValueFormat(unittest.TestCase):
    """数の整形（FR3.2、FR3.3、FR3.5、FR3.6）"""

    def test_cost_has_minus_sign_and_no_unit(self):
        """コスト（減る数）は先頭に - を付け、/s は付けないこと"""
        self.assertEqual("-3", game.format_popup_value(-3))

    def test_value_has_no_per_second_unit(self):
        """時間あたりの表示（/s）を廃止し、数だけを整形すること（FR4）"""
        self.assertEqual("-12", game.format_popup_value(-12))
        self.assertNotIn("/s", game.format_popup_value(-1))


class TestPopupDraw(TestParent):
    """ポップアップの描画（FR1、FR3、NFR2、NFR4）"""

    CHOP = 0

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)
        self.forest = (self.center[0] - 1, self.center[1])

    def draw_with(self, cell, button=None):
        self.core.selected_cell = cell
        self.core.active_button = button
        self.test_view.call_params.clear()
        self.core.draw()
        return self.test_view.get_call_params()

    def popup_calls(self, calls):
        """ポップアップの背景の矩形から後ろの呼び出し"""
        for index, call in enumerate(calls):
            if call[0] == "draw_rect" and call[5] == game.POPUP_BG:
                return calls[index:]
        return []

    def inside(self, rect, x, y, w, h):
        rx, ry, rw, rh = rect
        return rx <= x and ry <= y and x + w <= rx + rw and y + h <= ry + rh

    def test_no_popup_without_selection(self):
        """選択がないときは、ポップアップを描かないこと（FR1.7）"""
        calls = self.draw_with(None)
        self.assertEqual([], self.popup_calls(calls))

    def test_no_popup_when_nothing_to_show(self):
        """出す内容がない（ボタン未押下の空き地など）ときは、描かないこと（FR1.4）"""
        self.core.on_operation(self.CHOP, *self.forest)  # 空き地にする
        calls = self.draw_with(self.forest)
        self.assertEqual([], self.popup_calls(calls))

    def test_forest_popup_draws_background_frame_icon_and_number(self):
        """森のポップアップは、背景・枠・力のアイコン・伐採コストの文字を描くこと（FR1.1、FR3.1）"""
        calls = self.draw_with(self.forest, button=self.CHOP)
        popup = self.popup_calls(calls)
        text = game.format_popup_value(-1)  # 距離 1 の消費量
        width = game.popup_size(text)[0]
        rect = game.popup_rect(*self.forest, *game.popup_size(text))
        self.assertEqual(("draw_rect", *rect, game.POPUP_BG), popup[0])
        self.assertEqual(("draw_frame", *rect, game.UI_INK), popup[1])
        icons = [c for c in popup if c[0] == "draw_icon"]
        self.assertEqual(1, len(icons))
        self.assertEqual(game.POWER_ICON, (icons[0][3], icons[0][4]))
        glyphs = [c for c in popup if c[0] == "draw_glyph"]
        self.assertEqual(len(text), len(glyphs))
        self.assertEqual(width, rect[2])
        for call in icons + glyphs:  # 全てポップアップの領域の内側
            size = game.CELL if call[0] == "draw_icon" else game.GLYPH
            self.assertTrue(self.inside(rect, call[1], call[2], size, size))

    def test_build_cost_popup_uses_consumed_resource_icon(self):
        """建設ボタン押下中の空き地は、消費する資源（家は星、店は力）のアイコンで描くこと"""
        self.core.on_operation(self.CHOP, *self.forest)
        for button, icon in ((1, game.STAR_ICON), (2, game.POWER_ICON)):
            calls = self.draw_with(self.forest, button=button)
            icons = [c for c in self.popup_calls(calls) if c[0] == "draw_icon"]
            self.assertEqual(icon, (icons[0][3], icons[0][4]), button)

    def test_popup_is_inside_the_screen_for_every_cell(self):
        """全てのマスで、ポップアップの描画が画面の内側に収まること（NFR4）"""
        for button in (self.CHOP, 1, 2):
            for row in range(game.ROWS):
                for col in range(game.COLS):
                    calls = self.draw_with((col, row), button=button)
                    for call in self.popup_calls(calls):
                        if call[0] in ("draw_rect", "draw_frame"):
                            _, x, y, w, h, _ = call
                            self.assertTrue(0 <= x and x + w <= game.SCREEN_W)
                            self.assertTrue(0 <= y and y + h <= game.SCREEN_H)

    def test_popup_is_drawn_after_the_existing_drawing(self):
        """ポップアップを足しても、既存の描画（マス・資源・ボタン・選択枠）が変わらないこと（NFR2）"""
        with_popup = self.draw_with(self.forest, button=self.CHOP)
        popup = self.popup_calls(with_popup)
        without = with_popup[: len(with_popup) - len(popup)]
        self.core.selected_cell = self.forest
        self.core.active_button = self.CHOP
        self.test_view.call_params.clear()
        with patch.object(GameCore, "popup_content", return_value=None):
            self.core.draw()
        self.assertEqual(without, self.test_view.get_call_params())


class TestPopupDeselect(TestParent):
    """選択の解除でポップアップも消える（FR4.1、FR4.2）"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.forest = (game.COLS // 2 - 1, game.ROWS // 2)

    def press_cell(self, col, row):
        self.test_view.position = (
            game.FIELD_X + col * game.CELL + game.CELL // 2,
            game.TOP_BAR + row * game.CELL + game.CELL // 2,
        )
        self.test_view.pressed = True
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def test_press_without_button_shows_no_frame_and_no_popup(self):
        """ボタン未押下でマスを選んでも、枠もポップアップも出ないこと（FR1）"""
        self.press_cell(*self.forest)
        self.assertIsNone(self.core.popup_content())
        self.test_view.call_params.clear()
        self.core.draw()
        frames = [c for c in self.test_view.get_call_params() if c[0] == "draw_frame"]
        self.assertEqual([], frames)

    def test_second_press_with_button_still_commits(self):
        """ボタンが活性なときは、同じマスをもう一度選ぶと操作が成立すること（FR4.2）"""
        supply(self.core, power=100)
        self.core.active_button = 0  # 伐採
        self.press_cell(*self.forest)
        self.press_cell(*self.forest)
        self.assertEqual("empty", self.core.kind_at(*self.forest))


def build_all(game_map, except_cells=None):
    """マップの全マスを家にする。except_cells は {(col, row): 種類} で上書きする"""
    cells = game_map._cells  # pylint: disable=W0212
    for col in range(game.COLS):
        for row in range(game.ROWS):
            cells[(col, row)] = game.Cell("house", (0, 168))
    for pos, kind in (except_cells or {}).items():
        cells[pos] = game.Cell(kind, None if kind == "empty" else (0, 88))


class TestEndConditionMap(unittest.TestCase):
    """終了条件の判定の材料（FR1）"""

    def setUp(self):
        self.map = game.GameMap(choice=first_choice)

    def test_is_full_only_when_every_cell_is_house_or_shop(self):
        """全マスが家か店のときだけ真。森か空き地が 1 つでもあれば偽（FR1）"""
        build_all(self.map)
        self.map._cells[(0, 0)] = game.Cell("shop", (0, 184))  # pylint: disable=W0212
        self.assertTrue(self.map.is_full())
        build_all(self.map, {(0, 0): "forest"})
        self.assertFalse(self.map.is_full())
        build_all(self.map, {(0, 0): "empty"})
        self.assertFalse(self.map.is_full())


class TestEndJudgment(TestParent):
    """操作が成立した直後に、クリア・ゲームオーバーを判定する（FR1、FR2、FR6）"""

    CHOP, HOUSE_BUTTON = 0, 1

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.map = self.core._map  # pylint: disable=W0212

    def test_result_is_none_at_start(self):
        """開始時は終了していないこと"""
        self.assertIsNone(self.core.result)

    def test_clear_when_last_cell_is_built(self):
        """最後の空き地に建てて全マスが建物になった直後は clear。実行可能なアクションが無くても clear を先に判定する（FR1、FR6）"""
        build_all(self.map, {(0, 0): "empty"})
        supply(self.core, stars=self.map.build_cost("house"), power=0)
        self.core.on_operation(self.HOUSE_BUTTON, 0, 0)
        self.assertEqual("clear", self.core.result)

    def test_no_game_over_even_when_no_action_is_affordable(self):
        """実行できる資源がなくなっても、game over にならないこと（ID-018 FR3）"""
        build_all(self.map, {(0, 1): "forest", (0, 0): "forest"})
        chop = self.map.clear_cost(0, 1)
        supply(self.core, stars=0, power=chop)
        self.core.on_operation(self.CHOP, 0, 1)
        # 操作後: 星 = 距離 + 1、力 = 0。空き地の家のコストは家の数、残る森のコストは距離 8
        self.assertLess(self.core.stars, self.map.build_cost("house"))
        self.assertIsNone(self.core.result)

    def test_operation_with_negative_resources_does_not_end_the_game(self):
        """資源がマイナスになる操作でも、clear でも game over でもないこと（ID-018 FR1、FR3）"""
        supply(self.core, stars=0, power=0)
        self.core.on_operation(self.CHOP, game.COLS // 2 + 1, game.ROWS // 2)
        self.assertLess(self.core.power, 0)
        self.assertIsNone(self.core.result)


class TestGracePeriod(TestParent):
    """猶予期間。星または力がマイナスのとき、残り猶予回数でカウントダウンする（ID-019 FR1〜FR5）"""

    HOUSE_BUTTON = 1
    SHOP_BUTTON = 2
    CELLS = [(col, 0) for col in range(game.COLS)]  # 建てる空き地の候補

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.map = self.core._map  # pylint: disable=W0212
        # 空き地の候補以外は家にする（全マスが建物になる＝クリアを避けるため、候補は余分に残す）
        build_all(self.map, {pos: "empty" for pos in self.CELLS})
        self.next_cell = 0

    def act_house(self, stars_left, power_before=0):
        """家を建てる。操作後の星が stars_left になるように、操作前の星を決める"""
        supply(
            self.core,
            stars=self.map.build_cost("house") + stars_left,
            power=power_before,
        )
        self.core.on_operation(self.HOUSE_BUTTON, *self.CELLS[self.next_cell])
        self.next_cell += 1

    def act_shop(self, power_left):
        """店を建てる。操作後の力が power_left になるように、操作前の力を決める"""
        cell = self.CELLS[self.next_cell]
        cost = self.map.build_cost_at("shop", *cell)
        supply(self.core, stars=0, power=cost + power_left)
        self.core.on_operation(self.SHOP_BUTTON, *cell)
        self.next_cell += 1

    def test_no_grace_at_start(self):
        """開始時は猶予期間ではないこと（FR1）"""
        self.assertIsNone(self.core.grace_remaining)

    def test_grace_starts_with_full_count_when_stars_go_negative(self):
        """星がマイナスになったアクションの直後は、残り猶予回数が 5 で、そのアクション自体では減らない（FR1.1）"""
        self.act_house(stars_left=-1)
        self.assertEqual(game.GRACE_ACTIONS, self.core.grace_remaining)
        self.assertEqual(5, game.GRACE_ACTIONS)

    def test_grace_starts_when_only_power_goes_negative(self):
        """力だけがマイナスになったときも、猶予期間が始まること（FR1）"""
        self.act_shop(power_left=-1)
        self.assertGreaterEqual(self.core.stars, 0)
        self.assertEqual(game.GRACE_ACTIONS, self.core.grace_remaining)

    def test_each_action_during_grace_decrements_by_one(self):
        """猶予期間中は、アクションを 1 回実行するごとに残り猶予回数が 1 減ること（FR1.2）"""
        self.act_house(stars_left=-1)
        for done in range(1, 4):
            self.act_house(stars_left=-1)
            self.assertEqual(game.GRACE_ACTIONS - done, self.core.grace_remaining)

    def test_both_negative_counts_once_per_action(self):
        """星と力の両方がマイナスでも、1 回のアクションにつき 1 しか減らないこと（FR1）"""
        self.act_house(stars_left=-1, power_before=-(10**6))
        self.assertLess(self.core.power, 0)
        self.act_house(stars_left=-1, power_before=-(10**6))
        self.assertEqual(game.GRACE_ACTIONS - 1, self.core.grace_remaining)

    def test_recovery_ends_grace_and_resets_count(self):
        """アクションの後に星と力が 0 以上になったら、猶予期間を終了してリセットすること（FR2）"""
        self.act_house(stars_left=-1)
        self.act_house(stars_left=-1)
        self.act_house(stars_left=0)
        self.assertIsNone(self.core.grace_remaining)

    def test_negative_again_restarts_with_full_count(self):
        """猶予期間の終了後に再びマイナスになったら、5 から再開すること（FR4）"""
        self.act_house(stars_left=-1)
        self.act_house(stars_left=-1)
        self.act_house(stars_left=0)
        self.act_house(stars_left=-1)
        self.assertEqual(game.GRACE_ACTIONS, self.core.grace_remaining)

    def test_game_over_when_count_reaches_zero_and_still_negative(self):
        """残り猶予回数が 0 になったアクションでもマイナスのままなら、game over（FR3）"""
        self.act_house(stars_left=-1)  # 猶予開始（残り 5）
        for _ in range(game.GRACE_ACTIONS - 1):  # 残り 4、3、2、1
            self.act_house(stars_left=-1)
            self.assertIsNone(self.core.result)
        self.act_house(stars_left=-1)  # 残り 0
        self.assertEqual(0, self.core.grace_remaining)
        self.assertEqual("game over", self.core.result)

    def test_no_game_over_when_recovered_on_the_last_grace_action(self):
        """残り猶予回数が 0 になったアクションで両方が 0 以上になったら、game over にならないこと（FR3）"""
        self.act_house(stars_left=-1)
        for _ in range(game.GRACE_ACTIONS - 1):
            self.act_house(stars_left=-1)
        self.act_house(stars_left=0)
        self.assertIsNone(self.core.result)
        self.assertIsNone(self.core.grace_remaining)

    def test_clear_takes_priority_over_game_over(self):
        """最後のマスを建てて全マスが建物になったら、猶予が尽きていても clear であること（FR5）"""
        build_all(self.map, {(0, 0): "empty"})
        self.core._grace_remaining = 1  # pylint: disable=W0212
        self.core.on_operation(self.HOUSE_BUTTON, 0, 0)
        self.assertEqual("clear", self.core.result)

    def test_restart_resets_grace(self):
        """ゲームの初期化で、猶予期間もリセットされること（FR5）"""
        self.act_house(stars_left=-1)
        self.core.restart()
        self.assertIsNone(self.core.grace_remaining)

    def test_button_press_alone_does_not_count(self):
        """ボタンの操作だけでは、残り猶予回数が減らないこと（FR1.2）"""
        self.act_house(stars_left=-1)
        x, y, w, h = self.core.button_rect(0)
        self.test_view.position = (x + w // 2, y + h // 2)
        self.test_view.pressed = True
        self.core.update()
        self.assertEqual(game.GRACE_ACTIONS, self.core.grace_remaining)


class TestEndInput(TestParent):
    """終了中の入力と初期化（FR4.1、FR5）"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)

    def press(self, x, y):
        self.test_view.position = (x, y)
        self.test_view.pressed = True
        self.core.update()
        self.test_view.pressed = False
        self.core.update()

    def press_popup(self):
        x, y, w, h = game.end_popup_rect()
        self.press(x + w // 2, y + h // 2)

    def test_popup_rect_is_centered_and_inside_screen(self):
        """ポップアップの領域は画面の中央にあり、画面内に収まること"""
        x, y, w, h = game.end_popup_rect()
        self.assertEqual(game.SCREEN_W // 2, x + w // 2)
        self.assertEqual(game.SCREEN_H // 2, y + h // 2)
        self.assertTrue(0 <= x and x + w <= game.SCREEN_W)
        self.assertTrue(0 <= y and y + h <= game.SCREEN_H)

    def test_button_and_cell_presses_are_ignored_while_ended(self):
        """終了中は、ボタンとマスの押下を受け付けないこと（FR5）"""
        self.core.result = "clear"
        bx, by, bw, bh = self.core.button_rect(0)
        self.press(bx + bw // 2, by + bh // 2)
        self.assertIsNone(self.core.active_button)
        self.core.active_button = 0
        cx = game.FIELD_X + game.CELL // 2  # マス (0, 0)。ポップアップの外側
        cy = game.TOP_BAR + game.CELL // 2
        self.press(cx, cy)
        self.assertIsNone(self.core.selected_cell)
        self.assertEqual("clear", self.core.result)

    def test_press_outside_popup_does_nothing(self):
        """ポップアップの外側の押下は、初期化しないこと（FR5）"""
        self.core.result = "game over"
        supply(self.core, stars=50, power=9)
        self.press(0, 0)
        self.assertEqual("game over", self.core.result)
        self.assertEqual((50, 9), (self.core.stars, self.core.power))

    def test_press_inside_popup_restarts_the_game(self):
        """ポップアップの内側の押下で、ゲームが開始時の状態に戻ること（FR4.1）"""
        self.core.result = "clear"
        supply(self.core, stars=50, power=9)
        self.core.active_button = 1
        self.core.selected_cell = (2, 2)
        self.core._map.clear(*self.center)  # pylint: disable=W0212
        self.press_popup()
        self.assertIsNone(self.core.result)
        self.assertEqual(
            (game.INITIAL_STARS, game.INITIAL_POWER), (self.core.stars, self.core.power)
        )
        self.assertIsNone(self.core.active_button)
        self.assertIsNone(self.core.selected_cell)
        kinds = [
            self.core.kind_at(col, row)
            for col in range(game.COLS)
            for row in range(game.ROWS)
        ]
        self.assertEqual(0, kinds.count("house"))  # 初期配置の家はない
        self.assertEqual(game.COLS * game.ROWS - 1, kinds.count("forest"))
        self.assertEqual("empty", self.core.kind_at(*self.center))

    def test_game_is_playable_again_after_restart(self):
        """初期化の後は、通常どおり操作できること"""
        self.core.result = "clear"
        self.press_popup()
        self.core.active_button = 0
        cx = game.FIELD_X + (self.center[0] + 1) * game.CELL + game.CELL // 2
        cy = game.TOP_BAR + self.center[1] * game.CELL + game.CELL // 2
        self.press(cx, cy)
        self.assertEqual((self.center[0] + 1, self.center[1]), self.core.selected_cell)


class TestEndPopupDraw(TestParent):
    """終了ポップアップの描画（FR3.1、FR3.2）"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)

    def draw_popup_calls(self):
        """ポップアップの背景より後（最前面）に描かれた呼び出し"""
        self.test_view.call_params.clear()
        self.core.draw()
        calls = self.test_view.get_call_params()
        bg = ("draw_rect", *game.end_popup_rect(), game.POPUP_BG)
        self.assertIn(bg, calls)
        return calls[calls.index(bg) + 1 :]

    def glyph_calls(self, text, x, y):
        """text を (x, y) から 1 文字ずつ描く draw_glyph の呼び出し（文字コードから求める）"""
        return [
            (
                "draw_glyph",
                x + index * game.GLYPH,
                y,
                game.FONT_U + (ord(char) % 16) * game.GLYPH,
                game.FONT_V + (ord(char) - 0x20) // 16 * game.GLYPH,
            )
            for index, char in enumerate(text)
        ]

    def expected_text(self, first_line):
        left, top, width, _ = game.end_popup_rect()
        first_x = left + (width - game.GLYPH * len(first_line)) // 2
        second_x = left + (width - game.GLYPH * len(game.END_RESTART_TEXT)) // 2
        second_y = top + game.END_PAD + game.GLYPH + game.END_LINE_GAP
        return self.glyph_calls(first_line, first_x, top + game.END_PAD) + (
            self.glyph_calls(game.END_RESTART_TEXT, second_x, second_y)
        )

    def test_nothing_is_drawn_while_playing(self):
        """終了していないときは、ポップアップを描かないこと"""
        self.core.draw()
        rect = ("draw_rect", *game.end_popup_rect(), game.POPUP_BG)
        self.assertNotIn(rect, self.test_view.get_call_params())

    def test_clear_popup_text(self):
        """clear のとき、1 行目 clear、2 行目 tap to restart が 1 文字ずつ描かれること（FR3.1）"""
        self.core.result = "clear"
        glyphs = [c for c in self.draw_popup_calls() if c[0] == "draw_glyph"]
        self.assertEqual(self.expected_text("clear"), glyphs)

    def test_game_over_popup_text(self):
        """game over のとき、1 行目 game over、2 行目 tap to restart が描かれること（FR3.1）"""
        self.core.result = "game over"
        glyphs = [c for c in self.draw_popup_calls() if c[0] == "draw_glyph"]
        self.assertEqual(self.expected_text("game over"), glyphs)

    def test_popup_has_frame_and_is_topmost(self):
        """ポップアップの枠が領域に描かれ、背景より後に文字が描かれること（FR3.2）"""
        self.core.result = "clear"
        calls = self.draw_popup_calls()
        self.assertIn(("draw_frame", *game.end_popup_rect(), game.UI_INK), calls)
        self.assertEqual("draw_glyph", self.test_view.get_call_params()[-1][0])


class TestGainEffect(TestParent):
    """獲得した資源のアイコンと数が、対象マスの上部から上昇して止まり、消える（ID-013）"""

    CHOP, HOUSE_BUTTON, SHOP_BUTTON = 0, 1, 2

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)
        self.center = (game.COLS // 2, game.ROWS // 2)

    def make_empty(self, col, row):
        self.core._map.clear(col, row)  # pylint: disable=W0212

    def operate(self, button, col, row):
        """操作の成立だけを起こす（画面の押下は経由しない）。効果の経過は 0 フレーム"""
        self.core.on_operation(button, col, row)

    def advance(self, frames):
        for _ in range(frames):
            self.core.update()

    def effect_calls(self):
        """色つきで描かれた、獲得効果のアイコンと数字の呼び出し（赤で描く資源表示は除く）"""
        self.test_view.call_params.clear()
        self.core.draw()
        return [
            c
            for c in self.test_view.get_call_params()
            if c[0] in ("draw_icon", "draw_glyph") and len(c) == 6 and c[5] != game.RED
        ]

    def expected(self, col, row, resource, amount, age):
        """期待する描画。アイコンの左に数字が続く。上昇は進行に比例し、止まった後は動かない"""
        icon = {"stars": game.STAR_ICON, "power": game.POWER_ICON}[resource]
        text = str(amount)
        width = game.CELL + game.POPUP_GAP + game.GLYPH * len(text)
        cell_x = game.FIELD_X + col * game.CELL
        x = min(max(cell_x + game.CELL // 2 - width // 2, 0), game.SCREEN_W - width)
        rise = game.EFFECT_RISE * min(age, game.EFFECT_RISE_FRAMES)
        y = game.TOP_BAR + row * game.CELL - rise // game.EFFECT_RISE_FRAMES
        ink = game.EFFECT_INK[resource]
        glyphs = [
            (
                "draw_glyph",
                x + game.CELL + game.POPUP_GAP + index * game.GLYPH,
                y + (game.CELL - game.GLYPH) // 2,
                game.FONT_U + (ord(char) % 16) * game.GLYPH,
                game.FONT_V + (ord(char) - 0x20) // 16 * game.GLYPH,
                ink,
            )
            for index, char in enumerate(text)
        ]
        return [("draw_icon", x, y, *icon, ink)] + glyphs

    def test_chop_shows_star_effect_with_gain(self):
        """伐採で、獲得した星の数（距離 + 1）が、星の色で対象マスの上部に出ること（FR1、FR1.4）"""
        col, row = self.center[0] - 1, self.center[1]
        distance = 1
        self.operate(self.CHOP, col, row)
        self.assertEqual(
            self.expected(col, row, "stars", distance + 1, 0), self.effect_calls()
        )

    def test_house_shows_power_effect_with_gain(self):
        """家の建設で、獲得した力の数（家の数 + 2）が、力の色で出ること（FR1、FR1.4）"""
        self.make_empty(0, 0)
        supply(self.core, stars=5)
        self.operate(self.HOUSE_BUTTON, 0, 0)
        gain = (
            0 + 1
        ) + 1  # 建てる前の家の数（最初の 1 軒は 0）+ 1 = 消費量、獲得量 = 消費量 + 1
        self.assertEqual(self.expected(0, 0, "power", gain, 0), self.effect_calls())

    def test_shop_shows_star_effect_with_gain(self):
        """店の建設で、獲得した星の数（店の数 x 2 + 3）が出ること（FR1）"""
        self.make_empty(4, 0)
        supply(self.core, power=5)
        self.operate(self.SHOP_BUTTON, 4, 0)
        gain = 0 * 2 + 3  # 建てる前の店の数は 0
        self.assertEqual(self.expected(4, 0, "stars", gain, 0), self.effect_calls())

    def test_effect_rises_then_holds_then_disappears(self):
        """上昇して止まり、止まったまま保持され、寿命が尽きたら消えること（FR2、FR1.1）"""
        col, row = self.center[0] - 1, self.center[1]
        self.operate(self.CHOP, col, row)
        lifetime = game.EFFECT_RISE_FRAMES + game.EFFECT_HOLD_FRAMES
        for age in (
            1,
            game.EFFECT_RISE_FRAMES // 2,
            game.EFFECT_RISE_FRAMES,
            lifetime - 1,
        ):
            with self.subTest(age=age):
                self.core = GameCore(choice=first_choice)
                self.operate(self.CHOP, col, row)
                self.advance(age)
                self.assertEqual(
                    self.expected(col, row, "stars", 2, age), self.effect_calls()
                )
        self.core = GameCore(choice=first_choice)
        self.operate(self.CHOP, col, row)
        self.advance(lifetime)
        self.assertEqual([], self.effect_calls())

    def test_effect_appears_even_when_resources_are_short(self):
        """資源が足りなくても操作が成立するので、効果を出すこと（ID-018 FR2）"""
        col, row = self.center[0] - 1, self.center[1]
        supply(self.core, power=0)
        self.operate(self.CHOP, col, row)
        self.assertEqual(self.expected(col, row, "stars", 2, 0), self.effect_calls())

    def test_restart_clears_effects(self):
        """ゲームを最初からやり直すと、効果が消えること（FR3）"""
        self.operate(self.CHOP, self.center[0] - 1, self.center[1])
        self.core.restart()
        self.assertEqual([], self.effect_calls())

    def test_multiple_effects_and_input_are_not_blocked(self):
        """複数の効果が同時に出て、効果の最中も操作を受け付けること（FR1、NFR1）"""
        self.operate(self.CHOP, self.center[0] - 1, self.center[1])
        self.advance(3)
        self.operate(self.CHOP, self.center[0] + 1, self.center[1])  # 力は不足（-1）
        self.operate(self.CHOP, self.center[0], self.center[1] - 1)
        expected = (
            self.expected(self.center[0] - 1, self.center[1], "stars", 2, 3)
            + self.expected(self.center[0] + 1, self.center[1], "stars", 2, 0)
            + self.expected(self.center[0], self.center[1] - 1, "stars", 2, 0)
        )
        self.assertEqual(expected, self.effect_calls())

    def test_effect_has_no_frame_or_background_and_is_before_end_popup(self):
        """枠と背景を描かず、終了ポップアップより前（下）に描くこと（FR1.2）"""
        self.operate(self.CHOP, self.center[0] - 1, self.center[1])
        self.test_view.call_params.clear()
        self.core.draw()
        before = [c[0] for c in self.test_view.get_call_params()]
        self.core.result = "clear"
        self.test_view.call_params.clear()
        self.core.draw()
        after = self.test_view.get_call_params()
        # 終了ポップアップを足しても、効果の描画の数は変わらず、枠と背景が増えるのはポップアップの分だけ
        self.assertEqual(
            before.count("draw_rect") + 1, [c[0] for c in after].count("draw_rect")
        )
        self.assertEqual(
            before.count("draw_frame") + 1, [c[0] for c in after].count("draw_frame")
        )
        icon_index = next(
            i for i, c in enumerate(after) if c[0] == "draw_icon" and len(c) == 6
        )
        popup_index = after.index(("draw_rect", *game.end_popup_rect(), game.POPUP_BG))
        self.assertLess(icon_index, popup_index)

    def test_effect_is_clamped_inside_the_screen(self):
        """左端のマスでも、アイコンと数字が画面の内側に収まること（FR1）"""
        self.make_empty(0, 0)
        supply(self.core, stars=5)
        self.operate(self.HOUSE_BUTTON, 0, 0)
        for call in self.effect_calls():
            self.assertGreaterEqual(call[1], 0)


class TestPyxelViewInk(unittest.TestCase):
    """色を指定した描画（ID-013）。指定しないときは、これまでの UI の色（紺）"""

    def test_draw_icon_with_ink(self):
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_icon(4, 4, 80, 200, 10)
        self.assertEqual(
            [("pal", (7, 10)), ("blt", (4, 4, 0, 80, 200, 16, 16, 1)), ("pal", ())],
            [(c[0], c[1]) for c in fake.method_calls],
        )

    def test_draw_glyph_with_ink(self):
        fake = MagicMock()
        with patch.dict(sys.modules, {"pyxel": fake}):
            game.PyxelView().draw_glyph(24, 8, 88, 40, 14)
        self.assertEqual(
            [("pal", (0, 14)), ("blt", (24, 8, 0, 88, 40, 8, 8, 1)), ("pal", ())],
            [(c[0], c[1]) for c in fake.method_calls],
        )


class TestResourceDisplay(TestParent):
    """資源表示の変更（ID-021）。左寄せ、マイナスの赤表示、右上の残り猶予回数"""

    OLD_HUD_X = 4  # 変更前の星のアイコンの x

    def setUp(self):
        super().setUp()
        self.core = GameCore(choice=first_choice)

    def drawn(self):
        self.test_view.call_params.clear()
        self.core.draw()
        return self.test_view.get_call_params()

    @staticmethod
    def glyph(char):
        code = ord(char)
        return (
            game.FONT_U + (code % 16) * game.GLYPH,
            game.FONT_V + (code - 0x20) // 16 * game.GLYPH,
        )

    def grace_frames(self, calls):
        """右上の猶予表示の矩形（画面の右半分に描かれた枠）"""
        return [c for c in calls if c[0] == "draw_frame" and c[1] >= game.SCREEN_W // 2]

    def test_hud_moves_left(self):
        """FR1: 星と力のアイコンと数が、現行より左にあり、ブロック幅は 64 のままであること"""
        calls = self.drawn()
        icons = [c for c in calls if c[0] == "draw_icon" and c[2] == 4]
        self.assertLess(icons[0][1], self.OLD_HUD_X)
        self.assertEqual(game.HUD_BLOCK_W, icons[1][1] - icons[0][1])
        self.assertEqual(64, game.HUD_BLOCK_W)
        self.assertEqual(20, game.HUD_NUMBER_DX)

    def test_negative_number_is_red(self):
        """FR2: マイナスの数（- を含む）が赤で、0 以上の数は色を指定せずに描かれること"""
        supply(self.core, stars=-3, power=7)
        calls = self.drawn()
        star_x = game.HUD_X + game.HUD_NUMBER_DX
        power_x = game.HUD_X + game.HUD_BLOCK_W + game.HUD_NUMBER_DX
        for index, char in enumerate("-3"):
            u, v = self.glyph(char)
            self.assertIn(
                ("draw_glyph", star_x + index * game.GLYPH, 9, u, v, game.RED), calls
            )
        u, v = self.glyph("7")
        self.assertIn(("draw_glyph", power_x, 9, u, v), calls)  # 色の指定なし

    def test_negative_power_is_red_independently(self):
        """FR2: 力だけがマイナスのとき、力の数だけが赤になること"""
        supply(self.core, stars=2, power=-1)
        calls = self.drawn()
        star_x = game.HUD_X + game.HUD_NUMBER_DX
        power_x = game.HUD_X + game.HUD_BLOCK_W + game.HUD_NUMBER_DX
        u, v = self.glyph("2")
        self.assertIn(("draw_glyph", star_x, 9, u, v), calls)
        u, v = self.glyph("-")
        self.assertIn(("draw_glyph", power_x, 9, u, v, game.RED), calls)

    def test_grace_count_is_drawn_in_red_frame(self):
        """FR3: 猶予期間中は、右上に残り猶予回数の赤い数字と、それを囲む赤い矩形を描くこと"""
        supply(self.core, stars=-1)
        self.core._grace_remaining = 4  # pylint: disable=W0212
        calls = self.drawn()
        frames = self.grace_frames(calls)
        self.assertEqual(1, len(frames))
        _, fx, fy, fw, fh, color = frames[0]
        self.assertEqual(game.RED, color)
        u, v = self.glyph("4")
        digits = [c for c in calls if c[0] == "draw_glyph" and c[3:5] == (u, v)]
        grace = [c for c in digits if c[1] >= game.SCREEN_W // 2]
        self.assertEqual(1, len(grace))
        _, gx, gy, _, _, ink = grace[0]
        self.assertEqual(game.RED, ink)
        self.assertEqual(9, gy)  # 星・力の数字と同じ高さ
        self.assertEqual(game.SCREEN_W - 4, fx + fw)  # 右端との隙間は 4
        self.assertTrue(fx < gx and gx + game.GLYPH < fx + fw)  # 数字が矩形の内側
        self.assertTrue(fy < gy and gy + game.GLYPH < fy + fh)
        self.assertLessEqual(fx + fw, game.SCREEN_W)

    def test_grace_display_hidden_when_not_in_grace(self):
        """FR4: 星と力の両方が 0 以上のとき、猶予表示（矩形と赤い数字）を描かないこと"""
        supply(self.core, stars=0, power=0)
        calls = self.drawn()
        self.assertEqual([], self.grace_frames(calls))
        self.assertEqual(
            [], [c for c in calls if c[0] == "draw_glyph" and c[-1] == game.RED]
        )

    def test_grace_display_does_not_overlap_resources(self):
        """FR5: 猶予表示の矩形が、力の数（最大 6 文字）の右端と重ならないこと"""
        supply(self.core, stars=-1)
        self.core._grace_remaining = 5  # pylint: disable=W0212
        frames = self.grace_frames(self.drawn())
        power_number_x = game.HUD_X + game.HUD_BLOCK_W + game.HUD_NUMBER_DX
        self.assertGreaterEqual(frames[0][1], power_number_x + 6 * game.GLYPH)
