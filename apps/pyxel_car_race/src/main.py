# title: pyxel car race
# author: masatobu

import random
from abc import ABC, abstractmethod
from collections import namedtuple

try:  # ブラウザ版・pyxel play（src が import の起点）
    from save_store import (  # pylint: disable=E0401
        SaveStore,
        from_save_data,
        initial_save_state,
        to_save_data,
    )
except ImportError:  # テスト（リポジトリの直下が import の起点）
    from src.save_store import (
        SaveStore,
        from_save_data,
        initial_save_state,
        to_save_data,
    )

# 画面（240x320。幅:高さ = 3:4、高さは 320 が上限）と 3 段の範囲。y は両端を含む。
SCREEN_W = 240
SCREEN_H = 320
TOP_TIER = (0, 55)  # 上段: シグナルと俯瞰図（56px）
MIDDLE_TIER = (56, 235)  # 中段: コースの拡大図（180px）
BOTTOM_TIER = (236, 319)  # 下段: 所持金と改造（84px）
MIDDLE_TOP, MIDDLE_BOTTOM = MIDDLE_TIER

# 色（Pyxel のパレット番号）
COL_LINE = 7
COL_DISABLED = 13  # 参加できないボタンの暗い色
COL_BACKGROUND = 0  # 画面の背景（ポップアップの塗りつぶし）
CHAR_W = 4  # Pyxel の文字の幅
TEXT_H = 5  # Pyxel の文字の高さ
COL_COM = 6  # COM の車
COL_PLAYER = 8  # プレイヤーの車
COL_RED = 8  # コースの端の帯の赤

# コース（ワールド座標。x はスタートからの距離）
COURSE_LENGTH = 2000  # 画面幅より十分長い（拡大図に収まらない）
LANE_COUNT = 6
PLAYER_LANE = LANE_COUNT - 1  # 一番下のレーン

# 車の性能: 加速（1 フレームあたりの速度の増え方）、最大速度、ぶれの大きさ（進みに ±jitter の乱数を足す）
CarPerformance = namedtuple("CarPerformance", ["accel", "max_speed", "jitter"])
# レーンごとの初期の性能（加速は、最高速度から DROP_RATIO で落ちた速度を、約 1 秒＝30 フレームで取り戻す大きさ）。プレイヤー（PLAYER_LANE）は最大速度が真ん中、最速は 6.0
CAR_PERFORMANCES = (
    CarPerformance(0.083, 5.0, 1.0),
    CarPerformance(0.067, 4.0, 1.5),
    CarPerformance(0.075, 4.5, 1.0),
    CarPerformance(0.092, 6.0, 0.5),
    CarPerformance(0.083, 5.5, 1.5),
    CarPerformance(0.075, 5.0, 1.0),
)

# 上段: シグナルの丸 3 つ（右上の枠の中）
SIGNAL_XS = (191, 207, 223)
SIGNAL_Y = 15
SIGNAL_R = 7
SIGNAL_BOX = (
    179,
    6,
    57,
    19,
)  # x, y, w, h（丸を囲む。丸と枠の空きは左右とも 4px、上下とも 1px）

# 上段: 俯瞰図（スタートからゴールまでの横線と、車の位置の印）
OVERVIEW_Y = 46
OVERVIEW_LEFT = 12
OVERVIEW_RIGHT = SCREEN_W - 12  # 228
MARKER_SIZE = 4

# 中段: 拡大図。プレイヤーの車を画面の左寄りに固定し、前方を広く見せる
PLAYER_SCREEN_X = 14
TROUBLE_ICON = (40, 16, 16, 16)  # images.pyxres の画像 0 の (u, v, w, h)（3.13）
CAR_IMAGE_GREY = 13  # 車の画像の、車ごとに置き換える灰色（4.1）
TROUBLE_ICON_ANCHOR = (7, 15)  # アイコンの中の、車体の中央に重ねる点
COL_TRANSPARENT = 0  # 画像の透明色（黒）
CAR_W = 24
CAR_H = 14
CAR_IMAGE = (12, 17, CAR_W, CAR_H)  # images.pyxres の画像 0 の (u, v, w, h)（4.1）
STRIPE_W = 48  # 帯 1 本の幅（赤と白が交互。当初の 12 の 4 倍）
STRIPE_H = 6  # 帯の高さ
# 6 台は、上下の帯の内側に、同じ空きで並べる。空きは 7 か所（上端、車と車の間 5 か所、下端）。
# 帯の内側の高さから車 6 台分を引いた残りを分ける。割り切れない分は、車の間の空きに回す。
CURB_INNER_TOP = MIDDLE_TOP + 1 + STRIPE_H  # 上の帯の内側の最初の行
CURB_INNER_BOTTOM = MIDDLE_BOTTOM - STRIPE_H  # 下の帯の最初の行
_SPARE = CURB_INNER_BOTTOM - CURB_INNER_TOP - LANE_COUNT * CAR_H
EDGE_GAP = _SPARE // (LANE_COUNT + 1)  # 帯と車の空き（上端・下端）
CAR_GAP = (_SPARE - 2 * EDGE_GAP) // (LANE_COUNT - 1)  # 車と車の空き
LANE_H = CAR_H + CAR_GAP  # 車の間隔（上端から上端まで）
LANE_TOP = CURB_INNER_TOP + EDGE_GAP  # 一番上の車の y
START_LINE_XS = (CAR_W + 16, CAR_W + 20)  # ワールド座標。車の前に 2 本線
GOAL_CAR_X = COURSE_LENGTH - CAR_W  # 車の先頭がゴールの線に着くときの車の x（左端）
# 車が画面の外に出る x（スクロールが止まった後、車の左端が画面の右端に着く）
EXIT_CAR_X = GOAL_CAR_X + SCREEN_W - PLAYER_SCREEN_X

