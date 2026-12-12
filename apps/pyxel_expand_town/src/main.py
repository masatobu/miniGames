# title: pyxel expand town
# author: masatobu

import os
import random
from abc import ABC, abstractmethod

SCREEN_W = 150
SCREEN_H = 200
CELL = 16
GLYPH = 8
GLYPH_INK = 0  # 画像の文字は黒（パレットの 0）で描かれている
ICON_INK = 7  # 画像のアイコンは白（パレットの 7）で描かれている
SHOP_INK = 12  # 店のマスの画像は、白（ICON_INK）をこの色（薄い青）に置き換えて描く
UI_BG = 13  # 画面の背景（灰色）
UI_INK = 1  # アイコンと数字の色（紺）
RED = 8  # マイナスの数と、残り猶予回数の表示の色（赤）
# image_icons.md の 2（文字）: 文字コード 0x20 が (80, 32) から、1 行 16 文字
FONT_U = 80
FONT_V = 32
TRANSPARENT_COLOR = 1
FIELD_BG = 1  # 紺（全マスで統一）
COLS = 9
ROWS = 9
TOP_BAR = 24
HUD_X = 2  # 上端の帯の左の余白（右上の猶予表示と重ならない範囲で左へ寄せる）
HUD_BLOCK_W = 64  # 星と力のブロックの幅
HUD_NUMBER_DX = 20  # ブロックの左端から数字まで（アイコン 16 + 余白 4）
GRACE_BOX_PAD = 2  # 残り猶予回数の数字と矩形の間
GRACE_BOX_MARGIN = 4  # 残り猶予回数の矩形と画面の端の間
GRACE_BOX_Y = 6  # 残り猶予回数の矩形の上端
GRACE_TEXT_DY = 1  # 数字は、矩形の内側の上端からさらにこれだけ下に描く（星・力の数字と同じ高さにする）
BOTTOM_BAR = 32
FIELD_X = 3

INITIAL_STARS = 0
INITIAL_POWER = 1
GRACE_ACTIONS = 5  # 資源がマイナスのとき、ゲームオーバーまでに猶予するアクションの回数
# 資源は、時間経過では増えない。伐採・建設の実行時にだけ増減する（要件 3.1）

# image_icons.md 3.1（森）: y = 88、x = 0..240（16 種）
FOREST_IMAGES = [(x, 88) for x in range(0, 256, CELL)]
# image_icons.md 3.6（家・白）: y = 168、x = 0..192（13 種）
HOUSE_IMAGES = [(x, 168) for x in range(0, 208, CELL)]
# image_icons.md 3.7（店・建物・白）: y = 184、x = 0..240（16 種）
SHOP_IMAGES = [(x, 184) for x in range(0, 256, CELL)]
BUILDING_IMAGES = {"house": HOUSE_IMAGES, "shop": SHOP_IMAGES}
# 建設の資源。(消費する資源, 獲得する資源)。家は星を消費して力を、店は力を消費して星を得る
BUILD_RESOURCES = {"house": ("stars", "power"), "shop": ("power", "stars")}


# 店の立地係数 = 0.6 + 1.4 x 距離 / 隅の距離（中央 0.6、隅 2.0）。
# 浮動小数点の誤差で四捨五入がずれないよう、係数を LOCATION_SCALE 倍した整数で持つ
LOCATION_SCALE = 10
LOCATION_MIN = 6  # 0.6
LOCATION_SPAN = 14  # 1.4


class Cell:
    def __init__(self, kind, image):
        self.kind = kind
        self.image = image


