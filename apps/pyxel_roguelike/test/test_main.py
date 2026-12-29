import json
import random
import sys
import unittest
from unittest.mock import MagicMock, patch, call as expected_call
from src.main import (
    App,
    IView,
    GameCore,
    hp_bar_width,
    Floor,
    wall_parts,
    MAP_ORIGIN_Y,
    MAP_WIDTH,
    MAP_HEIGHT,
    STATUS_BG_COLOR,
    camera_origin,
    SAMPLE_FLOOR,
    FLOORS,
    FLOOR_WIDTH,
    FLOOR_HEIGHT,
    ROOM_COUNT,
    ROOM_MIN,
    ROOM_MAX,
    ROOM_WALL_MIN,
    Room,
    generate_rooms,
    ADJACENT_ROOMS,
    choose_links,
    carve_corridor,
    build_floor_rows,
    STAIRS_COUNT,
    ENEMY_COUNT,
    ENEMY_LIMIT,
    SPAWN_INTERVAL,
    spawn_cells,
    place_features,
    generate_floor,
    PLAYER_SPRITE,
    STAIRS_SPRITE,
    ENEMY_TIERS,
    EnemyTier,
    enemy_tier,
    PLAYER_ATTACK,
    INITIAL_HP,
    ATTACK_INTERVAL,
    DAMAGE_FRAMES,
    TEXT_WIDTH,
    TEXT_HEIGHT,
    player_start,
    next_step,
    visible_tiles,
    VISION_RADIUS,
    WAIT_FRAMES,
    MOVE_FRAMES,
    FLOOR_COLOR,
    WALL_COLOR,
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    STATUS_HEIGHT,
    TILE_SIZE,
    FLOOR_LABEL_POS,
    HP_BAR_X,
    HP_BAR_Y,
    HP_BAR_WIDTH,
    HP_BAR_HEIGHT,
    HP_TEXT_POS,
    LEVEL_TEXT_POS,
    EXP_BAR_X,
    EXP_BAR_WIDTH,
    EXP_FILL_COLOR,
    required_exp,
    HP_BACK_COLOR,
    HP_FILL_COLOR,
    POTION_ICON_SPRITE,
    POPUP_TEXT_SCALE,
    STARTUP_INPUT_GUARD_FRAMES,
    POPUP_FRAMES,
    POPUP_MAX_CHARS,
    GLYPH_BLANK,
    GLYPH_SIZE,
    PANEL_PADDING,
    PANEL_BORDER,
    PANEL_BG_COLOR,
    PANEL_BORDER_COLOR,
    PyxelView,
    font_sprite,
    EFFECT_FRAMES,
    ENEMY_EFFECT_ORIGIN,
    PLAYER_EFFECT_ORIGIN,
    effect_sprite,
    CHECK_SPRITE,
    CHECK_FRAMES,
    LUNGE_OFFSETS,
    DAMAGE_SHIFT,
    RUN_WAIT_FRAMES,
    RUN_MOVE_FRAMES,
    RUN_BUTTON_CENTER,
    BUTTON_RADIUS,
    BUTTON_COLOR,
    RUN_BUTTON_PRESSED_COLOR,
    BUTTON_BORDER_COLOR,
    RUN_BUTTON_ICON_SPRITE,
    on_button,
    ITEM_BUTTON_CENTER,
    ITEM_BUTTON_DISABLED_COLOR,
    ITEM_BUTTON_DISABLED_BORDER_COLOR,
    MODE_BUTTON_CENTER,
    MODE_STAIRS_ICON_SPRITE,
    MODE_EXPLORE_ICON_SPRITE,
    explore_step,
    weapon_attack,
    WEAPON_SPRITE,
    ATTACK_ICON_POS,
    ATTACK_TEXT_POS,
    CLEAR_FLOOR,
    GEM_SPRITE,
    GOLD_SPRITE,
    clear_floor,
    GAME_CLEAR_TEXT,
    RESTART_TEXT,
)

# 1 階の敵。段階の指定が無いテストは、この値で確かめる
ENEMY_HP = enemy_tier(1).hp
ENEMY_ATTACK = enemy_tier(1).attack
ENEMY_SPRITE = enemy_tier(1).sprite
# 倒れずに攻撃を受け続ける敵
TOUGH_ENEMY_TIERS = (
    EnemyTier(100, ENEMY_TIERS[0].attack, ENEMY_SPRITE, ENEMY_TIERS[0].exp),
)


class TestView(IView):
    def __init__(self):
        self.call_params = []
        self.tapped = False
        self.released = False
        self.tap_pos = (0, 0)
        self.hold_pos = None

    def draw_text(self, x, y, text):
        self.call_params.append(("draw_text", x, y, text))

    def draw_rect(self, x, y, w, h, color):
        self.call_params.append(("draw_rect", x, y, w, h, color))

    def draw_sprite(self, x, y, sprite):
        self.call_params.append(("draw_sprite", x, y, sprite))

    def draw_big_text(self, x, y, text, scale):
        self.call_params.append(("draw_big_text", x, y, text, scale))

    def tap_position(self):
        return self.tap_pos if self.tapped else None

    def is_released(self):
        return self.released

    def hold_position(self):
        return self.hold_pos

    def draw_circle(self, x, y, r, color):
        self.call_params.append(("draw_circle", x, y, r, color))

    def get_call_params(self):
        return self.call_params


def press_and_release(test_view, core, pos=(100, 150)):
    """画面を押して（1 フレーム）、離す（次の 1 フレーム）。ポップアップはこれで閉じる"""
    test_view.tapped = True
    test_view.tap_pos = pos
    core.update()
    test_view.tapped = False
    test_view.released = True
    core.update()
    test_view.released = False


# 移動モードボタンのアイコン（地図の階段と同じ絵なので、位置も合わせて見分ける）
MODE_STAIRS_ICON_CALL = (
    "draw_sprite",
    MODE_BUTTON_CENTER[0] - TILE_SIZE // 2,
    MODE_BUTTON_CENTER[1] - TILE_SIZE // 2,
    MODE_STAIRS_ICON_SPRITE,
)


def without_buttons(calls):
    """描画の呼び出しから、常に表示する画面下部のボタン（円・アイコン・個数）を除く"""
    return [
        c
        for c in calls
        if c[0] != "draw_circle"
        and c[-1]
        not in (RUN_BUTTON_ICON_SPRITE, POTION_ICON_SPRITE, MODE_EXPLORE_ICON_SPRITE)
        and c != MODE_STAIRS_ICON_CALL
        and not (c[0] == "draw_text" and c[-1].startswith("x"))
    ]


class TestParent(unittest.TestCase):
    def setUp(self):
        self.test_view = TestView()
        self.patcher_view = patch(
            "src.main.PyxelView.create", return_value=self.test_view
        )
        self.mock_view = self.patcher_view.start()

    def tearDown(self):
        self.patcher_view.stop()


class TestScreenLayout(unittest.TestCase):
    def test_screen_and_status_size(self):
        """画面は 150x200、ステータスは 16px（2 タイル分）で、タイルは 8x8 であること"""
        self.assertEqual((150, 200), (SCREEN_WIDTH, SCREEN_HEIGHT))
        self.assertEqual(16, STATUS_HEIGHT)
        self.assertEqual(STATUS_HEIGHT, TILE_SIZE * 2)


class TestHpBarWidth(unittest.TestCase):
    def test_full(self):
        """HP が満タンなら、バーは全幅であること"""
        self.assertEqual(40, hp_bar_width(10, 10, 40))

    def test_half(self):
        """HP が半分なら、バーは全幅の半分（全幅 × HP ÷ 最大 HP）であること"""
        self.assertEqual(40 * 5 // 10, hp_bar_width(5, 10, 40))

    def test_zero(self):
        """HP が 0 なら、バーの塗りは 0 であること"""
        self.assertEqual(0, hp_bar_width(0, 10, 40))


class TestHpBarWidthEdge(unittest.TestCase):
    def test_over_max_is_clamped_to_full(self):
        """HP が最大 HP を超えても、バーは全幅を超えないこと"""
        self.assertEqual(40, hp_bar_width(15, 10, 40))

    def test_negative_is_clamped_to_zero(self):
        """HP が負でも、バーの塗りは 0 であること"""
        self.assertEqual(0, hp_bar_width(-3, 10, 40))

    def test_zero_max_hp_does_not_divide_by_zero(self):
        """最大 HP が 0 でも、例外にならず塗りは 0 であること"""
        self.assertEqual(0, hp_bar_width(0, 0, 40))


class TestGameCoreStatus(TestParent):
    def draw_calls(self, **kwargs):
        core = GameCore(**kwargs)
        core.draw()
        return self.test_view.get_call_params()

    def test_draw_floor_label(self):
        """階数が B1 としてステータス領域に描かれること"""
        calls = self.draw_calls()
        self.assertIn(("draw_text", *FLOOR_LABEL_POS, "B1"), calls, calls)

    def test_draw_hp_bar_fill_is_proportional(self):
        """HP バーの塗りが、全幅 × HP ÷ 最大 HP の幅で描かれること"""
        calls = self.draw_calls(hp=5, max_hp=10)
        fill = HP_BAR_WIDTH * 5 // 10
        self.assertIn(
            ("draw_rect", HP_BAR_X, HP_BAR_Y, fill, HP_BAR_HEIGHT, HP_FILL_COLOR),
            calls,
            calls,
        )

    def test_draw_hp_bar_background_has_full_width(self):
        """HP バーの背景が、全幅で描かれること（減った分が見える）"""
        calls = self.draw_calls(hp=5, max_hp=10)
        self.assertIn(
            (
                "draw_rect",
                HP_BAR_X,
                HP_BAR_Y,
                HP_BAR_WIDTH,
                HP_BAR_HEIGHT,
                HP_BACK_COLOR,
            ),
            calls,
            calls,
        )

    def test_draw_hp_text_current_over_max(self):
        """HP バーの横に、現在値/最大値（n/n）が描かれること"""
        calls = self.draw_calls(hp=5, max_hp=10)
        self.assertIn(("draw_text", *HP_TEXT_POS, "5/10"), calls, calls)

    def test_draw_level(self):
        """レベルが LV の後に続けて描かれること"""
        calls = self.draw_calls(level=3)
        self.assertIn(("draw_text", *LEVEL_TEXT_POS, "LV3"), calls, calls)

    def test_exp_bar_fill_is_the_ratio_to_the_required_exp(self):
        """経験値のバーの塗りは、全幅 × 経験値 ÷ そのレベルの必要経験値（切り捨て）で、背景は全幅であること"""
        for level, exp in ((1, 0), (1, required_exp(1) // 2), (3, required_exp(3) - 1)):
            with self.subTest(level=level, exp=exp):
                self.test_view.call_params.clear()
                calls = self.draw_calls(level=level, exp=exp)
                exp_bar = ("draw_rect", EXP_BAR_X, HP_BAR_Y)
                fill = EXP_BAR_WIDTH * exp // required_exp(level)
                self.assertIn(
                    (*exp_bar, EXP_BAR_WIDTH, HP_BAR_HEIGHT, HP_BACK_COLOR), calls
                )
                self.assertIn((*exp_bar, fill, HP_BAR_HEIGHT, EXP_FILL_COLOR), calls)

    def test_status_items_do_not_overlap_with_two_digits(self):
        """HP とレベルが 2 桁でも、HP、レベル、経験値のバー、武器が、左から重ならずに並ぶこと"""
        hp_right = HP_TEXT_POS[0] + TEXT_WIDTH * len("53/53")
        level_right = LEVEL_TEXT_POS[0] + TEXT_WIDTH * len("LV20")
        self.assertLessEqual(hp_right, LEVEL_TEXT_POS[0])
        self.assertLessEqual(level_right, EXP_BAR_X)
        self.assertLess(EXP_BAR_X + EXP_BAR_WIDTH, ATTACK_ICON_POS[0])
        self.assertEqual(LEVEL_TEXT_POS[1], HP_TEXT_POS[1])

    def test_status_texts_share_height_and_are_centered_on_bar(self):
        """ステータスの数字（階数・HP）は同じ高さで、バーの縦の範囲の中央に近い位置に描かれること"""
        font_height = 5
        ys = {FLOOR_LABEL_POS[1], HP_TEXT_POS[1]}
        self.assertEqual(1, len(ys), ys)
        y = ys.pop()
        # 2px 下げて、バー（y = 4〜11）の中央に数字（高さ 5）を寄せる
        self.assertEqual(HP_BAR_Y + 2, y)
        self.assertLessEqual(y + font_height, HP_BAR_Y + HP_BAR_HEIGHT)

    def test_status_has_no_potion_icon_or_count(self):
        """回復アイテムのアイコンと個数は、ステータス欄に出さないこと"""
        calls = [c for c in self.draw_calls(potions=3) if c[0] != "draw_circle"]
        status = [c for c in calls if c[2] < STATUS_HEIGHT]
        self.assertEqual([], [c for c in status if c[-1] == POTION_ICON_SPRITE])
        self.assertEqual([], [c for c in status if c[-1] == "x3"])

    def test_status_is_within_status_area(self):
        """ステータスの描画は、すべてステータス領域（y < 16）に収まること（画面下部のボタンは除く）"""
        for call in without_buttons(self.draw_calls()):
            self.assertLess(call[2], STATUS_HEIGHT, call)


def part(u, v):
    """壁の部品のスプライト（バンク 1、4x4）"""
    return (1, u, v, 4, 4)


class TestFloor(unittest.TestCase):
    def test_is_floor(self):
        """'.' は床、'#' は壁であること"""
        floor = Floor(("#.",))
        self.assertEqual([False, True], [floor.is_floor(0, 0), floor.is_floor(1, 0)])

    def test_outside_is_wall(self):
        """マップの外は壁として扱うこと"""
        floor = Floor(("..",))
        for x, y in [(-1, 0), (2, 0), (0, -1), (0, 1)]:
            self.assertFalse(floor.is_floor(x, y), (x, y))


class TestWallParts(unittest.TestCase):
    """壁のタイルは、4x4 の区画ごとに、隣のマスが床かどうかで部品を選ぶ"""

    def parts(self, rows, x, y):
        return wall_parts(Floor(rows), x, y)

    def test_outer_corner(self):
        """h も v も床のとき、外側の角（右下の区画）"""
        parts = self.parts(("#.", ".."), 0, 0)
        self.assertIn((4, 4, part(44, 28)), parts)

    def test_horizontal_edge(self):
        """v だけ床のとき、横の辺（左下・右下の区画）"""
        parts = self.parts(("###", "#.#", "###"), 1, 0)
        self.assertIn((0, 4, part(32, 28)), parts)
        self.assertIn((4, 4, part(36, 28)), parts)

    def test_vertical_edge(self):
        """h だけ床のとき、縦の辺（右上・右下の区画）"""
        parts = self.parts(("###", "#.#", "###"), 0, 1)
        self.assertIn((4, 0, part(44, 16)), parts)
        self.assertIn((4, 4, part(44, 20)), parts)

    def test_inner_corner(self):
        """h と v は壁で d が床のとき、内側の角（右下の区画）"""
        parts = self.parts(("###", "#.#", "###"), 0, 0)
        self.assertEqual([(4, 4, part(108, 28))], parts)

    def test_no_edge(self):
        """周りがすべて壁なら、部品はない"""
        self.assertEqual([], self.parts(("###", "###", "###"), 1, 1))


class TestGameCoreFloor(TestParent):
    def draw_calls(self, rows):
        core = GameCore(floor_map=rows)
        core.draw()
        return self.test_view.get_call_params()

    def tile_origin(self, tile_x, tile_y, player_tile):
        """プレイヤーのマスを中央に置いたときの、マス (tile_x, tile_y) の描画位置"""
        cam_x, cam_y = camera_origin(
            player_tile[0] * TILE_SIZE, player_tile[1] * TILE_SIZE
        )
        return (tile_x * TILE_SIZE - cam_x, MAP_ORIGIN_Y + tile_y * TILE_SIZE - cam_y)

    def test_draw_floor_and_wall_tiles(self):
        """床は黒、壁は紺の矩形で、カメラの位置を引いた座標に描かれること"""
        calls = self.draw_calls(("#.",))
        wall_x, wall_y = self.tile_origin(0, 0, (1, 0))
        floor_x, floor_y = self.tile_origin(1, 0, (1, 0))
        self.assertEqual(STATUS_HEIGHT, MAP_ORIGIN_Y)
        self.assertIn(
            ("draw_rect", wall_x, wall_y, TILE_SIZE, TILE_SIZE, WALL_COLOR), calls
        )
        self.assertIn(
            ("draw_rect", floor_x, floor_y, TILE_SIZE, TILE_SIZE, FLOOR_COLOR), calls
        )

    def test_draw_wall_edge_parts_at_tile_position(self):
        """壁の縁の部品が、タイルの位置 + 区画のずれの座標に描かれること"""
        calls = self.draw_calls(("###", "#.#", "###"))
        # 壁 (1, 0) の左下の区画（横の辺）。プレイヤーは (1, 1)
        tile_x, tile_y = self.tile_origin(1, 0, (1, 1))
        self.assertIn(("draw_sprite", tile_x + 0, tile_y + 4, part(32, 28)), calls)

    def test_draw_nothing_below_status_without_map(self):
        """マップがなければ、マップ領域には何も描かないこと（常に出る画面下部のボタンは除く）"""
        calls = without_buttons(self.draw_calls(()))
        self.assertTrue(all(c[2] < MAP_ORIGIN_Y for c in calls), calls)


class TestSampleFloor(unittest.TestCase):
    def test_sample_floor_fits_map_area_and_is_rectangular(self):
        """サンプルフロアは長方形で、マップ領域（150 x 184）に収まること"""
        floor = Floor(SAMPLE_FLOOR)
        self.assertTrue(all(len(row) == floor.width for row in SAMPLE_FLOOR))
        self.assertLessEqual(floor.width * TILE_SIZE, SCREEN_WIDTH)
        self.assertLessEqual(floor.height * TILE_SIZE, SCREEN_HEIGHT - MAP_ORIGIN_Y)

    def test_sample_floor_has_floor_surrounded_by_walls(self):
        """サンプルフロアの外周は壁で、床が含まれること"""
        floor = Floor(SAMPLE_FLOOR)
        edge = [
            (x, y)
            for y in range(floor.height)
            for x in range(floor.width)
            if x in (0, floor.width - 1) or y in (0, floor.height - 1)
        ]
        self.assertFalse(any(floor.is_floor(x, y) for x, y in edge))
        self.assertTrue(any(c == "." for row in SAMPLE_FLOOR for c in row))

    def test_sample_floor_has_one_stairs_apart_from_start(self):
        """サンプルフロアに階段が 1 つあり、プレイヤーの初期位置とは別のマスであること"""
        floor = Floor(SAMPLE_FLOOR)
        self.assertEqual(1, sum(row.count(">") for row in SAMPLE_FLOOR))
        self.assertNotEqual(player_start(floor), floor.stairs)

    def test_every_floor_is_playable(self):
        """全フロアが、画面に収まり、階段が 1 つあり、初期位置から階段へ行けること"""
        for rows in FLOORS:
            floor = Floor(rows)
            self.assertTrue(all(len(row) == floor.width for row in rows))
            self.assertLessEqual(floor.width * TILE_SIZE, SCREEN_WIDTH)
            self.assertLessEqual(floor.height * TILE_SIZE, SCREEN_HEIGHT - MAP_ORIGIN_Y)
            self.assertEqual(1, sum(row.count(">") for row in rows))
            start = player_start(floor)
            self.assertNotEqual(start, floor.stairs)
            # 階段以外の床がすべて探索済みなら、最後に階段へ向かう道がある
            floor_tiles = {
                (x, y)
                for y in range(floor.height)
                for x in range(floor.width)
                if floor.is_floor(x, y)
            }
            self.assertIsNotNone(next_step(floor, start, floor_tiles - {floor.stairs}))


class TestPlayerStart(unittest.TestCase):
    def test_start_is_on_floor_in_sample_floor(self):
        """プレイヤーの初期位置は、サンプルフロアの床のマスであること"""
        floor = Floor(SAMPLE_FLOOR)
        x, y = player_start(floor)
        self.assertTrue(floor.is_floor(x, y), (x, y))

    def test_start_is_first_floor_tile(self):
        """プレイヤーの初期位置は、上の行・左の列から探した最初の床のマスであること"""
        self.assertEqual((1, 1), player_start(Floor(("###", "#.#", "..."))))

    def test_no_start_without_floor(self):
        """床がなければ、初期位置はないこと"""
        self.assertIsNone(player_start(Floor(("##",))))


class TestGameCorePlayer(TestParent):
    def draw_calls(self, rows):
        GameCore(floor_map=rows).draw()
        return self.test_view.get_call_params()

    def test_draw_player_at_center_of_map_area(self):
        """プレイヤーが、マップ領域の中央（プレイヤーの中心がマップ領域の中心）に描かれること"""
        calls = self.draw_calls(("#.",))
        self.assertIn(
            (
                "draw_sprite",
                MAP_WIDTH // 2 - TILE_SIZE // 2,
                MAP_ORIGIN_Y + MAP_HEIGHT // 2 - TILE_SIZE // 2,
                PLAYER_SPRITE,
            ),
            calls,
        )

    def test_player_is_drawn_once_after_floor(self):
        """プレイヤーは 1 回だけ、フロアの後（上に重なる順）で描かれること"""
        calls = self.draw_calls(("#.",))
        indexes = [i for i, c in enumerate(calls) if c[3:] == (PLAYER_SPRITE,)]
        self.assertEqual(1, len(indexes), calls)
        floor_rects = [i for i, c in enumerate(calls) if c[0] == "draw_rect"]
        self.assertGreater(indexes[0], max(floor_rects[:2]))

    def test_no_player_without_floor(self):
        """床がなければ、プレイヤーは描かれないこと"""
        calls = self.draw_calls(("##",))
        self.assertNotIn(PLAYER_SPRITE, [c[3] for c in calls if c[0] == "draw_sprite"])


class TestNextStep(unittest.TestCase):
    """next_step: 最も近い未探索の床への最短経路の、最初の 1 マス"""

    def test_straight_corridor(self):
        """一直線の通路では、隣の未探索のマスへ進むこと"""
        floor = Floor(("....",))
        self.assertEqual((1, 0), next_step(floor, (0, 0), {(0, 0)}))

    def test_corner_goes_through_path(self):
        """曲がり角の先の未探索のマスへは、経路の最初の 1 マスを返すこと"""
        floor = Floor(("...", "##."))
        visited = {(0, 0), (1, 0), (2, 0)}
        # 未探索は (2, 1) だけ。経路は (0,0) → (1,0) → (2,0) → (2,1) なので最初の 1 マスは (1, 0)
        self.assertEqual((1, 0), next_step(floor, (0, 0), visited))

    def test_nearest_unvisited_is_chosen(self):
        """遠い未探索より、近い未探索を目的地にすること"""
        floor = Floor((".....",))
        # 位置 (2, 0)。未探索は (0, 0)（距離 2）と (3, 0)（距離 1）。近い右へ進む
        visited = {(1, 0), (2, 0), (4, 0)}
        self.assertEqual((3, 0), next_step(floor, (2, 0), visited))

    def test_tie_prefers_upper_row(self):
        """同じ距離の候補は、上の行を優先すること"""
        floor = Floor(("...", "...", "..."))
        visited = {(x, y) for x in range(3) for y in range(3)} - {(1, 0), (1, 2)}
        self.assertEqual((1, 0), next_step(floor, (1, 1), visited))

    def test_tie_prefers_left_column(self):
        """同じ行で同じ距離の候補は、左の列を優先すること"""
        floor = Floor(("...", "...", "..."))
        visited = {(x, y) for x in range(3) for y in range(3)} - {(0, 1), (2, 1)}
        self.assertEqual((0, 1), next_step(floor, (1, 1), visited))

    def test_walks_around_wall(self):
        """壁は通らず、回り道の最初の 1 マスを返すこと"""
        floor = Floor(("...", ".#."))
        visited = {(0, 0), (1, 0), (2, 0), (0, 1)}
        # 未探索は (2, 1)。経路は (0,1) → (0,0) → (1,0) → (2,0) → (2,1) なので (0, 0)
        self.assertEqual((0, 0), next_step(floor, (0, 1), visited))

    def test_none_when_all_visited(self):
        """すべて探索済みなら None を返すこと"""
        floor = Floor(("..",))
        self.assertIsNone(next_step(floor, (0, 0), {(0, 0), (1, 0)}))

    def test_none_when_unvisited_unreachable(self):
        """壁で隔てられた未探索の床には到達できず、None を返すこと"""
        floor = Floor(("..#.",))
        self.assertIsNone(next_step(floor, (0, 0), {(0, 0), (1, 0)}))


class TestGameCoreWalk(TestParent):
    """GameCore.update: 待機（WAIT_FRAMES）→ 移動（MOVE_FRAMES）を繰り返して歩く"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def player_pixel(self, core):
        """フロア上のプレイヤーのピクセル位置。画面上のプレイヤーと、最初に描かれた
        マス (0, 0) の位置の差で求める（カメラの位置に依存しない）"""
        self.test_view.call_params.clear()
        core.draw()
        calls = self.test_view.get_call_params()
        sprites = [c for c in calls if c[3:] == (PLAYER_SPRITE,)]
        self.assertEqual(1, len(sprites), sprites)
        _, left, top, _ = sprites[0]
        _, tile_left, tile_top, _, _, _ = next(
            c for c in calls if c[0] == "draw_rect" and c[5] == FLOOR_COLOR
        )
        return (left - tile_left, top - tile_top)

    def tile_pixel(self, x, y):
        return (x * TILE_SIZE, y * TILE_SIZE)

    def update(self, core, times):
        for _ in range(times):
            core.update()

    def test_waits_before_moving(self):
        """待機のフレームの間は、動かないこと"""
        core = GameCore(floor_map=("....",))
        self.update(core, WAIT_FRAMES)
        self.assertEqual(self.tile_pixel(0, 0), self.player_pixel(core))

    def test_moves_by_pixels_during_move(self):
        """移動のフレームごとに、タイルの大きさ ÷ MOVE_FRAMES ずつ、ピクセル単位で進むこと"""
        core = GameCore(floor_map=("....",))
        self.update(core, WAIT_FRAMES)
        for frame in range(1, MOVE_FRAMES):
            core.update()
            # 右へ 1 マス（TILE_SIZE px）を MOVE_FRAMES 分割した、frame 番目の位置
            expected = (frame * TILE_SIZE // MOVE_FRAMES, 0)
            self.assertEqual(expected, self.player_pixel(core))

    def test_arrives_on_tile_after_move(self):
        """移動のフレームが終わると、次のマスの位置にぴったり着くこと"""
        core = GameCore(floor_map=("....",))
        self.update(core, self.CYCLE)
        self.assertEqual(self.tile_pixel(1, 0), self.player_pixel(core))

    def test_waits_again_after_arrival(self):
        """到着したら、また待機して、その間は動かないこと"""
        core = GameCore(floor_map=("....",))
        self.update(core, self.CYCLE + WAIT_FRAMES)
        self.assertEqual(self.tile_pixel(1, 0), self.player_pixel(core))

    def test_one_tile_per_cycle(self):
        """n 回分の周期（待機 + 移動）で、n マス進むこと（斜めには進まない）"""
        core = GameCore(floor_map=("." * 12,))
        self.update(core, self.CYCLE * 3)
        self.assertEqual(self.tile_pixel(3, 0), self.player_pixel(core))

    def test_moves_vertically_by_pixels(self):
        """下への移動も、ピクセル単位で進むこと"""
        core = GameCore(floor_map=tuple(".") * 8)
        self.update(core, WAIT_FRAMES + 1)
        self.assertEqual((0, 1 * TILE_SIZE // MOVE_FRAMES), self.player_pixel(core))

    def test_stops_once_all_tiles_are_in_sight(self):
        """未探索のマスがすべて視界に入ったら、そこで止まること（全部のマスは歩かない）"""
        length = 2 * VISION_RADIUS + 4  # 右端のマスは、開始位置からは視界の外
        core = GameCore(floor_map=("." * length,))
        self.update(core, self.CYCLE * length * 2)
        # 右端 (length - 1) が視界に入る位置 = 右端 - VISION_RADIUS で止まる
        self.assertEqual(
            self.tile_pixel(length - 1 - VISION_RADIUS, 0), self.player_pixel(core)
        )

    def test_does_not_move_when_everything_in_sight_at_start(self):
        """開始位置の視界に床がすべて入っているなら、まったく動かないこと"""
        core = GameCore(floor_map=("." * (VISION_RADIUS + 1),))
        self.update(core, self.CYCLE * 3)
        self.assertEqual(self.tile_pixel(0, 0), self.player_pixel(core))

    def test_stops_when_unexplored_tiles_are_unreachable(self):
        """壁の向こうの未探索のマスには行けないので、動かないこと"""
        core = GameCore(floor_map=("..#.......",))
        self.update(core, self.CYCLE * 5)
        self.assertEqual(self.tile_pixel(0, 0), self.player_pixel(core))

    def test_no_floor_does_not_fail(self):
        """床がなくても、更新で失敗しないこと"""
        core = GameCore(floor_map=("##",))
        self.update(core, self.CYCLE * 2)
        core.draw()
        sprites = [
            c[3] for c in self.test_view.get_call_params() if c[0] == "draw_sprite"
        ]
        self.assertNotIn(PLAYER_SPRITE, sprites)


class TestVisibleTiles(unittest.TestCase):
    """visible_tiles: プレイヤーを中心とする 5x5 の範囲の床"""

    def test_full_square_in_open_floor(self):
        """開けた床では、中心の周囲 (2 * 半径 + 1) 四方のマスがすべて視界に入ること"""
        size = 2 * VISION_RADIUS + 3
        floor = Floor(tuple("." * size for _ in range(size)))
        center = (size // 2, size // 2)
        side = 2 * VISION_RADIUS + 1
        self.assertEqual(side * side, len(visible_tiles(floor, center)))

    def test_clipped_at_floor_edge(self):
        """フロアの端では、範囲が外にはみ出した分だけ減ること"""
        size = 2 * VISION_RADIUS + 3
        floor = Floor(tuple("." * size for _ in range(size)))
        corner = VISION_RADIUS + 1
        self.assertEqual(corner * corner, len(visible_tiles(floor, (0, 0))))

    def test_walls_are_not_visible_tiles(self):
        """壁のマスは含まれず、床のマスだけが返ること"""
        floor = Floor(("..#", "..."))
        self.assertEqual(
            {(0, 0), (1, 0), (0, 1), (1, 1), (2, 1)}, visible_tiles(floor, (0, 0))
        )

    def test_outside_range_is_not_visible(self):
        """範囲の外の床は含まれないこと"""
        floor = Floor(("." * (2 * VISION_RADIUS + 2),))
        far = (2 * VISION_RADIUS + 1, 0)
        self.assertNotIn(far, visible_tiles(floor, (0, 0)))


class TestCameraOrigin(unittest.TestCase):
    """camera_origin: プレイヤーのピクセル位置から、マップ領域の左上に当たるフロア上の位置を求める"""

    def screen_pos(self, player_px, player_py):
        cam_x, cam_y = camera_origin(player_px, player_py)
        return (player_px - cam_x, player_py - cam_y)

    def test_map_area_size(self):
        """マップ領域は、画面の幅と、ステータスを除いた高さ（150 x 184）であること"""
        self.assertEqual(SCREEN_WIDTH, MAP_WIDTH)
        self.assertEqual(SCREEN_HEIGHT - STATUS_HEIGHT, MAP_HEIGHT)

    def test_player_is_centered_in_map_area(self):
        """プレイヤーの中心が、マップ領域の中心に一致すること（どの位置でも同じ）"""
        expected = (MAP_WIDTH // 2 - TILE_SIZE // 2, MAP_HEIGHT // 2 - TILE_SIZE // 2)
        for pos in ((0, 0), (8, 16), (100, 37), (-5, -3)):
            self.assertEqual(expected, self.screen_pos(*pos), pos)

    def test_camera_moves_with_player(self):
        """プレイヤーが動いた量と同じだけ、カメラも動くこと"""
        base_x, base_y = camera_origin(40, 56)
        self.assertEqual((base_x + 3, base_y), camera_origin(43, 56))
        self.assertEqual((base_x, base_y - 5), camera_origin(40, 51))


class TestGameCoreScroll(TestParent):
    BIG_FLOOR = ("." * 40,) * 40

    def tile_rects(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [
            (i, c)
            for i, c in enumerate(self.test_view.get_call_params())
            if c[0] == "draw_rect" and c[3:5] == (TILE_SIZE, TILE_SIZE)
        ]

    def test_player_stays_centered_while_moving(self):
        """移動の途中でも、プレイヤーは中央に描かれ、フロアが動くこと"""
        core = GameCore(floor_map=("." * 12,))
        for _ in range(WAIT_FRAMES):
            core.update()
        _, first_x, first_y = self.tile_rects(core)[0][1][:3]
        for frame in range(1, MOVE_FRAMES):
            core.update()
            tile = self.tile_rects(core)[0][1]
            # 右へ歩く間、フロアは左へ、プレイヤーの移動量と同じだけ動く
            self.assertEqual(first_x - frame * TILE_SIZE // MOVE_FRAMES, tile[1])
            self.assertEqual(first_y, tile[2])
            sprites = [
                c for c in self.test_view.get_call_params() if c[3:] == (PLAYER_SPRITE,)
            ]
            self.assertEqual(
                [
                    (
                        "draw_sprite",
                        MAP_WIDTH // 2 - TILE_SIZE // 2,
                        MAP_ORIGIN_Y + MAP_HEIGHT // 2 - TILE_SIZE // 2,
                        PLAYER_SPRITE,
                    )
                ],
                sprites,
            )

    def test_outside_the_floor_is_drawn_as_wall(self):
        """フロアの外は、フロア内の壁と同じ色で描かれ、マップ領域を埋めること"""
        core = GameCore(floor_map=("#.",))
        rects = [c for _, c in self.tile_rects(core)]
        # マップ領域（150 x 184）に、8 x 8 のマスが隙間なく並ぶ（端は一部がはみ出す）
        columns = -(-MAP_WIDTH // TILE_SIZE)
        rows = -(-MAP_HEIGHT // TILE_SIZE)
        self.assertLessEqual(columns * rows, len(rects))
        self.assertEqual({FLOOR_COLOR, WALL_COLOR}, {c[5] for c in rects})
        floors = [c for c in rects if c[5] == FLOOR_COLOR]
        self.assertEqual(1, len(floors), floors)

    def test_map_area_is_covered_without_gaps(self):
        """マップ領域のどの点も、いずれかのマスで覆われること（背景の黒が見えない）"""
        core = GameCore(floor_map=("#.",))
        rects = [c for _, c in self.tile_rects(core)]
        for px in (0, MAP_WIDTH - 1):
            for py in (MAP_ORIGIN_Y, MAP_ORIGIN_Y + MAP_HEIGHT - 1):
                self.assertTrue(
                    any(
                        r[1] <= px < r[1] + TILE_SIZE and r[2] <= py < r[2] + TILE_SIZE
                        for r in rects
                    ),
                    (px, py),
                )

    def test_draws_only_tiles_that_reach_the_map_area(self):
        """画面に入らないマスは描かないこと（描画量がフロアの大きさに比例しない）"""
        core = GameCore(floor_map=self.BIG_FLOOR)
        rects = self.tile_rects(core)
        self.assertLess(len(rects), 40 * 40)
        for _, (_, left, top, _, _, _) in rects:
            self.assertGreater(left, -TILE_SIZE, left)
            self.assertLess(left, MAP_WIDTH, left)
            self.assertGreater(top, MAP_ORIGIN_Y - TILE_SIZE, top)
            self.assertLess(top, MAP_ORIGIN_Y + MAP_HEIGHT, top)

    def test_status_area_is_covered_after_the_map(self):
        """ステータス領域は、マップの後に背景で塗り直され、マップに上書きされないこと"""
        core = GameCore(floor_map=self.BIG_FLOOR)
        rects = self.tile_rects(core)
        calls = self.test_view.get_call_params()
        background = (
            "draw_rect",
            0,
            0,
            SCREEN_WIDTH,
            STATUS_HEIGHT,
            STATUS_BG_COLOR,
        )
        self.assertIn(background, calls)
        self.assertGreater(calls.index(background), max(i for i, _ in rects))
        sprites = [i for i, c in enumerate(calls) if c[3:] == (PLAYER_SPRITE,)]
        self.assertGreater(calls.index(background), max(sprites))


class TestGameCorePopup(TestParent):
    """階数ポップアップ: 表示中は探索が止まり、タップで閉じて探索を始める"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def player_pixel(self, core):
        return TestGameCoreWalk.player_pixel(self, core)

    def popup_calls(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [c for c in self.test_view.get_call_params() if c[0] == "draw_big_text"]

    def test_does_not_walk_while_popup_is_shown(self):
        """ポップアップの表示中は、何フレーム経ってもプレイヤーが動かないこと"""
        core = GameCore(floor_map=("....",), show_popup=True)
        for _ in range(self.CYCLE * 3):
            core.update()
        self.assertEqual((0, 0), self.player_pixel(core))

    def test_tap_closes_popup_and_starts_walking(self):
        """タップするとポップアップが閉じ、続くフレームで探索（歩行）を始めること"""
        core = GameCore(floor_map=("....",), show_popup=True)
        press_and_release(self.test_view, core)
        for _ in range(self.CYCLE):
            core.update()
        # 1 マス分（TILE_SIZE px）右へ進んでいる
        self.assertEqual((TILE_SIZE, 0), self.player_pixel(core))

    def test_input_is_ignored_for_guard_frames_after_start(self):
        """起動直後の数フレーム（input_guard_frames）の押す・離すは数えず、ポップアップは閉じないこと
        （iPhone の Safari で、起動のタップの後に届く余分な入力で閉じないように）"""
        guard = 5
        core = GameCore(floor_map=("....",), show_popup=True, input_guard_frames=guard)
        for _ in range(guard // 2):
            press_and_release(self.test_view, core)
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_press_in_guard_and_release_after_guard_does_not_close(self):
        """猶予の中で押し、猶予の後で離しても、閉じないこと（押下は数えていないため）"""
        guard = 3
        core = GameCore(floor_map=("....",), show_popup=True, input_guard_frames=guard)
        self.test_view.tapped = True
        core.update()
        self.test_view.tapped = False
        for _ in range(guard):
            core.update()
        self.test_view.released = True
        core.update()
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_input_after_guard_closes_popup(self):
        """猶予が過ぎた後に押して離すと、閉じること"""
        guard = 3
        core = GameCore(floor_map=("....",), show_popup=True, input_guard_frames=guard)
        for _ in range(guard):
            core.update()
        press_and_release(self.test_view, core)
        self.assertEqual([], self.popup_calls(core))

    def test_guard_does_not_apply_to_next_floor_popup(self):
        """次のフロアのポップアップには猶予が無く、すぐに押して離せば閉じること"""
        core = GameCore(floors=(("..>",), ("..>",)), input_guard_frames=3)
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 4):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))
        press_and_release(self.test_view, core)
        self.assertEqual([], self.popup_calls(core))

    def test_startup_guard_is_half_a_second_or_more(self):
        """アプリの猶予は、30 fps で 0.5 秒（15 フレーム）以上であること"""
        self.assertGreaterEqual(STARTUP_INPUT_GUARD_FRAMES, 30 // 2)

    def test_popup_stays_while_pressed(self):
        """押しただけ（まだ離していない）では、ポップアップが閉じないこと"""
        core = GameCore(floor_map=("....",), show_popup=True)
        self.test_view.tapped = True
        core.update()
        self.test_view.tapped = False
        for _ in range(10):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_popup_closes_when_released_after_press(self):
        """ポップアップの表示中に押し、離したフレームで閉じること"""
        core = GameCore(floor_map=("....",), show_popup=True)
        self.test_view.tapped = True
        core.update()
        self.test_view.tapped = False
        for _ in range(5):
            core.update()
        self.test_view.released = True
        core.update()
        self.assertEqual([], self.popup_calls(core))

    def test_popup_ignores_release_of_press_started_before_it_was_shown(self):
        """ポップアップが出る前から押されていた指を離しただけでは、閉じないこと（起動のクリックなど）"""
        core = GameCore(floor_map=("....",), show_popup=True)
        self.test_view.released = True
        for _ in range(3):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_popup_closes_when_press_and_release_in_same_frame(self):
        """とても短いタップ（押すと離すが同じフレーム）でも、閉じること"""
        core = GameCore(floor_map=("....",), show_popup=True)
        self.test_view.tapped = True
        self.test_view.released = True
        core.update()
        self.assertEqual([], self.popup_calls(core))

    def test_release_alone_does_not_close_popup_after_arrival(self):
        """次のフロアのポップアップは、離しただけでは閉じないこと（新しく押して離すまで）"""
        core = GameCore(floors=(("..>",), ("..>",)))
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 4):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))
        self.test_view.released = True
        core.update()
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_popup_stays_without_tap(self):
        """タップが無い間は、ポップアップが閉じないこと"""
        core = GameCore(floor_map=("....",), show_popup=True)
        for _ in range(10):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_popup_shows_floor_number(self):
        """ポップアップは、階数（B1）を、拡大して描くこと"""
        core = GameCore(floor=1, floor_map=("....",), show_popup=True)
        calls = self.popup_calls(core)
        self.assertEqual(["B1"], [c[3] for c in calls])
        self.assertEqual([POPUP_TEXT_SCALE], [c[4] for c in calls])

    def test_popup_not_drawn_after_closed(self):
        """ポップアップを閉じた後は、描かれないこと"""
        core = GameCore(floor_map=("....",), show_popup=True)
        press_and_release(self.test_view, core)
        self.assertEqual([], self.popup_calls(core))

    def test_no_popup_by_default(self):
        """show_popup を指定しなければ、ポップアップは出ずに探索から始まること"""
        core = GameCore(floor_map=("....",))
        self.assertEqual([], self.popup_calls(core))