# 下段: 所持金（1 行）と部品の 3 行
MONEY_Y = 242
MONEY_COIN = (
    88,
    32,
    15,
    15,
)  # ドルコインの画像（images.pyxres の画像 0 の (u, v, w, h)。4.1）
MONEY_COIN_DY = (
    -4
)  # 所持金の文字の上端から画像の上端までのずれ（文字と縦の中央を揃える）
PART_LABELS = ("ENGINE", "BODY", "TIRE")
PART_ROW_TOP = 260
PART_ROW_H = 18
PART_IMAGE_SIZE = 14
PART_IMAGE_DY = -4  # 行の文字の上端から画像の上端までのずれ（文字と縦の中央を揃える）
# 部品の名前の画像 (u, v, w, h)（PART_LABELS の順: エンジン・車体・タイヤ。4.1）
PART_IMAGES = (
    (9, 1, PART_IMAGE_SIZE, PART_IMAGE_SIZE),
    (41, 1, PART_IMAGE_SIZE, PART_IMAGE_SIZE),
    (25, 1, PART_IMAGE_SIZE, PART_IMAGE_SIZE),
)
PART_LABEL_X = (
    28  # 部品の画像の x（画面左端との空き。数字の右端と画面右端の空きも同じ幅にする）
)
BUTTON_X = 131  # lv up ボタンの x
BUTTON_W, BUTTON_H = 16, 16  # lv up ボタンの大きさ（「↑」の画像と同じ大きさの正方形）
BUTTON_DY = -6  # 行の文字の上端から枠の上端までのずれ（文字と縦の中央を揃える）
LVUP_ARROW = (
    40,
    32,
    16,
    16,
)  # 「↑」の画像（images.pyxres の画像 0 の (u, v, w, h)。4.1）


# ゲームの状態（画面は切り替えず、表示だけを変える）
STATE_WAITING = "waiting"  # 待機（ランクの選択）
STATE_START = "start"  # スタート（シグナルの点灯）
STATE_RACING = "racing"  # レース中
STATE_RESULT = "result"  # 結果（ポップアップの表示中）
SIGNAL_INTERVAL = 30  # シグナルが次の段階（赤が 1 つ減る、緑になる）に変わるまでのフレーム数（30fps で 1 秒）
SIGNAL_COUNT = 3  # シグナルの丸の数

INITIAL_MONEY = 1000
# ランクごとの参加費（ランクの番号の順）。レースに参加するとき、所持金から引かれる
ENTRY_FEES = (0, 1200, 3000)
# ランクごとの COM の性能の幅（com_range = (下限, 上限)。車ごとの基準の性能に掛ける倍率の範囲）と、
# 順位ごとの賞金（初級は 6 位まで、中級・上級は 3 位まで。賞金の表にない順位は 0）。COM の加速と最大速度は、レースごとに、この幅の中から決める。
# 値は tools/balance_sim.py のシミュレーションで、要件 3.10 の目標になるよう調整した
Rank = namedtuple("Rank", ["com_range", "prizes"])
RANKS = (
    Rank((1.07, 1.42), (600, 300, 150, 50, 20, 10)),  # BEGINNER
    Rank((1.465, 1.665), (3600, 2400, 1800)),  # INTERMEDIATE
    Rank((1.99, 2.14), (13500, 9000, 6600)),  # ADVANCED
)
# 速度の低下（トラブル）。毎フレーム、車ごとに確率で判定し、当たると速度に DROP_RATIO を掛ける
DROP_RATIO = 0.7
PLAYER_DROP_BASE = 0.005  # プレイヤーの確率（タイヤ Lv1）
DROP_PER_TIRE_LEVEL = (
    0.0005  # タイヤが従来の 1 段分（m が 1）上がるごとの、確率の減り方
)
COM_DROP_BY_RANK = (
    0.006,
    0.006,
    0.006,
)  # COM の確率（ランクごと。タイヤの段階では変わらない）


# 部品の改造。部品の番号は PART_LABELS の順
PART_ENGINE, PART_BODY, PART_TIRE = 0, 1, 2
MAX_LEVEL = 99  # 改造の段階の上限
OLD_MAX_STEPS = (
    4  # 従来の上限（Lv5）の、Lv1 からの段数。Lv99 の性能の上がりはこれと同じ
)
LEVEL_STEP_SCALE = OLD_MAX_STEPS / (
    MAX_LEVEL - 1
)  # 1 段（1 回の改造）が、従来の何段分にあたるか
UPGRADE_BASE_COST = 250  # 改造の費用の係数
COST_EXPONENT = (
    3.75  # 改造の費用は、後半ほど急に増える（m + COST_OFFSET の COST_EXPONENT 乗）
)
COST_OFFSET = 0.5  # 序盤の 1 段の費用が 0 に近づかないようにする補正
MIN_UPGRADE_COST = 10  # 1 段の費用の下限
# 3 部品を Lv99 にする費用の合計は約 200,000（初級の 1 位の賞金 600 の約 330 回分）。
# 序盤（3 部品を Lv26 にするまで）は約 1,350（初級の 1 位の約 2 回分）
# 部品を Lv1 から m 段（従来の段数に換算）上げたときの、プレイヤーの車の性能の変化
ACCEL_PER_LEVEL = 0.005  # エンジン: 加速の増え方（m の EFFECT_EXPONENT 乗に比例）
MAX_SPEED_PER_LEVEL = 1.4  # 車体: 最大速度の増え方（m の EFFECT_EXPONENT 乗に比例）
EFFECT_EXPONENT = 1.4  # 段を重ねるほど、1 段あたりの効果が大きくなる
JITTER_PER_LEVEL = 0.2  # タイヤ: ぶれの減り方（m に比例）


