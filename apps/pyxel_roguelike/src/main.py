# title: pyxel roguelike
# author: masatobu

import logging
import os
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field as dataclass_field
from typing import NamedTuple

try:  # ブラウザ版・pyxel play（src が import の起点）
    from save_store import (  # pylint: disable=E0401
        SaveStore,
        from_save_data,
        to_save_data,
    )
except ImportError:  # テスト（リポジトリの直下が import の起点）
    from src.save_store import (
        SaveStore,
        from_save_data,
        to_save_data,
    )

logger = logging.getLogger(__name__)

SCREEN_WIDTH = 150
SCREEN_HEIGHT = 200
TILE_SIZE = 8
STATUS_HEIGHT = 16
FLOOR_LABEL_POS = (2, 6)
HP_BAR_X = 24
HP_BAR_Y = 4
HP_BAR_WIDTH = 40
HP_BAR_HEIGHT = 8
HP_TEXT_POS = (66, 6)
# レベル（2 桁を前提に 4 文字分）と、次のレベルまでの経験値の割合を示すバー（高さは HP のバーと同じ）
LEVEL_TEXT_POS = (90, 6)
EXP_BAR_X = 108
EXP_BAR_WIDTH = 16
EXP_FILL_COLOR = 10
# ステータス欄の右端の、武器のアイコンと攻撃力
ATTACK_ICON_POS = (130, 4)
ATTACK_TEXT_POS = (140, 6)
HP_BACK_COLOR = 5
HP_FILL_COLOR = 8
POTION_ICON_SPRITE = (0, 144, 0, 8, 8)
MAP_ORIGIN_Y = 16
FLOOR_COLOR = 0
WALL_COLOR = 1
STATUS_BG_COLOR = 0
GLYPH_SIZE = 8
FONT_BANK = 2
FONT_ORIGIN_U = 128
FONT_COLUMNS = 16
FONT_CODES = 256
FONT_BLANK_CODE = 32
POPUP_TEXT_SCALE = 2
# 起動直後に入力を数えないフレーム数（30 fps で 0.5 秒）。iPhone の Safari では、起動のタップの後に
# 余分な押す・離すが届き、最初のポップアップが勝手に閉じるため
STARTUP_INPUT_GUARD_FRAMES = 15
# 階数ポップアップを、タップが無くても閉じるまでのフレーム数（30 fps で約 1 秒）
POPUP_FRAMES = 30
# 階数は最大 3 桁（B999 の 4 文字）。枠はこの長さで固定する（B999 は倍率 2 で 64px 幅、画面 150px に余裕で収まる）
POPUP_MAX_CHARS = 4
GAME_OVER_TEXT = "GAME OVER"
GAME_OVER_TEXT_SCALE = 1
RESTART_TEXT = "click to restart"
GAME_OVER_LINE_GAP = 4
GAME_CLEAR_TEXT = "GAME CLEAR"
# アイテムを使った後に、プレイヤーの頭の上に出す吹き出し（青緑のチェック）と、出すフレーム数
CHECK_SPRITE = (2, 160, 192, 8, 8)
CHECK_FRAMES = 21
# フォントの 8 x 8 のマスの中で、文字の絵が使わない余白（左・上・右・下）のピクセル数
GLYPH_BLANK = (1, 1, 0, 0)
PANEL_PADDING = 8
PANEL_BORDER = 1
PANEL_BG_COLOR = 0
PANEL_BORDER_COLOR = 7
MAP_WIDTH = SCREEN_WIDTH
MAP_HEIGHT = SCREEN_HEIGHT - MAP_ORIGIN_Y