class TestGameCorePopupTimeout(TestParent):
    """階数ポップアップは、タップが無くても表示時間が過ぎると閉じる"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def player_pixel(self, core):
        return TestGameCoreWalk.player_pixel(self, core)

    def popup_calls(self, core):
        return TestGameCorePopup.popup_calls(self, core)

    def test_popup_closes_by_itself_after_about_one_second(self):
        """タップしなくても、30 フレーム（30 fps で約 1 秒）目で閉じ、続くフレームで探索を始めること"""
        core = GameCore(floor_map=("....",), show_popup=True)
        for _ in range(POPUP_FRAMES - 1):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))
        core.update()
        self.assertEqual([], self.popup_calls(core))
        self.assertEqual((0, 0), self.player_pixel(core))
        for _ in range(self.CYCLE):
            core.update()
        self.assertEqual((TILE_SIZE, 0), self.player_pixel(core))

    def test_popup_lasts_about_one_second(self):
        """自動で閉じるまでは、30 fps の 1 秒分であること"""
        self.assertEqual(30, POPUP_FRAMES)

    def test_display_time_includes_the_input_guard(self):
        """起動直後の入力の猶予の間も、表示時間に数えること（表示から約 1 秒で閉じる）"""
        core = GameCore(
            floor_map=("....",),
            show_popup=True,
            input_guard_frames=STARTUP_INPUT_GUARD_FRAMES,
        )
        for _ in range(POPUP_FRAMES):
            core.update()
        self.assertEqual([], self.popup_calls(core))

    def test_press_held_until_auto_close_is_discarded(self):
        """押したまま自動で閉じた後、次のフロアのポップアップは、離しただけでは閉じないこと"""
        core = GameCore(floors=(("..>",), ("..>",)), show_popup=True)
        self.test_view.tapped = True
        core.update()
        self.test_view.tapped = False
        for _ in range(POPUP_FRAMES - 1 + self.CYCLE * 2):
            core.update()
        self.assertEqual(["B2"], [c[3] for c in self.popup_calls(core)])
        self.test_view.released = True
        core.update()
        self.assertEqual(1, len(self.popup_calls(core)))

    def test_next_floor_popup_is_timed_again(self):
        """次のフロアのポップアップは、前のポップアップの残り時間に関わらず、30 フレーム表示すること"""
        core = GameCore(floors=(("..>",), ("..>",)))
        for _ in range(self.CYCLE * 2):
            core.update()
        for _ in range(POPUP_FRAMES - 1):
            core.update()
        self.assertEqual(1, len(self.popup_calls(core)))
        core.update()
        self.assertEqual([], self.popup_calls(core))


class TestFloorStairs(unittest.TestCase):
    def test_stairs_is_walkable(self):
        """階段のマスは、床として歩けること"""
        floor = Floor(("..>",))
        self.assertTrue(floor.is_floor(2, 0))

    def test_stairs_position(self):
        """階段の位置を返し、階段が無ければ None であること"""
        self.assertEqual((2, 1), Floor(("...", "..>")).stairs)
        self.assertIsNone(Floor(("...",)).stairs)

    def test_next_step_prefers_explored_stairs(self):
        """階段が探索済みなら、未探索の床より階段へ向かうこと"""
        floor = Floor(("....>",))
        explored = {(1, 0), (2, 0), (3, 0), (4, 0)}  # 未探索は (0, 0) だけ
        self.assertEqual((4, 0), next_step(floor, (3, 0), explored))

    def test_next_step_ignores_unexplored_stairs(self):
        """階段が未探索なら、従来どおり最も近い未探索の床へ向かうこと"""
        floor = Floor(("....>",))
        explored = {(1, 0), (2, 0), (3, 0)}  # 未探索は (0, 0) と階段
        self.assertEqual((4, 0), next_step(floor, (3, 0), explored))


class TestGameCoreStairs(TestParent):
    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def stairs_sprites(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [
            c
            for c in without_buttons(self.test_view.get_call_params())
            if c[3:] == (STAIRS_SPRITE,)
        ]

    def test_stairs_drawn_from_the_start(self):
        """探索の視界とは関係なく、最初から階段が描かれること（マップは全て表示する）"""
        core = GameCore(floor_map=("....>",))
        # 階段は、最初の視界（プレイヤーを中心とする 5x5）の外にある
        self.assertNotIn(
            (4, 0), visible_tiles(Floor(("....>",)), (0, 0), VISION_RADIUS)
        )
        self.assertEqual(1, len(self.stairs_sprites(core)))

    def test_stairs_drawn_once_only_after_exploring(self):
        """探索が進んで階段が視界に入っても、階段は 1 つだけ描かれること"""
        core = GameCore(floor_map=("....>",))
        for _ in range(self.CYCLE * 2):
            core.update()
        self.assertEqual(1, len(self.stairs_sprites(core)))

    def test_does_not_walk_toward_unexplored_stairs(self):
        """階段が見えていても、視界に入る（探索済みになる）まで、歩き方は変わらないこと"""
        floor = Floor(("....>", "....."))
        # 階段 (4, 0) は未探索。最も近い未探索の床は (0, 1) で、階段へは向かわない
        explored = {(x, y) for y in (0, 1) for x in range(4)} - {(0, 1)}
        self.assertEqual((0, 1), next_step(floor, (0, 0), explored))

    def test_walks_to_stairs_after_seeing_it(self):
        """階段が視界に入った後は、階段のマスに向かって歩いていくこと"""
        core = GameCore(floor_map=("....>",))
        # 階段（右端）が視界に入り、階段の 1 マス手前まで歩く
        for _ in range(self.CYCLE * 3):
            core.update()
        sprites = self.stairs_sprites(core)
        self.assertEqual(1, len(sprites))
        player = [
            c for c in self.test_view.get_call_params() if c[3:] == (PLAYER_SPRITE,)
        ]
        # プレイヤーは階段のすぐ左のマスにいる
        self.assertEqual((sprites[0][1] - TILE_SIZE, sprites[0][2]), player[0][1:3])


class TestGameCoreNextFloor(TestParent):
    """階段に着くと、次のフロアへ移動して、階数のポップアップを出す"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES
    FLOOR_A = ("..>",)
    FLOOR_B = ("...>",)

    def walk(self, core, cycles):
        for _ in range(cycles):
            for _ in range(self.CYCLE):
                core.update()

    def tap(self, core):
        """ポップアップを閉じるために、押して離す"""
        press_and_release(self.test_view, core)

    def calls(self, core, name):
        self.test_view.call_params.clear()
        core.draw()
        return [c for c in self.test_view.get_call_params() if c[0] == name]

    def floor_tile_count(self, core):
        """描かれた床のタイルの数（フロアの広さを表す）"""
        return len(
            [
                c
                for c in self.calls(core, "draw_rect")
                if c[3:5] == (TILE_SIZE, TILE_SIZE) and c[5] == FLOOR_COLOR
            ]
        )

    def descend(self, core):
        """階段まで歩いて、次のフロアのポップアップが出るまで進める"""
        self.walk(core, 3)

    def test_arriving_at_stairs_goes_to_next_floor(self):
        """階段に着くと、階数が 1 増え、ステータスに B2 と出ること"""
        core = GameCore(floors=(self.FLOOR_A, self.FLOOR_B))
        self.descend(core)
        texts = [c[3] for c in self.calls(core, "draw_text")]
        self.assertIn("B2", texts)

    def test_next_floor_shows_popup_and_stops(self):
        """次のフロアに着いた直後は、B2 のポップアップが出て、探索は止まること"""
        core = GameCore(floors=(self.FLOOR_A, self.FLOOR_B))
        self.descend(core)
        self.assertEqual(["B2"], [c[3] for c in self.calls(core, "draw_big_text")])
        # 表示時間（POPUP_FRAMES）の内側で待つ。到着は descend の途中なので、2 周期まで
        self.walk(core, 2)
        self.assertEqual(["B2"], [c[3] for c in self.calls(core, "draw_big_text")])

    def test_tap_after_arrival_starts_exploring_next_floor(self):
        """到着後のポップアップをタップすると閉じて、次のフロアの探索を始めること"""
        core = GameCore(floors=(self.FLOOR_A, self.FLOOR_B))
        self.descend(core)
        self.tap(core)
        self.assertEqual([], self.calls(core, "draw_big_text"))
        self.walk(core, 1)
        player = [c for c in self.calls(core, "draw_sprite") if c[3] == PLAYER_SPRITE]
        # 最初に描かれた床のタイル（フロアの左端のマス (0, 0)）
        tile = next(c for c in self.calls(core, "draw_rect") if c[5] == FLOOR_COLOR)
        self.assertEqual(TILE_SIZE, player[0][1] - tile[1])

    def test_next_floor_uses_next_floor_data(self):
        """次のフロアでは、次のフロアのデータ（床 4 マス）が使われること"""
        core = GameCore(floors=(self.FLOOR_A, self.FLOOR_B))
        self.assertEqual(3, self.floor_tile_count(core))
        self.descend(core)
        self.assertEqual(4, self.floor_tile_count(core))

    def test_hp_and_potions_are_kept(self):
        """フロアを移動しても、HP とアイテムの個数は引き継がれること"""
        core = GameCore(hp=7, potions=2, floors=(self.FLOOR_A, self.FLOOR_B))
        self.descend(core)
        texts = [c[3] for c in self.calls(core, "draw_text")]
        self.assertIn(f"7/{INITIAL_HP}", texts)
        self.assertIn("x2", texts)

    def test_last_floor_wraps_to_first(self):
        """最後のフロアの次は、最初のフロアに戻ること"""
        core = GameCore(floors=(self.FLOOR_A, self.FLOOR_B))
        self.descend(core)
        self.tap(core)
        self.walk(core, 4)
        self.assertEqual(3, self.floor_tile_count(core))
        texts = [c[3] for c in self.calls(core, "draw_text")]
        self.assertIn("B3", texts)