def effect_steps(level):
    """Lv1 からの段数を、従来の段数に換算した値 m（Lv1 が 0、Lv99 が 4）"""
    return (level - 1) * LEVEL_STEP_SCALE


def upgrade_cost_for_level(level):
    """現在の Lv からの改造の費用。上限の Lv では None。
    1 段の費用は、その段の中央の m で曲線を評価した値（10 の位に丸め、下限は MIN_UPGRADE_COST）"""
    if level >= MAX_LEVEL:
        return None
    mid = (effect_steps(level) + effect_steps(level + 1)) / 2
    cost = UPGRADE_BASE_COST * LEVEL_STEP_SCALE * (mid + COST_OFFSET) ** COST_EXPONENT
    return max(MIN_UPGRADE_COST, int(round(cost, -1)))


# 所持金と費用の数字の右端の x。右端と画面右端の空きを、部品の画像の左端と画面左端の空きと同じにする
NUMBER_RIGHT_X = SCREEN_W - PART_LABEL_X
# 最も長い費用の文字の左端の x。ほかの費用は、この右端に右詰めで描くので、これより右から始まる
PART_COST_X = NUMBER_RIGHT_X - CHAR_W * max(
    3, *(len(f"-{upgrade_cost_for_level(lv)}") for lv in range(1, MAX_LEVEL))
)
# Lv の文字の x。部品の画像の右端と lv up ボタンの間の真ん中に、最大の Lv（Lv99）の幅で置く
# （桁数で位置が動かないよう、左端を固定する）
PART_LEVEL_X = (
    PART_LABEL_X + PART_IMAGE_SIZE + BUTTON_X - len(f"Lv{MAX_LEVEL}") * CHAR_W
) // 2
MONEY_COIN_X = BUTTON_X  # ドルコインの画像の x（「↑」の画像と横の中央を揃える）


def right_aligned_x(text):
    """text を NUMBER_RIGHT_X に右詰めで描くときの左端の x（桁が増えた分だけ左に寄る）"""
    return NUMBER_RIGHT_X - len(text) * CHAR_W


def entry_fee(rank):
    """ランク（0 から数える）の参加費"""
    return ENTRY_FEES[rank]


def prize_for_rank(place, rank):
    """順位（1 から数える）とランク（0 から数える）に応じた賞金を返す。表に無い順位は 0"""
    prizes = RANKS[rank].prizes
    return prizes[place - 1] if 1 <= place <= len(prizes) else 0


# ランク選択のポップアップ（待機中。中段の内側）。ランクごとに 1 行: トロフィー・参加費・参加ボタン（「→」の画像）
RANK_TROPHY = (
    8,
    32,
    16,
    16,
)  # トロフィーの画像（images.pyxres の画像 0 の (u, v, w, h)。4.1）
RANK_TROPHY_COLORS = (
    9,
    13,
    10,
)  # ランクごとに、画像の灰色を置き換える色（初級＝銅、中級＝銀、上級＝金）
RANK_POPUP = (30, 84, 180, 100)  # 枠 x, y, w, h
RANK_ROW_TOP = 20  # 枠の上端から 1 行目の文字までの距離（トロフィーの上下の空きが同じ 14 になる値）
RANK_ROW_H = 28  # 行の間隔
RANK_LABEL_X = 12  # 枠の右端から参加ボタンまでの距離
RANK_TROPHY_DY = -6  # 行の文字の上端から画像の上端までのずれ（文字と縦の中央を揃える）
RANK_FEE_X = (
    76  # 枠の左端から参加費の文字までの距離（参加ボタンの左との空きが小さくなる位置）
)
# 枠の左端からトロフィーまでと、トロフィーの右端から参加費の文字までを、同じ空きにする
RANK_TROPHY_X = (RANK_FEE_X - RANK_TROPHY[2]) // 2
STAR_IMAGE = (
    72,
    32,
    16,
    16,
)  # 1 位を獲得したランクの星の画像（images.pyxres の画像 0 の (u, v, w, h)。4.1）
STAR_X = RANK_TROPHY_X - STAR_IMAGE[2]  # 枠の左端から星までの距離（トロフィーの左隣）
JOIN_ARROW = (
    24,
    32,
    16,
    16,
)  # 「→」の画像（images.pyxres の画像 0 の (u, v, w, h)。4.1）
JOIN_W, JOIN_H = 32, 16  # 参加ボタンの大きさ（高さは「→」の画像に合わせる）
COL_SIGNAL_RED = 8  # シグナルの赤
COL_SIGNAL_GREEN = 11  # シグナルの緑


def inside(box, x, y):
    """位置 (x, y) が枠 (x, y, w, h) の中か（左上を含み、右下は含まない）"""
    bx, by, bw, bh = box
    return bx <= x < bx + bw and by <= y < by + bh


def join_button(rank):
    """ランク（0 から数える）の参加ボタンの枠 x, y, w, h"""
    px, py, pw, _ = RANK_POPUP
    return (
        px + pw - RANK_LABEL_X - JOIN_W,
        py
        + RANK_ROW_TOP
        + rank * RANK_ROW_H
        + RANK_TROPHY_DY,  # 上端はトロフィーと同じ
        JOIN_W,
        JOIN_H,
    )


def lvup_button(part):
    """部品（PART_LABELS の順の番号）の lv up ボタンの枠 x, y, w, h"""
    row_y = PART_ROW_TOP + part * PART_ROW_H
    return (BUTTON_X, row_y + BUTTON_DY, BUTTON_W, BUTTON_H)