def font_sprite(char):
    """CP437 フォント（バンク 2）の、文字 char のスプライト

    フォントは x = 128 から、1 行 16 文字で文字コード順に並ぶ（8 x 8）。
    フォントにない文字（文字コードが 256 以上）は、空白（コード 32）にする。
    """
    code = ord(char) if ord(char) < FONT_CODES else FONT_BLANK_CODE
    return (
        FONT_BANK,
        FONT_ORIGIN_U + (code % FONT_COLUMNS) * GLYPH_SIZE,
        (code // FONT_COLUMNS) * GLYPH_SIZE,
        GLYPH_SIZE,
        GLYPH_SIZE,
    )


def ink_size(text, scale):
    """文字列の絵が占める大きさ（幅, 高さ）。フォントのマスの余白は含めない"""
    blank_left, blank_top, blank_right, blank_bottom = GLYPH_BLANK
    return (
        (GLYPH_SIZE * len(text) - blank_left - blank_right) * scale,
        (GLYPH_SIZE - blank_top - blank_bottom) * scale,
    )


def camera_origin(player_px, player_py):
    """マップ領域の左上に当たる、フロア上のピクセル位置

    プレイヤー（TILE_SIZE 四方）の中心が、マップ領域の中心に来るように決める。
    フロアの端でも止めない（フロアの外は描かない）。
    """
    return (
        player_px + TILE_SIZE // 2 - MAP_WIDTH // 2,
        player_py + TILE_SIZE // 2 - MAP_HEIGHT // 2,
    )


def hp_bar_width(hp, max_hp, full_width):
    """HP バーの塗りの幅。全幅 × HP ÷ 最大 HP（範囲は 0〜全幅）"""
    if max_hp <= 0:
        return 0
    return full_width * min(max(hp, 0), max_hp) // max_hp


# 画面に収まる 18 x 23 マスのサンプルフロア（'.' が床、'#' が壁）
SAMPLE_FLOOR = (
    "##################",
    "#....#######.....#",
    "#..P.#######.....#",
    "#....#######...E.#",
    "#................#",
    "#....#######.....#",
    "#....#######.....#",
    "##.###############",
    "##.###############",
    "##.###############",
    "##.##########....#",
    "##.##########....#",
    "#....########....#",
    "#....########.P..#",
    "#....###.........#",
    "#....###.####....#",
    "#...>###.####....#",
    "######...#########",
    "######.###########",
    "######.###########",
    "#...E....#########",
    "#........#########",
    "##################",
)

# 2 枚目のフロア（18 x 14 マス）。階段は右側の部屋にある
SECOND_FLOOR = (
    "##################",
    "#......##........#",
    "#......##...P....#",
    "#......##........#",
    "#................#",
    "#......##........#",
    "#...............>#",
    "#######..#########",
    "#######..#########",
    "#...E...##########",
    "#.......##########",
    "#.......##########",
    "#.......##########",
    "##################",
)
FLOORS = (SAMPLE_FLOOR, SECOND_FLOOR)

PLAYER_SPRITE = (2, 8, 0, 8, 8)
STAIRS_SPRITE = (0, 80, 0, 8, 8)
WEAPON_SPRITE = (0, 128, 240, 8, 8)
GEM_SPRITE = (0, 208, 128, 8, 8)
GOLD_SPRITE = (0, 144, 128, 8, 8)


class EnemyTier(NamedTuple):
    """敵の強さの段階"""

    hp: int
    attack: int
    sprite: tuple
    exp: int  # 倒すと入る経験値


# 敵は FLOORS_PER_ENEMY_TIER 階ごとに次の段階になる。表より上の階は、最後の段階を続ける
FLOORS_PER_ENEMY_TIER = 10
ENEMY_TIERS = (
    EnemyTier(6, 1, (2, 48, 96, 8, 8), 25),  # 青緑のスライム
    EnemyTier(12, 3, (2, 40, 152, 8, 8), 150),  # 骸骨
    EnemyTier(20, 5, (2, 48, 160, 8, 8), 900),  # トラ
    EnemyTier(30, 7, (2, 48, 184, 8, 8), 5000),  # 赤紫の悪魔
)
# 素手の攻撃力。武器を拾うと、拾った階の値に置き換わる
PLAYER_ATTACK = 2
# 階ごとの武器の攻撃力（1 階から 39 階まで）
WEAPON_ATTACKS = (
    (4, 4, 5, 5, 5, 5, 6, 6, 6, 7)
    + (7, 8, 8, 8, 9, 9, 10, 10, 11, 11)
    + (12, 12, 13, 13, 14, 14, 15, 15, 16, 16)
    + (17, 17, 18, 19, 19, 20, 20, 21, 21)
)
ATTACK_INTERVAL = 8
DAMAGE_FRAMES = 12
# 攻撃エフェクト: 6 コマ（8x8）を、1 コマ 1 フレームで、8 px 間隔で並ぶ画像から順に再生する（ATTACK_INTERVAL より短い）。(バンク, u, v) は 1 コマ目
EFFECT_FRAMES = 6
ENEMY_EFFECT_ORIGIN = (1, 128, 104)
PLAYER_EFFECT_ORIGIN = (1, 176, 120)
# 攻撃する側が対象へ踏み込む px（経過フレームごと。ATTACK_INTERVAL より短い）
LUNGE_OFFSETS = (1, 2, 3, 3, 2, 1)
# ダメージの数字を、攻撃してきた側へずらす px
DAMAGE_SHIFT = 1
# ターンの順に並ぶ、プレイヤーの印（敵は、マスの位置で表す）
PLAYER = "player"
# Pyxel 標準フォントは、幅 4px・高さ 6px。数字は、キャラクターの上に隙間なく置く
TEXT_WIDTH = 4
TEXT_HEIGHT = 6
VISION_RADIUS = 2
WAIT_FRAMES = 4
MOVE_FRAMES = 4
# 走るボタンを押している間の、待機と移動のフレーム数
RUN_WAIT_FRAMES = 0
RUN_MOVE_FRAMES = 2
# 走っている間の、戦闘と階数ポップアップの速さ（倍率）。攻撃の間隔と表示時間を 1/倍率にする
RUN_TIME_SPEED = 2
# 画面下部の丸いボタン（大きさ・高さ・色は共通）。指で押しやすいように、左右の端と下端から離す
BUTTON_RADIUS = 12
BUTTON_MARGIN = 10
RUN_BUTTON_CENTER = (
    SCREEN_WIDTH - 1 - BUTTON_MARGIN - BUTTON_RADIUS,
    SCREEN_HEIGHT - 1 - BUTTON_MARGIN - BUTTON_RADIUS,
)
BUTTON_COLOR = 5
BUTTON_BORDER_COLOR = 7
RUN_BUTTON_PRESSED_COLOR = 9
RUN_BUTTON_ICON_SPRITE = (2, 176, 232, 8, 8)
# アイテムボタン（画面下部の中央）
ITEM_BUTTON_CENTER = (SCREEN_WIDTH // 2, RUN_BUTTON_CENTER[1])
ITEM_BUTTON_DISABLED_COLOR = 1
ITEM_BUTTON_DISABLED_BORDER_COLOR = 5
# ボタンの中心から見た、アイテムのアイコンの左上と、個数の文字の上端
# 瓶の絵が左寄りに見えるため、アイコンは中央から 1px 右に置く
ITEM_BUTTON_ICON_OFFSET = (-TILE_SIZE // 2 + 1, -TILE_SIZE + 1)
ITEM_BUTTON_COUNT_TOP = 2
# 移動モードボタン（画面左下。走るボタンと左右対称の位置）。
# アイコンで、今のモード（階段へ進む／探索する）を示す
MODE_BUTTON_CENTER = (BUTTON_MARGIN + BUTTON_RADIUS, RUN_BUTTON_CENTER[1])
# ゲームの開始時の移動モード（真なら「探索する」）。気づかないうちに階段を降りないように
DEFAULT_EXPLORE_FIRST = True
MODE_STAIRS_ICON_SPRITE = (0, 80, 0, 8, 8)
MODE_EXPLORE_ICON_SPRITE = (0, 200, 48, 8, 8)
STAIRS_CHAR = ">"
ENEMY_CHAR = "E"
POTION_CHAR = "P"
WEAPON_CHAR = "W"
GEM_CHAR = "J"
GOLD_CHAR = "O"  # 金貨の山
FLOOR_CHARS = ".>EPWJO"
NEIGHBORS = ((0, -1), (-1, 0), (1, 0), (0, 1))


WALL_BANK = 1
PART_SIZE = TILE_SIZE // 2
# 区画 (左上, 右上, 左下, 右下) の、タイル内のずれと、h・v の隣のマスの向き
QUADRANTS = (
    (0, 0, -1, -1),
    (PART_SIZE, 0, 1, -1),
    (0, PART_SIZE, -1, 1),
    (PART_SIZE, PART_SIZE, 1, 1),
)
# 部品の座標（バンク 1）。区画の順は QUADRANTS と同じ
OUTER_CORNER = ((24, 8), (44, 8), (24, 28), (44, 28))
HORIZONTAL_EDGE = ((32, 8), (36, 8), (32, 28), (36, 28))
VERTICAL_EDGE = ((24, 16), (44, 16), (24, 20), (44, 20))
INNER_CORNER = ((88, 8), (92, 8), (112, 28), (108, 28))


def visible_range(cam, size):
    """カメラの位置 cam から size ピクセルの範囲に入る、マスの番号（フロアの外も含む）"""
    return range(cam // TILE_SIZE, (cam + size - 1) // TILE_SIZE + 1)


class Floor:
    """フロアの地形。範囲外は壁として扱う"""

    def __init__(self, rows, start=None, rooms=()):
        self.rows = rows
        self.rooms = rooms
        self._room_of = {
            cell: index for index, room in enumerate(rooms) for cell in room.cells()
        }
        # 生成したフロアだけが持つ、プレイヤーの初期位置（部屋の中で、乱数で決める）
        self.start = start
        # 描画のたびに探さないよう、階段のマスは作るときに 1 回だけ求める
        self.stairs = next(
            (
                (row.index(STAIRS_CHAR), y)
                for y, row in enumerate(rows)
                if STAIRS_CHAR in row
            ),
            None,
        )
        # 敵のマスも作るときに 1 回だけ求める（上の行・左の列の順）
        self.enemies = self._cells(ENEMY_CHAR)
        # アイテムのマスも作るときに 1 回だけ求める（上の行・左の列の順）
        self.potions = self._cells(POTION_CHAR)
        self.weapons = self._cells(WEAPON_CHAR)
        # 宝（宝石と金貨の山）は、クリアの階にだけある
        self.gem = next(iter(self._cells(GEM_CHAR)), None)
        self.golds = self._cells(GOLD_CHAR)

    def _cells(self, target):
        """文字 target のマス（上の行・左の列の順）"""
        return tuple(
            (x, y)
            for y, row in enumerate(self.rows)
            for x, char in enumerate(row)
            if char == target
        )

    @property
    def width(self):
        return max((len(row) for row in self.rows), default=0)

    @property
    def height(self):
        return len(self.rows)

    def without_stairs(self):
        """階段のマスを壁にした地形（経路を探すためのもの。部屋は同じ）"""
        rows = tuple(row.replace(STAIRS_CHAR, "#") for row in self.rows)
        return Floor(rows, rooms=self.rooms)

    def room_at(self, pos):
        """マス pos を含む部屋の番号（通路などは None）"""
        return self._room_of.get(pos)

    def is_floor(self, x, y):
        if not 0 <= y < len(self.rows) or not 0 <= x < len(self.rows[y]):
            return False
        return self.rows[y][x] in FLOOR_CHARS


# フロアの生成（ランダム）。幅・高さ・部屋数・部屋の大きさは、ここ 1 か所で決める
FLOOR_WIDTH = 24
FLOOR_HEIGHT = 24
ROOM_COUNT = 4  # 2 x 2 の区画に 1 つずつ置くため、4 以下
ROOM_MIN = 4
ROOM_MAX = 7
ROOM_WALL_MIN = 2  # 部屋どうし（と、つなぐ以外の通路）の間の壁の最小の幅


@dataclass(frozen=True)
class Room:
    """四角形の部屋。(x, y) は左上の床のマス"""

    x: int
    y: int
    width: int
    height: int

    def cells(self):
        return tuple(
            (x, y)
            for y in range(self.y, self.y + self.height)
            for x in range(self.x, self.x + self.width)
        )


def generate_rooms(rng):
    """フロアを 2 x 2 の区画に分け、各区画に 1 つ、部屋（縦横 ROOM_MIN〜ROOM_MAX）を置く。

    部屋は、区画の境界から、壁の最小の幅（ROOM_WALL_MIN）の半分（切り上げ）以上離すので、
    部屋どうしの間には、壁が ROOM_WALL_MIN マス以上ある。フロアの外周の壁の内側にも収まる。
    区画の順は、左上・右上・左下・右下。
    """
    margin = (ROOM_WALL_MIN + 1) // 2
    cell_width = FLOOR_WIDTH // 2
    cell_height = FLOOR_HEIGHT // 2
    rooms = []
    for index in range(ROOM_COUNT):
        origin_x = index % 2 * cell_width
        origin_y = index // 2 * cell_height
        width = rng.randint(ROOM_MIN, ROOM_MAX)
        height = rng.randint(ROOM_MIN, ROOM_MAX)
        rooms.append(
            Room(
                x=origin_x + margin + rng.randint(0, cell_width - 2 * margin - width),
                y=origin_y + margin + rng.randint(0, cell_height - 2 * margin - height),
                width=width,
                height=height,
            )
        )
    return tuple(rooms)


# 区画の添字で表した、隣り合う部屋の組（左右 (0,1)、(2,3)、上下 (0,2)、(1,3)）
ADJACENT_ROOMS = ((0, 1), (2, 3), (0, 2), (1, 3))


def choose_links(rng):
    """通路でつなぐ、隣り合う部屋の組を選ぶ。

    4 つの組は輪になっているので、どの 3 つを選んでも全部屋がつながる。
    残りの 1 つは、ランダムに足す（つなぐ組は 3 本か 4 本）。
    """
    skipped = rng.randrange(len(ADJACENT_ROOMS))
    links = [pair for index, pair in enumerate(ADJACENT_ROOMS) if index != skipped]
    if rng.random() < 0.5:
        links.append(ADJACENT_ROOMS[skipped])
    return tuple(links)


def carve_corridor(first, second, rng, horizontal):
    """部屋 first と second をつなぐ、幅 1 マスの通路のマス。

    horizontal が真なら、first が左、second が右。first の行 y1 で壁へ出て、
    列 xm で縦に y2 へ移り、second の行 y2 で second に入る（偽なら上下）。
    通路は、2 つの部屋の間の壁の中だけを通るので、ほかの部屋には届かない。
    """
    if not horizontal:
        transposed = [
            Room(room.y, room.x, room.height, room.width) for room in (first, second)
        ]
        return tuple((x, y) for y, x in carve_corridor(*transposed, rng, True))
    row_a = rng.randrange(first.y, first.y + first.height)
    row_b = rng.randrange(second.y, second.y + second.height)
    start = first.x + first.width
    end = second.x - 1
    turn = rng.randint(start, end)
    cells = {(x, row_a) for x in range(start, turn + 1)}
    cells |= {(turn, y) for y in range(min(row_a, row_b), max(row_a, row_b) + 1)}
    cells |= {(x, row_b) for x in range(turn, end + 1)}
    return tuple(sorted(cells))


_STEPS = ((0, -1), (-1, 0), (1, 0), (0, 1))


def _touches(cell, room_cells):
    """マス cell が、room_cells のどれかと辺で接している"""
    return any((cell[0] + dx, cell[1] + dy) in room_cells for dx, dy in _STEPS)


def _along_a_room(corridor, rooms):
    """部屋に沿って伸びる通路のマス。

    ある部屋の床と辺で接する通路のマスのうち、その部屋から離れた
    （その部屋の床と辺で接しない）通路のマスと辺でつながっていないもの。
    壁にしても、残る接するマスは部屋の床に直接つながっているので、
    床のマスは、すべてつながったままである。
    """
    along = set()
    for room in rooms:
        room_cells = set(room.cells())
        for x, y in corridor:
            if _touches((x, y), room_cells) and not any(
                (x + dx, y + dy) in corridor
                and not _touches((x + dx, y + dy), room_cells)
                for dx, dy in _STEPS
            ):
                along.add((x, y))
    return along


def build_floor_rows(rooms, rng):
    """部屋と通路から、壁（#）と床（.）の行を作る。部屋に沿って伸びる通路は、壁にする"""
    corridor = set()
    for first, second in choose_links(rng):
        corridor |= set(
            carve_corridor(rooms[first], rooms[second], rng, second - first == 1)
        )
    corridor -= _along_a_room(corridor, rooms)
    floor = corridor | {cell for room in rooms for cell in room.cells()}
    return tuple(
        "".join("." if (x, y) in floor else "#" for x in range(FLOOR_WIDTH))
        for y in range(FLOOR_HEIGHT)
    )


STAIRS_COUNT = 1
ENEMY_COUNT = 2
# 敵の自動スポーン: 湧くまでのプレイヤーの行動の数と、フロアの敵の上限
SPAWN_INTERVAL = 75
ENEMY_LIMIT = 4
# 1 つのフロアに、回復アイテムを 1 個置く確率
POTION_CHANCE = 0.5
# 1 つのフロアに、武器を 1 個置く確率
WEAPON_CHANCE = 0.25


def _inner_cells(room):
    """部屋の内側のマス（周りの 8 マスがすべて、その部屋の床）。壁や通路には隣り合わない"""
    return {
        (x, y)
        for x in range(room.x + 1, room.x + room.width - 1)
        for y in range(room.y + 1, room.y + room.height - 1)
    }


def weapon_attack(floor):
    """floor 階の武器の攻撃力（表より先の階は、最後の値）"""
    return WEAPON_ATTACKS[min(floor, len(WEAPON_ATTACKS)) - 1]


def enemy_tier(floor):
    """floor 階の敵の段階"""
    return ENEMY_TIERS[min((floor - 1) // FLOORS_PER_ENEMY_TIER, len(ENEMY_TIERS) - 1)]


def place_features(rows, rooms, rng, reserved=(), floor=1):
    """部屋の中の床のマスに、階段・敵・回復アイテム・武器を重複なく置く（通路には置かない）。

    回復アイテムは POTION_CHANCE、武器は WEAPON_CHANCE の確率で 1 個置く。
    武器は、攻撃力の表がある階（floor 階）にだけ置く。
    reserved のマス（プレイヤーの初期位置）には置かない。
    階段だけは、reserved のマスがない部屋の、内側のマス（壁や通路に隣り合わないマス）に置く。
    """
    free = {cell for room in rooms for cell in room.cells()} - set(reserved)
    # 着いた直後に降りてしまわないよう、初期位置の部屋には階段を置かない
    stairs_rooms = [room for room in rooms if not set(room.cells()) & set(reserved)]
    inner = sorted(free & set().union(*(_inner_cells(room) for room in stairs_rooms)))
    stairs = rng.sample(inner, STAIRS_COUNT)
    others = sorted(free - set(stairs))
    chars = ENEMY_CHAR * ENEMY_COUNT
    if rng.random() < POTION_CHANCE:
        chars += POTION_CHAR
    if floor <= len(WEAPON_ATTACKS) and rng.random() < WEAPON_CHANCE:
        chars += WEAPON_CHAR
    grid = [list(row) for row in rows]
    for (x, y), char in zip(
        stairs + rng.sample(others, len(chars)), STAIRS_CHAR * STAIRS_COUNT + chars
    ):
        grid[y][x] = char
    return tuple("".join(row) for row in grid)


def generate_floor(rng, floor=1):
    """floor 階のランダムなフロア。部屋と通路を作り、階段・敵・アイテムを部屋の中に置く"""
    rooms = generate_rooms(rng)
    rows = build_floor_rows(rooms, rng)
    start = rng.choice(sorted(cell for room in rooms for cell in room.cells()))
    return Floor(place_features(rows, rooms, rng, (start,), floor), start, rooms)


# この階に着いたらゲームクリア。宝石と金貨の山のある固定のフロアにする
CLEAR_FLOOR = 40
# クリアの階の部屋（周りに壁 1 マス）。プレイヤーは左右の中央で、下に床が CLEAR_ROWS_BELOW マス残る位置、
# 宝石はその TREASURE_DISTANCE マス上。部屋の下の壁が、画面下部のボタンに重ならない大きさにする
CLEAR_ROOM = Room(1, 1, 13, 13)
CLEAR_ROWS_BELOW = 4
TREASURE_DISTANCE = 6


def clear_floor():
    """クリアの階の固定のフロア。大きな部屋 1 つと宝だけで、通路・階段・敵・アイテムは無い

    宝は、宝石 1 つと、その上下左右の金貨の山。
    """
    room = CLEAR_ROOM
    start = (room.x + room.width // 2, room.y + room.height - 1 - CLEAR_ROWS_BELOW)
    gem = (start[0], start[1] - TREASURE_DISTANCE)
    chars = {cell: "." for cell in room.cells()}
    for dx, dy in NEIGHBORS:
        chars[(gem[0] + dx, gem[1] + dy)] = GOLD_CHAR
    chars[gem] = GEM_CHAR
    rows = tuple(
        "".join(chars.get((x, y), "#") for x in range(room.x + room.width + 1))
        for y in range(room.y + room.height + 1)
    )
    return Floor(rows, start, (room,))


def player_start(floor):
    """プレイヤーの初期位置。生成したフロアは乱数で決めた部屋の中のマス。

    地形だけのフロアは、上の行・左の列から探した最初の床のマス（なければ None）
    """
    if floor.start is not None:
        return floor.start
    for y in range(floor.height):
        for x in range(floor.width):
            if floor.is_floor(x, y):
                return (x, y)
    return None


def spawn_cells(floor, player_pos, taken):
    """敵が湧けるマス。プレイヤーのいない部屋（通路にいるときはどの部屋でも）のうち、
    視界・階段・taken（敵とアイテム）でないマス"""
    room = floor.room_at(player_pos)
    excluded = visible_tiles(floor, player_pos) | {floor.stairs} | taken
    return [
        cell
        for index, other in enumerate(floor.rooms)
        if index != room
        for cell in other.cells()
        if cell not in excluded
    ]


def visible_tiles(floor, pos, radius=VISION_RADIUS):
    """視界に入る床のマス。pos を中心とする (2 * radius + 1) 四方の範囲の床

    壁による視界の遮りは考えない（敵・アイテム・階段の追加で変わる可能性がある）。
    """
    x, y = pos
    return {
        (tx, ty)
        for ty in range(y - radius, y + radius + 1)
        for tx in range(x - radius, x + radius + 1)
        if floor.is_floor(tx, ty)
    }


def _path_to_nearest(floor, pos, is_goal, blocked=frozenset()):
    """is_goal を満たす最も近い床への最短経路のマスの列（pos は含めない。なければ空）

    上下左右 4 方向の幅優先探索で、距離が同じ候補は上の行、次に左の列を優先する。
    blocked のマスは通らない。
    """
    previous = {pos: None}
    frontier = [pos]
    while frontier:
        candidates = [cell for cell in frontier if is_goal(cell)]
        if candidates:
            cell = min(candidates, key=lambda cell: (cell[1], cell[0]))
            path = []
            while cell != pos:
                path.append(cell)
                cell = previous[cell]
            return path[::-1]
        following = []
        for cell in frontier:
            for dx, dy in NEIGHBORS:
                nxt = (cell[0] + dx, cell[1] + dy)
                if nxt in previous or nxt in blocked or not floor.is_floor(*nxt):
                    continue
                previous[nxt] = cell
                following.append(nxt)
        frontier = following
    return []


def _first_step_to_nearest(floor, pos, is_goal, blocked=frozenset()):
    """is_goal を満たす最も近い床への最短経路の最初の 1 マス（なければ None）"""
    return next(iter(_path_to_nearest(floor, pos, is_goal, blocked)), None)


def direction(origin, target):
    """隣り合う origin のマスから target のマスへの向き"""
    return (target[0] - origin[0], target[1] - origin[1])


def adjacent(first, second):
    """2 つのマスが、上下左右で隣り合っているか"""
    return abs(first[0] - second[0]) + abs(first[1] - second[1]) == 1


def next_step(floor, pos, explored, enemies=(), items=()):
    """次に歩くマス。最も近い未探索の床への最短経路の最初の 1 マス（なければ None）

    優先順位は、探索済みの敵の隣、探索済みのアイテム（回復アイテムと武器）、探索済みの階段、未探索の床の順。
    ただし、階段が探索済みなら、離れた敵は目指さない（隣の敵との戦闘は GameCore._player_turn）。
    """
    stairs = floor.stairs
    stairs_known = stairs in explored and stairs != pos
    seen = [] if stairs_known else [enemy for enemy in enemies if enemy in explored]
    if seen:
        return _first_step_to_nearest(
            floor, pos, lambda cell: any(adjacent(cell, enemy) for enemy in seen)
        )
    seen_items = [item for item in items if item in explored]
    if seen_items:
        return _first_step_to_nearest(floor, pos, lambda cell: cell in seen_items)
    if stairs_known:
        return _first_step_to_nearest(floor, pos, lambda cell: cell == stairs)
    return _first_step_to_nearest(floor, pos, lambda cell: cell not in explored)


def explore_step(floor, pos, explored, enemies=(), items=()):
    """「探索する」で次に歩くマス。探索し終えるまで、階段のマスを踏まない

    向かう順は、同じ部屋の敵、アイテムと未探索の床（next_step）、階段。離れた敵には、向かう階段がないとき（テスト用のフロアなど）だけ向かう。
    階段を壁にした地形で行き先を探し、行き先が無くなったら、next_step で階段へ向かう。
    """
    room = floor.room_at(pos)
    near = tuple(
        enemy for enemy in enemies if room is not None and floor.room_at(enemy) == room
    )
    wall = floor.without_stairs()
    # 同じ部屋の敵は、まだ探索していないマスにいても向かう
    step = next_step(wall, pos, explored | set(near), near, items) or next_step(
        wall, pos, explored, (), items
    )
    if step is None:
        return next_step(floor, pos, explored, (), items) or next_step(
            floor, pos, explored, enemies, items
        )
    return step


@dataclass(eq=False)
class Enemy:
    """1 体の敵。位置が変わっても同じ敵として扱う（同じ値でも別の敵）"""

    pos: tuple
    hp: int
    visited: set = dataclass_field(default_factory=set)
    # 描画のためだけの、移る前のマスと、移ってからのフレーム数（保存しない）
    came_from: tuple = None
    slid: int = 0
    slide_frames: int = MOVE_FRAMES

    def move_to(self, cell, frames=MOVE_FRAMES):
        """隣のマス cell へ移り、移る前のマスから、frames フレームで滑らせて描く"""
        self.came_from, self.pos, self.slid = self.pos, cell, 0
        self.slide_frames = frames

    def tick(self):
        """滑る描画を 1 フレーム進める"""
        if self.came_from is None:
            return
        self.slid += 1
        if self.slid >= self.slide_frames:
            self.came_from = None

    def pixel(self):
        """フロア上の描く位置（移動中は、移る前のマスとの間）"""
        x, y = self.came_from or self.pos
        return (
            x * TILE_SIZE
            + (self.pos[0] - x) * TILE_SIZE * self.slid // self.slide_frames,
            y * TILE_SIZE
            + (self.pos[1] - y) * TILE_SIZE * self.slid // self.slide_frames,
        )

    def arrive(self, floor):
        """部屋にいれば到達済みにする。全部屋に到達したら、今いる部屋だけにする"""
        room = floor.room_at(self.pos)
        if room is None:
            return
        self.visited.add(room)
        if len(self.visited) == len(floor.rooms):
            self.visited = {room}

    def is_unvisited(self, floor, cell):
        """cell が、まだ到達していない部屋の床か"""
        return floor.room_at(cell) not in (None, *self.visited)

    def route(self, floor, blocked):
        """未到達の部屋の最も近いマスまでの道（なければ空）。blocked のマスは通らない"""
        return _path_to_nearest(
            floor, self.pos, lambda cell: self.is_unvisited(floor, cell), blocked
        )

    def next_cell(self, floor, blocked):
        """次に移るマス（移れないときは None）。blocked はほかのキャラクターのマス"""
        return next(iter(self.route(floor, blocked)), None)

    def chase(self, floor, target, blocked):
        """同じ部屋の target の隣へ、部屋を出ずに向かうときの、次に移るマス（移れないときは None）"""
        room = floor.room_at(self.pos)
        outside = {
            (x, y)
            for y in range(floor.height)
            for x in range(floor.width)
            if floor.room_at((x, y)) != room
        }
        return _first_step_to_nearest(
            floor, self.pos, lambda cell: adjacent(cell, target), blocked | outside
        )

    def give_way(self, floor, way, blocked):
        """優先の敵の道 way を空けるときの、次に移るマス（移れないときは None）

        道の上にいれば、道の外の最も近いマスへ向かう。道の外にいれば、道に入らずに目的地へ
        向かい、そういう道がなければ、道の外の別の部屋の床へ動く（立ち止まらないように）。
        """
        if self.pos in way:
            return _first_step_to_nearest(
                floor, self.pos, lambda cell: cell not in way, blocked
            )
        closed = blocked | way
        return self.next_cell(floor, closed) or _first_step_to_nearest(
            floor,
            self.pos,
            lambda cell: cell != self.pos and floor.room_at(cell) is not None,
            closed,
        )


def on_button(pos, center):
    """位置 pos (x, y) が、中心 center の丸いボタンの内側か（pos が None なら、外側）"""
    if pos is None:
        return False
    dx, dy = pos[0] - center[0], pos[1] - center[1]
    return dx * dx + dy * dy <= BUTTON_RADIUS * BUTTON_RADIUS


def wall_parts(floor, x, y):
    """壁のタイル (x, y) に重ねる白線の部品を、(ずれ x, ずれ y, スプライト) で返す"""
    parts = []
    for index, (off_x, off_y, step_x, step_y) in enumerate(QUADRANTS):
        h_floor = floor.is_floor(x + step_x, y)
        v_floor = floor.is_floor(x, y + step_y)
        d_floor = floor.is_floor(x + step_x, y + step_y)
        if h_floor and v_floor:
            table = OUTER_CORNER
        elif v_floor:
            table = HORIZONTAL_EDGE
        elif h_floor:
            table = VERTICAL_EDGE
        elif d_floor:
            table = INNER_CORNER
        else:
            continue
        u, v = table[index]
        parts.append((off_x, off_y, (WALL_BANK, u, v, PART_SIZE, PART_SIZE)))
    return parts


def effect_sprite(is_player, elapsed):
    """攻撃エフェクトの、経過フレームに合うコマ（バンク, u, v, 幅, 高さ）。1 コマ 1 フレームで、終わったら None"""
    if elapsed >= EFFECT_FRAMES:
        return None
    bank, left, top = PLAYER_EFFECT_ORIGIN if is_player else ENEMY_EFFECT_ORIGIN
    return (bank, left + TILE_SIZE * elapsed, top, TILE_SIZE, TILE_SIZE)


class IView(ABC):
    @abstractmethod
    def draw_text(self, x, y, text):
        pass

    @abstractmethod
    def draw_rect(self, x, y, w, h, color):
        pass

    @abstractmethod
    def draw_sprite(self, x, y, sprite):
        pass

    @abstractmethod
    def draw_big_text(self, x, y, text, scale):
        pass

    @abstractmethod
    def tap_position(self):
        """この 1 フレームでタップ（クリック）された位置 (x, y)。タップが無ければ None"""

    def is_tapped(self):
        """この 1 フレームで、画面がタップ（クリック）されたか"""
        return self.tap_position() is not None

    @abstractmethod
    def is_released(self):
        """この 1 フレームで、画面から指（ボタン）を離したか"""

    @abstractmethod
    def hold_position(self):
        """画面を押し続けている位置 (x, y)。押していなければ None"""

    @abstractmethod
    def draw_circle(self, x, y, r, color):
        """中心 (x, y)、半径 r の、塗りつぶした円"""

    @classmethod
    def create(cls):
        return cls()


class PyxelView(IView):
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        self.pyxel = pyxel

    def draw_text(self, x, y, text):
        self.pyxel.text(x, y, text, 7)

    def draw_rect(self, x, y, w, h, color):
        self.pyxel.rect(x, y, w, h, color)

    def draw_sprite(self, x, y, sprite):
        bank, u, v, w, h = sprite
        self.pyxel.blt(x, y, bank, u, v, w, h, 0)

    def draw_big_text(self, x, y, text, scale):
        """CP437 フォントのスプライトを、1 文字ずつ scale 倍にして、左から並べて描く

        (x, y) は、拡大後の文字列の左上。pyxel.blt の scale は、マスの中心を基準に
        拡大するため、拡大で左・上へはみ出す量だけ、描く位置をずらす。
        """
        shift = (scale - 1) * GLYPH_SIZE // 2
        for index, char in enumerate(text):
            bank, u, v, w, h = font_sprite(char)
            self.pyxel.blt(
                x + index * GLYPH_SIZE * scale + shift,
                y + shift,
                bank,
                u,
                v,
                w,
                h,
                0,
                scale=scale,
            )

    def tap_position(self):
        if self.pyxel.btnp(self.pyxel.MOUSE_BUTTON_LEFT):
            return (self.pyxel.mouse_x, self.pyxel.mouse_y)
        return None

    def is_released(self):
        return self.pyxel.btnr(self.pyxel.MOUSE_BUTTON_LEFT)

    def hold_position(self):
        if self.pyxel.btn(self.pyxel.MOUSE_BUTTON_LEFT):
            return (self.pyxel.mouse_x, self.pyxel.mouse_y)
        return None

    def draw_circle(self, x, y, r, color):
        self.pyxel.circ(x, y, r, color)


@dataclass
class Damage:
    """1 回の攻撃の表示。tile は受けた敵のマス（None ならプレイヤー）

    attacker は攻撃した側（PLAYER か敵）、side は受けた側から見た、攻撃してきた側の向き。
    """

    tile: object
    value: int
    attacker: object
    side: tuple
    speed: int = (
        1  # 1 フレームに進めるコマ数（攻撃したときの速さで決め、途中では変えない）
    )
    frames: int = DAMAGE_FRAMES

    def lunge(self):
        """今のコマで、攻撃した側が対象へ踏み込む px（踏み込み終えたら 0）"""
        elapsed = DAMAGE_FRAMES - self.frames
        return LUNGE_OFFSETS[elapsed] if elapsed < len(LUNGE_OFFSETS) else 0


# 成長: 開始時の最大 HP、レベルが上がるときに増える最大 HP と HP
INITIAL_HP = 15
LEVEL_HP_GAIN = 2


# 次のレベルまでの必要経験値は、レベルごとに指数関数的に増える（敵の経験値は ENEMY_TIERS）
REQUIRED_EXP_BASE = 40
REQUIRED_EXP_RATE = 1.44


def _round_half_up(value):
    """四捨五入した整数（組み込みの round は偶数丸めなので使わない）。value は 0 以上"""
    return int(value + 0.5)


def required_exp(level):
    """レベル level から level + 1 に上がるのに必要な経験値"""
    return _round_half_up(REQUIRED_EXP_BASE * REQUIRED_EXP_RATE ** (level - 1))


class GameCore:
    def __init__(
        self,
        hp=INITIAL_HP,
        max_hp=INITIAL_HP,
        floor=1,
        potions=0,
        floor_map=(),
        show_popup=False,
        floors=None,
        save_store=None,
        input_guard_frames=0,
        rng=None,
        level=1,
        exp=0,
    ):
        self._save_store = save_store if save_store is not None else SaveStore()
        self._view = PyxelView.create()
        # もう一度始めるときの値（保存データではなく、生成時の値）
        self._new_game = (hp, max_hp, floor, potions, level, exp)
        self._hp = hp
        self._max_hp = max_hp
        self._floor = floor
        self._potions = potions
        self._level = level
        self._exp = exp
        self._attack = PLAYER_ATTACK
        self._floors = floors if floors else (floor_map,)
        # 地形を渡されず、乱数の元があるときだけ、階数ごとに生成する
        self._rng = rng if not floors and not floor_map else None
        self._floor_index = 0
        # 移動モード（階の移動では保つ。保存しない）
        self._explore_first = DEFAULT_EXPLORE_FIRST
        self._floor_map = Floor(())
        self._player_pos = None
        self._explored = set()
        self._wait = 0
        self._move = 0
        self._move_frames = MOVE_FRAMES  # 今の 1 マスの移動にかけるフレーム数
        self._step = None
        self._enemies = []
        self._potion_tiles = set()
        self._weapon_tiles = set()
        self._queue = []
        self._actor = None
        self._attack_wait = 0
        self._actions = 0
        self._damages = []
        # チェックの吹き出しを出す残りフレーム数（描画のためだけで、保存しない）
        self._check_frames = 0
        self._resume_floor_map = None
        self._resume_field = None
        self._resume()
        self._load_floor()
        self._restore_field()
        if self._resume_field is None:
            self._save_new_game()
        # 階数ポップアップを出す残りフレーム数（0 なら出していない）
        self._popup_frames = 0
        self._popup_pressed = False
        if show_popup:
            self._show_popup()
        self._input_guard = input_guard_frames

    @property
    def player_pos(self):
        return self._player_pos

    @property
    def hp(self):
        return self._hp

    @property
    def floor_number(self):
        return self._floor

    @property
    def game_over(self):
        """ゲームオーバーか（HP が 0 になると、探索・戦闘・入力がすべて止まる）"""
        return self._hp <= 0

    @property
    def game_clear(self):
        """クリアの階に着いたか"""
        return self._floor >= CLEAR_FLOOR

    @property
    def battling(self):
        """戦闘中か"""
        return (
            not self.game_over
            and self._player_pos is not None
            and self._adjacent_enemy() is not None
        )

    @property
    def explored(self):
        """探索済みのマス（読み取り用のコピー）"""
        return set(self._explored)

    @property
    def explore_first(self):
        """移動モードが「探索する」か（偽なら「階段へ進む」）"""
        return self._explore_first

    @property
    def max_hp(self):
        return self._max_hp

    @property
    def potions(self):
        """持っている回復アイテムの数"""
        return self._potions

    @property
    def exp(self):
        """今のレベルで得た経験値（required_exp(level) に達すると、レベルが上がる）"""
        return self._exp

    @property
    def level(self):
        """レベル。開始時は 1 で、必要経験値に達するたびに 1 上がる"""
        return self._level

    @property
    def attack(self):
        """今の攻撃力（素手、または最後に拾った武器の値）"""
        return self._attack

    @property
    def weapon_tiles(self):
        """床に残っている武器のマス"""
        return self._weapon_tiles

    @property
    def potion_tiles(self):
        """床に残っている回復アイテムのマス"""
        return self._potion_tiles

    @property
    def enemies(self):
        """生きている敵の、マス → HP（読み取り用のコピー）"""
        return {enemy.pos: enemy.hp for enemy in self._enemies}

    def _resume(self):
        """保存データがあれば、セーブしたときの階数・HP・最大 HP・所持数・攻撃力・レベル・経験値・フロアの状態で再開する。
        無い・使えないデータ（版が違うものを含む）のときは、何もせず新しく始める"""
        data = from_save_data(self._save_store.load(), self._make_floor, required_exp)
        if data is None:
            return
        self._floor = data["floor"]
        self._floor_index = self._floor_index_for(self._floor)
        self._hp = data["hp"]
        self._max_hp = data["max_hp"]
        self._potions = data["potions"]
        self._attack = data["attack"]
        self._level = data["level"]
        self._exp = data["exp"]
        self._resume_floor_map = data["floor_map"]
        self._resume_field = data["field"]

    def _floor_index_for(self, floor_number):
        """階数のフロアの番号。降りるときと同じ周期で選ぶ"""
        return (floor_number - 1) % len(self._floors)

    @staticmethod
    def _make_floor(rows, rooms):
        """保存した地形の行と部屋の配置から、再開のときの地形を作る"""
        return Floor(tuple(rows), rooms=tuple(Room(*room) for room in rooms))

    def _restore_field(self):
        """保存されたフロアの状態があれば、フロアの頭の状態を置き換える"""
        field = self._resume_field
        if field is None or self._floor >= CLEAR_FLOOR:
            return
        self._player_pos = field["player_pos"]
        self._explored = field["explored"]
        self._enemies = [
            Enemy(pos, hp, field["visited"][pos])
            for pos, hp in field["enemies"].items()
        ]
        self._potion_tiles = field["potion_tiles"]
        self._weapon_tiles = field["weapon_tiles"]

    def _load_floor(self):
        """今のフロアの地形で、プレイヤーを初期位置に置き、探索の状態をリセットする"""
        if self._floor >= CLEAR_FLOOR:
            # クリアの階は固定（前の版が保存した地形は使わない）
            self._floor_map = clear_floor()
            self._resume_floor_map = None
        elif self._resume_floor_map is not None:
            # 再開のときは、生成せず、保存した地形を 1 回だけ使う
            self._floor_map = self._resume_floor_map
            self._resume_floor_map = None
        elif self._rng is not None:
            self._floor_map = generate_floor(self._rng, self._floor)
        else:
            self._floor_map = Floor(self._floors[self._floor_index])
        self._player_pos = player_start(self._floor_map)
        self._explored = set()
        self._enemies = [
            Enemy(pos, enemy_tier(self._floor).hp) for pos in self._floor_map.enemies
        ]
        self._potion_tiles = set(self._floor_map.potions)
        self._weapon_tiles = set(self._floor_map.weapons)
        self._queue = []
        self._actor = None
        self._attack_wait = 0
        # 湧きのための、このフロアでのプレイヤーの行動の数（保存しない）
        self._actions = 0
        self._explore()
        self._wait = 0
        self._move = 0
        self._step = None

    def _descend(self):
        """次のフロアへ移動して自動で保存する。最後のフロアの次は、最初のフロアに戻る"""
        self._floor += 1
        self._floor_index = (self._floor_index + 1) % len(self._floors)
        self._damages = []
        self._load_floor()
        self._save()
        self._show_popup()

    def _explore(self):
        """視界に入った床のマスを、探索済みにする"""
        if self._player_pos is not None:
            self._explored |= visible_tiles(self._floor_map, self._player_pos)

    def update(self):
        """ターン制で進める。ラウンドの順（プレイヤー、敵）に、1 回ずつ行動する"""
        if self._input_guard > 0:
            # 起動直後の猶予の間は、入力を数えない（進むのは、ポップアップの表示時間だけ）
            self._input_guard -= 1
            self._tick_popup()
            return
        if self.game_over or self.game_clear:
            # ゲームオーバーとクリアでは、時間も入力も止める（押して離したら、もう一度始める）
            self._update_end_screen()
            return
        if self._popup_frames > 0:
            self._update_popup()
            return
        if self._check_frames > 0:
            # 吹き出しの表示中は、探索を止め、タップも数えない（残りフレームだけを進める）
            self._check_frames -= 1
            return
        tapped = self._view.tap_position()
        if on_button(tapped, ITEM_BUTTON_CENTER) and self._use_potion():
            # 使えたフレームから、吹き出しが消えるまで探索を止める
            self._check_frames = CHECK_FRAMES
            return
        if on_button(tapped, MODE_BUTTON_CENTER):
            # 歩いている途中の 1 マスは変えず、次の行き先から反映する
            self._explore_first = not self._explore_first
        self._tick_damages()
        for enemy in self._enemies:
            enemy.tick()
        if self._player_pos is not None:
            self._run_turns()

    def _run_turns(self):
        """時間を使わない行動（待機）は、同じフレームの中で、次の行動へ進める"""
        for _ in range(len(self._enemies) + 2):
            if self._actor is None:
                self._actor = self._next_actor()
            if self._act(self._actor):
                return

    def _update_end_screen(self):
        """ゲームオーバーとクリアの表示中。表示中に画面を押し、離したときに、新しいゲームを始める"""
        if self._view.is_tapped():
            self._popup_pressed = True
        if self._popup_pressed and self._view.is_released():
            self._restart()

    def _restart(self):
        """新しいゲームを始める。保存データは、読み込まず、新しいゲームの状態で上書きする"""
        (
            self._hp,
            self._max_hp,
            self._floor,
            self._potions,
            self._level,
            self._exp,
        ) = self._new_game
        self._attack = PLAYER_ATTACK
        self._floor_index = self._floor_index_for(self._floor)
        self._explore_first = DEFAULT_EXPLORE_FIRST
        self._damages = []
        self._load_floor()
        self._save_new_game()
        self._show_popup()

    def _update_popup(self):
        """階数ポップアップの表示中。表示中に画面を押して離すか、表示時間が過ぎると閉じる。
        表示される前から押されていた指（起動のためのクリックなど）を離しただけでは閉じない"""
        if self._view.is_tapped():
            self._popup_pressed = True
        if self._popup_pressed and self._view.is_released():
            self._close_popup()
        else:
            self._tick_popup()

    def _show_popup(self):
        """階数ポップアップを出す。クリアの階では、代わりにクリアの表示になるので出さない"""
        self._popup_frames = 0 if self.game_clear else POPUP_FRAMES
        self._popup_pressed = False

    def _tick_popup(self):
        """表示時間を 1 フレーム分（走っている間は倍率分）進め、過ぎたら閉じる"""
        speed = self._time_speed()
        if self._popup_frames > speed:
            self._popup_frames -= speed
        else:
            self._close_popup()

    def _close_popup(self):
        # 押したままの指は持ち越さない（ゲームオーバーでも、同じ押下の状態を使う）
        self._popup_frames = 0
        self._popup_pressed = False

    def _field_snapshot(self):
        """今のフロアの状態（位置・探索済み・敵・アイテム）を、JSON にできる形で返す"""
        return {
            "player_pos": list(self._player_pos),
            "explored": [list(pos) for pos in sorted(self._explored)],
            "enemies": [
                {
                    "pos": list(enemy.pos),
                    "hp": enemy.hp,
                    "visited": sorted(enemy.visited),
                }
                for enemy in self._enemies
            ],
            "potion_tiles": [list(pos) for pos in sorted(self._potion_tiles)],
            "weapon_tiles": [list(pos) for pos in sorted(self._weapon_tiles)],
        }

    def _save(self):
        """今の階数・HP・最大 HP・所持数・攻撃力・レベル・経験値・フロアの状態を、保存先に渡す。
        保存に失敗しても、ログに残して続ける（次の階数移動のときにまた試みる）"""
        data = to_save_data(
            self._floor,
            self._hp,
            self._max_hp,
            self._potions,
            self._attack,
            self._level,
            self._exp,
            self._field_snapshot(),
            self._floor_map.rows,
            [
                (room.x, room.y, room.width, room.height)
                for room in self._floor_map.rooms
            ],
        )
        if not self._save_store.save(data) and self._save_store.is_enabled():
            logger.error("セーブに失敗しました")

    def _save_new_game(self):
        """新しいゲームの開始直後を保存する（床の無いフロアは、保存するものが無い）"""
        if self._player_pos is not None:
            self._save()

    def _can_use_potion(self):
        """回復アイテムを使えるか。所持数 0、HP が最大、敵が隣接している間と、クリア後は使えない"""
        return (
            not self.game_clear
            and self._potions > 0
            and self._hp < self._max_hp
            and (self._player_pos is None or self._adjacent_enemy() is None)
        )

    def _use_potion(self):
        """使えるなら、回復アイテムを 1 つ使い、HP を全回復して True を返す"""
        if not self._can_use_potion():
            return False
        self._potions -= 1
        self._hp = self._max_hp
        return True

    def _next_actor(self):
        """ラウンドの順で、次に行動する者。倒された敵は飛ばす"""
        while True:
            if not self._queue:
                self._queue = [
                    PLAYER,
                    *sorted(self._enemies, key=lambda enemy: enemy.pos[::-1]),
                ]
            actor = self._queue.pop(0)
            if actor == PLAYER or actor in self._enemies:
                return actor

    def _end_turn(self):
        self._actor = None

    def _end_player_turn(self):
        """プレイヤーの行動を 1 回数え、SPAWN_INTERVAL 回になったら敵を湧かせて数え直す"""
        self._end_turn()
        self._actions += 1
        if self._actions >= SPAWN_INTERVAL:
            self._actions = 0
            self._spawn_enemy()

    def _spawn_enemy(self):
        """上限より少なければ、湧けるマス（spawn_cells）の 1 つに、敵を 1 体足す"""
        if len(self._enemies) >= ENEMY_LIMIT:
            return
        cells = spawn_cells(
            self._floor_map,
            self._player_pos,
            {enemy.pos for enemy in self._enemies}
            | self._potion_tiles
            | self._weapon_tiles,
        )
        if cells and self._rng is not None:
            self._enemies.append(
                Enemy(self._rng.choice(cells), enemy_tier(self._floor).hp)
            )

    def _act(self, actor):
        """actor が 1 フレーム分行動する。時間を使ったら True（待機は False）"""
        if actor == PLAYER:
            self._player_turn()
            return True
        return self._enemy_turn(actor)

    def _adjacent_enemy(self):
        return min(
            (enemy for enemy in self._enemies if adjacent(self._player_pos, enemy.pos)),
            key=lambda enemy: enemy.pos[::-1],
            default=None,
        )

    def _attack_ready(self):
        """攻撃の間隔（走っている間は短い）が経ったら True にして、数え直す"""
        self._attack_wait += 1
        if self._attack_wait < ATTACK_INTERVAL // self._time_speed():
            return False
        self._attack_wait = 0
        return True

    def _time_speed(self):
        """今の時間の進む速さ（倍率）。戦闘と階数ポップアップに使う"""
        return RUN_TIME_SPEED if self._running() else 1

    def _player_turn(self):
        """隣に敵がいれば攻撃し、いなければ 1 マス歩く（探索）"""
        target = self._adjacent_enemy() if self._step is None else None
        if target is None:
            self._walk()
        elif self._attack_ready():
            target.hp -= self._attack
            side = direction(target.pos, self._player_pos)
            self._add_damage(target.pos, self._attack, PLAYER, side)
            if target.hp <= 0:
                self._enemies.remove(target)
                self._gain_exp(enemy_tier(self._floor).exp)
            self._end_player_turn()

    def _gain_exp(self, amount):
        """経験値を足す。必要経験値を超えた分は次のレベルに持ち越し、レベルが上がるたびに
        最大 HP と HP を増やす（全回復はしない）"""
        self._exp += amount
        while self._exp >= required_exp(self._level):
            self._exp -= required_exp(self._level)
            self._level += 1
            self._max_hp += LEVEL_HP_GAIN
            self._hp += LEVEL_HP_GAIN

    def _add_damage(self, tile, value, attacker, side):
        """攻撃の表示を足す（引数は Damage と同じ）"""
        self._damages.append(Damage(tile, value, attacker, side, self._time_speed()))

    def _enemy_turn(self, enemy):
        """隣にプレイヤーがいれば攻撃する。いなければ 1 マス移る（時間は使わない）"""
        if not adjacent(self._player_pos, enemy.pos):
            self._move_enemy(enemy)
            self._end_turn()
            return False
        if self._attack_ready():
            attack = enemy_tier(self._floor).attack
            self._hp = max(0, self._hp - attack)
            side = direction(self._player_pos, enemy.pos)
            self._add_damage(None, attack, enemy, side)
            self._end_turn()
        return True

    def _move_enemy(self, enemy):
        """部屋への到達を記録し、次のマスがあれば移る。部屋のないフロアでは動かない"""
        floor = self._floor_map
        if not floor.rooms:
            return
        enemy.arrive(floor)
        leader = self._enemies[0]
        # プレイヤーは障害物にしない（避けると逃げて見える）。隣なら攻撃するので、そのマスへは入らない
        blocked = {other.pos for other in self._enemies}
        if self._sees_player(enemy):
            step = enemy.chase(floor, self._player_pos, blocked)
        elif enemy is leader:
            step = enemy.next_cell(floor, blocked)
        else:
            # 追いかけている敵は道を通らないので、譲らない
            way = (
                set() if self._sees_player(leader) else set(leader.route(floor, set()))
            )
            step = enemy.give_way(floor, way, blocked)
        if step is None:
            return
        reaches_new_room = enemy.is_unvisited(floor, step)
        enemy.move_to(step, self._pace()[1])
        enemy.arrive(floor)
        if enemy is leader and reaches_new_room:
            # 次の部屋に着いたら、優先を次の敵に譲る（順は保存される）
            self._enemies.append(self._enemies.pop(0))

    def _sees_player(self, enemy):
        """enemy が、プレイヤーと同じ部屋にいるか（通路は、どの部屋でもない）"""
        room = self._floor_map.room_at(self._player_pos)
        return room is not None and self._floor_map.room_at(enemy.pos) == room

    def _running(self):
        """走るボタンを押しているか"""
        return on_button(self._view.hold_position(), RUN_BUTTON_CENTER)

    def _pace(self):
        """今の速さの、(待機, 移動) のフレーム数"""
        if self._running():
            return (RUN_WAIT_FRAMES, RUN_MOVE_FRAMES)
        return (WAIT_FRAMES, MOVE_FRAMES)

    def _sliding_slower_than(self, move_frames):
        """move_frames より遅い速さで、滑っている途中の敵がいるか"""
        return any(
            enemy.came_from is not None and enemy.slide_frames > move_frames
            for enemy in self._enemies
        )

    def _walk(self):
        """待機 → 移動で、1 マス歩く。歩けないときは、ターンを譲る

        移動のフレーム数は、移動を始めるときに決め、移動の途中では変えない。
        待機が 0 のときは、行き先を決めたフレームで、移動の 1 コマ目まで進める。
        """
        if self._step is None:
            wait_frames, move_frames = self._pace()
            self._wait += 1
            # 歩きの速さで滑っている敵がいる間に押した場合は、滑り終えるまで待つ（表示が飛ばないように）
            if self._wait < wait_frames or self._sliding_slower_than(move_frames):
                return
            find_step = explore_step if self._explore_first else next_step
            self._step = find_step(
                self._floor_map,
                self._player_pos,
                self._explored,
                tuple(enemy.pos for enemy in self._enemies),
                tuple(self._potion_tiles | self._weapon_tiles),
            )
            if self._step is None:
                # 待機も、移動と同じ時間を使う
                if self._wait >= wait_frames + move_frames:
                    self._wait = 0
                    self._end_player_turn()
                return
            self._wait = 0
            self._move_frames = move_frames
            if wait_frames:
                return
        self._move += 1
        if self._move == self._move_frames:
            self._player_pos = self._step
            self._explore()
            self._pick_up()
            self._step = None
            self._move = 0
            if self._player_pos == self._floor_map.stairs:
                self._end_turn()
                self._descend()
            else:
                self._end_player_turn()

    def _pick_up(self):
        """プレイヤーのマスにアイテムがあれば拾って消す。
        回復アイテムは所持数 +1、武器は攻撃力をその階の値に置き換える"""
        if self._player_pos in self._potion_tiles:
            self._potion_tiles.remove(self._player_pos)
            self._potions += 1
        if self._player_pos in self._weapon_tiles:
            self._weapon_tiles.remove(self._player_pos)
            self._attack = weapon_attack(self._floor)

    def _tick_damages(self):
        """攻撃の表示を進め（速いものはコマを飛ばす）、終わったものを取り除く"""
        for damage in self._damages:
            damage.frames -= damage.speed
        self._damages = [damage for damage in self._damages if damage.frames > 0]

    def draw(self):
        camera = camera_origin(*self._player_pixel())
        self._draw_floor(camera)
        self._draw_potions(camera)
        self._draw_weapons(camera)
        self._draw_enemies(camera)
        self._draw_player(camera)
        self._draw_effects(camera)
        self._draw_damages(camera)
        self._draw_check(camera)
        self._draw_status()
        self._draw_item_button()
        self._draw_mode_button()
        self._draw_run_button()
        if self._popup_frames > 0:
            self._draw_popup()
        if self.game_over:
            self._draw_end_panel(GAME_OVER_TEXT)
        elif self.game_clear:
            self._draw_end_panel(GAME_CLEAR_TEXT)

    def _draw_button(self, center, color, border_color):
        """丸いボタン（縁の円と、その内側の背景の円）"""
        self._view.draw_circle(*center, BUTTON_RADIUS, border_color)
        self._view.draw_circle(*center, BUTTON_RADIUS - 1, color)

    def _draw_item_button(self):
        """中央の丸いボタン。アイコンと所持数を描く。使えない間は暗くする

        使った直後（チェックの吹き出しの間）は、押したことが分かる色にする。
        """
        if self._check_frames > 0:
            colors = (RUN_BUTTON_PRESSED_COLOR, BUTTON_BORDER_COLOR)
        elif self._can_use_potion():
            colors = (BUTTON_COLOR, BUTTON_BORDER_COLOR)
        else:
            colors = (ITEM_BUTTON_DISABLED_COLOR, ITEM_BUTTON_DISABLED_BORDER_COLOR)
        self._draw_button(ITEM_BUTTON_CENTER, *colors)
        x, y = ITEM_BUTTON_CENTER
        icon_x, icon_y = ITEM_BUTTON_ICON_OFFSET
        self._view.draw_sprite(x + icon_x, y + icon_y, POTION_ICON_SPRITE)
        text = f"x{self._potions}"
        # 最後の文字の右の余白 1px を除いた、絵の幅で中央に寄せる
        ink_width = TEXT_WIDTH * len(text) - 1
        self._view.draw_text(x - ink_width // 2, y + ITEM_BUTTON_COUNT_TOP, text)

    def _draw_mode_button(self):
        """左下の丸いボタン。今の移動モードのアイコンを描く"""
        sprite = (
            MODE_EXPLORE_ICON_SPRITE if self._explore_first else MODE_STAIRS_ICON_SPRITE
        )
        self._draw_button(MODE_BUTTON_CENTER, BUTTON_COLOR, BUTTON_BORDER_COLOR)
        self._draw_icon(MODE_BUTTON_CENTER, sprite)

    def _draw_icon(self, center, sprite):
        """ボタンの真ん中に、1 マス分のアイコンを描く"""
        x, y = center
        half = TILE_SIZE // 2
        self._view.draw_sprite(x - half, y - half, sprite)

    def _draw_run_button(self):
        """右下の丸いボタン。押している間は背景の色を変える（探索が止まっている間も）"""
        color = RUN_BUTTON_PRESSED_COLOR if self._running() else BUTTON_COLOR
        self._draw_button(RUN_BUTTON_CENTER, color, BUTTON_BORDER_COLOR)
        self._draw_icon(RUN_BUTTON_CENTER, RUN_BUTTON_ICON_SPRITE)

    def _draw_popup(self):
        """枠の真ん中に、階数を描く。枠は、最大桁数（POPUP_MAX_CHARS）の大きさで固定する

        文字は、フォントのマスの余白ではなく、文字の絵の範囲を、枠の縦横の中心に合わせる。
        """
        text = f"B{self._floor}"
        blank_left, blank_top, blank_right, blank_bottom = GLYPH_BLANK
        scale = POPUP_TEXT_SCALE
        area_width = (GLYPH_SIZE * POPUP_MAX_CHARS - blank_left - blank_right) * scale
        area_height = (GLYPH_SIZE - blank_top - blank_bottom) * scale
        left, top = self._draw_panel(area_width, area_height)
        ink_width = (GLYPH_SIZE * len(text) - blank_left - blank_right) * scale
        self._view.draw_big_text(
            left + (area_width - ink_width) // 2 - blank_left * scale,
            top - blank_top * scale,
            text,
            scale,
        )

    def _draw_end_panel(self, title):
        """枠の真ん中に、title を大きく、その下に click to restart を標準のフォントで描く

        大きい文字は、文字の絵の範囲を、枠の左右の中心に合わせる。
        """
        title_width, title_height = ink_size(title, GAME_OVER_TEXT_SCALE)
        hint_width = TEXT_WIDTH * len(RESTART_TEXT)
        area_width = max(title_width, hint_width)
        left, top = self._draw_panel(
            area_width, title_height + GAME_OVER_LINE_GAP + TEXT_HEIGHT
        )
        scale = GAME_OVER_TEXT_SCALE
        self._view.draw_big_text(
            left + (area_width - title_width) // 2 - GLYPH_BLANK[0] * scale,
            top - GLYPH_BLANK[1] * scale,
            title,
            scale,
        )
        self._view.draw_text(
            left + (area_width - hint_width) // 2,
            top + title_height + GAME_OVER_LINE_GAP,
            RESTART_TEXT,
        )

    def _draw_panel(self, inner_width, inner_height):
        """画面中央に、縁付きの四角（内側が inner_width x inner_height）を描く

        内側の左上の位置を返す。背景がどんな地形でも文字が読めるようにする。
        """
        width = inner_width + PANEL_PADDING * 2
        height = inner_height + PANEL_PADDING * 2
        left, top = (SCREEN_WIDTH - width) // 2, (SCREEN_HEIGHT - height) // 2
        self._view.draw_rect(left, top, width, height, PANEL_BORDER_COLOR)
        self._view.draw_rect(
            left + PANEL_BORDER,
            top + PANEL_BORDER,
            width - PANEL_BORDER * 2,
            height - PANEL_BORDER * 2,
            PANEL_BG_COLOR,
        )
        return (left + PANEL_PADDING, top + PANEL_PADDING)

    def _player_pixel(self):
        """フロア上のプレイヤーのピクセル位置（移動中は、移動の進み具合を含む）"""
        if self._player_pos is None:
            return (0, 0)
        x, y = self._player_pos
        left, top = x * TILE_SIZE, y * TILE_SIZE
        if self._step is not None:
            step_x, step_y = self._step
            left += (step_x - x) * TILE_SIZE * self._move // self._move_frames
            top += (step_y - y) * TILE_SIZE * self._move // self._move_frames
        return (left, top)

    def _draw_potions(self, camera):
        self._draw_items(camera, self._potion_tiles, POTION_ICON_SPRITE)

    def _draw_weapons(self, camera):
        self._draw_items(camera, self._weapon_tiles, WEAPON_SPRITE)

    def _draw_items(self, camera, tiles, sprite):
        """床のマス tiles に、アイテムの画像を描く"""
        for x, y in tiles:
            self._view.draw_sprite(
                x * TILE_SIZE - camera[0],
                MAP_ORIGIN_Y + y * TILE_SIZE - camera[1],
                sprite,
            )

    def _draw_enemies(self, camera):
        sprite = enemy_tier(self._floor).sprite
        for enemy in self._enemies:
            left, top = self._lunged(enemy, enemy.pixel())
            self._view.draw_sprite(
                left - camera[0], MAP_ORIGIN_Y + top - camera[1], sprite
            )

    def _damage_pixel(self, damage):
        """攻撃を受けたキャラクター（敵のマス。None はプレイヤー）の左上のピクセル位置"""
        if damage.tile is None:
            return self._player_pixel()
        return damage.tile[0] * TILE_SIZE, damage.tile[1] * TILE_SIZE

    def _draw_effects(self, camera):
        """攻撃エフェクトを、攻撃を受けたキャラクターの上（手前）に重ねて描く"""
        for damage in self._damages:
            sprite = effect_sprite(damage.tile is None, DAMAGE_FRAMES - damage.frames)
            if sprite is None:
                continue
            left, top = self._damage_pixel(damage)
            self._view.draw_sprite(
                left - camera[0], MAP_ORIGIN_Y + top - camera[1], sprite
            )

    def _draw_damages(self, camera):
        """ダメージの数字を、受けたキャラクターの頭の上から、攻撃してきた側へずらして描く"""
        for damage in self._damages:
            left, top = self._damage_pixel(damage)
            left += damage.side[0] * DAMAGE_SHIFT
            top += damage.side[1] * DAMAGE_SHIFT
            text = str(damage.value)
            self._view.draw_text(
                left + (TILE_SIZE - TEXT_WIDTH * len(text)) // 2 - camera[0],
                MAP_ORIGIN_Y + top - TEXT_HEIGHT - camera[1],
                text,
            )

    def _draw_player(self, camera):
        if self._player_pos is None:
            return
        left, top = self._lunged(PLAYER, self._player_pixel())
        self._view.draw_sprite(
            left - camera[0], MAP_ORIGIN_Y + top - camera[1], PLAYER_SPRITE
        )

    def _lunged(self, attacker, pixel):
        """attacker を描く位置。攻撃した直後は、pixel から対象の方向へ踏み込む"""
        left, top = pixel
        for damage in self._damages:
            if damage.attacker == attacker:
                offset = damage.lunge()
                left -= damage.side[0] * offset
                top -= damage.side[1] * offset
        return (left, top)

    def _draw_check(self, camera):
        """吹き出しを、プレイヤーの 1 マス上に描く（ダメージの数字より手前）"""
        if self._check_frames <= 0:
            return
        left, top = self._player_pixel()
        self._view.draw_sprite(
            left - camera[0], MAP_ORIGIN_Y + top - TILE_SIZE - camera[1], CHECK_SPRITE
        )

    def _draw_floor(self, camera):
        """画面に入るマスだけを描く。フロアの外は壁として描く"""
        if self._floor_map.height == 0:
            return
        cam_x, cam_y = camera
        columns = visible_range(cam_x, MAP_WIDTH)
        rows = visible_range(cam_y, MAP_HEIGHT)
        for y in rows:
            for x in columns:
                self._draw_tile(x, y, (x * TILE_SIZE - cam_x, self._screen_y(y, cam_y)))

    @staticmethod
    def _screen_y(tile_y, cam_y):
        return MAP_ORIGIN_Y + tile_y * TILE_SIZE - cam_y

    def _draw_tile(self, x, y, origin):
        floor = self._floor_map
        left, top = origin
        is_floor = floor.is_floor(x, y)
        color = FLOOR_COLOR if is_floor else WALL_COLOR
        self._view.draw_rect(left, top, TILE_SIZE, TILE_SIZE, color)
        if is_floor and (x, y) == floor.stairs:
            self._view.draw_sprite(left, top, STAIRS_SPRITE)
        if (x, y) == floor.gem:
            self._view.draw_sprite(left, top, GEM_SPRITE)
        if (x, y) in floor.golds:
            self._view.draw_sprite(left, top, GOLD_SPRITE)
        if not is_floor:
            for off_x, off_y, sprite in wall_parts(floor, x, y):
                self._view.draw_sprite(left + off_x, top + off_y, sprite)

    def _draw_status(self):
        # マップの端のタイルが、ステータス領域にはみ出していても、塗り直して隠す
        self._view.draw_rect(0, 0, SCREEN_WIDTH, STATUS_HEIGHT, STATUS_BG_COLOR)
        self._view.draw_text(*FLOOR_LABEL_POS, f"B{self._floor}")
        self._view.draw_rect(
            HP_BAR_X, HP_BAR_Y, HP_BAR_WIDTH, HP_BAR_HEIGHT, HP_BACK_COLOR
        )
        self._view.draw_rect(
            HP_BAR_X,
            HP_BAR_Y,
            hp_bar_width(self._hp, self._max_hp, HP_BAR_WIDTH),
            HP_BAR_HEIGHT,
            HP_FILL_COLOR,
        )
        self._view.draw_text(*HP_TEXT_POS, f"{self._hp}/{self._max_hp}")
        self._draw_level()
        self._draw_attack()

    def _draw_level(self):
        """レベルと、経験値のバー（次のレベルまでの必要経験値に対する割合）"""
        self._view.draw_text(*LEVEL_TEXT_POS, f"LV{self.level}")
        fill = EXP_BAR_WIDTH * self._exp // required_exp(self._level)
        for width, color in ((EXP_BAR_WIDTH, HP_BACK_COLOR), (fill, EXP_FILL_COLOR)):
            self._view.draw_rect(EXP_BAR_X, HP_BAR_Y, width, HP_BAR_HEIGHT, color)

    def _draw_attack(self):
        """武器のアイコン（素手の間も同じ）と、攻撃力"""
        self._view.draw_sprite(*ATTACK_ICON_POS, WEAPON_SPRITE)
        self._view.draw_text(*ATTACK_TEXT_POS, str(self._attack))


class App:
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.init(SCREEN_WIDTH, SCREEN_HEIGHT, title="pyxel roguelike")
        pyxel.mouse(True)  # PC でマウスカーソルを表示する（スマホではタップ）
        pyxel.load(os.path.join(os.path.dirname(__file__), "maptile.pyxres"))
        self._core = GameCore(
            rng=random.Random(),
            show_popup=True,
            save_store=SaveStore(),
            input_guard_frames=STARTUP_INPUT_GUARD_FRAMES,
        )
        pyxel.run(self.update, self.draw)

    def update(self):
        self._core.update()

    def draw(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.cls(0)
        self._core.draw()


if __name__ == "__main__":
    App()