class TestFontSprite(unittest.TestCase):
    """CP437 フォント（バンク 2、x = 128〜255、y = 0〜127）のスプライト"""

    def expected(self, code):
        # 1 行 16 文字で、文字コード順に並ぶ（image_icons.md の 4.9）
        return (2, 128 + (code % 16) * 8, (code // 16) * 8, 8, 8)

    def test_letter(self):
        """英字は、文字コードから決まる位置のスプライトになること（B = 66）"""
        self.assertEqual(self.expected(ord("B")), font_sprite("B"))
        self.assertEqual((2, 136, 32, 8, 8), font_sprite("A"))

    def test_digit(self):
        """数字は、文字コードから決まる位置のスプライトになること（1 = 49）"""
        self.assertEqual(self.expected(ord("1")), font_sprite("1"))
        self.assertEqual((2, 128, 24, 8, 8), font_sprite("0"))

    def test_not_in_font_is_blank(self):
        """フォントにない文字（256 以上の文字コード）は、空白になること"""
        self.assertEqual(self.expected(32), font_sprite("あ"))


class TestPyxelViewBigText(unittest.TestCase):
    def test_draws_each_glyph_scaled(self):
        """1 文字ずつ、フォントのスプライトを scale 倍して、左から並べて描くこと"""
        with patch.dict("sys.modules", {"pyxel": MagicMock()}) as modules:
            pyxel = modules["pyxel"]
            PyxelView().draw_big_text(10, 20, "B1", 3)
        # pyxel.blt の scale は、マスの中心を基準に拡大する。(x, y) を拡大後の
        # 左上にするため、拡大で左・上へはみ出す量（(scale - 1) * 8 / 2）だけずらす
        shift = (3 - 1) * 8 // 2
        _, u_b, v_b, _, _ = font_sprite("B")
        _, u_1, v_1, _, _ = font_sprite("1")
        self.assertEqual(
            [
                expected_call(10 + shift, 20 + shift, 2, u_b, v_b, 8, 8, 0, scale=3),
                expected_call(
                    10 + 8 * 3 + shift, 20 + shift, 2, u_1, v_1, 8, 8, 0, scale=3
                ),
            ],
            pyxel.blt.call_args_list,
        )


class TestPopupPanel(TestParent):
    """階数ポップアップは、枠（縁と背景）の真ん中に、階数を描く"""

    SCALE = POPUP_TEXT_SCALE
    BLANK_LEFT, BLANK_TOP, BLANK_RIGHT, BLANK_BOTTOM = GLYPH_BLANK

    def draw_popup(self, floor):
        # 4 桁の階まで確かめるため、クリアの階（階数ポップアップを出さない）を遠くする
        with patch("src.main.CLEAR_FLOOR", 1000):
            core = GameCore(floor=floor, floor_map=("....",), show_popup=True)
        self.test_view.call_params.clear()
        core.draw()
        calls = self.test_view.get_call_params()
        text_index = next(i for i, c in enumerate(calls) if c[0] == "draw_big_text")
        border, fill = [c for c in calls[:text_index] if c[0] == "draw_rect"][-2:]
        return border, fill, calls[text_index]

    def ink_box(self, text_call):
        """文字の絵が占める範囲（左, 上, 右, 下）。マスの余白は、絵に含めない"""
        _, x, y, text, scale = text_call
        return (
            x + self.BLANK_LEFT * scale,
            y + self.BLANK_TOP * scale,
            x + (GLYPH_SIZE * len(text) - self.BLANK_RIGHT) * scale,
            y + (GLYPH_SIZE - self.BLANK_BOTTOM) * scale,
        )

    def test_panel_is_sized_for_three_digit_floor(self):
        """枠の大きさは、階数が 3 桁（B999）でも文字が余白付きで収まる大きさであること"""
        border, _, _ = self.draw_popup(1)
        ink_width = (GLYPH_SIZE * POPUP_MAX_CHARS - self.BLANK_RIGHT) * self.SCALE
        ink_height = (GLYPH_SIZE - self.BLANK_BOTTOM) * self.SCALE
        ink_width -= self.BLANK_LEFT * self.SCALE
        ink_height -= self.BLANK_TOP * self.SCALE
        self.assertEqual(ink_width + PANEL_PADDING * 2, border[3])
        self.assertEqual(ink_height + PANEL_PADDING * 2, border[4])
        self.assertLessEqual(border[3], SCREEN_WIDTH)

    def test_panel_has_border_and_background(self):
        """縁（外側の四角）の内側に、縁の太さ分だけ小さい背景の四角があること"""
        border, fill, _ = self.draw_popup(1)
        self.assertEqual(PANEL_BORDER_COLOR, border[5])
        self.assertEqual(PANEL_BG_COLOR, fill[5])
        inset = PANEL_BORDER
        self.assertEqual(
            (border[1] + inset, border[2] + inset, border[3] - 2 * inset),
            fill[1:4],
        )
        self.assertEqual(border[4] - 2 * inset, fill[4])

    def test_panel_is_centered_on_screen(self):
        """枠は、画面の真ん中にあること（左右・上下の余白の差が 1px 以内）"""
        border, _, _ = self.draw_popup(1)
        _, left, top, width, height, _ = border
        self.assertLessEqual(abs(left - (SCREEN_WIDTH - left - width)), 1)
        self.assertLessEqual(abs(top - (SCREEN_HEIGHT - top - height)), 1)

    def test_text_is_centered_in_panel_for_every_digit_count(self):
        """階数が 1 桁でも 2 桁でも 3 桁でも、文字の絵が、枠の縦横の真ん中に来ること"""
        for floor in (1, 9, 10, 99, 100, 999):
            border, _, text = self.draw_popup(floor)
            _, left, top, width, height, _ = border
            ink_left, ink_top, ink_right, ink_bottom = self.ink_box(text)
            with self.subTest(floor=floor):
                # 中心の座標を 2 倍にして、整数のまま比べる（余りを出さない）
                self.assertEqual(2 * left + width, ink_left + ink_right)
                self.assertEqual(2 * top + height, ink_top + ink_bottom)

    def test_panel_size_is_the_same_for_every_floor(self):
        """階数の桁数が変わっても、枠の大きさと位置は変わらないこと"""
        borders = {self.draw_popup(floor)[0] for floor in (1, 10, 100)}
        self.assertEqual(1, len(borders))

    def test_no_panel_after_popup_closed(self):
        """ポップアップを閉じた後は、枠も描かれないこと"""
        core = GameCore(floor_map=("....",), show_popup=True)
        press_and_release(self.test_view, core)
        self.test_view.call_params.clear()
        core.draw()
        self.assertNotIn(
            PANEL_BORDER_COLOR,
            [c[5] for c in self.test_view.get_call_params() if c[0] == "draw_rect"],
        )


class TestFloorEnemies(unittest.TestCase):
    def test_enemies_are_the_marked_tiles(self):
        """フロアデータの `E` のマスが、敵の位置になること（上の行・左の列の順）"""
        floor = Floor(("E..", ".#E"))
        self.assertEqual(((0, 0), (2, 1)), floor.enemies)

    def test_no_enemies_without_marks(self):
        self.assertEqual((), Floor(("...", "..>")).enemies)

    def test_enemy_tile_is_floor(self):
        """敵のマスは床として歩ける（敵が倒された後に通れる）"""
        self.assertTrue(Floor(("E",)).is_floor(0, 0))

    def test_no_enemy_on_start_or_stairs_in_any_floor(self):
        """全フロアで、プレイヤーの初期位置と階段のマスに敵がいないこと"""
        for rows in FLOORS:
            floor = Floor(rows)
            with self.subTest(rows=rows[0]):
                self.assertNotIn(player_start(floor), floor.enemies)
                self.assertNotIn(floor.stairs, floor.enemies)

    def test_every_floor_has_an_enemy(self):
        for rows in FLOORS:
            self.assertGreaterEqual(len(Floor(rows).enemies), 1)


class TestGameCoreEnemies(TestParent):
    """敵はフロアの固定データから置かれ、スプライトで描かれる"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def enemy_sprites(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [c for c in self.test_view.get_call_params() if c[3:] == (ENEMY_SPRITE,)]

    def test_enemies_start_with_full_hp(self):
        core = GameCore(floor_map=("..E.", "E..."))
        self.assertEqual({(2, 0): ENEMY_HP, (0, 1): ENEMY_HP}, core.enemies)

    def test_enemy_drawn_from_the_start_at_its_tile(self):
        """視界とは関係なく、最初から、敵のマスの位置に描かれること"""
        core = GameCore(floor_map=("....E",))
        player = PLAYER_SPRITE
        sprites = self.enemy_sprites(core)
        self.assertEqual(1, len(sprites))
        players = [c for c in self.test_view.get_call_params() if c[3:] == (player,)]
        # 敵は、プレイヤーの 4 マス右（プレイヤーは (0, 0)、敵は (4, 0)）
        self.assertEqual(
            (players[0][1] + 4 * TILE_SIZE, players[0][2]), sprites[0][1:3]
        )

    def test_enemy_is_drawn_before_the_player(self):
        """プレイヤーが敵に隠れないよう、敵を先に描くこと"""
        core = GameCore(floor_map=("E.",))
        core.draw()
        calls = [
            c[3] for c in self.test_view.get_call_params() if c[0] == "draw_sprite"
        ]
        self.assertLess(calls.index(ENEMY_SPRITE), calls.index(PLAYER_SPRITE))

    def test_next_floor_replaces_enemies(self):
        """次のフロアへ移ると、敵がそのフロアのものに入れ替わること"""
        core = GameCore(floors=(("..>E",), (".E>",)))
        self.assertEqual({(3, 0): ENEMY_HP}, core.enemies)
        # 階段（2 マス先）まで歩くと、次のフロアへ移る
        for _ in range(self.CYCLE * 2):
            core.update()
        self.assertEqual({(1, 0): ENEMY_HP}, core.enemies)


class TestGameCoreEnemyTiers(TestParent):
    """敵の最大 HP・攻撃力・画像は、10 階ごとの段階で決まる"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES
    # (階, 最大 HP, 攻撃力, 画像)。段階の境目の階を確かめる（40 階は、敵のいないクリアのフロア）
    TIERS = (
        (1, 6, 1, (2, 48, 96, 8, 8)),
        (10, 6, 1, (2, 48, 96, 8, 8)),
        (11, 12, 3, (2, 40, 152, 8, 8)),
        (20, 12, 3, (2, 40, 152, 8, 8)),
        (21, 20, 5, (2, 48, 160, 8, 8)),
        (30, 20, 5, (2, 48, 160, 8, 8)),
        (31, 30, 7, (2, 48, 184, 8, 8)),
        (39, 30, 7, (2, 48, 184, 8, 8)),
    )

    def test_floors_above_the_table_keep_the_last_tier(self):
        self.assertEqual(enemy_tier(39), enemy_tier(100))

    def test_full_hp_survives_two_attacks_on_every_floor(self):
        # バランスの方針: 満タンから敵の攻撃 1〜2 発で倒れない。
        # 最大 HP はレベルで増えるだけなので、開始時の値で確かめる
        for floor in range(1, CLEAR_FLOOR):
            with self.subTest(floor=floor):
                self.assertGreater(INITIAL_HP, 2 * enemy_tier(floor).attack)

    def test_max_hp_follows_the_floor(self):
        for floor, hp, _, _ in self.TIERS:
            with self.subTest(floor=floor):
                core = GameCore(floor=floor, floor_map=("....E",))
                self.assertEqual({(4, 0): hp}, core.enemies)

    def test_next_floor_takes_the_next_tier(self):
        core = GameCore(floor=10, floors=(("..>E",), (".E>",)))
        for _ in range(self.CYCLE * 2):
            core.update()
        self.assertEqual((11, {(1, 0): 12}), (core.floor_number, core.enemies))

    def test_attack_and_damage_number_follow_the_floor(self):
        for floor, _, attack, _ in self.TIERS:
            with self.subTest(floor=floor):
                core = GameCore(floor=floor, hp=50, max_hp=50, floor_map=(".E",))
                for _ in range(ATTACK_INTERVAL * 3):
                    core.update()
                    if core.hp < 50:
                        break
                self.assertEqual(50 - attack, core.hp)
                self.test_view.call_params.clear()
                core.draw()
                self.assertIn(
                    str(attack),
                    [
                        c[3]
                        for c in self.test_view.get_call_params()
                        if c[0] == "draw_text"
                    ],
                )

    def test_sprite_follows_the_floor(self):
        for floor, _, _, sprite in self.TIERS:
            with self.subTest(floor=floor):
                core = GameCore(floor=floor, floor_map=("....E",))
                self.test_view.call_params.clear()
                core.draw()
                self.assertIn(
                    sprite,
                    [
                        c[3]
                        for c in self.test_view.get_call_params()
                        if c[0] == "draw_sprite"
                    ],
                )


class TestNextStepEnemy(unittest.TestCase):
    def test_goes_next_to_a_seen_enemy(self):
        """探索済み（視界に入った）の敵の隣のマスへ向かうこと"""
        floor = Floor(("...E.",))
        explored = {(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)}
        self.assertEqual((1, 0), next_step(floor, (0, 0), explored, ((3, 0),)))

    def test_stairs_come_before_a_seen_enemy(self):
        """階段が探索済みなら、離れた敵より階段が先であること"""
        floor = Floor((">..E",))
        explored = {(0, 0), (1, 0), (2, 0), (3, 0)}
        self.assertEqual((0, 0), next_step(floor, (1, 0), explored, ((3, 0),)))

    def test_unseen_enemy_is_ignored(self):
        """未探索の敵の方へは、敵を目当てには向かわないこと（探索の動きのまま）"""
        floor = Floor(("..E.", "...."))
        explored = {(0, 0), (1, 0), (0, 1), (1, 1)}
        self.assertEqual(
            next_step(floor, (0, 0), explored, ()),
            next_step(floor, (0, 0), explored, ((2, 0),)),
        )


class TestGameCoreBattle(TestParent):
    """敵の隣に着くと戦闘になる。敵が先に攻撃し、交互に攻撃する"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES
    FLOOR = ("....E",)

    def engage(self, core):
        for _ in range(self.CYCLE * 10):
            if core.battling:
                return
            core.update()
        self.fail("戦闘にならなかった")

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def test_not_in_battle_at_the_start(self):
        core = GameCore(floor_map=self.FLOOR)
        self.assertFalse(core.battling)

    def test_battle_starts_next_to_the_enemy(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        # 敵 (4, 0) の左隣のマス
        self.assertEqual((3, 0), core.player_pos)

    def test_enemy_attacks_first_after_the_interval(self):
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL - 1)
        self.assertEqual(10, core.hp)
        self.frames(core, 1)
        self.assertEqual(10 - ENEMY_ATTACK, core.hp)
        self.assertEqual(ENEMY_HP, core.enemies[(4, 0)])

    def test_player_attacks_next_then_alternates(self):
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL * 2)
        self.assertEqual(10 - ENEMY_ATTACK, core.hp)
        self.assertEqual(ENEMY_HP - PLAYER_ATTACK, core.enemies[(4, 0)])
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(10 - ENEMY_ATTACK * 2, core.hp)

    def test_does_not_walk_while_fighting(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        pos = core.player_pos
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(pos, core.player_pos)

    def test_enemy_defeated_after_enough_player_attacks(self):
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.engage(core)
        # 倒すまでのプレイヤーの攻撃回数 = ceil(敵 HP ÷ プレイヤー攻撃)
        hits = -(-ENEMY_HP // PLAYER_ATTACK)
        # 敵が先攻なので、攻撃の合計は hits * 2 回。敵の攻撃は hits 回
        self.frames(core, ATTACK_INTERVAL * hits * 2)
        self.assertEqual({}, core.enemies)
        self.assertFalse(core.battling)
        self.assertEqual(10 - ENEMY_ATTACK * hits, core.hp)

    def test_resumes_walking_after_the_enemy_is_defeated(self):
        core = GameCore(floors=(("..E>",),))
        self.engage(core)
        # 倒すまでの攻撃の合計は、敵とプレイヤーで hits * 2 回（敵が先攻）
        hits = -(-ENEMY_HP // PLAYER_ATTACK)
        self.frames(core, ATTACK_INTERVAL * hits * 2)
        self.assertFalse(core.battling)
        self.frames(core, self.CYCLE * 4)
        # 敵を倒した後は、階段へ向かって次のフロアへ移る
        self.assertEqual(2, core.floor_number)

    def test_player_hp_stops_at_zero_and_everything_stops(self):
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK, max_hp=10)
        self.engage(core)
        pos = core.player_pos
        self.frames(core, ATTACK_INTERVAL * 6)
        self.assertEqual(0, core.hp)
        self.assertFalse(core.battling)
        self.assertEqual(pos, core.player_pos)
        self.assertEqual({(4, 0): ENEMY_HP}, core.enemies)

    def test_enemy_does_not_move(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL * 3)
        self.assertEqual({(4, 0)}, set(core.enemies))

    def test_status_shows_hp_after_damage(self):
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        self.test_view.call_params.clear()
        core.draw()
        texts = [c[3] for c in self.test_view.get_call_params() if c[0] == "draw_text"]
        self.assertIn(f"{10 - ENEMY_ATTACK}/10", texts)


class TestExpCurve(unittest.TestCase):
    """敵の経験値は種類ごとに決まり、必要経験値はレベルごとに指数関数的に増える"""

    def test_enemy_exp_is_decided_by_the_enemy_type(self):
        """経験値は敵の種類で決まり、同じ種類なら階が違っても同じであること"""
        floors = (1, 10, 11, 20, 21, 30, 31, 39)
        self.assertEqual(
            [25, 25, 150, 150, 900, 900, 5000, 5000],
            [enemy_tier(floor).exp for floor in floors],
        )

    def test_required_exp_grows_by_level(self):
        """レベル L から L+1 に必要な経験値は、40 × 1.44^(L-1) を四捨五入した値であること"""
        levels = (1, 2, 3, 20)
        expected = [int(40 * 1.44 ** (level - 1) + 0.5) for level in levels]
        self.assertEqual(expected, [required_exp(level) for level in levels])


class TestGameCoreGrowth(TestParent):
    """敵を倒すと経験値が入り、必要経験値に達するとレベルが上がって、最大 HP と HP が 2 増える"""

    FLOOR = ("....E",)
    # 敵を倒すまでのプレイヤーの攻撃回数 = ceil(敵 HP ÷ プレイヤー攻撃)。敵が先攻で、同じ回数攻撃する
    HITS = -(-ENEMY_HP // PLAYER_ATTACK)

    def defeat(self, **kwargs):
        """1 体目の敵を倒すまで進める"""
        core = GameCore(floor_map=self.FLOOR, **kwargs)
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                break
            core.update()
        # 深い階の敵は HP が多いので、敵が倒れるまで進める
        for _ in range(ATTACK_INTERVAL * 100):
            if not core.enemies:
                break
            core.update()
        self.assertEqual({}, core.enemies)
        return core

    @staticmethod
    def status(core):
        return (core.level, core.exp, core.hp, core.max_hp)

    def test_new_game_starts_with_level_one_and_fifteen_hp(self):
        """開始時は、レベル 1、経験値 0、HP と最大 HP は 15 であること"""
        core = GameCore()
        self.assertEqual((1, 0, 15, 15), self.status(core))

    def test_defeating_an_enemy_gives_its_exp_without_growth(self):
        """1 体倒すと、その敵の経験値が入り、必要経験値に満たない間は成長しないこと"""
        core = self.defeat()
        self.assertEqual(
            (1, enemy_tier(1).exp, 15 - ENEMY_ATTACK * self.HITS, 15), self.status(core)
        )

    def test_level_up_carries_over_the_excess_exp_without_full_heal(self):
        """必要経験値を超えた分は持ち越し、レベル +1、最大 HP と HP が +2 されること"""
        exp = required_exp(1) - 1
        core = self.defeat(exp=exp, hp=10)
        self.assertEqual(
            (
                2,
                exp + enemy_tier(1).exp - required_exp(1),
                10 - ENEMY_ATTACK * self.HITS + 2,
                15 + 2,
            ),
            self.status(core),
        )

    def test_one_enemy_can_raise_several_levels(self):
        """深い階の敵 1 体で、2 レベル以上上がり、上がった数だけ HP が増えること"""
        core = self.defeat(floor=20, hp=100, max_hp=100)
        level, exp = 1, enemy_tier(20).exp
        while exp >= required_exp(level):
            exp -= required_exp(level)
            level += 1
        self.assertGreater(level, 2)
        self.assertEqual(
            (level, exp, 100 + 2 * (level - 1)),
            (core.level, core.exp, core.max_hp),
        )

    def test_restart_resets_growth(self):
        """ゲームオーバーからやり直すと、レベル、経験値、最大 HP が、開始時の値に戻ること"""
        core = self.defeat(exp=required_exp(1) - 1)
        self.assertEqual((2, 15 + 2), (core.level, core.max_hp))
        core._hp = 0  # pylint: disable=W0212
        press_and_release(self.test_view, core)
        self.assertEqual((1, required_exp(1) - 1, 15, 15), self.status(core))


class TestGameCoreGameOver(TestParent):
    """HP が 0 になったらゲームオーバー。進行がすべて止まり、回復して再開することもできない"""

    FLOOR = ("....E",)

    def engage(self, core):
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                return
            core.update()
        self.fail("戦闘にならなかった")

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def drawn(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return list(self.test_view.get_call_params())

    def dead_core(self, potions=0):
        """敵の最初の攻撃で HP が 0 になる状態にして、その攻撃の直後まで進める"""
        core = GameCore(
            floor_map=self.FLOOR, hp=ENEMY_ATTACK, max_hp=10, potions=potions
        )
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        return core

    def test_not_game_over_at_the_start(self):
        self.assertFalse(GameCore(floor_map=self.FLOOR).game_over)

    def test_not_game_over_while_hp_is_left(self):
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK + 1, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(1, core.hp)
        self.assertFalse(core.game_over)

    def test_game_over_when_the_enemy_attack_brings_hp_to_zero(self):
        core = self.dead_core()
        self.assertEqual(0, core.hp)
        self.assertTrue(core.game_over)

    def test_everything_stops_after_game_over(self):
        core = self.dead_core()
        pos, enemies, screen = core.player_pos, dict(core.enemies), self.drawn(core)
        # ダメージの数字が消えるはずのフレーム数を超えても、画面は変わらない
        self.frames(core, DAMAGE_FRAMES * 3)
        self.assertEqual(pos, core.player_pos)
        self.assertEqual(enemies, core.enemies)
        self.assertEqual(screen, self.drawn(core))

    def test_potion_cannot_bring_the_player_back(self):
        core = self.dead_core(potions=1)
        # 押しただけ（離さない）では、回復もやり直しもしない
        self.test_view.tapped = True
        self.test_view.tap_pos = ITEM_BUTTON_CENTER
        self.frames(core, ATTACK_INTERVAL * 3)
        self.test_view.tapped = False
        self.assertEqual(0, core.hp)
        self.assertEqual(1, core.potions)
        self.assertTrue(core.game_over)


class TestGameCoreRestart(TestParent):
    """ゲームオーバーの表示中に画面を押して離すと、新しいゲームを始める"""

    FLOOR = ("....E",)

    def die(self, store=None, **kwargs):
        """敵の最初の攻撃で HP が 0 になる状態にして、その攻撃の直後まで進める"""
        core = GameCore(
            floors=(self.FLOOR, ("..>",)),
            hp=ENEMY_ATTACK,
            max_hp=10,
            save_store=store or RecordingSaveStore(),
            **kwargs,
        )
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                break
            core.update()
        for _ in range(ATTACK_INTERVAL):
            core.update()
        self.assertTrue(core.game_over)
        return core

    def test_tap_after_game_over_starts_a_new_game(self):
        core = self.die(potions=1)
        press_and_release(self.test_view, core)
        # 生成時の値（HP は ENEMY_ATTACK、最大 HP は 10、1 階、アイテムは生成時の 1 個）で始める
        self.assertFalse(core.game_over)
        self.assertEqual((ENEMY_ATTACK, 10, 1, 1), self.status(core))
        self.assertEqual({(4, 0): ENEMY_HP}, core.enemies)

    @staticmethod
    def status(core):
        return (core.hp, core.max_hp, core.floor_number, core.potions)

    def test_new_game_shows_the_floor_popup(self):
        core = self.die()
        press_and_release(self.test_view, core)
        # ポップアップの表示中は、探索が止まっている
        pos = core.player_pos
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 3):
            core.update()
        self.assertEqual(pos, core.player_pos)
        press_and_release(self.test_view, core)
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 3):
            core.update()
        self.assertNotEqual(pos, core.player_pos)

    def test_new_game_popup_closes_by_itself(self):
        """やり直しのポップアップも、タップしなくても 30 フレームで閉じること"""
        core = self.die()
        press_and_release(self.test_view, core)
        for _ in range(POPUP_FRAMES - 1):
            core.update()
        self.test_view.call_params.clear()
        core.draw()
        self.assertIn("draw_big_text", [c[0] for c in self.test_view.get_call_params()])
        core.update()
        self.test_view.call_params.clear()
        core.draw()
        self.assertNotIn(
            "draw_big_text", [c[0] for c in self.test_view.get_call_params()]
        )

    def test_new_game_starts_from_the_first_floor_after_descending(self):
        core = GameCore(
            floors=(("..>",), ("....E",)),
            hp=ENEMY_ATTACK,
            max_hp=10,
            show_popup=True,
            save_store=RecordingSaveStore(),
        )
        press_and_release(self.test_view, core)
        for _ in range(200):
            core.update()
            if core.floor_number == 2:
                break
        # 2 階のポップアップを閉じてから、敵に倒されるまで進める
        press_and_release(self.test_view, core)
        for _ in range(2000):
            core.update()
            if core.game_over:
                break
        self.assertEqual(2, core.floor_number)
        press_and_release(self.test_view, core)
        self.assertEqual(1, core.floor_number)

    def test_press_only_does_not_restart(self):
        core = self.die()
        self.test_view.tapped = True
        self.test_view.tap_pos = (100, 150)
        core.update()
        self.test_view.tapped = False
        self.assertTrue(core.game_over)

    def test_release_of_an_earlier_press_does_not_restart(self):
        """ゲームオーバーになる前から押されていた指を離しただけでは、始めない"""
        core = self.die()
        self.test_view.released = True
        core.update()
        self.test_view.released = False
        self.assertTrue(core.game_over)


class TestGameCoreGameOverScreen(TestParent):
    """ゲームオーバーの表示: GAME OVER を大きく、その下に click to restart を標準のフォントで出す（階数は出さない）"""

    FLOOR = ("....E",)
    RESTART_TEXT = "click to restart"

    def over(self, floor=1):
        core = GameCore(
            floor=floor,
            floor_map=self.FLOOR,
            hp=ENEMY_ATTACK,
            max_hp=10,
            save_store=RecordingSaveStore(),
        )
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                break
            core.update()
        for _ in range(ATTACK_INTERVAL):
            core.update()
        self.assertTrue(core.game_over)
        return core

    def drawn(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return list(self.test_view.get_call_params())

    def big_texts(self, core):
        return [c[3] for c in self.drawn(core) if c[0] == "draw_big_text"]

    def panel(self, calls):
        """GAME OVER の文字の直前に描かれた、枠（縁の四角）"""
        index = next(i for i, c in enumerate(calls) if c[0] == "draw_big_text")
        return [c for c in calls[:index] if c[0] == "draw_rect"][-2]

    def restart_call(self, calls):
        return next(
            c for c in calls if c[0] == "draw_text" and c[3] == self.RESTART_TEXT
        )

    def test_game_over_and_restart_texts_are_shown(self):
        core = self.over(floor=3)
        self.assertEqual(["GAME OVER"], self.big_texts(core))
        self.assertTrue(
            any(
                c[0] == "draw_text" and c[3] == self.RESTART_TEXT
                for c in self.drawn(core)
            )
        )

    def test_floor_is_not_shown_on_the_game_over_screen(self):
        """ステータスの階数（B3）以外に、枠の中の階数は出さない"""
        calls = self.drawn(self.over(floor=3))
        self.assertEqual(
            [], [c for c in calls if c[0] == "draw_big_text" and c[3] != "GAME OVER"]
        )
        # 枠より後に描かれた文字に、階数の表記（B + 数字）がない
        after_panel = calls[calls.index(self.panel(calls)) :]
        texts = [c[3] for c in after_panel if c[0] in ("draw_text", "draw_big_text")]
        self.assertNotIn("B3", texts)

    def test_texts_are_ascii_only(self):
        for text in [*self.big_texts(self.over()), self.RESTART_TEXT]:
            self.assertTrue(text.isascii())

    def test_nothing_is_shown_while_alive(self):
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.assertEqual([], self.big_texts(core))
        self.assertFalse(
            any(
                c[3] == self.RESTART_TEXT
                for c in self.drawn(core)
                if c[0] == "draw_text"
            )
        )

    def test_panel_is_inside_the_screen_and_centered(self):
        _, left, top, width, height, color = self.panel(self.drawn(self.over()))
        self.assertEqual(PANEL_BORDER_COLOR, color)
        self.assertLessEqual(width, SCREEN_WIDTH)
        self.assertLessEqual(abs(left - (SCREEN_WIDTH - left - width)), 1)
        self.assertLessEqual(abs(top - (SCREEN_HEIGHT - top - height)), 1)

    def test_texts_are_inside_the_panel_and_restart_is_below_the_title(self):
        calls = self.drawn(self.over())
        _, left, top, width, height, _ = self.panel(calls)
        _, title_x, title_y, title, scale = next(
            c for c in calls if c[0] == "draw_big_text"
        )
        _, text_x, text_y, text = self.restart_call(calls)
        self.assertGreaterEqual(title_x, left)
        self.assertLessEqual(title_x + GLYPH_SIZE * len(title) * scale, left + width)
        self.assertGreaterEqual(text_x, left)
        self.assertLessEqual(text_x + TEXT_WIDTH * len(text), left + width)
        self.assertGreater(text_y, title_y + GLYPH_SIZE * scale - 1)
        self.assertLessEqual(text_y + TEXT_HEIGHT, top + height)

    def test_restart_text_is_centered_horizontally_in_the_panel(self):
        calls = self.drawn(self.over())
        _, left, _, width, _, _ = self.panel(calls)
        _, text_x, _, text = self.restart_call(calls)
        # 中心の座標を 2 倍にして、整数のまま比べる（余りを出さない）。文字幅の余白の 1px 以内
        self.assertLessEqual(
            abs(2 * left + width - (2 * text_x + TEXT_WIDTH * len(text))), 2
        )


class TestGameCoreDamageNumbers(TestParent):
    """ダメージは、攻撃を受けたキャラクターの頭の上に、数字で一時的に表示する"""

    FLOOR = ("....E",)

    def engage(self, core):
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                return
            core.update()
        self.fail("戦闘にならなかった")

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def numbers(self, core):
        """マップ領域に描かれた、数字だけの文字列の描画（x, y, text）"""
        self.test_view.call_params.clear()
        core.draw()
        return [
            c[1:]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_text" and c[3].isdigit() and c[2] >= MAP_ORIGIN_Y
        ]

    def sprite_at(self, sprite):
        return next(
            c[1:3]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite" and c[3] == sprite
        )

    def above(self, sprite_xy, text, side):
        """スプライトの真上（中央揃え）から、攻撃してきた側（side）へずらした数字の位置"""
        left, top = sprite_xy
        return (
            left + (TILE_SIZE - TEXT_WIDTH * len(text)) // 2 + side[0] * DAMAGE_SHIFT,
            top - TEXT_HEIGHT + side[1] * DAMAGE_SHIFT,
        )

    def test_no_numbers_before_any_attack(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.assertEqual([], self.numbers(core))

    def test_player_damage_is_above_the_player(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        text = str(ENEMY_ATTACK)
        numbers = self.numbers(core)
        self.assertEqual(
            [self.above(self.sprite_at(PLAYER_SPRITE), text, (1, 0)) + (text,)],
            numbers,
        )

    def test_enemy_damage_is_above_the_enemy(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL * 2)
        text = str(PLAYER_ATTACK)
        numbers = self.numbers(core)
        self.assertIn(
            self.above(self.sprite_at(ENEMY_SPRITE), text, (-1, 0)) + (text,), numbers
        )

    def test_number_disappears_after_its_frames(self):
        """数字は DAMAGE_FRAMES フレームで消えること"""
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK * 3, max_hp=30)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        enemy_hit = str(ENEMY_ATTACK)
        self.frames(core, DAMAGE_FRAMES - 1)
        self.assertIn(enemy_hit, [n[2] for n in self.numbers(core)])
        self.frames(core, 1)
        self.assertNotIn(enemy_hit, [n[2] for n in self.numbers(core)])

    def test_number_of_the_final_blow_stays_after_game_over(self):
        """ゲームオーバーで時間が止まるため、とどめの数字は消えずに残ること"""
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        self.frames(core, DAMAGE_FRAMES * 2)
        self.assertEqual(1, len(self.numbers(core)))

    def test_number_of_a_defeated_enemy_stays_for_its_frames(self):
        """倒した敵の頭の上の数字は、敵が消えた後も、フレーム数だけ表示されること"""
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.engage(core)
        hits = -(-ENEMY_HP // PLAYER_ATTACK)
        self.frames(core, ATTACK_INTERVAL * hits * 2)
        self.assertEqual({}, core.enemies)
        self.assertIn(str(PLAYER_ATTACK), [n[2] for n in self.numbers(core)])

    def test_number_follows_the_camera(self):
        """画面の位置は、キャラクターのスプライトと同じだけずれること（スクロールに追従）"""
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        before = self.numbers(core)[0]
        sprite = self.sprite_at(PLAYER_SPRITE)
        # プレイヤーは常に画面の中心。数字は、プレイヤーの頭の上（右の敵の側）のまま
        self.assertEqual(self.above(sprite, before[2], (1, 0)), before[:2])


class TestEffectSprite(unittest.TestCase):
    """攻撃エフェクトは、1 コマ 1 フレームで EFFECT_FRAMES コマを再生し、次の行動の前に終わる"""

    def test_frame_count_matches_the_requirement(self):
        self.assertEqual(6, EFFECT_FRAMES)

    def test_enemy_effect_starts_at_the_peach_dots_origin(self):
        self.assertEqual(
            ENEMY_EFFECT_ORIGIN + (TILE_SIZE, TILE_SIZE), effect_sprite(False, 0)
        )

    def test_player_effect_starts_at_the_cross_sparkle_origin(self):
        self.assertEqual((1, 176, 120, TILE_SIZE, TILE_SIZE), effect_sprite(True, 0))

    def test_frames_advance_by_one_tile_width_in_order(self):
        """6 コマが、8 px 間隔で、最初から最後まで順に並ぶこと"""
        for kind, (bank, left, top) in (
            (False, ENEMY_EFFECT_ORIGIN),
            (True, PLAYER_EFFECT_ORIGIN),
        ):
            shown = [effect_sprite(kind, elapsed) for elapsed in range(EFFECT_FRAMES)]
            expected = [
                (bank, left + TILE_SIZE * i, top, TILE_SIZE, TILE_SIZE)
                for i in range(EFFECT_FRAMES)
            ]
            self.assertEqual(expected, shown)

    def test_effect_ends_after_its_last_frame(self):
        self.assertIsNone(effect_sprite(False, EFFECT_FRAMES))
        self.assertIsNone(effect_sprite(True, DAMAGE_FRAMES - 1))

    def test_effect_ends_before_the_next_attack_starts(self):
        """エフェクトの長さは、攻撃の間隔より短いこと（次の行動の前に終わる）"""
        self.assertLessEqual(EFFECT_FRAMES, ATTACK_INTERVAL)


class TestGameCoreAttackEffect(TestParent):
    """攻撃を受けたキャラクターの上に、エフェクトを、ダメージの数字と同時に重ねる"""

    FLOOR = ("....E",)

    def engage(self, core):
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                return
            core.update()
        self.fail("戦闘にならなかった")

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def effects(self, core):
        """描画された攻撃エフェクト（x, y, sprite）"""
        self.test_view.call_params.clear()
        core.draw()
        return [
            c[1:]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite" and c[3][0] == 1 and c[3][3] == TILE_SIZE
        ]

    def sprite_at(self, sprite):
        return next(
            c[1:3]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite" and c[3] == sprite
        )

    def test_no_effect_before_any_attack(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.assertEqual([], self.effects(core))

    def test_player_effect_is_on_the_player_when_hit(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        effects = self.effects(core)
        self.assertEqual(
            [self.sprite_at(PLAYER_SPRITE) + (effect_sprite(True, 0),)], effects
        )

    def test_enemy_effect_is_on_the_enemy_when_hit(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL * 2)
        effects = self.effects(core)
        self.assertIn(
            self.sprite_at(ENEMY_SPRITE) + (effect_sprite(False, 0),), effects
        )

    def test_effect_plays_every_frame_in_order_then_disappears(self):
        """EFFECT_FRAMES の間に 6 コマが 1 コマ 1 フレームで再生され、その後は消えること（数字は残る）"""
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK * 3, max_hp=30)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        player_top = PLAYER_EFFECT_ORIGIN[2]

        def player_effects():
            # 敵が受けたエフェクトも同時に出るため、プレイヤー側のコマだけを見る
            return [e[2] for e in self.effects(core) if e[2][2] == player_top]

        for elapsed in range(EFFECT_FRAMES):
            self.assertEqual([effect_sprite(True, elapsed)], player_effects())
            self.frames(core, 1)
        self.assertEqual([], player_effects())
        # ダメージの数字は、エフェクトが終わった後も DAMAGE_FRAMES の間は残る
        self.assertIn(
            str(ENEMY_ATTACK),
            [c[3] for c in self.test_view.call_params if c[0] == "draw_text"],
        )

    def test_effect_does_not_advance_while_the_bubble_is_shown(self):
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK * 3, max_hp=30, potions=1)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        before = self.effects(core)
        self.assertEqual(1, len(before))
        use_item(self.test_view, core)
        self.frames(core, DAMAGE_FRAMES)
        self.assertEqual(before, self.effects(core))

    def test_effect_of_the_final_blow_stays_after_game_over(self):
        """ゲームオーバーでは時間が止まるため、とどめのエフェクトも残ること"""
        core = GameCore(floor_map=self.FLOOR, hp=ENEMY_ATTACK, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        self.frames(core, DAMAGE_FRAMES * 2)
        self.assertEqual(1, len(self.effects(core)))

    def test_effect_is_drawn_after_the_characters(self):
        """エフェクトは、スプライトの手前（後に描く）こと"""
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL)
        self.effects(core)
        sprites = [
            c[3] for c in self.test_view.get_call_params() if c[0] == "draw_sprite"
        ]
        self.assertLess(
            sprites.index(PLAYER_SPRITE), sprites.index(effect_sprite(True, 0))
        )


class TestGameCoreAttackLunge(TestParent):
    """攻撃する側は、対象の方向へ少し踏み込んで戻る。数字は、攻撃してきた側へずらす"""

    FLOOR = ("....E",)
    # 敵が、プレイヤーの下から攻撃する地形
    COLUMN = (".", ".", ".", ".", "E")

    def engage(self, core):
        for _ in range((WAIT_FRAMES + MOVE_FRAMES) * 10):
            if core.battling:
                return
            core.update()
        self.fail("戦闘にならなかった")

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def drawn(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return list(self.test_view.get_call_params())

    def sprite(self, core, sprite):
        return next(
            c[1:3] for c in self.drawn(core) if c[0] == "draw_sprite" and c[3] == sprite
        )

    def numbers(self, core):
        return {
            c[3]: c[1:3]
            for c in self.drawn(core)
            if c[0] == "draw_text" and c[3].isdigit() and c[2] >= MAP_ORIGIN_Y
        }

    def lunge_positions(self, core, sprite, base, toward):
        """踏み込みの間と、その直後の 1 フレームの、スプライトの位置と期待値"""
        actual, expected = [], []
        for offset in LUNGE_OFFSETS + (0,):
            actual.append(self.sprite(core, sprite))
            expected.append(
                (base[0] + toward[0] * offset, base[1] + toward[1] * offset)
            )
            self.frames(core, 1)
        return actual, expected

    def test_lunge_is_small_and_ends_before_the_next_attack(self):
        self.assertEqual((1, 2, 3, 3, 2, 1), LUNGE_OFFSETS)
        self.assertLess(len(LUNGE_OFFSETS), ATTACK_INTERVAL)

    def test_enemy_lunges_toward_the_player_and_returns(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        base = self.sprite(core, ENEMY_SPRITE)
        self.frames(core, ATTACK_INTERVAL)
        actual, expected = self.lunge_positions(core, ENEMY_SPRITE, base, (-1, 0))
        self.assertEqual(expected, actual)

    def test_player_lunges_toward_the_enemy_and_returns(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)
        base = self.sprite(core, PLAYER_SPRITE)
        self.frames(core, ATTACK_INTERVAL * 2)
        actual, expected = self.lunge_positions(core, PLAYER_SPRITE, base, (1, 0))
        self.assertEqual(expected, actual)

    def test_only_the_attacking_enemy_lunges(self):
        """隣の敵が 2 体のとき、踏み込むのは攻撃した敵だけであること"""
        core = GameCore(floor_map=(".E", "E."), hp=10, max_hp=10)

        def enemies():
            return sorted(
                c[1:3]
                for c in self.drawn(core)
                if c[0] == "draw_sprite" and c[3] == ENEMY_SPRITE
            )

        before = enemies()
        # ラウンドの順は、プレイヤー、右の敵、下の敵
        self.frames(core, ATTACK_INTERVAL * 2)
        moved = [pair for pair in zip(before, enemies()) if pair[0] != pair[1]]
        self.assertEqual(1, len(moved))
        old, new = moved[0]
        self.assertEqual((old[0] - LUNGE_OFFSETS[0], old[1]), new)

    def test_lunge_does_not_move_the_camera(self):
        core = GameCore(floor_map=self.FLOOR)
        self.engage(core)

        def floor():
            return [c for c in self.drawn(core) if c[0] == "draw_rect"]

        self.frames(core, ATTACK_INTERVAL * 2 - 1)
        before = floor()
        self.frames(core, 1)
        self.assertEqual(before, floor())

    def test_lunge_stops_while_the_bubble_is_shown(self):
        core = GameCore(floor_map=self.FLOOR, hp=5, max_hp=10, potions=1)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL + 1)
        before = self.sprite(core, ENEMY_SPRITE)
        use_item(self.test_view, core)
        self.frames(core, DAMAGE_FRAMES)
        self.assertEqual(before, self.sprite(core, ENEMY_SPRITE))

    def test_numbers_of_both_sides_do_not_overlap(self):
        """隣り合うプレイヤーと敵の数字が、横に並んで読めること（ずらすのは 1 px）"""
        self.assertEqual(1, DAMAGE_SHIFT)
        core = GameCore(floor_map=self.FLOOR, hp=10, max_hp=10)
        self.engage(core)
        self.frames(core, ATTACK_INTERVAL * 2)
        numbers = self.numbers(core)
        player = numbers[str(ENEMY_ATTACK)]
        enemy = numbers[str(PLAYER_ATTACK)]
        self.assertGreaterEqual(enemy[0] - player[0], TEXT_WIDTH)

    def test_numbers_shift_toward_the_attacker_vertically(self):
        """下から受けた数字は下へ、上から受けた数字は上へずれること"""
        core = GameCore(floor_map=self.COLUMN, hp=10, max_hp=10)
        self.engage(core)
        head = (TILE_SIZE - TEXT_WIDTH) // 2
        player = self.sprite(core, PLAYER_SPRITE)
        enemy = self.sprite(core, ENEMY_SPRITE)
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(
            (player[0] + head, player[1] - TEXT_HEIGHT + DAMAGE_SHIFT),
            self.numbers(core)[str(ENEMY_ATTACK)],
        )
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(
            (enemy[0] + head, enemy[1] - TEXT_HEIGHT - DAMAGE_SHIFT),
            self.numbers(core)[str(PLAYER_ATTACK)],
        )


class TestGameCoreTurns(TestParent):
    """移動も攻撃も同じターン制。プレイヤー → 各敵の順に、1 回ずつ行動する"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES
    # プレイヤーの初期位置 (0, 0) の右 (1, 0) と下 (0, 1) に、敵がいる
    TWO_ENEMIES = (".E", "E.")

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def test_each_action_takes_one_turn(self):
        """隣に敵が 2 体いても、1 つの行動が終わるまで、次の行動は始まらないこと"""
        core = GameCore(floor_map=self.TWO_ENEMIES, hp=10, max_hp=10)
        self.frames(core, ATTACK_INTERVAL - 1)
        self.assertEqual({(1, 0): ENEMY_HP, (0, 1): ENEMY_HP}, core.enemies)
        self.assertEqual(10, core.hp)
        self.frames(core, 1)
        # 最初の行動は、プレイヤーの攻撃（上の行・左の列の敵 (1, 0) へ）
        self.assertEqual(
            {(1, 0): ENEMY_HP - PLAYER_ATTACK, (0, 1): ENEMY_HP}, core.enemies
        )
        self.assertEqual(10, core.hp)

    def test_each_enemy_attacks_in_its_own_turn(self):
        """ラウンドの順は、プレイヤー、敵 (1, 0)、敵 (0, 1)。各敵は自分のターンで 1 回ずつ攻撃すること"""
        core = GameCore(floor_map=self.TWO_ENEMIES, hp=10, max_hp=10)
        self.frames(core, ATTACK_INTERVAL * 2)
        self.assertEqual(10 - ENEMY_ATTACK, core.hp)
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(10 - ENEMY_ATTACK * 2, core.hp)

    def test_a_defeated_enemy_loses_its_turn(self):
        """ラウンドの途中で倒された敵は、そのラウンドでは行動しないこと"""
        core = GameCore(floor_map=self.TWO_ENEMIES, hp=10, max_hp=10)
        first = core._enemies[0]  # pylint: disable=W0212
        self.assertEqual((1, 0), first.pos)
        first.hp = PLAYER_ATTACK  # 次の一撃で倒れる
        self.frames(core, ATTACK_INTERVAL)
        self.assertNotIn((1, 0), core.enemies)
        # 残る敵 (0, 1) だけが攻撃する（倒した敵は攻撃しない）
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(10 - ENEMY_ATTACK, core.hp)
        self.frames(core, ATTACK_INTERVAL)
        self.assertEqual(ENEMY_HP - PLAYER_ATTACK, core.enemies[(0, 1)])

    def test_distant_enemy_waits_without_taking_time(self):
        """隣にいない敵は待機し、時間を使わないこと（歩く速さは変わらない）"""
        core = GameCore(floor_map=("....E",))
        self.frames(core, self.CYCLE)
        self.assertEqual((1, 0), core.player_pos)
        self.assertEqual({(4, 0): ENEMY_HP}, core.enemies)


class TestFloorPotions(unittest.TestCase):
    def test_potions_are_the_marked_tiles(self):
        """フロアデータの `P` のマスが、アイテムの位置になること（上の行・左の列の順）"""
        floor = Floor(("P..", ".#P"))
        self.assertEqual(((0, 0), (2, 1)), floor.potions)

    def test_no_potions_without_marks(self):
        self.assertEqual((), Floor(("...", "..>")).potions)

    def test_potion_tile_is_floor(self):
        """アイテムのマスは床として歩ける（拾うために入れる）"""
        self.assertTrue(Floor(("P",)).is_floor(0, 0))

    def test_no_potion_on_start_or_stairs_in_any_floor(self):
        """全フロアで、プレイヤーの初期位置と階段のマスにアイテムがないこと"""
        for rows in FLOORS:
            floor = Floor(rows)
            with self.subTest(rows=rows[0]):
                self.assertNotIn(player_start(floor), floor.potions)
                self.assertNotIn(floor.stairs, floor.potions)

    def test_every_floor_has_a_potion(self):
        for rows in FLOORS:
            self.assertGreaterEqual(len(Floor(rows).potions), 1)


class TestGameCorePotions(TestParent):
    """アイテムはフロアの固定データから置かれ、スプライトで描かれる"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def map_sprites(self, core, sprite):
        """マップ領域（ステータスの下）に描かれた sprite の呼び出し"""
        self.test_view.call_params.clear()
        core.draw()
        return [
            c
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite"
            and c[3] == sprite
            and c[2] >= MAP_ORIGIN_Y
            and c[1:3] != item_icon_pos()
        ]

    def test_potion_tiles_come_from_the_floor(self):
        core = GameCore(floor_map=("..P.", "P..."))
        self.assertEqual({(2, 0), (0, 1)}, core.potion_tiles)

    def test_potion_drawn_from_the_start_at_its_tile(self):
        """視界とは関係なく、最初から、アイテムのマスの位置に描かれること"""
        core = GameCore(floor_map=("....P",))
        sprites = self.map_sprites(core, POTION_ICON_SPRITE)
        self.assertEqual(1, len(sprites))
        players = [
            c for c in self.test_view.get_call_params() if c[3:] == (PLAYER_SPRITE,)
        ]
        # アイテムは、プレイヤーの 4 マス右（プレイヤーは (0, 0)、アイテムは (4, 0)）
        self.assertEqual(
            (players[0][1] + 4 * TILE_SIZE, players[0][2]), sprites[0][1:3]
        )

    def test_potion_is_drawn_before_the_player(self):
        """プレイヤーがアイテムに隠れないよう、アイテムを先に描くこと"""
        core = GameCore(floor_map=("P.",))
        core.draw()
        calls = [
            c[3]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite" and c[2] >= MAP_ORIGIN_Y
        ]
        # 床のアイテム（先に現れる方）が、プレイヤーより先
        self.assertLess(calls.index(POTION_ICON_SPRITE), calls.index(PLAYER_SPRITE))

    def test_next_floor_replaces_potions(self):
        """次のフロアへ移ると、アイテムがそのフロアのものに入れ替わること"""
        core = GameCore(floors=(("..>P",), (".P>",)))
        self.assertEqual({(3, 0)}, core.potion_tiles)
        # 階段（2 マス先）まで歩くと、次のフロアへ移る
        for _ in range(self.CYCLE * 2):
            core.update()
        self.assertEqual({(1, 0)}, core.potion_tiles)


class TestNextStepPotion(unittest.TestCase):
    def test_goes_to_a_seen_potion(self):
        """探索済み（視界に入った）のアイテムのマスへ向かうこと"""
        floor = Floor(("...P.",))
        explored = {(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)}
        self.assertEqual((1, 0), next_step(floor, (0, 0), explored, (), ((3, 0),)))

    def test_seen_potion_comes_before_stairs(self):
        """階段が探索済みでも、探索済みのアイテムが先であること"""
        floor = Floor((">..P",))
        explored = {(0, 0), (1, 0), (2, 0), (3, 0)}
        # アイテムなしなら階段 (0, 0) へ、アイテムありならアイテム (3, 0) へ
        self.assertEqual((0, 0), next_step(floor, (1, 0), explored, (), ()))
        self.assertEqual((2, 0), next_step(floor, (1, 0), explored, (), ((3, 0),)))

    def test_seen_enemy_comes_before_potion(self):
        """探索済みの敵の隣が、アイテムより先であること"""
        floor = Floor(("P..E",))
        explored = {(0, 0), (1, 0), (2, 0), (3, 0)}
        # 敵なしならアイテム (0, 0) へ、敵ありなら敵の隣 (2, 0) へ
        self.assertEqual((0, 0), next_step(floor, (1, 0), explored, (), ((0, 0),)))
        self.assertEqual(
            (2, 0), next_step(floor, (1, 0), explored, ((3, 0),), ((0, 0),))
        )

    def test_unseen_potion_is_ignored(self):
        """未探索のアイテムへは、アイテムを目当てには向かわないこと（探索の動きのまま）"""
        floor = Floor(("..P.", "...."))
        explored = {(0, 0), (1, 0), (0, 1), (1, 1)}
        self.assertEqual(
            next_step(floor, (0, 0), explored, ()),
            next_step(floor, (0, 0), explored, (), ((2, 0),)),
        )


class TestGameCorePickup(TestParent):
    """アイテムのマスに着くと、自動で拾う。所持数が増え、アイテムが消える"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def count_text(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [
            c[3]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_text" and c[3].startswith("x")
        ]

    def test_arriving_on_a_potion_picks_it_up(self):
        """到着で、所持数が 1 増え、そのマスからアイテムが消えること"""
        core = GameCore(potions=1, floor_map=("..P",))
        # (2, 0) まで 2 マス歩く。1 マス目では、まだ拾わない
        self.frames(core, self.CYCLE)
        self.assertEqual((1, 0), core.player_pos)
        self.assertEqual(1, core.potions)
        self.frames(core, self.CYCLE)
        self.assertEqual((2, 0), core.player_pos)
        self.assertEqual(1 + 1, core.potions)
        self.assertEqual(set(), core.potion_tiles)

    def test_picks_up_every_potion_on_the_way(self):
        """複数のアイテムを続けて拾うこと（所持数 = 初期値 + 拾った数）"""
        floor = (".P.P.P",)
        core = GameCore(potions=2, floor_map=floor)
        self.frames(core, self.CYCLE * 8)
        self.assertEqual(2 + 3, core.potions)
        self.assertEqual(set(), core.potion_tiles)

    def test_walks_to_a_seen_potion_before_the_stairs(self):
        """階段より先に、視界に入ったアイテムを拾うこと"""
        core = GameCore(floor_map=(">.P",))
        self.frames(core, self.CYCLE * 2)
        self.assertEqual(1, core.potions)
        self.assertEqual(1, core.floor_number)

    def test_picked_potion_is_no_longer_drawn(self):
        core = GameCore(floor_map=("..P",))
        self.frames(core, self.CYCLE * 2)
        self.test_view.call_params.clear()
        core.draw()
        sprites = [
            c
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite" and c[3] == POTION_ICON_SPRITE
        ]
        # 残るのは、アイテムボタンのアイコンだけ
        self.assertEqual([item_icon_pos()], [c[1:3] for c in sprites])

    def test_button_count_follows_the_pickup(self):
        """ボタンの個数の数字（x<個数>）が、拾うと増えること。上限はない"""
        core = GameCore(potions=98, floor_map=("..P",))
        self.assertEqual(["x98"], self.count_text(core))
        self.frames(core, self.CYCLE * 2)
        self.assertEqual(["x99"], self.count_text(core))


class TestWeaponAttack(unittest.TestCase):
    """武器の攻撃力は、拾った階ごとの固定値"""

    # 要件の表（1〜39 階。10 階ずつ）
    TABLE = (
        (4, 4, 5, 5, 5, 5, 6, 6, 6, 7)
        + (7, 8, 8, 8, 9, 9, 10, 10, 11, 11)
        + (12, 12, 13, 13, 14, 14, 15, 15, 16, 16)
        + (17, 17, 18, 19, 19, 20, 20, 21, 21)
    )

    def test_each_floor_has_the_value_in_the_table(self):
        self.assertEqual(self.TABLE, tuple(weapon_attack(n) for n in range(1, 40)))

    def test_floors_past_the_table_keep_the_last_value(self):
        self.assertEqual(self.TABLE[-1], weapon_attack(40))


class TestGameCoreWeapon(TestParent):
    """武器のマスに着くと拾い、攻撃力がその階の固定値に置き換わる"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def test_starts_with_bare_hands(self):
        self.assertEqual(2, GameCore(floor_map=("..W",)).attack)

    def test_arriving_on_a_weapon_replaces_the_attack(self):
        """到着で、攻撃力が階の値になり、武器が消えること（加算しない）"""
        for floor in (1, 5):
            core = GameCore(floor=floor, floor_map=("..W",))
            self.frames(core, self.CYCLE)
            self.assertEqual(PLAYER_ATTACK, core.attack)
            self.frames(core, self.CYCLE)
            self.assertEqual((2, 0), core.player_pos)
            self.assertEqual(weapon_attack(floor), core.attack)
            self.assertEqual(set(), core.weapon_tiles)

    def test_attacks_with_the_weapon(self):
        """拾った後の攻撃は、武器の攻撃力で与え、その値を表示すること"""
        with patch("src.main.ENEMY_TIERS", TOUGH_ENEMY_TIERS):
            core = GameCore(hp=50, max_hp=50, floor_map=(".W.E",))
            # 武器を拾って敵の隣へ進み、最初の 1 回を攻撃するまで
            for _ in range(self.CYCLE * 2 + ATTACK_INTERVAL * 3):
                core.update()
                if core.enemies[(3, 0)] < 100:
                    break
        self.assertEqual({(3, 0): 100 - weapon_attack(1)}, core.enemies)
        self.test_view.call_params.clear()
        core.draw()
        self.assertIn(
            str(weapon_attack(1)),
            [c[3] for c in self.test_view.get_call_params() if c[0] == "draw_text"],
        )

    def test_walks_to_a_seen_weapon_before_the_stairs_in_both_modes(self):
        for explore_first in (True, False):
            core = GameCore(floor_map=(">.W",))
            if not explore_first:
                tap_at(self.test_view, core, MODE_BUTTON_CENTER)
            self.assertEqual(explore_first, core.explore_first)
            self.frames(core, self.CYCLE * 2)
            self.assertEqual(weapon_attack(1), core.attack)
            self.assertEqual(1, core.floor_number)

    def weapon_draws(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [
            c[1:3]
            for c in self.test_view.get_call_params()
            # ステータス欄のアイコンは除き、地図に描いたものだけ
            if c[0] == "draw_sprite" and c[3] == WEAPON_SPRITE and c[2] >= MAP_ORIGIN_Y
        ]

    def test_status_shows_bare_hands_and_the_attack(self):
        calls = self.status_calls(GameCore(floor_map=("..W",)))
        self.assertIn(("draw_sprite", *ATTACK_ICON_POS, WEAPON_SPRITE), calls)
        self.assertIn(("draw_text", *ATTACK_TEXT_POS, str(PLAYER_ATTACK)), calls)

    def test_status_shows_the_weapon_and_its_attack_after_pickup(self):
        core = GameCore(floor=5, floor_map=("..W",))
        self.frames(core, self.CYCLE * 2)
        calls = self.status_calls(core)
        self.assertIn(("draw_sprite", *ATTACK_ICON_POS, WEAPON_SPRITE), calls)
        self.assertIn(("draw_text", *ATTACK_TEXT_POS, str(weapon_attack(5))), calls)

    def status_calls(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return self.test_view.get_call_params()

    def test_weapon_is_drawn_on_the_floor_until_picked_up(self):
        core = GameCore(floor_map=("..W",))
        # 武器のマス (2, 0) を、プレイヤー (0, 0) を中心にした画面の位置に描く
        camera = camera_origin(0, 0)
        self.assertEqual(
            [(2 * TILE_SIZE - camera[0], MAP_ORIGIN_Y - camera[1])],
            self.weapon_draws(core),
        )
        self.frames(core, self.CYCLE * 2)
        self.assertEqual([], self.weapon_draws(core))

    def test_a_new_game_starts_with_bare_hands_again(self):
        with patch("src.main.ENEMY_TIERS", TOUGH_ENEMY_TIERS):
            core = GameCore(hp=1, floor_map=(".W.E",))
            self.frames(core, self.CYCLE * 4)
            self.assertTrue(core.game_over)
            self.assertEqual(weapon_attack(1), core.attack)
            self.frames(core, DAMAGE_FRAMES)
            press_and_release(self.test_view, core)
        self.assertFalse(core.game_over)
        self.assertEqual(PLAYER_ATTACK, core.attack)


def item_icon_pos():
    """アイテムボタンの中のアイコンの左上（中心から左へ 3px、上へ 7px）"""
    x, y = ITEM_BUTTON_CENTER
    return (x - TILE_SIZE // 2 + 1, y - TILE_SIZE + 1)


def use_item(test_view, core):
    """敵が隣にいない扱いにして、アイテムボタンを押す"""
    with patch.object(core, "_adjacent_enemy", return_value=None):
        tap_at(test_view, core, ITEM_BUTTON_CENTER)


def tap_at(test_view, core, pos):
    """pos を 1 フレームだけタップする"""
    test_view.tapped = True
    test_view.tap_pos = pos
    core.update()
    test_view.tapped = False


class TestGameCoreItemButton(TestParent):
    """アイテムボタン: 押すと、その場で回復アイテムを 1 個使う"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def press(self, core):
        tap_at(self.test_view, core, ITEM_BUTTON_CENTER)

    def core(self, floor_map=("....",), **kwargs):
        kwargs = {"hp": 2, "max_hp": 10, "potions": 3, **kwargs}
        return GameCore(floor_map=floor_map, **kwargs)

    def test_press_heals_to_max_hp_and_consumes_one(self):
        """HP が最大 HP まで回復し、所持数が 1 減ること"""
        core = self.core(max_hp=30)
        self.press(core)
        self.assertEqual((30, 3 - 1), (core.hp, core.potions))

    def test_holding_uses_only_once(self):
        """押し続けても（tap_position は押した瞬間だけ）、使うのは 1 回だけ"""
        core = self.core(floor_map=(".",), max_hp=30)
        self.press(core)
        core._hp = 2  # pylint: disable=W0212  # もう一度使える状態にする
        self.test_view.hold_pos = ITEM_BUTTON_CENTER
        for _ in range(CHECK_FRAMES * 2):
            core.update()
        self.assertEqual(3 - 1, core.potions)

    def test_nothing_happens_without_potions(self):
        core = self.core(potions=0)
        self.press(core)
        self.assertEqual((2, 0), (core.hp, core.potions))

    def test_potion_is_kept_when_hp_is_full(self):
        core = self.core(hp=10)
        self.press(core)
        self.assertEqual((10, 3), (core.hp, core.potions))

    def test_potion_is_kept_while_an_enemy_is_adjacent(self):
        """敵が上下左右に隣接している間は使えないこと"""
        for floor_map in ((".E",), (".", "E")):
            core = self.core(floor_map=floor_map)
            self.press(core)
            self.assertEqual((2, 3), (core.hp, core.potions), floor_map)

    def test_usable_with_a_diagonal_enemy(self):
        core = self.core(floor_map=("..", ".E"))
        self.press(core)
        self.assertEqual(3 - 1, core.potions)

    def test_unusable_press_does_not_stop_exploring(self):
        core = self.core(potions=0)
        self.press(core)
        for _ in range(self.CYCLE - 1):
            core.update()
        self.assertEqual((1, 0), core.player_pos)

    def test_tap_outside_the_button_does_nothing(self):
        """ボタン以外の場所を押しても、使わず、探索も止まらないこと"""
        core = self.core()
        tap_at(self.test_view, core, (100, 100))
        for _ in range(self.CYCLE - 1):
            core.update()
        self.assertEqual(((1, 0), 3), (core.player_pos, core.potions))

    def test_press_while_popup_is_shown_only_closes_the_popup(self):
        core = self.core(show_popup=True)
        press_and_release(self.test_view, core, ITEM_BUTTON_CENTER)
        self.assertEqual((2, 3), (core.hp, core.potions))

    def test_press_after_game_over_does_not_use(self):
        core = self.core(hp=0)
        self.press(core)
        self.assertEqual((0, 3), (core.hp, core.potions))
        self.assertTrue(core.game_over)

    def test_press_does_not_save(self):
        store = RecordingSaveStore()
        core = self.core(save_store=store)
        self.press(core)
        self.assertEqual(1, len(store.saved))  # 開始直後の 1 回だけ


class TestGameCoreCheckBubble(TestParent):
    """アイテムを使った後、プレイヤーの頭の上に、チェックの吹き出しを 21 フレーム出す"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def use(self, core):
        tap_at(self.test_view, core, ITEM_BUTTON_CENTER)

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def core(self, floor_map=("....",), **kwargs):
        kwargs = {"hp": 2, "max_hp": 10, "potions": 3, **kwargs}
        return GameCore(floor_map=floor_map, **kwargs)

    def sprites(self, core, sprite):
        self.test_view.call_params.clear()
        core.draw()
        return [
            c[1:3]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_sprite" and c[3] == sprite
        ]

    def assert_above_player(self, core):
        x, y = self.sprites(core, PLAYER_SPRITE)[0]
        self.assertEqual([(x, y - TILE_SIZE)], self.sprites(core, CHECK_SPRITE))

    def test_bubble_is_the_teal_check_of_the_image_bank(self):
        self.assertEqual((2, 160, 192, TILE_SIZE, TILE_SIZE), CHECK_SPRITE)
        # 約 0.7 秒 = 30 fps × 0.7
        self.assertEqual(30 * 7 // 10, CHECK_FRAMES)

    def test_bubble_is_above_the_player_after_using(self):
        core = self.core()
        self.assertEqual([], self.sprites(core, CHECK_SPRITE))
        self.use(core)
        self.assert_above_player(core)

    def test_bubble_disappears_after_its_frames(self):
        core = self.core(floor_map=(".",))
        self.use(core)
        self.frames(core, CHECK_FRAMES - 1)
        self.assert_above_player(core)
        self.frames(core, 1)
        self.assertEqual([], self.sprites(core, CHECK_SPRITE))

    def test_player_stands_still_while_the_bubble_is_shown(self):
        """吹き出しの表示中は歩かず、消えた後の CYCLE フレーム目で 1 マス進むこと"""
        core = self.core(floor_map=("........",))
        self.use(core)
        self.frames(core, CHECK_FRAMES)
        self.assertEqual((0, 0), core.player_pos)
        self.assertEqual([], self.sprites(core, CHECK_SPRITE))
        self.frames(core, self.CYCLE)
        self.assertEqual((1, 0), core.player_pos)

    def test_no_attack_while_the_bubble_is_shown(self):
        """吹き出しの表示中は、歩いて近づくことも攻撃することもなく、消えた後に再開すること"""
        core = self.core(floor_map=("..E",), hp=5, max_hp=30)
        self.use(core)
        before = (core.player_pos, core.hp, dict(core.enemies))
        self.frames(core, CHECK_FRAMES)
        self.assertEqual(before, (core.player_pos, core.hp, dict(core.enemies)))
        self.frames(core, self.CYCLE + ATTACK_INTERVAL * 3)
        self.assertNotEqual(before[1:], (core.hp, dict(core.enemies)))

    def test_press_while_the_bubble_is_shown_does_not_use_again(self):
        core = self.core(max_hp=30)
        self.use(core)
        core._hp = 2  # pylint: disable=W0212  # もう一度使える状態にする
        self.use(core)
        self.assertEqual(3 - 1, core.potions)
        self.assert_above_player(core)

    def test_presses_neither_extend_nor_shorten_the_bubble(self):
        core = self.core(floor_map=(".",), max_hp=30)
        self.use(core)
        core._hp = 2  # pylint: disable=W0212  # もう一度使える状態にする
        for _ in range(CHECK_FRAMES - 1):
            self.use(core)
        self.assert_above_player(core)
        self.use(core)
        self.assertEqual([], self.sprites(core, CHECK_SPRITE))
        self.use(core)
        self.assertEqual(3 - 2, core.potions)

    def test_damage_numbers_and_effect_stop_while_the_bubble_is_shown(self):
        """敵が離れた後も残る攻撃の表示は、吹き出しの間は進まないこと"""
        core = self.core(floor_map=(".E",), hp=5, max_hp=30)
        self.frames(core, self.CYCLE + ATTACK_INTERVAL * 2)
        core._enemies.clear()  # pylint: disable=W0212
        self.use(core)

        def attacks():
            self.test_view.call_params.clear()
            core.draw()
            return [
                c
                for c in self.test_view.get_call_params()
                if c[0] == "draw_text" and c[3].isdigit() and c[2] >= MAP_ORIGIN_Y
            ]

        before = attacks()
        self.assertTrue(before)
        self.frames(core, DAMAGE_FRAMES)
        self.assertEqual(before, attacks())

    def test_no_bubble_when_nothing_is_used(self):
        for kwargs in ({"potions": 0}, {"hp": 10}, {"floor_map": (".E",)}):
            core = self.core(**kwargs)
            self.use(core)
            self.assertEqual([], self.sprites(core, CHECK_SPRITE), kwargs)

    def test_bubble_is_drawn_over_the_damage_numbers_and_under_the_status(self):
        core = self.core(floor_map=(".E",), hp=5, max_hp=30)
        self.frames(core, self.CYCLE + ATTACK_INTERVAL * 2)
        core._enemies.clear()  # pylint: disable=W0212
        self.use(core)
        self.sprites(core, CHECK_SPRITE)
        calls = self.test_view.get_call_params()
        check = next(i for i, c in enumerate(calls) if c[-1] == CHECK_SPRITE)
        numbers = [
            i
            for i, c in enumerate(calls)
            if c[0] == "draw_text" and c[2] > STATUS_HEIGHT and c[3].isdigit()
        ]
        status = next(
            i for i, c in enumerate(calls) if c[:4] == ("draw_rect", 0, 0, SCREEN_WIDTH)
        )
        self.assertTrue(numbers)
        self.assertLess(max(numbers), check)
        self.assertLess(check, status)


class RecordingSaveStore:
    """save の呼び出しを記録する、セーブの窓口（SaveStore）の代わり"""

    def __init__(self, fail=False, loaded=None, enabled=True):
        self.saved = []
        self.fail = fail
        self.loaded = loaded
        self.enabled = enabled

    def is_enabled(self):
        return self.enabled

    def save(self, data):
        self.saved.append(data)
        return not self.fail

    def load(self):
        return self.loaded


class TestGameCoreAutoSave(TestParent):
    """新しいゲームの開始直後と、階段で次のフロアに着いた直後に、自動で 1 回保存する"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES
    FIRST = ("..>",)
    SECOND = ("....E..>",)

    def make(self, store, **kwargs):
        return GameCore(floors=(self.FIRST, self.SECOND), save_store=store, **kwargs)

    def descend(self, core):
        for _ in range(self.CYCLE * 10):
            if core.floor_number == 2:
                return
            core.update()
        self.fail("次のフロアに着かなかった")

    def test_descending_stairs_saves_the_new_floor_once(self):
        store = RecordingSaveStore()
        core = self.make(store, hp=7, max_hp=12, potions=4)
        self.descend(core)
        for _ in range(self.CYCLE):
            core.update()  # ポップアップの表示中は、何度進めても保存は増えない
        self.assertEqual(2, len(store.saved))  # 開始直後と、降りた直後
        saved = store.saved[-1]
        self.assertEqual(
            (2, 7, 12, 4),
            tuple(saved[key] for key in ("floor", "hp", "max_hp", "potions")),
        )
        self.assertEqual(list(self.SECOND), saved["terrain"])
        self.assertEqual([0, 0], saved["field"]["player_pos"])

    def test_starting_a_new_game_saves_it_once(self):
        store = RecordingSaveStore()
        self.make(store).update()
        self.assertEqual(1, len(store.saved))
        self.assertEqual(1, store.saved[0]["floor"])

    def test_reopening_on_the_first_floor_shows_the_same_floor(self):
        store = RecordingSaveStore()
        first = GameCore(rng=random.Random(1), save_store=store)
        data = json.loads(json.dumps(store.saved[-1]))
        again = GameCore(
            rng=random.Random(2), save_store=RecordingSaveStore(loaded=data)
        )
        self.assertEqual(first.player_pos, again.player_pos)
        self.assertEqual(first.enemies, again.enemies)
        self.assertEqual(first.potion_tiles, again.potion_tiles)

    def test_resuming_does_not_save(self):
        data = make_save_data(self.SECOND)
        store = RecordingSaveStore(loaded=data)
        GameCore(floors=(self.SECOND,), save_store=store).update()
        self.assertEqual([], store.saved)

    def test_restarting_after_game_over_saves_the_new_game(self):
        store = RecordingSaveStore()
        core = GameCore(floor_map=("....E",), hp=ENEMY_ATTACK, save_store=store)
        for _ in range(self.CYCLE * 10):
            core.update()
        self.assertTrue(core.game_over)
        store.saved.clear()
        press_and_release(self.test_view, core)
        self.assertFalse(core.game_over)
        self.assertEqual(1, len(store.saved))
        self.assertEqual(
            (1, ENEMY_ATTACK), (store.saved[0]["floor"], store.saved[0]["hp"])
        )

    def test_save_failure_is_logged_and_game_continues(self):
        core = self.make(RecordingSaveStore(fail=True))
        with self.assertLogs("src.main", level="ERROR") as logs:
            self.descend(core)
        self.assertIn("セーブに失敗", "\n".join(logs.output))
        self.assertEqual(2, core.floor_number)

    def test_disabled_store_does_not_log_failure(self):
        core = self.make(RecordingSaveStore(fail=True, enabled=False))
        with self.assertNoLogs("src.main", level="ERROR"):
            self.descend(core)

    def test_damage_numbers_of_the_previous_floor_are_cleared(self):
        # 敵を倒した直後に、隣の階段へ降りる（ダメージの表示は 12 フレーム、1 歩は 8 フレーム）
        core = GameCore(
            floors=((".E", ">."), self.SECOND), save_store=RecordingSaveStore()
        )
        self.descend(core)
        self.test_view.call_params.clear()
        core.draw()
        # ステータス欄の攻撃力は、ダメージの数字ではないので除く
        texts = [
            c[3]
            for c in self.test_view.get_call_params()
            if c[0] == "draw_text" and c[1:3] != ATTACK_TEXT_POS
        ]
        self.assertNotIn(str(PLAYER_ATTACK), texts)
        self.assertNotIn(str(ENEMY_ATTACK), texts)


def make_save_data(rows, **kwargs):
    """rows のフロアの頭の状態から、保存データを作る（JSON を通した形）"""
    store = RecordingSaveStore()
    core = GameCore(floors=(rows,), save_store=store, **kwargs)
    core._save()  # pylint: disable=W0212
    return json.loads(json.dumps(store.saved[-1]))


class TestGameCoreResume(TestParent):
    """起動時に、セーブしたとき（フロアの状態を含む）から再開する"""

    def core(self, loaded):
        return GameCore(floors=FLOORS, save_store=RecordingSaveStore(loaded=loaded))

    def saved(self, floor=2, **kwargs):
        rows = FLOORS[(floor - 1) % len(FLOORS)]
        kwargs = {"hp": 4, "max_hp": 12, "potions": 3, **kwargs}
        return make_save_data(rows, floor=floor, **kwargs)

    def test_resumes_from_saved_state(self):
        """保存された階数・HP・最大 HP・所持数で始まること"""
        core = self.core(self.saved())
        self.assertEqual(
            (2, 4, 12, 3), (core.floor_number, core.hp, core.max_hp, core.potions)
        )

    def test_resumes_the_level_and_exp(self):
        """保存されたレベルと経験値で再開し、最大 HP も保存時のままであること"""
        exp = required_exp(3) - 1
        core = self.core(self.saved(level=3, exp=exp))
        # 最大 HP は保存した値で、再開でレベルの分を足し直さない
        self.assertEqual((3, exp, 12), (core.level, core.exp, core.max_hp))

    def test_resumes_on_saved_floor(self):
        """再開するフロアは、保存された階数のフロアであること"""
        core = self.core(self.saved(floor=2))
        self.assertEqual(player_start(Floor(FLOORS[1])), core.player_pos)

    def test_floor_number_wraps_like_descending(self):
        """階数がフロアの数を超えていても、降りるときと同じ周期でフロアを選ぶこと"""
        floor = len(FLOORS) + 1
        core = self.core(self.saved(floor=floor))
        self.assertEqual(player_start(Floor(FLOORS[0])), core.player_pos)
        self.assertEqual(floor, core.floor_number)

    def test_no_saved_data_starts_new_game(self):
        """保存データが無い（None）ときは、新しく始まること"""
        core = self.core(None)
        self.assertEqual((1, INITIAL_HP, 0), (core.floor_number, core.hp, core.potions))

    def test_invalid_saved_data_starts_new_game(self):
        """項目が足りない・型が違う・範囲外・フロアの状態が無いデータは使わず、新しく始まること"""
        good = self.saved()
        bad = [
            {k: v for k, v in good.items() if k != "max_hp"},
            {k: v for k, v in good.items() if k != "field"},
            {**good, "hp": "4"},
            {**good, "floor": 0},
            {**good, "hp": 0},
            {**good, "hp": 13},
            {**good, "potions": -1},
            {**good, "floor": True},
            "not a dict",
        ]
        for data in bad:
            with self.subTest(data=data):
                core = self.core(data)
                self.assertEqual(
                    (1, INITIAL_HP, 0), (core.floor_number, core.hp, core.potions)
                )

    def test_default_store_starts_new_game(self):
        """保存先を渡さないとき（既定の SaveStore。ネイティブ実行では無効）は、新しく始まること"""
        core = GameCore(floors=FLOORS)
        self.assertEqual(1, core.floor_number)


class TestGameCoreClearFloor(TestParent):
    """クリアの階（40 階）は、宝石と金貨の山のある固定のフロア"""

    ROOM = Room(1, 1, 13, 13)  # 周りに壁 1 マスを付けた、幅 13 x 高さ 13 の部屋
    CENTER = (1 + 13 // 2, 1 + 13 - 1 - 4)  # 左右の中央で、下に床が 4 マス残る位置
    GEM = (CENTER[0], CENTER[1] - 6)  # プレイヤーの 6 マス上
    # 宝石の上下左右の金貨の山（上の行・左の列の順）
    GOLDS = (
        (GEM[0], GEM[1] - 1),
        (GEM[0] - 1, GEM[1]),
        (GEM[0] + 1, GEM[1]),
        (GEM[0], GEM[1] + 1),
    )
    # プレイヤーは画面のマップの中央（y = 104）に描くので、宝石はその 6 マス上（y = 56）
    GEM_X = (MAP_WIDTH - TILE_SIZE) // 2
    GEM_Y = MAP_ORIGIN_Y + (MAP_HEIGHT - TILE_SIZE) // 2 - 6 * TILE_SIZE
    TREASURE_CALLS = (
        ("draw_sprite", GEM_X, GEM_Y, GEM_SPRITE),
        ("draw_sprite", GEM_X, GEM_Y - TILE_SIZE, GOLD_SPRITE),
        ("draw_sprite", GEM_X - TILE_SIZE, GEM_Y, GOLD_SPRITE),
        ("draw_sprite", GEM_X + TILE_SIZE, GEM_Y, GOLD_SPRITE),
        ("draw_sprite", GEM_X, GEM_Y + TILE_SIZE, GOLD_SPRITE),
    )

    def drawn(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return self.test_view.get_call_params()

    def assert_clear_floor(self, core):
        self.assertEqual(
            (self.CENTER, {}, set(), set()),
            (core.player_pos, core.enemies, core.potion_tiles, core.weapon_tiles),
        )
        calls = self.drawn(core)
        for call in self.TREASURE_CALLS:
            self.assertIn(call, calls)

    def test_shape_of_the_clear_floor(self):
        """大きな部屋が 1 つだけで、通路と階段は無く、宝石と金貨はプレイヤーの真上にあること"""
        floor = clear_floor()
        cells = {
            (x, y)
            for y in range(floor.height)
            for x in range(floor.width)
            if floor.is_floor(x, y)
        }
        self.assertEqual(set(self.ROOM.cells()), cells)
        self.assertEqual((self.ROOM,), floor.rooms)
        self.assertEqual(
            (self.CENTER, self.GEM, None), (floor.start, floor.gem, floor.stairs)
        )
        self.assertEqual(self.GOLDS, floor.golds)

    def test_room_does_not_overlap_the_buttons(self):
        """部屋の下の壁（1 マス）が、画面下部のボタンより上にあること"""
        floor = clear_floor()
        player_top = MAP_ORIGIN_Y + (MAP_HEIGHT - TILE_SIZE) // 2
        # プレイヤーのマス + 下の床 4 マス + 壁 1 マス
        wall_bottom = player_top + (1 + 4 + 1) * TILE_SIZE
        self.assertEqual(floor.start[1] + 1 + 4 + 1, floor.height)
        self.assertLessEqual(wall_bottom, RUN_BUTTON_CENTER[1] - BUTTON_RADIUS)

    def test_the_treasure_pictures(self):
        self.assertEqual(40, CLEAR_FLOOR)
        self.assertEqual((0, 208, 128, 8, 8), GEM_SPRITE)
        self.assertEqual((0, 144, 128, 8, 8), GOLD_SPRITE)

    def test_descending_from_the_39th_floor_arrives_at_the_clear_floor(self):
        core = GameCore(floor=CLEAR_FLOOR - 1, rng=random.Random(1))
        self.assertNotIn(GEM_SPRITE, [c[-1] for c in self.drawn(core)])
        core._descend()  # pylint: disable=W0212
        self.assertEqual(CLEAR_FLOOR, core.floor_number)
        self.assert_clear_floor(core)

    def test_old_save_of_the_clear_floor_resumes_on_the_fixed_floor(self):
        """前の版が保存した 40 階（ランダムな地形と敵）は、固定のフロアで再開し、書き直さないこと"""
        data = make_save_data(FLOORS[0], floor=2)
        data["floor"] = CLEAR_FLOOR
        store = RecordingSaveStore(loaded=data)
        core = GameCore(rng=random.Random(1), save_store=store)
        self.assert_clear_floor(core)
        self.assertEqual([], store.saved)

    def test_saved_clear_floor_resumes(self):
        store = RecordingSaveStore()
        core = GameCore(floor=CLEAR_FLOOR - 1, rng=random.Random(1), save_store=store)
        core._descend()  # pylint: disable=W0212
        data = json.loads(json.dumps(store.saved[-1]))
        resumed_store = RecordingSaveStore(loaded=data)
        resumed = GameCore(rng=random.Random(2), save_store=resumed_store)
        self.assertEqual(CLEAR_FLOOR, resumed.floor_number)
        self.assert_clear_floor(resumed)
        self.assertEqual([], resumed_store.saved)


class TestGameCoreGameClear(TestParent):
    """クリアの階に着くと、GAME CLEAR を出して止まり、押して離すと新しいゲームを始める"""

    FRAMES = (WAIT_FRAMES + MOVE_FRAMES) * 10  # 階数ポップアップ（30 フレーム）より長い

    def arrive(self, **kwargs):
        """39 階で始めて、40 階に降りる"""
        store = RecordingSaveStore()
        kwargs = {"floor": CLEAR_FLOOR - 1, "show_popup": True, **kwargs}
        core = GameCore(rng=random.Random(1), save_store=store, **kwargs)
        core._descend()  # pylint: disable=W0212
        return core, store

    def drawn(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return list(self.test_view.get_call_params())

    def big_texts(self, core):
        return [c[3] for c in self.drawn(core) if c[0] == "draw_big_text"]

    def test_text_is_ascii(self):
        self.assertEqual("GAME CLEAR", GAME_CLEAR_TEXT)

    def test_shows_game_clear_instead_of_the_floor_popup(self):
        core, _ = self.arrive()
        self.assertTrue(core.game_clear)
        self.assertEqual(["GAME CLEAR"], self.big_texts(core))
        self.assertIn(RESTART_TEXT, [c[-1] for c in self.drawn(core)])

    def test_not_clear_before_the_clear_floor(self):
        core = GameCore(floor=CLEAR_FLOOR - 1, floor_map=("..",))
        self.assertFalse(core.game_clear)
        self.assertNotIn(GAME_CLEAR_TEXT, self.big_texts(core))

    def test_panel_hides_the_player_and_leaves_the_treasure(self):
        core, _ = self.arrive()
        _, _, top, _, height, _ = next(
            c
            for c in self.drawn(core)
            if c[0] == "draw_rect" and c[5] == PANEL_BORDER_COLOR
        )
        player_top = MAP_ORIGIN_Y + (MAP_HEIGHT - TILE_SIZE) // 2
        # 宝のいちばん下は、宝石の下の金貨（プレイヤーの 5 マス上）
        treasure_bottom = player_top - 5 * TILE_SIZE + TILE_SIZE
        self.assertLessEqual(treasure_bottom, top)
        self.assertLessEqual(top, player_top)
        self.assertLessEqual(player_top + TILE_SIZE, top + height)

    def test_exploration_stops(self):
        core, _ = self.arrive()
        before = (core.player_pos, set(core.explored))
        for _ in range(self.FRAMES):
            core.update()
        self.assertEqual(before, (core.player_pos, core.explored))

    def test_item_and_mode_buttons_do_not_respond(self):
        core, _ = self.arrive(potions=1, hp=1, show_popup=False)
        mode = core.explore_first
        for center in (ITEM_BUTTON_CENTER, MODE_BUTTON_CENTER):
            tap_at(self.test_view, core, center)
        self.assertEqual((1, 1, mode), (core.potions, core.hp, core.explore_first))
        self.assertIn(
            (
                "draw_circle",
                *ITEM_BUTTON_CENTER,
                BUTTON_RADIUS - 1,
                ITEM_BUTTON_DISABLED_COLOR,
            ),
            self.drawn(core),
        )

    def test_press_and_release_starts_a_new_game(self):
        """ボタンの上でも、押して離すと新しいゲームを始めて、保存を上書きすること"""
        core, store = self.arrive()
        press_and_release(self.test_view, core, ITEM_BUTTON_CENTER)
        self.assertFalse(core.game_clear)
        self.assertEqual(CLEAR_FLOOR - 1, core.floor_number)
        self.assertEqual(CLEAR_FLOOR - 1, store.saved[-1]["floor"])
        self.assertEqual([f"B{CLEAR_FLOOR - 1}"], self.big_texts(core))

    def test_release_only_does_not_restart(self):
        core, _ = self.arrive()
        self.test_view.released = True
        core.update()
        self.assertTrue(core.game_clear)

    def test_resumes_on_the_clear_screen(self):
        """クリア画面で終了して起動し直すと、クリア画面で、猶予の間は入力を数えないこと"""
        _, store = self.arrive()
        data = json.loads(json.dumps(store.saved[-1]))
        core = GameCore(
            rng=random.Random(2),
            save_store=RecordingSaveStore(loaded=data),
            show_popup=True,
            input_guard_frames=STARTUP_INPUT_GUARD_FRAMES,
        )
        press_and_release(self.test_view, core)
        self.assertEqual(["GAME CLEAR"], self.big_texts(core))
        for _ in range(STARTUP_INPUT_GUARD_FRAMES):
            core.update()
        press_and_release(self.test_view, core)
        self.assertFalse(core.game_clear)


class TestGameCoreFieldResume(TestParent):
    """セーブしたときのマップの状態（位置・探索済み・敵・アイテム）を再現する"""

    ROWS = (
        "###########",
        "#.P..E..P.#",
        "#.........#",
        "#.....E...#",
        "#######.###",
        "#########.#",
    )

    def make(self, loaded=None):
        store = RecordingSaveStore(loaded=loaded)
        core = GameCore(floors=(self.ROWS,), potions=1, save_store=store)
        return core, store

    def advance(self, core, frames):
        for _ in range(frames):
            core.update()

    @staticmethod
    def save_and_close(core, store):
        """今の状態を保存して、保存したデータを JSON を通して返す"""
        core._save()  # pylint: disable=W0212
        return json.loads(json.dumps(store.saved[-1]))

    def observed(self, core):
        """見た目と状態: 画面の描画の呼び出しと、位置・HP・探索済み・敵・アイテム"""
        self.test_view.call_params.clear()
        core.draw()
        return (
            tuple(self.test_view.get_call_params()),
            core.player_pos,
            core.hp,
            frozenset(core.explored),
            tuple(sorted(core.enemies.items())),
            frozenset(core.potion_tiles),
            frozenset(core.weapon_tiles),
            core.attack,
        )

    def test_restores_the_picked_up_weapon(self):
        """拾った武器の攻撃力を再現し、拾った武器は床に戻らず、残りの武器は残ること"""
        floor = ("..W...W",)
        store = RecordingSaveStore()
        core = GameCore(floor=5, floors=(floor,), save_store=store)
        self.advance(core, (WAIT_FRAMES + MOVE_FRAMES) * 2)
        self.assertEqual({(6, 0)}, core.weapon_tiles)
        data = self.save_and_close(core, store)
        restored = GameCore(floors=(floor,), save_store=RecordingSaveStore(loaded=data))
        self.assertEqual(weapon_attack(5), restored.attack)
        self.assertEqual({(6, 0)}, restored.weapon_tiles)

    def test_restores_the_field_at_save_time(self):
        """歩いた後の探索済み・位置・敵・アイテムを、そのまま再現すること"""
        core, store = self.make()
        self.advance(core, (WAIT_FRAMES + MOVE_FRAMES) * 2)
        data = self.save_and_close(core, store)
        restored, _ = self.make(loaded=data)
        self.assertNotEqual(player_start(Floor(self.ROWS)), restored.player_pos)
        self.assertEqual(self.observed(core), self.observed(restored))

    def test_restores_enemy_hp_during_battle(self):
        """戦闘中（敵の HP が減った後）にセーブしても、敵の HP を再現すること"""
        core, store = self.make()
        for _ in range(2000):
            core.update()
            if core.battling and any(hp < ENEMY_HP for hp in core.enemies.values()):
                break
        self.assertTrue(core.battling)
        data = self.save_and_close(core, store)
        restored, _ = self.make(loaded=data)
        self.assertEqual(core.enemies, restored.enemies)

    def test_picked_up_items_stay_gone(self):
        """拾ったアイテムは、再開後も無いままのこと"""
        core, store = self.make()
        for _ in range(2000):
            core.update()
            if core.potions == 2:
                break
        self.assertEqual(2, core.potions)
        data = self.save_and_close(core, store)
        restored, _ = self.make(loaded=data)
        self.assertEqual(core.potion_tiles, restored.potion_tiles)
        self.assertEqual(2, restored.potions)

    def test_defeated_enemy_stays_defeated(self):
        """倒した敵は、再開後も居ないこと"""
        core, store = self.make()
        for _ in range(4000):
            core.update()
            if len(core.enemies) == 1:
                break
        self.assertEqual(1, len(core.enemies))
        data = self.save_and_close(core, store)
        restored, _ = self.make(loaded=data)
        self.assertEqual(core.enemies, restored.enemies)

    def test_unusable_field_starts_new_game(self):
        """フロアの状態が使えない形のときは、保存データ全体を使わず、新しく始まること"""
        core, store = self.make()
        self.advance(core, WAIT_FRAMES + MOVE_FRAMES + 3)
        good = {**self.save_and_close(core, store), "hp": 3}
        wall = [0, 0]
        far = [99, 99]
        bad_fields = {
            "player_pos on a wall": {**good["field"], "player_pos": wall},
            "player_pos missing": {
                k: v for k, v in good["field"].items() if k != "player_pos"
            },
            "enemy outside the floor": {
                **good["field"],
                "enemies": [{"pos": far, "hp": 3}],
            },
            "enemy hp zero": {
                **good["field"],
                "enemies": [
                    {"pos": e["pos"], "hp": 0} for e in good["field"]["enemies"]
                ],
            },
            "explored not a list": {**good["field"], "explored": "x"},
            "field is not a dict": [],
        }
        for name, field in bad_fields.items():
            with self.subTest(name):
                restored, _ = self.make(loaded={**good, "field": field})
                self.assertEqual(player_start(Floor(self.ROWS)), restored.player_pos)
                self.assertEqual((1, INITIAL_HP), (restored.floor_number, restored.hp))

    def test_saved_field_is_json_serializable_and_complete(self):
        """保存するマップの状態が JSON にでき、ターンの途中の状態を含まないこと"""
        core, store = self.make()
        self.advance(core, WAIT_FRAMES + 1)
        data = self.save_and_close(core, store)
        self.assertEqual(
            {"player_pos", "explored", "enemies", "potion_tiles", "weapon_tiles"},
            set(data["field"]),
        )


class TestGameCoreEnemyResume(TestParent):
    """セーブして再開しても、敵の探索は続きになる"""

    def play(self, core, frames):
        history = []
        for _ in range(frames):
            core.update()
            history.append((core.player_pos, core.hp, core.floor_number, core.enemies))
        return history

    def test_game_resumed_from_the_autosave_plays_the_same(self):
        """階段で降りたときの自動セーブから再開すると、敵の動きまで同じになること"""
        store = RecordingSaveStore()
        original = GameCore(rng=random.Random(5), hp=999, max_hp=999, save_store=store)
        for _ in range(5000):
            original.update()
            if original.floor_number == 2:
                break
        self.assertEqual(2, original.floor_number)
        data = json.loads(json.dumps(store.saved[-1]))
        restored = GameCore(
            rng=random.Random(99),
            save_store=RecordingSaveStore(loaded=data),
        )
        press_and_release(self.test_view, original)  # 階数ポップアップを閉じる
        self.assertEqual(self.play(original, 300), self.play(restored, 300))


class TestGenerateRooms(unittest.TestCase):
    """フロアの部屋の配置（フロアの生成の第 1 段階）"""

    SEEDS = range(50)

    def rooms(self, seed):
        return generate_rooms(random.Random(seed))

    def test_room_count_is_four(self):
        """部屋の数は定数（4）で決まる"""
        for seed in self.SEEDS:
            self.assertEqual(ROOM_COUNT, len(self.rooms(seed)))
        self.assertEqual(4, ROOM_COUNT)

    def test_room_size_is_in_range(self):
        """部屋の縦と横は、それぞれ 4〜7 マス"""
        self.assertEqual((4, 7), (ROOM_MIN, ROOM_MAX))
        for seed in self.SEEDS:
            for room in self.rooms(seed):
                self.assertTrue(ROOM_MIN <= room.width <= ROOM_MAX)
                self.assertTrue(ROOM_MIN <= room.height <= ROOM_MAX)

    def test_rooms_fit_inside_outer_wall(self):
        """部屋の床は、フロアの外周の壁の内側に収まる"""
        for seed in self.SEEDS:
            for room in self.rooms(seed):
                for x, y in room.cells():
                    self.assertTrue(1 <= x <= FLOOR_WIDTH - 2)
                    self.assertTrue(1 <= y <= FLOOR_HEIGHT - 2)

    def test_rooms_do_not_touch_each_other(self):
        """部屋の床のマスは、ほかの部屋の床のマスと辺で接しない（間に壁が 1 マス以上）"""
        for seed in self.SEEDS:
            rooms = self.rooms(seed)
            for i, first in enumerate(rooms):
                for second in rooms[i + 1 :]:
                    for x, y in first.cells():
                        for dx, dy in ((0, 0), (0, -1), (-1, 0), (1, 0), (0, 1)):
                            self.assertNotIn((x + dx, y + dy), second.cells())

    def test_walls_between_rooms_are_at_least_two_tiles(self):
        """部屋の床のマスの間には、壁が 2 マス以上ある（床のマスの距離が 3 以上）"""
        self.assertEqual(2, ROOM_WALL_MIN)
        for seed in self.SEEDS:
            rooms = self.rooms(seed)
            for i, first in enumerate(rooms):
                for second in rooms[i + 1 :]:
                    gap = min(
                        max(abs(x1 - x2), abs(y1 - y2))
                        for x1, y1 in first.cells()
                        for x2, y2 in second.cells()
                    )
                    self.assertGreater(gap, ROOM_WALL_MIN)

    def test_vision_never_reaches_another_room(self):
        """どの部屋のどのマスにいても、視界（5x5）に、ほかの部屋の床は入らない"""
        for seed in self.SEEDS:
            rooms = self.rooms(seed)
            floor = Floor(build_floor_rows(rooms, random.Random(seed)))
            for room in rooms:
                others = {
                    cell for other in rooms if other != room for cell in other.cells()
                }
                for cell in room.cells():
                    self.assertFalse(visible_tiles(floor, cell) & others, (seed, cell))

    def test_same_seed_gives_same_rooms(self):
        """同じ乱数の元からは、同じ配置ができる"""
        self.assertEqual(self.rooms(7), self.rooms(7))

    def test_different_seeds_give_different_rooms(self):
        """乱数の元が変わると、配置が変わる"""
        layouts = {self.rooms(seed) for seed in self.SEEDS}
        self.assertGreater(len(layouts), 1)

    def test_room_cells_cover_its_rectangle(self):
        """Room.cells() は、左上の座標と幅・高さの長方形のマスをすべて返す"""
        room = Room(x=3, y=5, width=4, height=2)
        self.assertEqual(
            {(x, y) for x in range(3, 7) for y in range(5, 7)}, set(room.cells())
        )


def connected(cells):
    """マスの集合が、辺でつながった 1 つのまとまりか（空は偽）"""
    cells = set(cells)
    if not cells:
        return False
    seen = set()
    stack = [next(iter(cells))]
    while stack:
        x, y = stack.pop()
        if (x, y) in seen:
            continue
        seen.add((x, y))
        stack.extend(
            (x + dx, y + dy)
            for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1))
            if (x + dx, y + dy) in cells
        )
    return seen == cells


def touches(cell, cells):
    """マス cell が、cells のどれかと辺で接する（重なる場合も含む）"""
    x, y = cell
    return any(
        (x + dx, y + dy) in cells
        for dx, dy in ((0, 0), (0, -1), (-1, 0), (1, 0), (0, 1))
    )


class TestChooseLinks(unittest.TestCase):
    """どの隣り合う部屋の組を通路でつなぐか"""

    SEEDS = range(50)

    def links(self, seed):
        return choose_links(random.Random(seed))

    def test_links_are_adjacent_rooms_only(self):
        """つなぐのは、区画が隣り合う部屋の組だけ"""
        self.assertEqual({(0, 1), (2, 3), (0, 2), (1, 3)}, set(ADJACENT_ROOMS))
        for seed in self.SEEDS:
            self.assertTrue(set(self.links(seed)) <= set(ADJACENT_ROOMS))

    def test_links_connect_every_room(self):
        """どのシードでも、全部屋がつながる"""
        for seed in self.SEEDS:
            reached = {0}
            for _ in ADJACENT_ROOMS:
                for first, second in self.links(seed):
                    if first in reached or second in reached:
                        reached |= {first, second}
            self.assertEqual({0, 1, 2, 3}, reached)

    def test_link_count_varies_between_three_and_four(self):
        """全体がつながる 3 本に、ランダムに 1 本が加わることがある"""
        counts = {len(self.links(seed)) for seed in self.SEEDS}
        self.assertEqual({3, 4}, counts)

    def test_same_seed_gives_same_links(self):
        self.assertEqual(self.links(3), self.links(3))


class TestCarveCorridor(unittest.TestCase):
    """2 つの部屋をつなぐ幅 1 マスの通路"""

    SEEDS = range(50)

    def layout(self, seed):
        return generate_rooms(random.Random(seed))

    def corridors(self, seed):
        """(つなぐ 2 部屋の添字, 通路のマス) を、隣り合う全組について返す"""
        rooms = self.layout(seed)
        rng = random.Random(seed + 1000)
        return rooms, [
            (
                pair,
                carve_corridor(
                    rooms[pair[0]], rooms[pair[1]], rng, pair[1] - pair[0] == 1
                ),
            )
            for pair in ADJACENT_ROOMS
        ]

    def test_corridor_does_not_overlap_the_linked_rooms(self):
        """通路は、つなぐ部屋の床の外にある"""
        for seed in self.SEEDS:
            rooms, corridors = self.corridors(seed)
            for (first, second), cells in corridors:
                room_cells = set(rooms[first].cells()) | set(rooms[second].cells())
                self.assertFalse(room_cells & set(cells))

    def test_corridor_joins_the_two_rooms(self):
        """2 つの部屋と通路が、1 つのまとまりになる"""
        for seed in self.SEEDS:
            rooms, corridors = self.corridors(seed)
            for (first, second), cells in corridors:
                union = (
                    set(rooms[first].cells()) | set(rooms[second].cells()) | set(cells)
                )
                self.assertTrue(connected(union), (seed, first, second))

    def test_corridor_does_not_touch_other_rooms(self):
        """通路は、つなぐ 2 つ以外の部屋の床に重ならず、辺で接しない"""
        for seed in self.SEEDS:
            rooms, corridors = self.corridors(seed)
            for (first, second), cells in corridors:
                others = set()
                for index, room in enumerate(rooms):
                    if index not in (first, second):
                        others |= set(room.cells())
                for cell in cells:
                    self.assertFalse(touches(cell, others), (seed, first, second))

    def test_corridor_stays_out_of_vision_of_other_rooms(self):
        """通路は、つなぐ 2 つ以外の部屋の床から、視界の半径より離れている"""
        for seed in self.SEEDS:
            rooms, corridors = self.corridors(seed)
            for (first, second), cells in corridors:
                for index, room in enumerate(rooms):
                    if index in (first, second):
                        continue
                    for x, y in cells:
                        for u, v in room.cells():
                            self.assertGreater(
                                max(abs(x - u), abs(y - v)), VISION_RADIUS
                            )

    def test_corridor_is_one_tile_wide(self):
        """通路のマスの中に、2 x 2 のかたまりはない"""
        for seed in self.SEEDS:
            _, corridors = self.corridors(seed)
            for _, cells in corridors:
                cell_set = set(cells)
                for x, y in cell_set:
                    block = {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}
                    self.assertFalse(block <= cell_set)


class TestBuildFloorRows(unittest.TestCase):
    """壁と床の行（フロアの地形）"""

    SEEDS = range(50)

    def build(self, seed):
        rng = random.Random(seed)
        rooms = generate_rooms(rng)
        return rooms, build_floor_rows(rooms, rng)

    @staticmethod
    def floor_cells(rows):
        return {
            (x, y)
            for y, row in enumerate(rows)
            for x, char in enumerate(row)
            if char == "."
        }

    def test_size_and_characters(self):
        """行は FLOOR_HEIGHT 本で、幅は FLOOR_WIDTH。壁（#）と床（.）だけ"""
        for seed in self.SEEDS:
            _, rows = self.build(seed)
            self.assertEqual(FLOOR_HEIGHT, len(rows))
            for row in rows:
                self.assertEqual(FLOOR_WIDTH, len(row))
                self.assertLessEqual(set(row), {"#", "."})

    def test_outer_edge_is_wall(self):
        """外周は、すべて壁"""
        for seed in self.SEEDS:
            _, rows = self.build(seed)
            self.assertEqual("#" * FLOOR_WIDTH, rows[0])
            self.assertEqual("#" * FLOOR_WIDTH, rows[-1])
            for row in rows:
                self.assertEqual(("#", "#"), (row[0], row[-1]))

    def test_every_room_floor_is_floor(self):
        """部屋の床は、すべて床"""
        for seed in self.SEEDS:
            rooms, rows = self.build(seed)
            floor = self.floor_cells(rows)
            for room in rooms:
                self.assertLessEqual(set(room.cells()), floor)

    def test_all_floor_tiles_are_connected(self):
        """床のマスは、すべて、床を通って行き来できる"""
        for seed in self.SEEDS:
            _, rows = self.build(seed)
            self.assertTrue(connected(self.floor_cells(rows)), seed)

    def test_corridor_does_not_run_along_a_room(self):
        """部屋の床と辺で接する通路のマスは、その部屋から離れた通路のマスと辺でつながっている"""
        for seed in self.SEEDS:
            rooms, rows = self.build(seed)
            floor = self.floor_cells(rows)
            room_sets = [set(room.cells()) for room in rooms]
            corridor = floor - set().union(*room_sets)
            for cell in corridor:
                for room_cells in room_sets:
                    if not touches(cell, room_cells):
                        continue
                    x, y = cell
                    away = [
                        (x + dx, y + dy)
                        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1))
                        if (x + dx, y + dy) in corridor
                        and not touches((x + dx, y + dy), room_cells)
                    ]
                    self.assertTrue(away, (seed, cell))

    def test_floor_is_more_than_rooms_alone(self):
        """部屋のほかに、通路の床がある"""
        for seed in self.SEEDS:
            rooms, rows = self.build(seed)
            room_cells = {cell for room in rooms for cell in room.cells()}
            self.assertGreater(len(self.floor_cells(rows)), len(room_cells))

    def test_same_seed_gives_same_rows(self):
        self.assertEqual(self.build(5)[1], self.build(5)[1])