RESULT_POPUP = (40, 100, 160, 80)  # 結果のポップアップの枠 x, y, w, h（中段の内側）
RESULT_RANK_Y = 20  # 枠の上端から順位の文字までの距離
RESULT_PRIZE_Y = 44  # 枠の上端から賞金の文字までの距離
# 待機中のリセット（要件 3.12）。ボタンと確認ポップアップの枠 x, y, w, h
RESET_IMAGE = (
    56,
    32,
    16,
    16,
)  # 「×」の画像（images.pyxres の画像 0 の (u, v, w, h)。4.1）
RESET_BUTTON = (
    OVERVIEW_LEFT,
    SIGNAL_BOX[1],
    RESET_IMAGE[2],
    RESET_IMAGE[3],
)  # 左上（俯瞰図の上）。画像と同じ大きさ
CONFIRM_POPUP = (60, 112, 120, 60)  # ランク選択のポップアップの上に重ねる確認の枠
CONFIRM_YES = (72, 148, 40, 11)
CONFIRM_NO = (128, 148, 40, 11)
CONFIRM_TEXT_Y = 14  # 確認の枠の上端から「really?」までの距離
_ORDINALS = {1: "1ST", 2: "2ND", 3: "3RD"}
# 結果のポップアップの順位の文字の色（要件 3.3）。1 位＝金（黄色）、2 位＝銀（灰色）、3 位＝銅（茶色）。4 位以下は青
RESULT_RANK_COLORS = {1: 10, 2: 13, 3: 4}
RESULT_RANK_COLOR_OTHER = 12


def ordinal(rank):
    """順位（1 から数える）の ASCII の序数。1ST, 2ND, 3RD, 4TH ..."""
    return _ORDINALS.get(rank, f"{rank}TH")


def course_to_screen_x(world_x, player_x):
    """拡大図の画面 x。プレイヤーの車が常に PLAYER_SCREEN_X に来るよう追従する"""
    return world_x - player_x + PLAYER_SCREEN_X


def course_to_overview_x(world_x):
    """俯瞰図の画面 x。スタートが線の左端、ゴールが右端になる"""
    return OVERVIEW_LEFT + world_x * (OVERVIEW_RIGHT - OVERVIEW_LEFT) // COURSE_LENGTH


class IView(ABC):
    @abstractmethod
    def draw_rect(self, x, y, w, h, col):
        pass

    @abstractmethod
    def draw_rectb(self, x, y, w, h, col):
        pass

    @abstractmethod
    def draw_circ(self, x, y, r, col):
        pass

    @abstractmethod
    def draw_circb(self, x, y, r, col):
        pass

    @abstractmethod
    def draw_line(self, x1, y1, x2, y2, col):
        pass

    @abstractmethod
    def draw_text(self, x, y, text, col=COL_LINE):
        pass

    @abstractmethod
    def draw_image(self, x, y, u, v, w, h, recolor=None):
        """images.pyxres の画像 0 の (u, v) から w x h を、(x, y) に描く（黒は透明）

        recolor が (前, 後) なら、画像の色「前」を「後」に置き換えて描く
        """

    @abstractmethod
    def mouse_click(self):
        """そのフレームにクリック（タップ）された位置 (x, y)。無ければ None"""

    @classmethod
    def create(cls):
        return cls()


class PyxelView(IView):
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        self.pyxel = pyxel

    def draw_rect(self, x, y, w, h, col):
        self.pyxel.rect(x, y, w, h, col)

    def draw_rectb(self, x, y, w, h, col):
        self.pyxel.rectb(x, y, w, h, col)

    def draw_circ(self, x, y, r, col):
        self.pyxel.circ(x, y, r, col)

    def draw_circb(self, x, y, r, col):
        self.pyxel.circb(x, y, r, col)

    def draw_line(self, x1, y1, x2, y2, col):
        self.pyxel.line(x1, y1, x2, y2, col)

    def draw_text(self, x, y, text, col=COL_LINE):
        self.pyxel.text(x, y, text, col)

    def draw_image(self, x, y, u, v, w, h, recolor=None):
        if recolor is not None:
            self.pyxel.pal(*recolor)
        self.pyxel.blt(x, y, 0, u, v, w, h, COL_TRANSPARENT)
        if recolor is not None:
            self.pyxel.pal()  # 置き換えを元に戻す

    def mouse_click(self):
        if self.pyxel.btnp(self.pyxel.MOUSE_BUTTON_LEFT):
            return (self.pyxel.mouse_x, self.pyxel.mouse_y)
        return None