class GameMap:
    def __init__(self, choice=random.choice):
        center = (COLS // 2, ROWS // 2)
        self._choice = choice
        self._cells = {}
        for row in range(ROWS):
            for col in range(COLS):
                if (col, row) == center:
                    self._cells[(col, row)] = Cell("empty", None)
                else:
                    self._cells[(col, row)] = Cell("forest", choice(FOREST_IMAGES))

    def cell(self, col, row):
        return self._cells[(col, row)]

    def is_clearable(self, col, row):
        """伐採できる森か。空き地・家・店のいずれかに上下左右で隣接する森だけ"""
        if self.cell(col, row).kind != "forest":
            return False
        neighbors = ((col, row - 1), (col - 1, row), (col + 1, row), (col, row + 1))
        return any(
            pos in self._cells and self._cells[pos].kind != "forest"
            for pos in neighbors
        )

    def distance(self, col, row):
        """最初の地点（中央）からの、上下左右の移動数"""
        return abs(col - COLS // 2) + abs(row - ROWS // 2)

    def clear_cost(self, col, row):
        """マスを伐採するために必要な力 = 距離"""
        return self.distance(col, row)

    def clear_gain(self, col, row):
        """マスを伐採して得られる星 = 距離 + 1"""
        return self.distance(col, row) + 1

    def clear(self, col, row):
        """森を空き地に変える。空き地は画像を持たない"""
        self._cells[(col, row)] = Cell("empty", None)

    def build(self, col, row, kind):
        """空き地に建物（house、shop）を建てる。画像は建てるときに選んで保持する"""
        if self.cell(col, row).kind != "empty":
            return
        self._cells[(col, row)] = Cell(kind, self._choice(BUILDING_IMAGES[kind]))

    def count(self, kind):
        """マップにある、その種類のマスの数。初期配置の建物はないため、開始時は 0"""
        return sum(1 for cell in self._cells.values() if cell.kind == kind)

    def build_cost(self, kind):
        """建物を 1 つ建てるために消費する資源の量。建てる前のその種類の数で決まる。

        家 = 家の数 + 1（星）、店 = 店の数 x 2 + 2（力）
        """
        if kind == "house":
            return self.count(kind) + 1
        return self.count(kind) * 2 + 2

    def location_factor(self, col, row):
        """店の立地係数 = 0.6 + 1.4 x 距離 / 隅の距離（中央 0.6、隅 2.0）"""
        return self._scaled_factor(col, row) / (
            LOCATION_SCALE * self._corner_distance()
        )

    @staticmethod
    def _corner_distance():
        """最初の地点（中央）から隅までの、上下左右の移動数"""
        return COLS // 2 + ROWS // 2

    def _scaled_factor(self, col, row):
        """立地係数 x LOCATION_SCALE x 隅の距離（整数）"""
        corner = self._corner_distance()
        return LOCATION_MIN * corner + LOCATION_SPAN * self.distance(col, row)

    def build_cost_at(self, kind, col, row):
        """そのマスに建物を建てるときの、消費する資源の量。店だけ立地係数を掛ける。

        店 = 四捨五入（基本コスト x 立地係数）、最小 1。家は build_cost のまま。
        """
        if kind != "shop":
            return self.build_cost(kind)
        numerator = self.build_cost(kind) * self._scaled_factor(col, row)
        denominator = LOCATION_SCALE * self._corner_distance()
        rounded = (2 * numerator + denominator) // (2 * denominator)  # 0.5 は切り上げ
        return max(1, rounded)

    def build_gain(self, kind):
        """建物を 1 つ建てて獲得する資源の量 = 消費量 + 1。家 = 家の数 + 2（力）、店 = 店の数 x 2 + 3（星）"""
        return self.build_cost(kind) + 1

    def is_full(self):
        """全マスが家か店か（クリアの条件）"""
        return all(cell.kind in BUILDING_IMAGES for cell in self._cells.values())


class IView(ABC):
    @abstractmethod
    def draw_glyph(self, x, y, u, v, ink=UI_INK):
        pass

    @abstractmethod
    def draw_image(self, x, y, u, v, ink=None):
        pass

    @abstractmethod
    def draw_icon(self, x, y, u, v, ink=UI_INK):
        pass

    @abstractmethod
    def draw_rect(self, x, y, w, h, color):
        pass

    @abstractmethod
    def draw_frame(self, x, y, w, h, color):
        pass

    @abstractmethod
    def mouse_pressed(self):
        pass

    @abstractmethod
    def mouse_position(self):
        pass

    @classmethod
    def create(cls):
        return cls()


class PyxelView(IView):
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        self.pyxel = pyxel

    def draw_glyph(self, x, y, u, v, ink=UI_INK):
        self.pyxel.pal(GLYPH_INK, ink)
        self.pyxel.blt(x, y, 0, u, v, GLYPH, GLYPH, TRANSPARENT_COLOR)
        self.pyxel.pal()

    def draw_image(self, x, y, u, v, ink=None):
        """マスの画像を描く。ink を指定すると、画像の白をその色に置き換えて描く"""
        if ink is None:
            self.pyxel.blt(x, y, 0, u, v, CELL, CELL, TRANSPARENT_COLOR)
        else:
            self.draw_icon(x, y, u, v, ink)

    def draw_icon(self, x, y, u, v, ink=UI_INK):
        self.pyxel.pal(ICON_INK, ink)
        self.pyxel.blt(x, y, 0, u, v, CELL, CELL, TRANSPARENT_COLOR)
        self.pyxel.pal()

    def draw_rect(self, x, y, w, h, color):
        self.pyxel.rect(x, y, w, h, color)

    def draw_frame(self, x, y, w, h, color):
        self.pyxel.rectb(x, y, w, h, color)

    def mouse_pressed(self):
        return self.pyxel.btnp(self.pyxel.MOUSE_BUTTON_LEFT)

    def mouse_position(self):
        return (self.pyxel.mouse_x, self.pyxel.mouse_y)


STAR_ICON = (80, 200)
POWER_ICON = (96, 200)
BUTTON_ICONS = [(144, 200), (112, 200), (128, 200)]  # 伐採（斧）、家、店
CHOP_BUTTON = 0  # BUTTON_ICONS の添字（伐採）
BUILD_BUTTONS = {1: "house", 2: "shop"}  # BUTTON_ICONS の添字と、建てる建物の種類
BUTTON_MARGIN = 4  # ボタンの領域は、アイコンの周囲に余白を取る
CONSUMED_ICON = {"house": "star", "shop": "power"}  # 建設で消費する資源のアイコン
POPUP_BG = UI_BG  # ポップアップの背景（灰色。紺のフィールドの上で目立つ）
POPUP_PAD = 2  # ポップアップの内側の余白
POPUP_GAP = 2  # アイコンと数字の間
POPUP_ICONS = {"power": POWER_ICON, "star": STAR_ICON}
ACTIVE_FRAME = 7  # 活性なボタンの枠の色（白。選択枠と同じ）
SELECT_FRAME = 7  # 選択したマスの枠の色（白）
EFFECT_RISE = 12  # 獲得効果が上昇する距離（px）
EFFECT_RISE_FRAMES = 8  # 上昇にかける時間（フレーム）
EFFECT_HOLD_FRAMES = 15  # 上昇の後、止まって見せる時間（フレーム）
EFFECT_INK = {"stars": 10, "power": 14}  # 獲得効果の色。星は黄色、力は薄赤色
EFFECT_ICONS = {"stars": STAR_ICON, "power": POWER_ICON}
EFFECT_LIFE = EFFECT_RISE_FRAMES + EFFECT_HOLD_FRAMES  # 効果が出ている時間（フレーム）


class Effect:
    """獲得した資源の効果。対象マスの上部から上昇して止まり、寿命が尽きたら消える"""

    def __init__(self, col, row, resource, amount):
        self.col = col
        self.row = row
        self.resource = resource
        self.amount = amount
        self.age = 0  # 登録してからの経過フレーム

    def step(self):
        self.age += 1

    def is_alive(self):
        return self.age < EFFECT_LIFE

    def rise(self):
        """ここまでに上昇した距離（px）。上昇の時間で最後まで上がり、その後は動かない"""
        return EFFECT_RISE * min(self.age, EFFECT_RISE_FRAMES) // EFFECT_RISE_FRAMES

    def rect(self):
        """アイコンと数字を合わせた領域 (x, y, w, h)。マスの中央に揃え、画面の内側に収める"""
        width = CELL + POPUP_GAP + GLYPH * len(str(self.amount))
        cell_x = FIELD_X + self.col * CELL
        x = min(max(cell_x + CELL // 2 - width // 2, 0), SCREEN_W - width)
        return (x, TOP_BAR + self.row * CELL - self.rise(), width, CELL)


def format_popup_value(value):
    """ポップアップの数の文字。消費する数なので、先頭に - を付ける（例: -1）"""
    return f"{value:+d}"


def popup_size(text):
    """ポップアップの大きさ (w, h)。アイコンと数の文字が収まる大きさ"""
    return (
        POPUP_PAD + CELL + POPUP_GAP + GLYPH * len(text) + POPUP_PAD,
        POPUP_PAD + CELL + POPUP_PAD,
    )


def popup_rect(col, row, width, height):
    """ポップアップの領域 (x, y, w, h)。選んだマスの上に、マスの中央に揃えて置く。

    必ずマスの上側に置く（下側には置かない）。上端の星と力の表示に重なってよい。
    縦は画面の上端（y = 0）より上にはみ出さないように収め、
    横は画面の左右の内側に収まるようにずらす（要件 4.3）。
    """
    cell_x = FIELD_X + col * CELL
    cell_y = TOP_BAR + row * CELL
    x = min(max(cell_x + CELL // 2 - width // 2, 0), SCREEN_W - width)
    y = max(cell_y - height, 0)
    return (x, y, width, height)


END_PAD = 8  # 終了ポップアップの内側の余白
END_LINE_GAP = 4  # 終了ポップアップの 2 行の間
END_RESULTS = {"clear": "clear", "game over": "game over"}  # 終了の状態と 1 行目の文字
END_RESTART_TEXT = "tap to restart"  # 2 行目の文字（どちらの終了でも同じ）


def end_popup_rect():
    """終了ポップアップの領域 (x, y, w, h)。画面の中央に置く。描画と当たり判定で共有する"""
    width = END_PAD * 2 + GLYPH * len(END_RESTART_TEXT)
    height = END_PAD * 2 + GLYPH * 2 + END_LINE_GAP
    return ((SCREEN_W - width) // 2, (SCREEN_H - height) // 2, width, height)


class GameCore:
    def __init__(self, choice=random.choice, on_operation=None):
        self._view = PyxelView.create()
        self._choice = choice
        self._map = GameMap(choice=choice)
        self._stars = INITIAL_STARS
        self._power = INITIAL_POWER
        self.active_button = None
        self.selected_cell = None
        self.result = None  # 終了の状態。None（続行）、"clear"、"game over"
        self._grace_remaining = None  # 残り猶予回数。猶予期間でないときは None
        self._effects = []  # 獲得効果（Effect）。登録順に並ぶ
        # 操作の成立の通知。差し替えなければ、ボタンの種類ごとの効果を起こす
        self.on_operation = on_operation or self._operate

    def restart(self):
        """ゲームを開始時の状態に戻す（マップ、資源、選択、ボタン、終了の状態）"""
        self._map = GameMap(choice=self._choice)
        self._stars = INITIAL_STARS
        self._power = INITIAL_POWER
        self.active_button = None
        self.selected_cell = None
        self.result = None
        self._grace_remaining = None
        self._effects = []

    @property
    def grace_remaining(self):
        """残り猶予回数。星または力がマイナスの猶予期間でないときは None"""
        return self._grace_remaining

    @property
    def stars(self):
        return self._stars

    @property
    def power(self):
        return self._power

    def kind_at(self, col, row):
        """マスの種類（forest、empty、house）"""
        return self._map.cell(col, row).kind

    def _operate(self, button, col, row):
        """操作の成立。資源が消費量に足りなくても実行する（資源に下限はない）。

        消費量と獲得量は、マスを変える前（建てる前の数）の状態から求める。
        """
        if button == CHOP_BUTTON and self._map.is_clearable(col, row):
            gain = self._map.clear_gain(col, row)
            self._exchange("power", self._map.clear_cost(col, row), "stars", gain)
            self._effects.append(Effect(col, row, "stars", gain))
            self._map.clear(col, row)
            self._judge()
        elif button in BUILD_BUTTONS and self.kind_at(col, row) == "empty":
            kind = BUILD_BUTTONS[button]
            spend, earn = BUILD_RESOURCES[kind]
            cost = self._map.build_cost_at(kind, col, row)
            gain = self._map.build_gain(kind)
            self._exchange(spend, cost, earn, gain)
            self._effects.append(Effect(col, row, earn, gain))
            self._map.build(col, row, kind)
            self._judge()

    def _judge(self):
        """操作が成立した直後の判定。全マスが建物ならクリア。そうでなければ猶予期間を進める"""
        if self._map.is_full():
            self.result = "clear"
            return
        self._advance_grace()

    def _advance_grace(self):
        """猶予期間を進める。星または力がマイナスの間、アクション 1 回ごとに残りを 1 減らす。

        マイナスになったアクション自体では減らさず、残りを GRACE_ACTIONS にする。
        両方が 0 以上になったらリセットし、残りが 0 でマイナスのままなら game over にする。
        """
        if self._stars >= 0 and self._power >= 0:
            self._grace_remaining = None
        elif self._grace_remaining is None:
            self._grace_remaining = GRACE_ACTIONS
        else:
            self._grace_remaining -= 1
            if self._grace_remaining <= 0:
                self.result = "game over"

    def _exchange(self, spend, cost, earn, gain):
        """資源 spend を cost だけ減らし、資源 earn を gain だけ増やす。残高は負になってよい"""
        setattr(self, f"_{spend}", getattr(self, f"_{spend}") - cost)
        setattr(self, f"_{earn}", getattr(self, f"_{earn}") + gain)

    def popup_content(self):
        """選択中のマスのポップアップの内容。(アイコンの種類, 数)。

        数は消費量（負）。ボタンが活性のときだけ出す。出さないときは None（要件 4.3）。
        """
        if self.selected_cell is None:
            return None
        col, row = self.selected_cell
        kind = self.kind_at(col, row)
        button = self.active_button
        if kind == "forest" and button == CHOP_BUTTON:
            return ("power", -self._map.clear_cost(col, row))
        if kind == "empty" and button in BUILD_BUTTONS:
            build = BUILD_BUTTONS[button]
            return (CONSUMED_ICON[build], -self._map.build_cost_at(build, col, row))
        return None

    def update(self):
        for effect in self._effects:
            effect.step()
        self._effects = [effect for effect in self._effects if effect.is_alive()]
        if self._view.mouse_pressed():
            self._on_press(*self._view.mouse_position())

    def _on_press(self, x, y):
        if self.result is not None:  # 終了中は、ポップアップの押下だけを受け付ける
            left, top, width, height = end_popup_rect()
            if left <= x < left + width and top <= y < top + height:
                self.restart()
            return
        index = self._button_at(x, y)
        if index is not None:
            self.active_button = None if self.active_button == index else index
            self.selected_cell = None  # 選択は、ボタンの後に選び直す
            return
        cell = self.cell_at(x, y)
        if cell is None or not self.can_select(*cell):
            return
        if cell == self.selected_cell:
            self.selected_cell = None  # ボタンの活性化は維持する（連続して操作できる）
            self.on_operation(self.active_button, *cell)
        else:
            self.selected_cell = cell

    def cell_at(self, x, y):
        """画面の座標のマス (col, row)。フィールドの外は None"""
        col, row = (x - FIELD_X) // CELL, (y - TOP_BAR) // CELL
        if x < FIELD_X or y < TOP_BAR or col >= COLS or row >= ROWS:
            return None
        return (col, row)

    def can_select(self, col, row):
        """マスを選択できるか。選択の可否は、ここで決める。

        ボタンが活性でないときは、どのマスも選べない（要件 4.2）。
        伐採ボタンの活性化中は、伐採できる森以外を選べない。
        家・店のボタンの活性化中は、空き地以外を選べない。
        """
        if self.active_button == CHOP_BUTTON:
            return self._map.is_clearable(col, row)
        if self.active_button in BUILD_BUTTONS:
            return self.kind_at(col, row) == "empty"
        return False

    def _button_at(self, x, y):
        for index in range(len(BUTTON_ICONS)):
            left, top, width, height = self.button_rect(index)
            if left <= x < left + width and top <= y < top + height:
                return index
        return None

    def button_rect(self, index):
        """ボタンの領域 (x, y, w, h)。描画と当たり判定で共有する"""
        slot = SCREEN_W // len(BUTTON_ICONS)
        icon_x = slot * index + (slot - CELL) // 2
        icon_y = TOP_BAR + ROWS * CELL + 8
        size = CELL + 2 * BUTTON_MARGIN
        return (icon_x - BUTTON_MARGIN, icon_y - BUTTON_MARGIN, size, size)

    def draw(self):
        self._draw_map()
        self._draw_resources()
        self._draw_buttons()
        self._draw_selection()
        self._draw_popup()
        self._draw_effects()
        self._draw_end_popup()

    def _draw_effects(self):
        """獲得効果のアイコンと数字を、枠も背景もなしで描く"""
        for effect in self._effects:
            x, y, _, _ = effect.rect()
            ink = EFFECT_INK[effect.resource]
            self._view.draw_icon(x, y, *EFFECT_ICONS[effect.resource], ink)
            self.draw_text(
                x + CELL + POPUP_GAP,
                y + (CELL - GLYPH) // 2,
                str(effect.amount),
                ink=ink,
            )

    def _draw_popup(self):
        content = self.popup_content()
        if content is None:
            return
        icon, value = content
        text = format_popup_value(value)
        x, y, w, h = popup_rect(*self.selected_cell, *popup_size(text))
        self._view.draw_rect(x, y, w, h, POPUP_BG)
        self._view.draw_frame(x, y, w, h, UI_INK)
        self._view.draw_icon(x + POPUP_PAD, y + POPUP_PAD, *POPUP_ICONS[icon])
        self.draw_number(x + POPUP_PAD + CELL + POPUP_GAP, y + (h - GLYPH) // 2, text)

    def _draw_selection(self):
        if self.selected_cell is None:
            return
        col, row = self.selected_cell
        self._view.draw_frame(
            FIELD_X + col * CELL, TOP_BAR + row * CELL, CELL, CELL, SELECT_FRAME
        )

    def _draw_map(self):
        for row in range(ROWS):
            for col in range(COLS):
                cell = self._map.cell(col, row)
                x = FIELD_X + col * CELL
                y = TOP_BAR + row * CELL
                self._view.draw_rect(x, y, CELL, CELL, FIELD_BG)
                if cell.image is not None:  # 空き地は背景色だけ
                    ink = SHOP_INK if cell.kind == "shop" else None  # 家は白のまま
                    self._view.draw_image(x, y, *cell.image, ink)

    def _draw_resources(self):
        blocks = [(STAR_ICON, self._stars), (POWER_ICON, self._power)]
        for index, (icon, value) in enumerate(blocks):
            x = HUD_X + index * HUD_BLOCK_W
            self._view.draw_icon(x, 4, *icon)
            if value < 0:
                self.draw_text(x + HUD_NUMBER_DX, 9, str(value), ink=RED)
            else:
                self.draw_number(x + HUD_NUMBER_DX, 9, value)
        self._draw_grace()

    def _draw_grace(self):
        """猶予期間（星または力がマイナス）のとき、残り猶予回数を右上に赤い矩形で囲んで描く"""
        if self._grace_remaining is None:
            return
        text = str(self._grace_remaining)
        width = GLYPH * len(text) + 2 * GRACE_BOX_PAD
        height = GLYPH + 2 * GRACE_BOX_PAD
        x = SCREEN_W - GRACE_BOX_MARGIN - width
        self._view.draw_frame(x, GRACE_BOX_Y, width, height, RED)
        self.draw_text(
            x + GRACE_BOX_PAD,
            GRACE_BOX_Y + GRACE_BOX_PAD + GRACE_TEXT_DY,
            text,
            ink=RED,
        )

    def _draw_end_popup(self):
        """終了ポップアップ（背景、枠、2 行の文字）。終了していないときは描かない。最前面に描く"""
        if self.result is None:
            return
        left, top, width, height = end_popup_rect()
        self._view.draw_rect(left, top, width, height, POPUP_BG)
        self._view.draw_frame(left, top, width, height, UI_INK)
        lines = [END_RESULTS[self.result], END_RESTART_TEXT]
        for index, line in enumerate(lines):
            x = left + (width - GLYPH * len(line)) // 2
            y = top + END_PAD + index * (GLYPH + END_LINE_GAP)
            self.draw_text(x, y, line)

    def draw_number(self, x, y, value):
        self.draw_text(x, y, str(value))

    def draw_text(self, x, y, text, **style):
        """文字を 1 文字ずつ、文字コードから求めた画像の座標で描く（pyxel.text は使わない）。

        style（ink）は、指定したときだけ文字の描画へ渡す
        """
        for index, char in enumerate(text):
            code = ord(char)
            u = FONT_U + (code % 16) * GLYPH
            v = FONT_V + (code - 0x20) // 16 * GLYPH
            self._view.draw_glyph(x + index * GLYPH, y, u, v, **style)

    def _draw_buttons(self):
        for index, (u, v) in enumerate(BUTTON_ICONS):
            x, y, _, _ = self.button_rect(index)
            self._view.draw_icon(x + BUTTON_MARGIN, y + BUTTON_MARGIN, u, v)
        if self.active_button is not None:
            self._view.draw_frame(*self.button_rect(self.active_button), ACTIVE_FRAME)


class App:
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.init(SCREEN_W, SCREEN_H, title="pyxel expand town")
        pyxel.load(os.path.join(os.path.dirname(__file__), "images.pyxres"))
        pyxel.mouse(True)
        self._core = GameCore()
        pyxel.run(self.update, self.draw)

    def update(self):
        self._core.update()

    def draw(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.cls(UI_BG)
        self._core.draw()


if __name__ == "__main__":
    App()