def feature_cells(rows, char):
    return {
        (x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == char
    }


class TestPlaceFeatures(unittest.TestCase):
    """部屋の中への、階段・敵・回復アイテムの配置"""

    SEEDS = range(50)

    def placed(self, seed, floor=1):
        rng = random.Random(seed)
        rooms = generate_rooms(rng)
        rows = build_floor_rows(rooms, rng)
        start = player_start(Floor(rows))
        placed = place_features(rows, rooms, rng, (start,), floor)
        return rooms, rows, start, placed

    def test_counts(self):
        """階段 1・敵 2 は必ず置かれ、回復アイテムは 0 個か 1 個"""
        self.assertEqual((1, 2), (STAIRS_COUNT, ENEMY_COUNT))
        for seed in self.SEEDS:
            _, _, _, rows = self.placed(seed)
            self.assertEqual(STAIRS_COUNT, len(feature_cells(rows, ">")))
            self.assertEqual(ENEMY_COUNT, len(feature_cells(rows, "E")))
            self.assertIn(len(feature_cells(rows, "P")), (0, 1))

    def test_about_half_of_the_floors_have_a_potion(self):
        """50% の確率で置くので、400 フロアのうち 4〜6 割に 1 個ある"""
        floors = 400
        with_potion = sum(
            len(feature_cells(self.placed(seed)[3], "P")) for seed in range(floors)
        )
        self.assertTrue(floors * 0.4 < with_potion < floors * 0.6, with_potion)

    def test_potion_chance_decides_whether_a_potion_is_placed(self):
        """確率は定数 1 か所で決まる（1 なら必ず 1 個、0 なら置かない）"""
        for chance, count in ((1.0, 1), (0.0, 0)):
            with patch("src.main.POTION_CHANCE", chance):
                for seed in self.SEEDS:
                    rows = self.placed(seed)[3]
                    self.assertEqual(count, len(feature_cells(rows, "P")), seed)

    def test_about_a_quarter_of_the_floors_have_a_weapon(self):
        """25% の確率で置くので、400 フロアのうち 18〜32%（25% ± 7%）に 1 個ある"""
        floors = 400
        with_weapon = sum(
            len(feature_cells(self.placed(seed)[3], "W")) for seed in range(floors)
        )
        self.assertTrue(floors * 0.18 < with_weapon < floors * 0.32, with_weapon)

    def test_weapons_are_placed_up_to_the_39th_floor_only(self):
        """確率を 1 にすると、39 階までは必ず 1 個、40 階からは置かない"""
        with patch("src.main.WEAPON_CHANCE", 1.0):
            for floor, count in ((1, 1), (39, 1), (40, 0), (41, 0)):
                for seed in self.SEEDS:
                    rows = self.placed(seed, floor)[3]
                    self.assertEqual(count, len(feature_cells(rows, "W")), floor)

    def test_features_are_inside_rooms(self):
        """置くのは部屋の中の床だけ（通路には置かない）"""
        for seed in self.SEEDS:
            rooms, _, _, rows = self.placed(seed)
            room_cells = {cell for room in rooms for cell in room.cells()}
            for char in ">EPW":
                self.assertLessEqual(feature_cells(rows, char), room_cells)

    def test_stairs_are_inside_the_room_not_on_its_edge(self):
        """階段は、部屋の内側のマス（周りの 8 マスがすべて同じ部屋の床）にだけ置く"""
        for seed in self.SEEDS:
            rooms, _, _, rows = self.placed(seed)
            (stairs,) = feature_cells(rows, ">")
            room = next(room for room in rooms if stairs in room.cells())
            x, y = stairs
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    self.assertIn((x + dx, y + dy), room.cells(), (seed, stairs))

    def test_enemies_and_potions_may_be_on_the_edge(self):
        """敵と回復アイテムには、この制約はない（外周のマスにも置かれうる）"""
        edge = 0
        for seed in self.SEEDS:
            rooms, _, _, rows = self.placed(seed)
            for char in "EP":
                for x, y in feature_cells(rows, char):
                    room = next(room for room in rooms if (x, y) in room.cells())
                    if not all(
                        (x + dx, y + dy) in room.cells()
                        for dx in (-1, 0, 1)
                        for dy in (-1, 0, 1)
                    ):
                        edge += 1
        self.assertGreater(edge, 0)

    def test_features_do_not_share_a_tile_or_the_start(self):
        """同じマスに 2 つ置かず、プレイヤーの初期位置にも置かない"""
        for seed in self.SEEDS:
            _, _, start, rows = self.placed(seed)
            total = sum(len(feature_cells(rows, char)) for char in ">EPW")
            items = sum(len(feature_cells(rows, char)) for char in "PW")
            self.assertEqual(STAIRS_COUNT + ENEMY_COUNT + items, total)
            for char in ">EPW":
                self.assertNotIn(start, feature_cells(rows, char))

    def test_floor_tiles_stay_floor(self):
        """床と壁の形は、置いても変わらない"""
        for seed in self.SEEDS:
            _, before, _, after = self.placed(seed)
            self.assertEqual(
                before,
                tuple(row.translate(str.maketrans(">EPW", "....")) for row in after),
            )

    def test_same_seed_gives_same_placement(self):
        self.assertEqual(self.placed(9)[3], self.placed(9)[3])


class TestGenerateFloor(unittest.TestCase):
    """生成したフロア（Floor）"""

    SEEDS = range(50)

    def test_floor_has_stairs_enemies_and_potions(self):
        for seed in self.SEEDS:
            floor = generate_floor(random.Random(seed))
            self.assertIsInstance(floor, Floor)
            self.assertIsNotNone(floor.stairs)
            self.assertEqual(ENEMY_COUNT, len(floor.enemies))
            self.assertLessEqual(len(floor.potions), 1)
            self.assertEqual((FLOOR_WIDTH, FLOOR_HEIGHT), (floor.width, floor.height))

    def test_stairs_are_not_in_the_start_room(self):
        """着いた直後に降りてしまわないよう、階段は初期位置と別の部屋にある"""
        for seed in range(500):
            floor = generate_floor(random.Random(seed))
            self.assertNotEqual(
                floor.room_at(floor.start), floor.room_at(floor.stairs), seed
            )

    def test_player_can_reach_everything(self):
        """初期位置から、床を通って、階段・敵・回復アイテムのすべてに行ける"""
        for seed in self.SEEDS:
            floor = generate_floor(random.Random(seed))
            floor_cells = {
                (x, y)
                for y in range(floor.height)
                for x in range(floor.width)
                if floor.is_floor(x, y)
            }
            self.assertTrue(connected(floor_cells), seed)
            start = player_start(floor)
            targets = {floor.stairs, *floor.enemies, *floor.potions}
            self.assertNotIn(start, targets)
            self.assertLessEqual(targets, floor_cells)

    def test_same_seed_gives_same_floor(self):
        self.assertEqual(
            generate_floor(random.Random(4)).rows, generate_floor(random.Random(4)).rows
        )

    def test_different_seeds_give_different_floors(self):
        floors = {generate_floor(random.Random(seed)).rows for seed in self.SEEDS}
        self.assertGreater(len(floors), 1)

    def test_start_is_in_a_room_and_apart_from_features(self):
        """初期位置は、部屋の床のマスで、階段・敵・回復アイテムと重ならない（FR1, FR1.1）"""
        for seed in self.SEEDS:
            rooms = generate_rooms(random.Random(seed))
            room_cells = {cell for room in rooms for cell in room.cells()}
            floor = generate_floor(random.Random(seed))
            start = player_start(floor)
            self.assertIn(start, room_cells, seed)
            self.assertNotIn(start, {floor.stairs, *floor.enemies, *floor.potions})

    def test_start_varies_with_the_seed(self):
        """初期位置は、毎回同じではなく、シードによって変わる（FR1.3）"""
        starts = {player_start(generate_floor(random.Random(s))) for s in self.SEEDS}
        self.assertGreater(len(starts), 1)
        first_tiles = {
            player_start(Floor(generate_floor(random.Random(s)).rows))
            for s in self.SEEDS
        }
        self.assertNotEqual(first_tiles, starts)

    def test_same_seed_gives_same_start(self):
        """同じシードからは、同じ初期位置が得られる（FR1.2）"""
        self.assertEqual(
            player_start(generate_floor(random.Random(4))),
            player_start(generate_floor(random.Random(4))),
        )

    def test_floor_without_start_uses_the_first_floor_tile(self):
        """地形だけを渡した Floor（固定フロア・再開時の地形）は、最初の床のマス（FR4）"""
        generated = generate_floor(random.Random(3))
        self.assertEqual(
            player_start(Floor(generated.rows)),
            next(
                (x, y)
                for y in range(generated.height)
                for x in range(generated.width)
                if generated.is_floor(x, y)
            ),
        )


class TestGameCoreGeneratedFloor(TestParent):
    """GameCore が、乱数の元を受け取って、階数ごとにフロアを生成する"""

    def test_starts_on_a_generated_floor(self):
        """生成したフロアで始まり、敵と回復アイテムが部屋の中にいる"""
        core = GameCore(rng=random.Random(1))
        self.assertIsNotNone(core.player_pos)
        self.assertEqual(ENEMY_COUNT, len(core.enemies))
        self.assertLessEqual(len(core.potion_tiles), 1)
        self.assertIn(core.player_pos, core.explored)

    def test_same_seed_gives_same_start(self):
        first = GameCore(rng=random.Random(5))
        second = GameCore(rng=random.Random(5))
        self.assertEqual(
            (first.player_pos, first.enemies, first.potion_tiles),
            (second.player_pos, second.enemies, second.potion_tiles),
        )

    def test_descending_places_player_in_a_room_of_the_new_floor(self):
        """階段を下りた次のフロアでも、初期位置は新しいフロアの部屋の中（FR2）"""
        core = GameCore(rng=random.Random(1))
        for _ in range(5):
            core._descend()  # pylint: disable=W0212
            floor = core._floor_map  # pylint: disable=W0212
            self.assertEqual(player_start(floor), core.player_pos)
            self.assertNotIn(core.player_pos, {floor.stairs, *floor.enemies})

    def test_descending_generates_a_new_floor(self):
        """階段を下りるたびに、新しい地形になる"""
        core = GameCore(rng=random.Random(1))
        before = core._floor_map.rows  # pylint: disable=W0212
        core._descend()  # pylint: disable=W0212
        self.assertEqual(2, core.floor_number)
        self.assertNotEqual(before, core._floor_map.rows)  # pylint: disable=W0212

    def test_weapons_follow_the_floor_number(self):
        """生成するフロアの階数で、武器を置くかが決まる"""
        with patch("src.main.WEAPON_CHANCE", 1.0):
            core = GameCore(floor=39, rng=random.Random(1))
            self.assertEqual(1, len(core.weapon_tiles))
            core._descend()  # pylint: disable=W0212
            self.assertEqual(set(), core.weapon_tiles)

    def test_fixed_floor_is_used_when_given(self):
        """floor_map・floors を渡したときは、乱数の元があっても生成しない"""
        core = GameCore(floor_map=SAMPLE_FLOOR, rng=random.Random(1))
        self.assertEqual(player_start(Floor(SAMPLE_FLOOR)), core.player_pos)
        core = GameCore(floors=FLOORS, rng=random.Random(1))
        self.assertEqual(player_start(Floor(FLOORS[0])), core.player_pos)

    @staticmethod
    def saved_data(seed=1, **kwargs):
        """生成モードで始めて保存した、保存データ（JSON を通した形）"""
        store = RecordingSaveStore()
        saved = GameCore(rng=random.Random(seed), save_store=store, **kwargs)
        saved._save()  # pylint: disable=W0212
        return saved, json.loads(json.dumps(store.saved[-1]))

    def test_resumes_on_the_saved_terrain(self):
        """生成モードでも、保存した地形・位置・探索済み・敵・アイテムで再開する"""
        saved, data = self.saved_data(seed=1, floor=3, hp=5)
        core = GameCore(
            rng=random.Random(2), save_store=RecordingSaveStore(loaded=data)
        )
        self.assertEqual((3, 5), (core.floor_number, core.hp))
        self.assertEqual(
            saved._floor_map.rows, core._floor_map.rows  # pylint: disable=W0212
        )
        self.assertEqual(
            core._floor_map.stairs, saved._floor_map.stairs  # pylint: disable=W0212
        )
        self.assertEqual(saved.player_pos, core.player_pos)
        self.assertEqual(saved.explored, core.explored)
        self.assertEqual(saved.enemies, core.enemies)
        self.assertEqual(saved.potion_tiles, core.potion_tiles)

    def test_resume_does_not_generate_a_floor(self):
        """再開のときは、フロアを生成せず、保存した地形を使う"""
        _, data = self.saved_data()
        with patch("src.main.generate_floor") as generate:
            GameCore(rng=random.Random(2), save_store=RecordingSaveStore(loaded=data))
        generate.assert_not_called()

    def test_saved_position_that_does_not_fit_starts_new_game(self):
        """保存した位置が、保存した地形に合わない（壁にある）再開は、新しく始める"""
        saved, data = self.saved_data(floor=3, hp=5)
        wall = next(
            [x, y]
            for y, row in enumerate(saved._floor_map.rows)  # pylint: disable=W0212
            for x, char in enumerate(row)
            if char == "#"
        )
        data["field"]["player_pos"] = wall
        core = GameCore(
            rng=random.Random(2), save_store=RecordingSaveStore(loaded=data)
        )
        self.assertEqual((1, INITIAL_HP), (core.floor_number, core.hp))


class TestFloorRooms(unittest.TestCase):
    """フロアは部屋の配置を持ち、マスがどの部屋かを答える"""

    def test_room_at_returns_the_room_index_or_none(self):
        floor = Floor(("..#..",), rooms=(Room(0, 0, 2, 1), Room(3, 0, 2, 1)))
        self.assertEqual([0, 0, None, 1, 1], [floor.room_at((x, 0)) for x in range(5)])

    def test_generated_floor_keeps_its_rooms(self):
        floor = generate_floor(random.Random(3))
        for index, room in enumerate(generate_rooms(random.Random(3))):
            self.assertEqual({index}, {floor.room_at(cell) for cell in room.cells()})


# 2 つの部屋（x = 1〜3 と x = 7〜9）を、y = 3 の通路（x = 4〜6）でつないだフロア
# (5, 1) は、どことも繋がらない床（敵に関わらないプレイヤーの置き場）
TWO_ROOMS = (
    "###########",
    "#...#.#...#",
    "#...###...#",
    "#.........#",
    "#...###...#",
    "###########",
)
TWO_ROOMS_PLAN = (Room(1, 1, 3, 4), Room(7, 1, 3, 4))


class TwoRoomsCase(TestParent):
    """歩く先のないプレイヤーと敵を、2 部屋のフロアに置くテストの土台"""

    # プレイヤーに歩く先がないときの、1 回の行動のフレーム数
    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def setUp(self):
        super().setUp()
        patcher = patch("src.main.next_step", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make(self, *enemies, save_store=None, start=(5, 1)):
        """プレイヤーが start に居続ける、2 部屋のフロアで始める"""
        rows = tuple(
            "".join("E" if (x, y) in enemies else char for x, char in enumerate(row))
            for y, row in enumerate(TWO_ROOMS)
        )
        floor = Floor(rows, start, TWO_ROOMS_PLAN)
        with patch("src.main.generate_floor", return_value=floor):
            return GameCore(rng=random.Random(0), save_store=save_store)

    def frames(self, core, count):
        for _ in range(count):
            core.update()

    def first_turn(self, core):
        """プレイヤーの 1 回の行動と、続く敵の番（次の 1 フレーム）まで進める"""
        self.frames(core, self.CYCLE + 1)


class TestGameCoreEnemyChase(TwoRoomsCase):
    """敵は、同じ部屋のプレイヤーを追いかけ、部屋が違えば探索に戻る"""

    def test_chases_the_player_in_the_same_room(self):
        """同じ部屋なら、次の部屋ではなく、プレイヤーの隣を目指す"""
        core = self.make((3, 1), start=(1, 1))
        self.first_turn(core)
        self.assertEqual([(2, 1)], list(core.enemies))

    def test_does_not_chase_a_player_in_another_room(self):
        core = self.make((3, 1), start=(8, 1))
        self.first_turn(core)
        self.assertEqual([(3, 2)], list(core.enemies))

    def test_loses_the_player_who_left_the_room(self):
        """追いかけていても、プレイヤーが別の部屋に移ったら、次の部屋を目指す"""
        core = self.make((3, 1), start=(1, 1))
        self.first_turn(core)
        chasing = list(core.enemies)
        core._player_pos = (8, 1)  # pylint: disable=W0212
        # 追いついて隣にいた番の攻撃の数え分があるので、1 フレーム長く進める
        self.frames(core, self.CYCLE + 1)
        self.assertEqual(([(2, 1)], [(3, 1)]), (chasing, list(core.enemies)))

    def test_waits_when_the_player_is_surrounded(self):
        """プレイヤーの隣に空きがなければ、同じ部屋の敵は部屋を出ずに待つ"""
        core = self.make((2, 1), (3, 1), (1, 2), start=(1, 1))
        self.first_turn(core)
        self.assertIn((3, 1), core.enemies)

    def test_others_do_not_give_way_to_a_chasing_enemy(self):
        core = self.make((3, 1), (7, 3), start=(1, 1))
        self.first_turn(core)
        self.assertEqual([(2, 1), (6, 3)], list(core.enemies))


class TestGameCoreEnemyMovement(TwoRoomsCase):
    """敵は、未到達の部屋を目指して、自分の番に 1 マスずつ歩く"""

    def test_steps_one_cell_toward_the_unvisited_room(self):
        core = self.make((2, 3))
        self.first_turn(core)
        self.assertEqual({(3, 3): ENEMY_HP}, core.enemies)

    def test_moves_once_per_player_action_of_a_full_cycle(self):
        core = self.make((2, 3))
        self.first_turn(core)
        self.frames(core, self.CYCLE - 1)
        self.assertEqual({(3, 3): ENEMY_HP}, core.enemies)
        self.frames(core, 1)
        self.assertEqual({(4, 3): ENEMY_HP}, core.enemies)

    def test_visits_the_rooms_again_and_again(self):
        core = self.make((2, 3))
        floor = Floor(TWO_ROOMS, rooms=TWO_ROOMS_PLAN)
        visits = [0]
        for _ in range(40):
            self.frames(core, self.CYCLE)
            room = floor.room_at(next(iter(core.enemies)))
            if room is not None and room != visits[-1]:
                visits.append(room)
        self.assertEqual([0, 1, 0, 1], visits[:4])

    def test_detours_around_another_enemy(self):
        """順番が先の (1, 3) の敵は避けて回り込み、(2, 3) の敵はその道から外れる"""
        core = self.make((1, 3), (2, 3))
        self.first_turn(core)
        self.assertEqual([(1, 2), (1, 3)], list(core.enemies))

    def test_other_enemy_gives_way_to_the_one_with_right_of_way(self):
        """道をふさぎ合うと、先の敵（優先）は待ち、後の敵は道を空ける"""
        core = self.make((3, 3), (7, 3))
        self.first_turn(core)
        self.assertEqual([(3, 3), (7, 2)], list(core.enemies))
        self.frames(core, self.CYCLE)
        self.assertEqual((4, 3), list(core.enemies)[0])

    def test_walks_up_to_a_player_who_stands_in_the_corridor(self):
        """通路のプレイヤーを避けずに目的地へ向かい、隣に着いたら攻撃する"""
        core = self.make((2, 3), start=(5, 3))
        positions = []
        for _ in range(3):
            self.frames(core, self.CYCLE + 1)
            positions.append(list(core.enemies))
        self.assertEqual([(3, 3)], positions[0])
        self.assertEqual([(4, 3)], positions[-1])
        # 隣に着いた後は、先にプレイヤーが攻撃し、続く敵の番で敵が攻撃する
        self.frames(core, ATTACK_INTERVAL * 2)
        self.assertEqual(core.max_hp - ENEMY_ATTACK, core.hp)

    def test_other_enemy_keeps_moving_when_its_way_is_taken(self):
        """優先の敵の道しか先に進む道がなくても、止まらず、道の外の別のマスへ動く"""
        core = self.make((3, 3), (7, 3))
        self.first_turn(core)
        self.frames(core, self.CYCLE)
        # (7, 2) にいた後の敵は、次の 1 マス (7, 3) が道の上なので、別の床 (7, 1) へ動く
        self.assertEqual([(4, 3), (7, 1)], list(core.enemies))

    def test_one_enemy_in_the_doorway_leaves_it_to_the_one_with_right_of_way(self):
        """戸口をふさぐ敵が 1 体だけでも、戸口を空けて、部屋の中の優先の敵を通す"""
        core = self.make((2, 2), (7, 3))
        self.first_turn(core)
        self.assertEqual([(2, 2), (7, 2)], list(core.enemies))
        self.frames(core, self.CYCLE)
        self.assertEqual((3, 2), list(core.enemies)[0])

    def test_right_of_way_passes_on_when_the_room_is_reached(self):
        """優先の敵が次の部屋に着くと、優先は他の敵に移る（保存しても順は変わらない）"""
        store = RecordingSaveStore()
        core = self.make((3, 3), (7, 3), save_store=store)
        self.first_turn(core)
        for _ in range(4):
            self.frames(core, self.CYCLE)
        self.assertEqual((7, 3), list(core.enemies)[1])
        core._save()  # pylint: disable=W0212
        data = json.loads(json.dumps(store.saved[-1]))
        restored = GameCore(save_store=RecordingSaveStore(loaded=data))
        self.assertEqual(list(core.enemies), list(restored.enemies))

    @patch("src.main.SPAWN_INTERVAL", 10**9)  # 敵が 2 体のままで確かめる
    def test_enemies_facing_each_other_across_a_corridor_both_get_through(self):
        core = self.make((3, 3), (7, 3))
        floor = Floor(TWO_ROOMS, rooms=TWO_ROOMS_PLAN)
        reached = [set(), set()]
        for _ in range(60):
            self.frames(core, self.CYCLE)
            for index, pos in enumerate(core.enemies):
                reached[index].add(floor.room_at(pos))
        self.assertTrue(all({0, 1} <= rooms for rooms in reached), reached)

    def enemy_offset(self, core):
        """描かれた敵の、プレイヤーから見たピクセル位置"""
        self.test_view.call_params.clear()
        core.draw()
        calls = self.test_view.get_call_params()
        enemy = next(c for c in calls if c[3:] == (ENEMY_SPRITE,))
        player = next(c for c in calls if c[3:] == (PLAYER_SPRITE,))
        return (enemy[1] - player[1], enemy[2] - player[2])

    def test_moved_enemy_slides_from_the_previous_cell(self):
        core = self.make((2, 3))
        self.first_turn(core)
        # プレイヤー (5, 1) から見て、(2, 3) から (3, 3) へ、MOVE_FRAMES かけて滑る
        for elapsed in range(MOVE_FRAMES + 1):
            x = (2 - 5) * TILE_SIZE + TILE_SIZE * elapsed // MOVE_FRAMES
            self.assertEqual((x, (3 - 1) * TILE_SIZE), self.enemy_offset(core))
            self.frames(core, 1)
        self.assertEqual(
            ((3 - 5) * TILE_SIZE, (3 - 1) * TILE_SIZE), self.enemy_offset(core)
        )

    def test_slide_does_not_advance_while_the_bubble_is_shown(self):
        core = self.make((2, 3))
        core._hp, core._potions = 2, 1  # pylint: disable=W0212
        self.first_turn(core)
        self.frames(core, 1)
        before = self.enemy_offset(core)
        use_item(self.test_view, core)
        self.frames(core, MOVE_FRAMES)
        self.assertEqual(before, self.enemy_offset(core))

    def test_moved_enemies_are_saved_at_their_current_cells(self):
        store = RecordingSaveStore()
        core = self.make((2, 3), save_store=store)
        self.first_turn(core)
        core._save()  # pylint: disable=W0212
        data = json.loads(json.dumps(store.saved[-1]))
        restored = GameCore(save_store=RecordingSaveStore(loaded=data))
        self.assertEqual({(3, 3): ENEMY_HP}, restored.enemies)


class TestGameCoreSpawn(TwoRoomsCase):
    """フロアに着いてから、プレイヤーの行動 SPAWN_INTERVAL 回ごとに、敵が 1 体湧く"""

    # (5, 1) のプレイヤーは通路にいるので、敵はどちらの部屋にも湧く
    SPAWN_FRAMES = SPAWN_INTERVAL * TwoRoomsCase.CYCLE

    def test_interval_and_limit(self):
        self.assertEqual((75, 4), (SPAWN_INTERVAL, ENEMY_LIMIT))

    def test_an_enemy_appears_after_the_interval_of_waits(self):
        """敵がいない間の待機も、待機と移動のフレーム数で 1 回と数える"""
        core = self.make()
        self.frames(core, self.SPAWN_FRAMES - 1)
        self.assertEqual({}, core.enemies)
        self.frames(core, 1)
        self.assertEqual([ENEMY_HP], list(core.enemies.values()))

    def test_running_waits_are_two_frames(self):
        self.test_view.hold_pos = RUN_BUTTON_CENTER
        core = self.make()
        frames = SPAWN_INTERVAL * (RUN_WAIT_FRAMES + RUN_MOVE_FRAMES)
        self.frames(core, frames - 1)
        self.assertEqual({}, core.enemies)
        self.frames(core, 1)
        self.assertEqual(1, len(core.enemies))

    def test_the_enemy_appears_in_a_room_without_the_player(self):
        core = self.make(start=(2, 2))  # 左の部屋
        self.frames(core, self.SPAWN_FRAMES)
        (pos,) = core.enemies
        self.assertIn(pos, TWO_ROOMS_PLAN[1].cells())

    def test_no_enemy_beyond_the_limit_and_the_count_starts_over(self):
        enemies = ((1, 1), (2, 1), (1, 2), (2, 2))
        core = self.make(*enemies)
        self.frames(core, self.SPAWN_FRAMES)
        self.assertEqual(ENEMY_LIMIT, len(core.enemies))
        core._enemies.pop()  # pylint: disable=W0212
        self.frames(core, self.SPAWN_FRAMES - self.CYCLE)
        self.assertEqual(ENEMY_LIMIT - 1, len(core.enemies))
        self.frames(core, self.CYCLE)
        self.assertEqual(ENEMY_LIMIT, len(core.enemies))

    def test_a_new_floor_starts_the_count_over(self):
        core = self.make()
        self.frames(core, self.SPAWN_FRAMES - self.CYCLE)
        core._load_floor()  # pylint: disable=W0212
        self.frames(core, self.SPAWN_FRAMES - 1)
        self.assertEqual({}, core.enemies)


class TestGameCoreSpawnActions(TestParent):
    """移動と攻撃も、1 回の行動と数える"""

    def make(self, rows, start):
        floor = Floor(rows, start, TWO_ROOMS_PLAN)
        with patch("src.main.generate_floor", return_value=floor):
            return GameCore(rng=random.Random(0))

    def test_an_attack_is_one_action(self):
        rows = (TWO_ROOMS[0], "#E..#.#...#") + TWO_ROOMS[2:]
        core = self.make(rows, (2, 1))
        with patch("src.main.SPAWN_INTERVAL", 1):
            for _ in range(ATTACK_INTERVAL):
                core.update()
        self.assertEqual(2, len(core.enemies))

    def test_a_step_is_one_action(self):
        core = self.make(TWO_ROOMS, (2, 2))
        with patch("src.main.SPAWN_INTERVAL", 1):
            for _ in range(WAIT_FRAMES + MOVE_FRAMES):
                core.update()
        self.assertEqual(1, len(core.enemies))


class TestSpawnCells(unittest.TestCase):
    """敵が湧けるマスは、視界と階段を除く"""

    def test_visible_cells_are_excluded(self):
        floor = Floor(TWO_ROOMS, rooms=TWO_ROOMS_PLAN)
        player = (5, 1)  # 通路。視界（5x5）は、両方の部屋の端にかかる
        cells = set(spawn_cells(floor, player, set()))
        every = {cell for room in TWO_ROOMS_PLAN for cell in room.cells()}
        self.assertEqual(every - visible_tiles(floor, player), cells)

    def test_stairs_are_excluded(self):
        rows = (TWO_ROOMS[0], "#...#.#..>#") + TWO_ROOMS[2:]
        floor = Floor(rows, rooms=TWO_ROOMS_PLAN)
        self.assertNotIn((9, 1), spawn_cells(floor, (2, 2), set()))


class TestGameCoreSpawnPlacement(TwoRoomsCase):
    """回復アイテムと武器のマスには湧かせない。置けなければ湧かせない"""

    def spawn(self, items):
        """左の部屋のプレイヤーと、右の部屋の items（マス → 文字）で、湧くまで進める"""
        rows = tuple(
            "".join(items.get((x, y), char) for x, char in enumerate(row))
            for y, row in enumerate(TWO_ROOMS)
        )
        floor = Floor(rows, (2, 2), TWO_ROOMS_PLAN)
        with patch("src.main.generate_floor", return_value=floor):
            core = GameCore(rng=random.Random(0))
        self.frames(core, SPAWN_INTERVAL * self.CYCLE)
        return core

    def test_enemy_avoids_potions_and_weapons(self):
        free = (8, 3)
        items = {cell: "P" for cell in TWO_ROOMS_PLAN[1].cells() if cell != free}
        items[(7, 1)] = "W"
        self.assertEqual([free], list(self.spawn(items).enemies))

    def test_no_enemy_without_a_free_cell(self):
        items = {cell: "P" for cell in TWO_ROOMS_PLAN[1].cells()}
        self.assertEqual({}, self.spawn(items).enemies)


class TestStairsReachableWithSpawns(TestParent):
    """敵が湧き続けても、「階段へ進む」で次の階に降りられる"""

    SEEDS = range(60)
    ACTIONS = 1000  # 湧きが 20 回入る長さ

    def frames_to_descend(self, seed, floor):
        core = GameCore(floor=floor, hp=10**9, max_hp=10**9, rng=random.Random(seed))
        press_and_release(self.test_view, core, MODE_BUTTON_CENTER)
        for frame in range(self.ACTIONS * (WAIT_FRAMES + MOVE_FRAMES)):
            core.update()
            if core.floor_number > floor:
                return frame
        return None

    def test_stairs_are_reached_on_every_floor(self):
        # 敵が弱い 1 階と、素手では倒すのに最も時間がかかる 39 階
        for floor in (1, 39):
            stuck = [s for s in self.SEEDS if self.frames_to_descend(s, floor) is None]
            self.assertEqual([], stuck, floor)


class TestEnemiesOnGeneratedFloors(TestParent):
    """生成したフロアで、敵が全部屋を回り続ける（互いにふさいで、止まったままにならない）"""

    SEEDS = range(60)
    CYCLE = WAIT_FRAMES + MOVE_FRAMES
    ROUNDS = 400  # 後半の 200 ラウンドでも、全部屋に到達すること

    @patch("src.main.SPAWN_INTERVAL", 10**9)  # 敵が 2 体のままで確かめる
    def test_every_enemy_keeps_reaching_every_room(self):
        for seed in self.SEEDS:
            base = generate_floor(random.Random(seed))
            rooms = generate_rooms(random.Random(seed))
            # プレイヤーは、フロアの外に置いて、敵から届かないようにする
            floor = Floor(base.rows, (-10, -10), rooms)
            with patch("src.main.generate_floor", return_value=floor):
                core = GameCore(rng=random.Random(seed))
            enemies = list(core._enemies)  # pylint: disable=W0212
            reached = [set() for _ in enemies]
            for turn in range(self.ROUNDS):
                for _ in range(self.CYCLE):
                    core.update()
                self.assertEqual(ENEMY_COUNT, len(core.enemies), seed)
                if turn >= self.ROUNDS // 2:
                    for index, enemy in enumerate(enemies):
                        reached[index].add(floor.room_at(enemy.pos))
            with self.subTest(seed=seed):
                for visited in reached:
                    self.assertLessEqual(set(range(ROOM_COUNT)), visited)


class TestRunButtonHit(unittest.TestCase):
    """on_button: 丸いボタンの内側か"""

    def test_button_is_away_from_the_screen_edges(self):
        """指で押しやすいように、右端と下端から 10px 離す"""
        margin = 10
        x, y = RUN_BUTTON_CENTER
        self.assertEqual(
            (SCREEN_WIDTH - margin, SCREEN_HEIGHT - margin),
            (x + BUTTON_RADIUS + 1, y + BUTTON_RADIUS + 1),
        )

    def test_center_and_edge_are_on_the_button(self):
        x, y = RUN_BUTTON_CENTER
        for pos in ((x, y), (x - BUTTON_RADIUS, y), (x, y + BUTTON_RADIUS)):
            self.assertTrue(on_button(pos, RUN_BUTTON_CENTER), pos)

    def test_outside_the_circle_is_not_on_the_button(self):
        """円を囲む四角の角と、円の 1px 外は、ボタンの外。押していない（None）も外"""
        x, y = RUN_BUTTON_CENTER
        corner = (x - BUTTON_RADIUS, y - BUTTON_RADIUS)
        for pos in (corner, (x - BUTTON_RADIUS - 1, y), None):
            self.assertFalse(on_button(pos, RUN_BUTTON_CENTER), pos)


class TestGameCoreRun(TestParent):
    """走るボタンを押している間は、待機なし・移動 2 フレームで歩く"""

    CYCLE = TestGameCoreWalk.CYCLE
    player_pixel = TestGameCoreWalk.player_pixel
    tile_pixel = TestGameCoreWalk.tile_pixel
    update = TestGameCoreWalk.update
    RUN_CYCLE = RUN_WAIT_FRAMES + RUN_MOVE_FRAMES

    def hold(self, pos=RUN_BUTTON_CENTER):
        self.test_view.hold_pos = pos

    def release(self):
        self.test_view.hold_pos = None

    def test_runs_one_tile_every_two_frames(self):
        core = GameCore(floor_map=("." * 12,))
        self.hold()
        for tile in range(1, 4):
            self.update(core, self.RUN_CYCLE)
            self.assertEqual((tile, 0), core.player_pos)

    def test_slides_half_a_tile_on_the_first_frame(self):
        core = GameCore(floor_map=("....",))
        self.hold()
        core.update()
        self.assertEqual((TILE_SIZE // RUN_MOVE_FRAMES, 0), self.player_pixel(core))

    def test_press_during_a_move_takes_effect_from_the_next_tile(self):
        core = GameCore(floor_map=("." * 12,))
        self.update(core, WAIT_FRAMES + 1)  # 歩きの移動の 1 コマ目
        self.hold()
        core.update()
        # 歩きの速さのまま、2 コマ目の位置
        self.assertEqual((2 * TILE_SIZE // MOVE_FRAMES, 0), self.player_pixel(core))
        self.update(core, MOVE_FRAMES - 2)
        self.assertEqual((1, 0), core.player_pos)
        self.update(core, self.RUN_CYCLE)
        self.assertEqual((2, 0), core.player_pos)

    def test_release_during_a_move_takes_effect_from_the_next_tile(self):
        core = GameCore(floor_map=("." * 12,))
        self.hold()
        core.update()
        self.release()
        core.update()
        self.assertEqual(self.tile_pixel(1, 0), self.player_pixel(core))
        self.update(core, self.CYCLE - 1)
        self.assertEqual((1, 0), core.player_pos)
        core.update()
        self.assertEqual((2, 0), core.player_pos)

    def test_finger_outside_the_button_walks(self):
        core = GameCore(floor_map=("....",))
        self.hold((0, 20))
        self.update(core, self.CYCLE - 1)
        self.assertEqual((0, 0), core.player_pos)

    def test_tap_on_the_run_button_uses_no_potion_and_keeps_running(self):
        core = GameCore(floor_map=("....",), hp=2, potions=1)
        self.hold()
        tap_at(self.test_view, core, RUN_BUTTON_CENTER)
        core.update()
        self.assertEqual((1, (1, 0)), (core.potions, core.player_pos))

    def test_nothing_advances_while_the_bubble_is_shown(self):
        core = GameCore(floor_map=("....",), hp=2, potions=1)
        tap_at(self.test_view, core, ITEM_BUTTON_CENTER)
        self.hold()
        self.update(core, CHECK_FRAMES)
        self.assertEqual((0, 0), core.player_pos)

    def test_nothing_advances_after_game_over(self):
        core = GameCore(floor_map=("....",), hp=0)
        self.hold()
        self.update(core, self.CYCLE * 2)
        self.assertEqual((0, 0), core.player_pos)

    def test_press_and_release_on_the_button_closes_the_popup(self):
        core = GameCore(floor_map=("....",), show_popup=True)
        self.hold()
        press_and_release(self.test_view, core, RUN_BUTTON_CENTER)
        self.update(core, self.RUN_CYCLE)
        self.assertEqual((1, 0), core.player_pos)

    def test_press_and_release_on_the_button_restarts_after_game_over(self):
        core = GameCore(floor_map=("....",), hp=0)
        press_and_release(self.test_view, core, RUN_BUTTON_CENTER)
        # 生成時の HP は 0 なので、ポップアップが出ることで、始め直しを確かめる
        core.draw()
        kinds = [c[0] for c in self.test_view.get_call_params()]
        self.assertIn("draw_big_text", kinds)


class TestGameCoreRunEnemy(TwoRoomsCase):
    """走っている間は、敵の行動の間隔と、滑る描画も 2 フレーム"""

    RUN_CYCLE = RUN_WAIT_FRAMES + RUN_MOVE_FRAMES

    def setUp(self):
        super().setUp()
        self.test_view.hold_pos = RUN_BUTTON_CENTER

    def test_enemy_moves_once_every_two_frames_without_a_target(self):
        core = self.make((2, 3))
        self.frames(core, self.RUN_CYCLE + 1)
        self.assertEqual({(3, 3): ENEMY_HP}, core.enemies)
        self.frames(core, self.RUN_CYCLE - 1)
        self.assertEqual({(3, 3): ENEMY_HP}, core.enemies)
        self.frames(core, 1)
        self.assertEqual({(4, 3): ENEMY_HP}, core.enemies)

    def test_enemy_slides_in_two_frames(self):
        core = self.make((2, 3))
        self.frames(core, self.RUN_CYCLE + 1)
        enemy = core._enemies[0]  # pylint: disable=W0212
        start = (2 * TILE_SIZE, 3 * TILE_SIZE)
        self.assertEqual(start, enemy.pixel())
        self.frames(core, 1)
        self.assertEqual((start[0] + TILE_SIZE // 2, start[1]), enemy.pixel())


class TestGameCoreRunEnemyPressed(TwoRoomsCase):
    """敵が歩きの速さで滑っている途中に押しても、敵の表示は飛ばない"""

    def test_enemy_does_not_jump_when_pressed_during_its_slide(self):
        core = self.make((2, 3))
        self.first_turn(core)  # 敵が歩きの速さ（4 フレーム）で滑り始める
        enemy = core._enemies[0]  # pylint: disable=W0212
        self.test_view.hold_pos = RUN_BUTTON_CENTER
        lefts = [enemy.pixel()[0]]
        for _ in range(8):
            core.update()
            lefts.append(enemy.pixel()[0])
        steps = [b - a for a, b in zip(lefts, lefts[1:])]
        # 1 フレームに進むのは、走りの速さ（タイル ÷ RUN_MOVE_FRAMES）まで
        self.assertLessEqual(max(steps), TILE_SIZE // RUN_MOVE_FRAMES, lefts)


class TestRunButtonDraw(TestParent):
    """走るボタンは、縁（半径 r の円）と背景（半径 r - 1 の円）で描く"""

    def circles(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return [
            c
            for c in self.test_view.get_call_params()
            if c[0] == "draw_circle" and c[1] == RUN_BUTTON_CENTER[0]
        ]

    def button(self, color):
        x, y = RUN_BUTTON_CENTER
        return [
            ("draw_circle", x, y, BUTTON_RADIUS, BUTTON_BORDER_COLOR),
            ("draw_circle", x, y, BUTTON_RADIUS - 1, color),
        ]

    def test_draws_the_button_in_the_normal_color(self):
        core = GameCore(floor_map=("....",))
        self.assertEqual(self.button(BUTTON_COLOR), self.circles(core))

    def test_color_changes_only_while_the_button_is_held(self):
        core = GameCore(floor_map=("....",))
        self.test_view.hold_pos = RUN_BUTTON_CENTER
        self.assertEqual(self.button(RUN_BUTTON_PRESSED_COLOR), self.circles(core))
        self.test_view.hold_pos = None
        self.assertEqual(self.button(BUTTON_COLOR), self.circles(core))

    def test_button_is_over_the_map_and_under_the_popup(self):
        core = GameCore(floor_map=("....",), show_popup=True)
        self.test_view.call_params.clear()
        core.draw()
        calls = self.test_view.get_call_params()
        first = calls.index(self.button(BUTTON_COLOR)[0])
        player = next(i for i, c in enumerate(calls) if c[3:] == (PLAYER_SPRITE,))
        popup = next(i for i, c in enumerate(calls) if c[0] == "draw_big_text")
        self.assertTrue(player < first < popup, (player, first, popup))


class TestItemButtonDraw(TestParent):
    """アイテムボタン: 中央の丸いボタン。アイコンと所持数を描き、使えない間は暗くする"""

    def draws(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return self.test_view.get_call_params()

    def circles(self, core):
        return [
            c
            for c in self.draws(core)
            if c[0] == "draw_circle" and c[1] == ITEM_BUTTON_CENTER[0]
        ]

    def button(self, color, border_color):
        x, y = ITEM_BUTTON_CENTER
        return [
            ("draw_circle", x, y, BUTTON_RADIUS, border_color),
            ("draw_circle", x, y, BUTTON_RADIUS - 1, color),
        ]

    def test_is_at_the_bottom_center_at_the_height_of_the_other_buttons(self):
        self.assertEqual((SCREEN_WIDTH // 2, RUN_BUTTON_CENTER[1]), ITEM_BUTTON_CENTER)

    def test_draws_the_icon_and_count_inside_the_button(self):
        core = GameCore(floor_map=("....",), potions=3)
        x, y = ITEM_BUTTON_CENTER
        calls = self.draws(core)
        self.assertIn(("draw_sprite", *item_icon_pos(), POTION_ICON_SPRITE), calls)
        # 個数はアイコンの下
        self.assertIn(("draw_text", x - 3, y + 2, "x3"), calls)

    def test_count_is_centered_by_its_digits(self):
        """個数は、桁数に合わせて、文字の絵の幅（右端の余白 1px を除く）で中央に寄せること"""
        x, y = ITEM_BUTTON_CENTER
        for potions in (3, 42, 100):
            text = f"x{potions}"
            ink_width = TEXT_WIDTH * len(text) - 1
            calls = self.draws(GameCore(floor_map=("....",), potions=potions))
            self.assertIn(("draw_text", x - ink_width // 2, y + 2, text), calls)

    def test_usable_button_has_the_normal_color(self):
        core = GameCore(floor_map=("....",), hp=2, potions=1)
        self.assertEqual(
            self.button(BUTTON_COLOR, BUTTON_BORDER_COLOR), self.circles(core)
        )

    def test_unusable_button_is_dark(self):
        dark = self.button(
            ITEM_BUTTON_DISABLED_COLOR, ITEM_BUTTON_DISABLED_BORDER_COLOR
        )
        for floor_map, hp, potions in (
            (("....",), 2, 0),
            (("....",), INITIAL_HP, 1),
            ((".E",), 2, 1),
        ):
            core = GameCore(floor_map=floor_map, hp=hp, potions=potions)
            self.assertEqual(dark, self.circles(core), (floor_map, hp, potions))

    def test_background_is_highlighted_while_the_bubble_is_shown(self):
        """使ってから吹き出しが消えるまで、背景を走るボタンを押したときと同じ色にすること。
        使った後に使えない状態（残り 0 個）でも、暗くしない"""
        core = GameCore(floor_map=(".",), hp=2, potions=1)
        tap_at(self.test_view, core, ITEM_BUTTON_CENTER)
        highlighted = self.button(RUN_BUTTON_PRESSED_COLOR, BUTTON_BORDER_COLOR)
        self.assertEqual(highlighted, self.circles(core))
        for _ in range(CHECK_FRAMES - 1):
            core.update()
        self.assertEqual(highlighted, self.circles(core))
        core.update()
        self.assertEqual(
            self.button(ITEM_BUTTON_DISABLED_COLOR, ITEM_BUTTON_DISABLED_BORDER_COLOR),
            self.circles(core),
        )


class TestRunButtonIcon(TestParent):
    """走るボタンの真ん中に、アイコンを描く"""

    def test_icon_is_centered_over_the_button_even_while_held(self):
        x, y = RUN_BUTTON_CENTER
        half = TILE_SIZE // 2
        icon = ("draw_sprite", x - half, y - half, RUN_BUTTON_ICON_SPRITE)
        core = GameCore(floor_map=("....",))
        for hold_pos in (None, RUN_BUTTON_CENTER):
            self.test_view.hold_pos = hold_pos
            self.test_view.call_params.clear()
            core.draw()
            calls = self.test_view.get_call_params()
            last_circle = max(i for i, c in enumerate(calls) if c[0] == "draw_circle")
            self.assertEqual([icon], calls[last_circle + 1 : last_circle + 2], calls)

    def test_icon_is_the_sprite_of_the_image_bank(self):
        self.assertEqual((2, 176, 232, 8, 8), RUN_BUTTON_ICON_SPRITE)


class TestPyxelViewRunButton(unittest.TestCase):
    def test_hold_position_is_the_mouse_position_while_pressed(self):
        with patch.dict("sys.modules", {"pyxel": MagicMock()}) as modules:
            pyxel = modules["pyxel"]
            pyxel.mouse_x, pyxel.mouse_y = 3, 4
            pyxel.btn.return_value = True
            view = PyxelView()
            self.assertEqual((3, 4), view.hold_position())
            pyxel.btn.return_value = False
            self.assertIsNone(view.hold_position())
        pyxel.btn.assert_called_with(pyxel.MOUSE_BUTTON_LEFT)

    def test_draw_circle_fills_a_circle(self):
        with patch.dict("sys.modules", {"pyxel": MagicMock()}) as modules:
            pyxel = modules["pyxel"]
            PyxelView().draw_circle(1, 2, 3, 4)
        pyxel.circ.assert_called_once_with(1, 2, 3, 4)


class TestGameCoreRunBattle(TestParent):
    """走っている間は、戦闘も半分の時間（攻撃の間隔は半分、攻撃の表示は 1 コマおき）"""

    INTERVAL = ATTACK_INTERVAL // 2
    player_pixel = TestGameCoreWalk.player_pixel
    update = TestGameCoreWalk.update

    def setUp(self):
        super().setUp()
        self.test_view.hold_pos = RUN_BUTTON_CENTER
        self.core = GameCore(floor_map=(".E..",))

    def draws(self):
        self.test_view.call_params.clear()
        self.core.draw()
        return self.test_view.get_call_params()

    def enemy_effect(self):
        """敵が受けた攻撃の、今描かれているエフェクトのコマ"""
        _, _, top = ENEMY_EFFECT_ORIGIN
        return [
            c[3]
            for c in self.draws()
            if c[0] == "draw_sprite" and c[3][0] == 1 and c[3][2] == top
        ]

    def test_attacks_come_at_half_the_interval(self):
        hurt = {(1, 0): ENEMY_HP - PLAYER_ATTACK}
        self.update(self.core, self.INTERVAL - 1)
        self.assertEqual({(1, 0): ENEMY_HP}, self.core.enemies)
        self.update(self.core, 1)
        self.assertEqual(hurt, self.core.enemies)
        self.update(self.core, self.INTERVAL - 1)
        self.assertEqual(INITIAL_HP, self.core.hp)
        self.update(self.core, 1)
        self.assertEqual(INITIAL_HP - ENEMY_ATTACK, self.core.hp)

    def test_effect_skips_every_other_frame(self):
        self.update(self.core, self.INTERVAL)
        shown = []
        for _ in range(EFFECT_FRAMES // 2 + 1):
            shown.append(self.enemy_effect())
            self.core.update()
        expected = [[effect_sprite(False, i)] for i in range(0, EFFECT_FRAMES, 2)]
        self.assertEqual(expected + [[]], shown)

    def test_damage_number_stays_half_as_long(self):
        self.update(self.core, self.INTERVAL)
        frames = 0
        # ステータス欄の攻撃力（同じ「2」）は除き、地図上のダメージの数字だけを見る
        while any(
            c[0] == "draw_text" and c[3] == "2" and c[2] >= MAP_ORIGIN_Y
            for c in self.draws()
        ):
            frames += 1
            self.core.update()
        self.assertEqual(DAMAGE_FRAMES // 2, frames)

    def test_lunge_skips_every_other_frame(self):
        self.update(self.core, self.INTERVAL)
        offsets = []
        for _ in range(4):
            offsets.append(self.player_pixel(self.core)[0])
            self.core.update()
        self.assertEqual([*LUNGE_OFFSETS[::2], 0], offsets)

    def test_release_keeps_the_speed_of_the_shown_attack(self):
        self.update(self.core, self.INTERVAL)
        self.test_view.hold_pos = None
        self.update(self.core, 1)
        self.assertEqual([effect_sprite(False, 2)], self.enemy_effect())


class TestGameCoreRunPopup(TestParent):
    """走るボタンを押している間は、階数ポップアップが半分の時間で閉じる"""

    def setUp(self):
        super().setUp()
        self.core = GameCore(floor_map=("....",), show_popup=True)

    def frames_until_closed(self):
        frames = 0
        while True:
            self.test_view.call_params.clear()
            self.core.draw()
            kinds = [c[0] for c in self.test_view.get_call_params()]
            if "draw_big_text" not in kinds:
                return frames
            self.core.update()
            frames += 1

    def test_closes_in_half_the_time_while_held(self):
        self.test_view.hold_pos = RUN_BUTTON_CENTER
        self.assertEqual(POPUP_FRAMES // 2, self.frames_until_closed())

    def test_release_slows_only_the_remaining_time(self):
        self.test_view.hold_pos = RUN_BUTTON_CENTER
        held = 5
        for _ in range(held):
            self.core.update()
        self.test_view.hold_pos = None
        # 押していた間は 2 コマずつ進み、残りは 1 コマずつ
        self.assertEqual(POPUP_FRAMES - held * 2, self.frames_until_closed())


class TestExploreStep(unittest.TestCase):
    """explore_step（「探索する」）: 探索し終えるまで、階段のマスを踏まない"""

    def test_goes_on_exploring_although_the_stairs_are_known(self):
        floor = Floor((".>.", "..."))
        explored = {(0, 0), (1, 0), (0, 1), (1, 1), (2, 1)}
        # 階段 (1, 0) は通らず、下の行を回って未探索の (2, 0) へ向かう
        self.assertEqual((0, 1), explore_step(floor, (0, 0), explored))
        self.assertEqual((1, 0), next_step(floor, (0, 0), explored))

    def test_goes_down_after_everything_is_explored(self):
        floor = Floor(("..>",))
        explored = {(0, 0), (1, 0), (2, 0)}
        self.assertEqual((1, 0), explore_step(floor, (0, 0), explored))

    def test_passes_around_the_stairs_to_an_item(self):
        floor = Floor((".>.", "..."))
        explored = {(x, y) for x in range(3) for y in range(2)}
        self.assertEqual((0, 1), explore_step(floor, (0, 0), explored, items=((2, 0),)))

    def test_stairs_are_passed_if_there_is_no_other_way(self):
        """階段を通らないと行けない地形では、立ち止まらずに階段へ向かうこと"""
        floor = Floor((".>..",))
        explored = {(0, 0), (1, 0), (2, 0)}
        self.assertEqual((1, 0), explore_step(floor, (0, 0), explored))


class TestExploreStepEnemy(unittest.TestCase):
    """「探索する」は、離れた敵より探索を優先し、同じ部屋の敵には先に向かう"""

    # プレイヤー (2, 0) の左端 (0, 0) が未探索で、敵は右の (4, 0)
    ROWS = ("....E.>",)
    ROOM = Room(2, 0, 4, 1)  # プレイヤーと敵がいる部屋
    EXPLORED = {(x, 0) for x in range(1, 6)}

    def step(self, explored, rooms=()):
        floor = Floor(self.ROWS, rooms=rooms)
        return explore_step(floor, (2, 0), explored, ((4, 0),))

    def test_exploring_comes_before_a_distant_enemy(self):
        self.assertEqual((1, 0), self.step(self.EXPLORED))

    def test_an_enemy_in_the_same_room_comes_first(self):
        self.assertEqual((3, 0), self.step(self.EXPLORED, (self.ROOM,)))

    def test_an_unexplored_enemy_in_the_same_room_comes_first(self):
        self.assertEqual((3, 0), self.step({(1, 0), (2, 0), (3, 0)}, (self.ROOM,)))

    def test_the_stairs_come_before_a_distant_enemy_after_exploring(self):
        floor = Floor((">.....E",))
        explored = {(x, 0) for x in range(7)}
        self.assertEqual((1, 0), explore_step(floor, (2, 0), explored, ((6, 0),)))


class TestGameCoreMoveMode(TestParent):
    """移動モードボタン: 押すたびに「探索する」と「階段へ進む」を切り替える"""

    CYCLE = WAIT_FRAMES + MOVE_FRAMES

    def press(self, core):
        tap_at(self.test_view, core, MODE_BUTTON_CENTER)

    def test_starts_in_explore_and_toggles_on_each_press(self):
        core = GameCore(floor_map=("....",))
        self.assertTrue(core.explore_first)
        self.press(core)
        self.assertFalse(core.explore_first)
        self.press(core)
        self.assertTrue(core.explore_first)

    def test_holding_toggles_only_once(self):
        core = GameCore(floor_map=("....",))
        self.press(core)
        self.test_view.hold_pos = MODE_BUTTON_CENTER
        for _ in range(self.CYCLE):
            core.update()
        self.assertFalse(core.explore_first)

    def test_the_step_being_walked_is_not_changed(self):
        """移動の途中の切り替えは、次の 1 マスから反映すること"""
        floor_map = ("......>", ".......")
        core = GameCore(floor_map=floor_map)
        for _ in range(WAIT_FRAMES):
            core.update()
        first = core._step  # pylint: disable=W0212
        self.press(core)
        for _ in range(MOVE_FRAMES):
            core.update()
        self.assertEqual(first, core.player_pos)

    def test_explore_mode_does_not_descend_before_exploring_everything(self):
        floor_map = (".>......", "........")
        for explore_first, floor_number in ((False, 2), (True, 1)):
            core = GameCore(floor_map=floor_map)
            if not explore_first:
                self.press(core)
            for _ in range(self.CYCLE):
                core.update()
            self.assertEqual(floor_number, core.floor_number, explore_first)

    def test_no_response_during_popup_bubble_and_game_over(self):
        popup = GameCore(floor_map=("....",), show_popup=True)
        bubble = GameCore(floor_map=(".",), hp=2, potions=1)
        tap_at(self.test_view, bubble, ITEM_BUTTON_CENTER)
        over = GameCore(floor_map=("....",), hp=0)
        for core in (popup, bubble, over):
            self.press(core)
            self.assertTrue(core.explore_first)

    def test_mode_is_kept_on_the_next_floor(self):
        core = GameCore(floor_map=(".>",))
        self.press(core)
        for _ in range(self.CYCLE):
            core.update()
        self.assertEqual((2, False), (core.floor_number, core.explore_first))

    def test_new_game_returns_to_explore(self):
        core = GameCore(floor_map=("....",))
        self.press(core)
        core._hp = 0  # pylint: disable=W0212
        press_and_release(self.test_view, core)
        self.assertTrue(core.explore_first)


class TestModeButtonDraw(TestParent):
    """移動モードボタン: 画面左下。モードごとにアイコンを変える"""

    def draws(self, core):
        self.test_view.call_params.clear()
        core.draw()
        return self.test_view.get_call_params()

    def test_position_mirrors_the_run_button(self):
        """走るボタンと同じ高さで、左端から 10px 離すこと"""
        x, y = MODE_BUTTON_CENTER
        self.assertEqual((10, RUN_BUTTON_CENTER[1]), (x - BUTTON_RADIUS, y))

    def test_draws_the_button_with_the_icon_of_the_mode(self):
        core = GameCore(floor_map=("....",))
        x, y = MODE_BUTTON_CENTER
        half = TILE_SIZE // 2
        for sprite in (MODE_EXPLORE_ICON_SPRITE, MODE_STAIRS_ICON_SPRITE):
            calls = self.draws(core)
            start = calls.index(
                ("draw_circle", x, y, BUTTON_RADIUS, BUTTON_BORDER_COLOR)
            )
            self.assertEqual(
                [
                    ("draw_circle", x, y, BUTTON_RADIUS - 1, BUTTON_COLOR),
                    ("draw_sprite", x - half, y - half, sprite),
                ],
                calls[start + 1 : start + 3],
            )
            tap_at(self.test_view, core, MODE_BUTTON_CENTER)

    def test_icons_are_the_sprites_of_the_image_bank(self):
        self.assertEqual((0, 80, 0, 8, 8), MODE_STAIRS_ICON_SPRITE)
        self.assertEqual((0, 200, 48, 8, 8), MODE_EXPLORE_ICON_SPRITE)


class TestApp(unittest.TestCase):
    """起動の準備"""

    def test_the_mouse_cursor_is_shown(self):
        """PC でボタンを押せるように、カーソルを表示する"""
        pyxel = MagicMock()
        with patch.dict(sys.modules, {"pyxel": pyxel}), patch("src.main.GameCore"):
            App()
        pyxel.mouse.assert_called_once_with(True)