class GameCore:  # pylint: disable=too-many-public-methods
    def __init__(
        self,
        rng=None,
        performances=None,
        store=None,
        com_rng=None,
        ranks=RANKS,
        drop_rng=None,
        drop_scale=1,
        shuffle_bases=True,
    ):
        self._view = PyxelView.create()
        self._rng = rng if rng is not None else random.Random()
        self._com_rng = com_rng if com_rng is not None else random.Random()
        self._ranks = ranks  # ランクの表（テストで COM の性能の幅を差し替える）
        self._drop_rng = drop_rng if drop_rng is not None else random.Random()
        self._drop_scale = drop_scale  # 速度が落ちる確率に掛ける倍率（0 で無効）
        self._shuffle_bases = (
            shuffle_bases  # False なら、COM の基準の性能はレーン固定（テスト用）
        )
        self._performances = performances or CAR_PERFORMANCES
        self._store = store if store is not None else SaveStore()
        self.state = STATE_WAITING
        self.rank = None  # 参加したランク（0 から数える）
        # 所持金、部品の番号の順の Lv、ランクごとの 1 位の記録（3.14）
        self.money, self.part_levels, self._first_places = self._restore()
        self._confirming_reset = False  # リセットの確認ポップアップを表示中か
        self._reset_race()

    def _restore(self):
        """保存データから (所持金, 部品の Lv のリスト, 1 位の記録のリスト) を復元する。
        無い・不正なときは初期値"""
        restored = from_save_data(
            self._store.load(), len(PART_LABELS), MAX_LEVEL, len(RANKS)
        )
        if restored is None:
            return self._initial_state()
        return restored

    @staticmethod
    def _initial_state():
        """初期状態の (所持金, 部品の Lv のリスト, 1 位の記録のリスト)"""
        return initial_save_state(INITIAL_MONEY, len(PART_LABELS), len(RANKS))

    def _save(self):
        """所持金・部品の Lv・1 位の記録を保存する。失敗しても無視する（次の保存のときにまた試みる）"""
        self._store.save(to_save_data(self.money, self.part_levels, self._first_places))

    def upgrade_cost(self, part):
        """部品の次の改造の費用。上限の Lv では None"""
        return upgrade_cost_for_level(self.part_levels[part])

    def can_upgrade(self, part):
        """部品が改造できるか（上限の Lv ではなく、所持金が費用以上。ゲームの状態は問わない）"""
        cost = self.upgrade_cost(part)
        return cost is not None and self.money >= cost

    def is_upgrade_enabled(self, part):
        """lv up ボタンを押せる見た目にするか（待機中で、かつ改造できるとき）"""
        return self.is_rank_popup_visible() and self.can_upgrade(part)

    def upgrade(self, part):
        """待機中に、所持金を支払って部品の Lv を 1 上げる。改造できたかを返す。
        待機以外、上限の Lv、所持金が費用より少ないときは、何も変えない"""
        if self.state != STATE_WAITING or not self.can_upgrade(part):
            return False
        cost = self.upgrade_cost(part)
        self.money -= cost
        self.part_levels[part] += 1
        self._save()
        return True

    def _reset_race(self):
        """1 レース分の状態を初期化する（車をスタートに戻す）"""
        self._car_xs = [0] * LANE_COUNT  # 各車のワールド x（待機中はスタート）
        self._speeds = [0.0] * LANE_COUNT  # 各車の現在の速度（ぶれを除く）
        self._in_trouble = [False] * LANE_COUNT  # 各車が、速度が落ちた状態か（3.13）
        self._arrivals = []  # ゴールの線に着いた順のレーン番号
        self._start_frames = 0  # スタートになってからのフレーム数
        # このレースの COM の車ごとの (加速, 最大速度) の倍率。join で決める
        self._com_scales = [(1.0, 1.0)] * LANE_COUNT
        # レーンごとの基準の性能の番号（COM のレーンは、join で入れ替える。プレイヤーは固定）
        self._base_lanes = list(range(LANE_COUNT))

    def can_join(self, rank):
        """所持金がランクの参加費以上か"""
        return self.money >= entry_fee(rank)

    def join(self, rank):
        """待機中に、ランク（0 から数える）を選んでレースに参加し、参加費を払う。参加できたかを返す。
        待機以外、所持金が参加費より少ないときは、何も変えない"""
        if self.state != STATE_WAITING or not self.can_join(rank):
            return False
        self.money -= entry_fee(rank)
        self.rank = rank
        self._shuffle_com_bases()
        self._com_scales[:] = [self._draw_com_scale() for _ in range(LANE_COUNT)]
        self.state = STATE_START
        self._save()
        return True

    def _shuffle_com_bases(self):
        """COM の基準の性能を、COM のレーンの間でランダムに入れ替える（顔ぶれは変わらない）"""
        if not self._shuffle_bases:
            return
        com_lanes = [lane for lane in range(LANE_COUNT) if lane != PLAYER_LANE]
        bases = com_lanes[:]
        self._com_rng.shuffle(bases)
        for lane, base_lane in zip(com_lanes, bases):
            self._base_lanes[lane] = base_lane

    def _draw_com_scale(self):
        """COM の 1 台の、加速と最大速度の倍率（それぞれ、参加したランクの幅の一様分布）"""
        low, high = self._ranks[self.rank].com_range
        return self._com_rng.uniform(low, high), self._com_rng.uniform(low, high)

    def is_rank_popup_visible(self):
        """ランク選択のポップアップを表示中か（待機中だけ）"""
        return self.state == STATE_WAITING

    def _player_performance(self, base):
        """プレイヤーの性能。基準の性能に、部品の Lv（従来の段数に換算した m）ごとの変化を足す"""
        engine, body, tire = (effect_steps(level) for level in self.part_levels)
        return CarPerformance(
            base.accel + ACCEL_PER_LEVEL * engine**EFFECT_EXPONENT,
            base.max_speed + MAX_SPEED_PER_LEVEL * body**EFFECT_EXPONENT,
            base.jitter - JITTER_PER_LEVEL * tire,
        )

    def performance(self, lane):
        """このレースで、レーンの車が使う性能。COM は、参加したランクの幅の中から
        レースごとに決めた倍率を加速と最大速度に掛ける（ぶれの大きさは変えない）。
        プレイヤーの車は、部品の Lv で決まる"""
        base = self._performances[self._base_lanes[lane]]
        if lane == PLAYER_LANE:
            return self._player_performance(base)
        if self.rank is None:
            return base
        accel_scale, speed_scale = self._com_scales[lane]
        return CarPerformance(
            base.accel * accel_scale,
            base.max_speed * speed_scale,
            base.jitter,
        )

    def speed(self, lane):
        """レーンの車の現在の速度（ぶれを除く）"""
        return self._speeds[lane]

    def drop_probability(self, lane):
        """レーンの車の、1 フレームあたりの速度が落ちる確率。
        プレイヤーはタイヤの Lv が高いほど低く、COM は参加したランクで決まる（未参加は 0）"""
        if lane == PLAYER_LANE:
            tire = effect_steps(self.part_levels[PART_TIRE])
            return max(0.0, PLAYER_DROP_BASE - DROP_PER_TIRE_LEVEL * tire)
        if self.rank is None:
            return 0.0
        return COM_DROP_BY_RANK[self.rank]

    def signal_lights(self):
        """シグナルの丸 3 つ（左から）の色。消灯は None。待機中は消灯、スタートは赤 3 つ →
        赤 2 つ → 赤 1 つ（SIGNAL_INTERVAL フレームごとに右の丸から消える）、レース中と結果は緑 3 つ"""
        if self.state == STATE_WAITING:
            return [None] * SIGNAL_COUNT
        if self.state == STATE_START:
            reds = SIGNAL_COUNT - self._start_frames // SIGNAL_INTERVAL
            return [COL_SIGNAL_RED] * reds + [None] * (SIGNAL_COUNT - reds)
        return [COL_SIGNAL_GREEN] * SIGNAL_COUNT

    def player_rank(self):
        """全車ゴール後は、プレイヤーの順位（1 から数える）。それまでは None"""
        ranking = self.ranking()
        return None if ranking is None else ranking.index(PLAYER_LANE) + 1

    def prize(self):
        """全車ゴール後は、プレイヤーが獲得した賞金。それまでは None"""
        rank = self.player_rank()
        return None if rank is None else prize_for_rank(rank, self.rank)

    def can_reset(self):
        """待機中（ランク選択のポップアップの表示中）なら、いつでもリセットできる"""
        return self.is_rank_popup_visible()

    def has_first_place(self, rank):
        """ランク（0 から数える）で 1 位を獲得した記録があるか（リセットまで残る）"""
        return self._first_places[rank]

    def is_confirm_visible(self):
        """リセットの確認ポップアップを表示中か"""
        return self._confirming_reset

    def _reset_game(self):
        """保存データを消去し、ゲームを初期状態（所持金・部品 Lv・ランクなし・待機）に戻す"""
        self.money, self.part_levels, self._first_places = self._initial_state()
        self.rank = None
        self.state = STATE_WAITING
        self._confirming_reset = False
        self._reset_race()
        self._store.clear()
        self._save()  # ブラウザ版の保存先に古いデータを残さないよう、初期状態を保存し直す

    def is_result_visible(self):
        """結果のポップアップを表示中か（全車ゴール後、閉じるまで）"""
        return self.state == STATE_RESULT

    def click(self, x, y):
        """クリックされた位置を受け取る。リセットの確認の表示中は Yes・No だけを受け付ける。
        待機中は参加ボタンの枠の中ならそのランクに参加し、lv up ボタンの枠の中ならその部品を改造し、
        リセットボタンの枠の中なら確認を出す。結果の表示中はポップアップの枠の中なら待機に戻る"""
        if self.is_confirm_visible():
            if inside(CONFIRM_YES, x, y):
                self._reset_game()
            elif inside(CONFIRM_NO, x, y):
                self._confirming_reset = False
            return
        if self.is_rank_popup_visible():
            for rank in range(len(RANKS)):
                if inside(join_button(rank), x, y):
                    self.join(rank)
                    return
            for part in range(len(PART_LABELS)):
                if inside(lvup_button(part), x, y):
                    self.upgrade(part)
                    return
        if self.can_reset() and inside(RESET_BUTTON, x, y):
            self._confirming_reset = True
            return
        if self.is_result_visible() and inside(RESULT_POPUP, x, y):
            self.state = STATE_WAITING
            self._reset_race()

    def is_finished(self):
        """全車がゴールしたか"""
        return len(self._arrivals) == LANE_COUNT

    def ranking(self):
        """全車ゴール後は、ゴールした順のレーン番号のリスト。それまでは None"""
        return list(self._arrivals) if self.is_finished() else None

    def car_x(self, lane):
        """レーンの車のワールド x（左端）"""
        return self._car_xs[lane]

    def update(self):
        """状態ごとに 1 フレーム進める。スタート中はシグナルの時間を数え、
        レース中と結果の表示中は車を進める（ゴールを越えて画面の外に出たら止める）"""
        if self.state == STATE_START:
            self._start_frames += 1
            if self._start_frames == SIGNAL_INTERVAL * SIGNAL_COUNT:  # 緑 3 つになる
                self.state = STATE_RACING
        elif self.state in (STATE_RACING, STATE_RESULT):
            self._move_cars()
            if self.state == STATE_RACING and self.is_finished():
                # レース中から結果に変わるのは 1 レースで 1 回だけなので、賞金も 1 回だけ加わる
                self.state = STATE_RESULT
                if self.player_rank() == 1:
                    self._first_places[self.rank] = True
                self.money += self.prize()
                self._save()
        clicked = self._view.mouse_click()
        if clicked is not None:
            self.click(*clicked)

    def is_in_trouble(self, lane):
        """3.13 その車が、速度が落ちた状態（落ちてから最高速度へ戻るまで）か"""
        return self._in_trouble[lane]

    def _move_cars(self):
        """6 台の車を、車ごとの性能で 1 フレーム進め、ゴールに着いた車を順位に加える"""
        for lane in range(LANE_COUNT):
            perf = self.performance(lane)
            self._speeds[lane] = min(self._speeds[lane] + perf.accel, perf.max_speed)
            if self._drop_rng.random() < self.drop_probability(lane) * self._drop_scale:
                self._speeds[lane] *= DROP_RATIO
                self._in_trouble[lane] = True
            elif self._speeds[lane] >= perf.max_speed:
                self._in_trouble[lane] = False  # 最高速度へ戻った
            jitter = self._rng.uniform(-perf.jitter, perf.jitter)
            step = max(0.0, self._speeds[lane] + jitter)  # 後ろへは戻らない
            self._car_xs[lane] = min(self._car_xs[lane] + step, EXIT_CAR_X)
        self._record_arrivals()

    def _record_arrivals(self):
        """このフレームで先頭がゴールの線に着いた車を、順位に加える。
        同じフレームに着いた車は、ゴールを越えた距離が大きい順、同じならレーン番号順"""
        arrived = [
            lane
            for lane in range(LANE_COUNT)
            if lane not in self._arrivals and self._car_xs[lane] >= GOAL_CAR_X
        ]
        arrived.sort(key=lambda lane: (-self._car_xs[lane], lane))
        self._arrivals.extend(arrived)

    def draw(self):
        self._draw_signal()
        self._draw_reset_button()
        self._draw_overview()
        self._draw_course()
        self._draw_upgrade_panel()
        if self.is_rank_popup_visible():
            self._draw_rank_popup()
        if self.is_result_visible():
            self._draw_result_popup()
        if self.is_confirm_visible():
            self._draw_confirm_popup()

    @staticmethod
    def _car_color(lane):
        return COL_PLAYER if lane == PLAYER_LANE else COL_COM

    def _lanes_player_last(self):
        """プレイヤーを最後にしたレーンの順（重なってもプレイヤーが見える）"""
        return [i for i in range(LANE_COUNT) if i != PLAYER_LANE] + [PLAYER_LANE]

    def _draw_signal(self):
        """上段: 右上の枠に、スタートのシグナル 3 つを描く。点灯は塗りつぶしの赤か緑、消灯は輪郭だけ"""
        self._view.draw_rectb(*SIGNAL_BOX, COL_LINE)
        for x, col in zip(SIGNAL_XS, self.signal_lights()):
            if col is None:
                self._view.draw_circb(x, SIGNAL_Y, SIGNAL_R, COL_LINE)
            else:
                self._view.draw_circ(x, SIGNAL_Y, SIGNAL_R, col)

    def _draw_overview(self):
        """上段: コース全体を横から見た俯瞰図（横線と各車の位置の印）を描く"""
        self._view.draw_line(
            OVERVIEW_LEFT, OVERVIEW_Y, OVERVIEW_RIGHT, OVERVIEW_Y, COL_LINE
        )
        for lane in self._lanes_player_last():
            x = course_to_overview_x(int(min(self._car_xs[lane], GOAL_CAR_X)))
            self._view.draw_rect(
                x - MARKER_SIZE // 2,
                OVERVIEW_Y - MARKER_SIZE,
                MARKER_SIZE,
                MARKER_SIZE,
                self._car_color(lane),
            )

    def _draw_course(self):
        """中段: プレイヤーの車を基準にした拡大図（上端と下端の罫線・スタートライン・ゴール・6 台）を描く"""
        # カメラはプレイヤーの車に追従するが、先頭がゴールの線に着いたら止まる
        player_x = int(min(self._car_xs[PLAYER_LANE], GOAL_CAR_X))
        # コースの上端と下端: 上段・下段と区切る横罫線
        for y in (MIDDLE_TOP, MIDDLE_BOTTOM):
            self._view.draw_line(0, y, SCREEN_W - 1, y, COL_LINE)
        self._draw_curbs(player_x)
        for world_x in START_LINE_XS + (COURSE_LENGTH,):
            x = course_to_screen_x(world_x, player_x)
            if 0 <= x < SCREEN_W:  # 表示範囲に入ったものだけ描く
                self._view.draw_line(x, MIDDLE_TOP, x, MIDDLE_BOTTOM, COL_LINE)
        for lane in range(LANE_COUNT):
            self._view.draw_image(
                course_to_screen_x(int(self._car_xs[lane]), player_x),
                LANE_TOP + lane * LANE_H,
                *CAR_IMAGE,
                recolor=(CAR_IMAGE_GREY, self._car_color(lane)),
            )
        for lane in range(
            LANE_COUNT
        ):  # 速度が落ちた車の上に、トラブルのアイコン（3.13）
            if self._in_trouble[lane]:
                x = course_to_screen_x(int(self._car_xs[lane]), player_x)
                self._view.draw_image(
                    x + CAR_W // 2 - TROUBLE_ICON_ANCHOR[0],
                    LANE_TOP + lane * LANE_H + CAR_H // 2 - TROUBLE_ICON_ANCHOR[1],
                    *TROUBLE_ICON,
                )

    def _draw_curbs(self, camera_x):
        """コースの上端と下端の内側に、赤と白を交互に並べた帯を描く（ワールド座標に固定）"""
        first = (camera_x - PLAYER_SCREEN_X) // STRIPE_W  # 画面の左端にかかる帯
        count = SCREEN_W // STRIPE_W + 2
        for i in range(first, first + count):
            x = course_to_screen_x(i * STRIPE_W, camera_x)
            left, right = max(x, 0), min(x + STRIPE_W, SCREEN_W)  # 画面で切り詰める
            if right <= left:
                continue
            col = COL_RED if i % 2 == 0 else COL_LINE
            for y in (MIDDLE_TOP + 1, MIDDLE_BOTTOM - STRIPE_H):
                self._view.draw_rect(left, y, right - left, STRIPE_H, col)

    def _draw_upgrade_panel(self):
        """下段: 所持金（ドルコインの画像と金額）と、部品ごとの Lv・lv up ボタン・費用を描く。「lv up」ボタンは「↑」の画像で描き、待機中以外と、改造できない部品は枠も「↑」も暗い色にする"""
        self._view.draw_image(MONEY_COIN_X, MONEY_Y + MONEY_COIN_DY, *MONEY_COIN)
        self._view.draw_text(right_aligned_x(str(self.money)), MONEY_Y, str(self.money))
        for part, image in enumerate(PART_IMAGES):
            y = PART_ROW_TOP + part * PART_ROW_H
            cost = self.upgrade_cost(part)
            self._view.draw_image(PART_LABEL_X, y + PART_IMAGE_DY, *image)
            self._view.draw_text(PART_LEVEL_X, y, f"Lv{self.part_levels[part]}")
            enabled = self.is_upgrade_enabled(part)
            col = COL_LINE if enabled else COL_DISABLED
            bx, by, bw, bh = lvup_button(part)
            self._view.draw_rectb(bx, by, bw, bh, col)
            self._view.draw_image(
                bx + (bw - LVUP_ARROW[2]) // 2,
                by + (bh - LVUP_ARROW[3]) // 2,
                *LVUP_ARROW,
                recolor=(CAR_IMAGE_GREY, COL_LINE) if enabled else None,
            )
            cost_text = "MAX" if cost is None else f"-{cost}"
            self._view.draw_text(right_aligned_x(cost_text), y, cost_text)

    def _draw_rank_popup(self):
        """中段のコースの上に、ランクのトロフィー・参加費・参加ボタン（「→」の画像）を 1 行ずつ並べたポップアップを重ねる。
        所持金が参加費に足りないランクの参加ボタンは、枠も「→」も暗い色にする"""
        x, y, w, h = RANK_POPUP
        self._view.draw_rect(x, y, w, h, COL_BACKGROUND)
        self._view.draw_rectb(x, y, w, h, COL_LINE)
        for rank, color in enumerate(RANK_TROPHY_COLORS):
            bx, by, bw, bh = join_button(rank)
            row_y = y + RANK_ROW_TOP + rank * RANK_ROW_H  # 行の文字の上端
            self._view.draw_image(
                x + RANK_TROPHY_X,
                by,
                *RANK_TROPHY,
                recolor=(CAR_IMAGE_GREY, color),
            )
            if self.has_first_place(rank):
                self._view.draw_image(x + STAR_X, by, *STAR_IMAGE)
            if entry_fee(rank) > 0:
                self._view.draw_text(x + RANK_FEE_X, row_y, f"-{entry_fee(rank)}")
            can_join = self.can_join(rank)
            self._view.draw_rectb(
                bx, by, bw, bh, COL_LINE if can_join else COL_DISABLED
            )
            self._view.draw_image(
                bx + (bw - JOIN_ARROW[2]) // 2,
                by + (bh - JOIN_ARROW[3]) // 2,
                *JOIN_ARROW,
                recolor=(CAR_IMAGE_GREY, COL_LINE) if can_join else None,
            )

    def _draw_result_popup(self):
        """中段のコースの上に、プレイヤーの順位と獲得した賞金のポップアップを重ねる"""
        x, y, w, h = RESULT_POPUP
        self._view.draw_rect(x, y, w, h, COL_BACKGROUND)
        self._view.draw_rectb(x, y, w, h, COL_LINE)
        place = self.player_rank()
        for dy, text, col in (
            (
                RESULT_RANK_Y,
                ordinal(place),
                RESULT_RANK_COLORS.get(place, RESULT_RANK_COLOR_OTHER),
            ),
            (RESULT_PRIZE_Y, f"PRIZE +{self.prize()}", COL_LINE),
        ):
            self._view.draw_text(x + (w - CHAR_W * len(text)) // 2, y + dy, text, col)

    def _draw_reset_button(self):
        """上段: 左上（俯瞰図の上）に、リセットボタン（「×」の画像）を常時表示する。押せるのは待機中だけで、
        それ以外は枠も画像も暗い色にする"""
        bx, by, bw, bh = RESET_BUTTON
        col = COL_LINE if self.can_reset() else COL_DISABLED
        self._view.draw_rectb(bx, by, bw, bh, col)
        self._view.draw_image(
            bx,
            by,
            *RESET_IMAGE,
            recolor=(CAR_IMAGE_GREY, COL_LINE) if self.can_reset() else None,
        )

    def _draw_button(self, box, text):
        """枠の中央に文字を置いたボタンを描く"""
        x, y, w, h = box
        self._view.draw_rectb(x, y, w, h, COL_LINE)
        self._view.draw_text(
            x + (w - CHAR_W * len(text)) // 2, y + (h - TEXT_H) // 2, text
        )

    def _draw_confirm_popup(self):
        """ランク選択のポップアップの上に、リセットの確認（really? と YES・NO）を重ねる"""
        x, y, w, h = CONFIRM_POPUP
        self._view.draw_rect(x, y, w, h, COL_BACKGROUND)
        self._view.draw_rectb(x, y, w, h, COL_LINE)
        text = "really?"
        self._view.draw_text(
            x + (w - CHAR_W * len(text)) // 2, y + CONFIRM_TEXT_Y, text
        )
        self._draw_button(CONFIRM_YES, "YES")
        self._draw_button(CONFIRM_NO, "NO")


class App:
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.init(SCREEN_W, SCREEN_H, title="pyxel car race")
        pyxel.load("images.pyxres")
        pyxel.mouse(True)  # PC でマウスカーソルを表示する（スマホではタップ）
        self._core = GameCore()
        pyxel.run(self.update, self.draw)

    def update(self):
        self._core.update()

    def draw(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.cls(0)
        self._core.draw()


if __name__ == "__main__":
    App()
