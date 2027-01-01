# title: pyxel trend dive
# author: masatobu

from abc import ABC, abstractmethod

try:
    from field_of_view import (  # パッケージ版は src/ が起点
        INVALID,
        OPEN,
        OTHER,
        RETURN,
        cut_at_frame,
        look,
        neighbors,
        start_node,
    )
    from news import NewsRanking
    from play import Play, choose_goal, nearest, reachable
    from scroll import Scroll
except ImportError:
    from src.field_of_view import (
        INVALID,
        OPEN,
        OTHER,
        RETURN,
        cut_at_frame,
        look,
        neighbors,
        start_node,
    )
    from src.news import NewsRanking
    from src.play import Play, choose_goal, nearest, reachable
    from src.scroll import Scroll

SCREEN_WIDTH = 150
SCREEN_HEIGHT = 200
CHAR_WIDTH = 4  # Pyxel 標準フォントの 1 文字の幅

LEFT = 8
TITLE_TOP = 60
STATUS_TOP = 120  # タイトル画面の状態
# 開始画面のボタン (x, y, 幅, 高さ)。重ねず、間を空ける
GAME_BUTTON = (39, 104, 72, 14)
BROWSE_BUTTON = (39, 122, 72, 14)
BUTTON_TEXT_TOP = 4  # ボタンの枠の上端から文字まで
DATA_TOP, DATA_LINE_STEP = 150, 10  # ボタンの下の、期間とノード数
FETCH_ERRORS = ("NO DATA", "FORMAT")  # 1 回だけ取り直す、データ取得の失敗
# クリア、ゲームオーバー、全ノード到達のポップアップ (x, y, 幅, 高さ)。現在地とその名前より下に置く
POPUP = (33, 128, 84, 36)
POPUP_TEXT_TOP, POPUP_LINE_STEP = 136, 14
BACK_COLOR = 0
CENTER_X, CENTER_Y = SCREEN_WIDTH // 2, 106  # 現在地を置く位置
# 視界の枠の、中心からの幅と高さの半分（配置の座標 1 = 1 画素）
VIEW_HALF_WIDTH, VIEW_HALF_HEIGHT = 71, 84
NODE_RADIUS = 2
NAME_LIMIT = 8  # ノードの下に出す名前の文字数
TEXT_COLOR = 7
START_COLOR = 10  # モードのボタンは黄色で目立たせる
DATA_COLOR = 5  # 開始画面の期間とノード数は、控えめな青
LINE_COLOR = 1  # 現在地以外のエッジは暗くする
INVALID_LINE_COLOR = 2  # 無効な道。移動できる道より目立たせない
CURRENT_LINE_COLOR = 12
RETURN_LINE_COLOR = 14  # 移動済みの語へ戻れる道は、薄い赤
FRAME_COLOR = 5
MARK_COLOR = 10  # 現在地の出口の ?（移動先の候補）
VISITED_MARK_COLOR = 11  # 行き先が移動済みの ? は緑
MARK_INSET = 4  # ? を枠の内側に置く幅
OTHER_COLOR = 13  # 現在地とつながっていない語は灰色
NODE_COLOR = 10
CURRENT_COLOR = 8
VISITED_COLOR = 3  # 移動済みの語
TAP_RADIUS = 10  # 移動先を選べる、中心からの距離
# NOW と GOAL の行の、見出しを含めた文字数（画面の幅に収まる数）
STATUS_LIMIT = (SCREEN_WIDTH - LEFT) // CHAR_WIDTH


def to_screen(offset):
    """現在地を原点にした座標を、画面の座標にする"""
    return round(CENTER_X + offset[0]), round(CENTER_Y + offset[1])


def inside_frame(x, y):
    """枠の上の点を、枠の少し内側に寄せる"""
    width = VIEW_HALF_WIDTH - MARK_INSET
    height = VIEW_HALF_HEIGHT - MARK_INSET
    return (
        min(max(x, CENTER_X - width), CENTER_X + width),
        min(max(y, CENTER_Y - height), CENTER_Y + height),
    )


def inside(rect, point):
    """point が rect (x, y, 幅, 高さ) の中にあるか"""
    x, y, width, height = rect
    return x <= point[0] < x + width and y <= point[1] < y + height


class IView(ABC):
    @abstractmethod
    def draw_text(self, x, y, text):
        pass

    @abstractmethod
    def draw_start_text(self, x, y, text):
        """開始画面のボタンの文字"""

    @abstractmethod
    def draw_button(self, x, y, width, height):
        """開始画面のボタンの枠"""

    @abstractmethod
    def draw_data_text(self, x, y, text):
        """開始画面の期間とノード数"""

    @abstractmethod
    def draw_line(self, x1, y1, x2, y2):
        pass

    @abstractmethod
    def draw_current_line(self, x1, y1, x2, y2):
        """現在地から出るエッジの線"""

    @abstractmethod
    def draw_invalid_line(self, x1, y1, x2, y2):
        """移動済みの語につながる、無効な道の線"""

    @abstractmethod
    def draw_return_line(self, x1, y1, x2, y2):
        """移動済みの語へ戻れる道の線"""

    @abstractmethod
    def draw_frame(self, x, y, width, height):
        """視界の枠"""

    @abstractmethod
    def draw_popup(self, x, y, width, height):
        """マップの上に重ねる、塗りつぶした枠"""

    @abstractmethod
    def draw_mark(self, x, y, *, visited=False):
        """(x, y) を中心にした、現在地の出口の ?。visited は行き先が移動済み"""

    @abstractmethod
    def draw_other(self, x, y, radius):
        """現在地とつながっていないノードの円"""

    @abstractmethod
    def draw_faded_text(self, x, y, text):
        """現在地とつながっていない語の名前"""

    @abstractmethod
    def draw_circle(self, x, y, radius):
        """塗りつぶした円"""

    @abstractmethod
    def draw_current(self, x, y, radius):
        """現在地の円"""

    @abstractmethod
    def draw_visited(self, x, y, radius):
        """移動済みのノードの円"""

    @abstractmethod
    def draw_visited_text(self, x, y, text):
        """移動済みの語の名前"""

    @abstractmethod
    def is_clicked(self):
        """このフレームで、クリックまたはタップされたか"""

    @abstractmethod
    def pointer(self):
        """クリックまたはタップした位置 (x, y)"""

    @classmethod
    def create(cls):
        return cls()


class PyxelView(IView):
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        self.pyxel = pyxel

    def draw_text(self, x, y, text):
        self.pyxel.text(x, y, text, TEXT_COLOR)

    def draw_start_text(self, x, y, text):
        self.pyxel.text(x, y, text, START_COLOR)

    def draw_button(self, x, y, width, height):
        self.pyxel.rectb(x, y, width, height, START_COLOR)

    def draw_data_text(self, x, y, text):
        self.pyxel.text(x, y, text, DATA_COLOR)

    def draw_line(self, x1, y1, x2, y2):
        self.pyxel.line(x1, y1, x2, y2, LINE_COLOR)

    def draw_current_line(self, x1, y1, x2, y2):
        self.pyxel.line(x1, y1, x2, y2, CURRENT_LINE_COLOR)

    def draw_invalid_line(self, x1, y1, x2, y2):
        self.pyxel.line(x1, y1, x2, y2, INVALID_LINE_COLOR)

    def draw_return_line(self, x1, y1, x2, y2):
        self.pyxel.line(x1, y1, x2, y2, RETURN_LINE_COLOR)

    def draw_frame(self, x, y, width, height):
        self.pyxel.rectb(x, y, width, height, FRAME_COLOR)

    def draw_popup(self, x, y, width, height):
        self.pyxel.rect(x, y, width, height, BACK_COLOR)
        self.pyxel.rectb(x, y, width, height, TEXT_COLOR)

    def draw_mark(self, x, y, *, visited=False):
        color = VISITED_MARK_COLOR if visited else MARK_COLOR
        self.pyxel.text(x - CHAR_WIDTH // 2, y - 3, "?", color)

    def draw_other(self, x, y, radius):
        self.pyxel.circ(x, y, radius, OTHER_COLOR)

    def draw_faded_text(self, x, y, text):
        self.pyxel.text(x, y, text, OTHER_COLOR)

    def draw_circle(self, x, y, radius):
        self.pyxel.circ(x, y, radius, NODE_COLOR)

    def draw_current(self, x, y, radius):
        self.pyxel.circ(x, y, radius, CURRENT_COLOR)

    def draw_visited(self, x, y, radius):
        self.pyxel.circ(x, y, radius, VISITED_COLOR)

    def draw_visited_text(self, x, y, text):
        self.pyxel.text(x, y, text, VISITED_COLOR)

    def is_clicked(self):
        return self.pyxel.btnp(self.pyxel.MOUSE_BUTTON_LEFT)  # タップも左ボタン

    def pointer(self):
        return self.pyxel.mouse_x, self.pyxel.mouse_y


class GameCore:
    def __init__(self):
        self._view = PyxelView.create()
        self._news = NewsRanking.create()
        self._retried = False  # 取得を取り直したか
        self._play = None  # 開始してから作る
        self._scroll = None  # 移動中のスクロール
        self._drawn = {}  # 描画対象の語の座標。開始時に決める

    def update(self):
        if self._is_ended():
            if self._view.is_clicked():
                self._play = None  # 開始画面に戻る。取得したデータとマップは残す
            return
        if self._scroll is not None:
            self._advance_scroll()  # 移動中は、クリックを受け付けない
            return
        if self._play is not None:
            self._choose_move()
            return  # 開始後は通信しない
        # 取得を進める前に調べて、ボタンを描く前のクリックでは始めない
        if self._is_ready() and self._view.is_clicked():
            self._choose_mode()
            return
        self._news.start()  # 2 回目以降は取得側が無視する
        self._news.update()
        self._retry_once()

    def _retry_once(self):
        """データの取得に失敗したら、1 回だけ取り直す"""
        if self._fetch_failed() and not self._retried:
            self._retried = True
            self._news = NewsRanking.create()  # 途中の結果を持ち越さない

    def _fetch_failed(self):
        return self._news.state == "error" and self._news.error in FETCH_ERRORS

    def _choose_mode(self):
        """クリックしたボタンのモードで始める。ボタンの外では始めない"""
        point = self._view.pointer()
        if inside(GAME_BUTTON, point):
            self._start(browse=False)
        elif inside(BROWSE_BUTTON, point):
            self._start(browse=True)

    def _start(self, *, browse):
        """閲覧モードは、ゴールの語を決めない"""
        start = start_node(self._news.nodes, self._news.edges)
        goal = None
        if not browse:
            goal = choose_goal(start, self._news.nodes, self._news.edges)
        self._play = Play(start, self._news.edges, goal)
        # スタート地点と届く語だけを描く。両端が外のエッジは look が捨てる
        shown = reachable(self._news.edges, start) | {start}
        self._drawn = {
            word: at for word, at in self._news.positions.items() if word in shown
        }

    def _is_ended(self):
        """クリア、ゲームオーバー、全ノード到達で、プレイが終わったか"""
        return self._play is not None and (
            self._play.is_clear() or self._play.is_over() or self._play.is_complete()
        )

    def _advance_scroll(self):
        """スクロールを進めて、着いたら移動する（クリアとゲームオーバーは着いた後に決まる）"""
        if self._scroll.advance():
            self._play.move(self._scroll.word)
            self._scroll = None

    def _choose_move(self):
        """クリックした移動先の候補へ、スクロールを始める"""
        if not self._view.is_clicked():
            return
        word = nearest(self._targets(), self._view.pointer(), TAP_RADIUS)
        if word is not None:
            positions = self._news.positions
            self._scroll = Scroll(word, positions[self._play.current], positions[word])

    def _targets(self):
        """移動先の候補を選ぶ位置 {語: 画面の座標}。視界の外は「?」の位置"""
        positions = self._news.positions
        center_x, center_y = positions[self._play.current]
        candidates = self._play.candidates()
        targets = {}
        for word in (word for edge in self._news.edges for word in edge[:2]):
            if word not in candidates:
                continue
            x, y = positions[word][0] - center_x, positions[word][1] - center_y
            if abs(x) <= VIEW_HALF_WIDTH and abs(y) <= VIEW_HALF_HEIGHT:
                targets[word] = to_screen((x, y))
            else:
                edge = cut_at_frame((0, 0), (x, y), VIEW_HALF_WIDTH, VIEW_HALF_HEIGHT)
                targets[word] = inside_frame(*to_screen(edge))
        return targets

    def draw(self):
        if self._play is not None:
            self._draw_network()
            if self._is_ended():
                self._draw_result()
        else:
            self._draw_centered(TITLE_TOP, "PYXEL TREND DIVE")
            if self._is_ready():
                self._draw_buttons()
                self._draw_data_info()
            else:
                self._draw_centered(STATUS_TOP, self._status_text())

    def _is_ready(self):
        """マップができて、始められるか"""
        return self._news.state == "done" and bool(self._news.edges)

    def _draw_buttons(self):
        for rect, text in ((GAME_BUTTON, "GAME MODE"), (BROWSE_BUTTON, "BROWSE MODE")):
            self._view.draw_button(*rect)
            top = rect[1] + BUTTON_TEXT_TOP
            self._draw_centered(top, text, self._view.draw_start_text)

    def _draw_data_info(self):
        """作成データの期間（UTC）と、マップに配置したノード数"""
        news = self._news
        period = f"{news.oldest} - {news.newest} UTC" if news.oldest else "DATE UNKNOWN"
        for line, text in enumerate((period, f"NODES: {len(news.positions)}")):
            y = DATA_TOP + line * DATA_LINE_STEP
            self._draw_centered(y, text, self._view.draw_data_text)

    def _draw_result(self):
        """最後の位置のマップの上に、終わり方のポップアップを重ねる"""
        self._view.draw_popup(*POPUP)
        if self._play.is_complete():
            title = "ALL WORDS REACHED"
        else:
            title = "GAME CLEAR" if self._play.is_clear() else "GAME OVER"
        for line, text in enumerate((title, "CLICK TO TITLE")):
            self._draw_centered(POPUP_TEXT_TOP + line * POPUP_LINE_STEP, text)

    def _draw_centered(self, y, text, draw_text=None):
        """画面の中央にそろえて描く。draw_text を省くと白"""
        draw_text = draw_text or self._view.draw_text
        draw_text((SCREEN_WIDTH - len(text) * CHAR_WIDTH) // 2, y, text)

    def _status_text(self):
        news = self._news
        if self._fetch_failed():
            # 取り直す前の失敗は見せず、取得中のままにする
            return "LOAD FAILED" if self._retried else "DOWNLOADING... 0%"
        if news.state == "done" and not news.edges:
            return "NO DATA"  # 遊べるマップが無い。取り直さない
        texts = {
            "counting": "BUILDING DICTIONARY...",
            "extracting": f"FINDING NAMES... {news.name_progress}%",
            "linking": f"LINKING... {news.link_progress}%",
            "mapping": f"MAPPING... {news.map_progress}%",
            "error": f"ERROR: {news.error}",
            "unavailable": "NEWS: BROWSER VERSION ONLY",
        }
        return texts.get(news.state, f"DOWNLOADING... {news.progress}%")

    def _draw_network(self):
        """現在地とゴールの語（閲覧モードは到達数）の見出しと、視界を描く"""
        current = self._play.current
        second = f"GOAL: {self._play.goal}"
        if self._play.goal is None:
            second = f"REACHED: {len(self._play.visited)}/{len(self._drawn)}"
        for y, text in ((4, f"NOW: {current}"), (12, second)):
            self._view.draw_text(LEFT, y, text[:STATUS_LIMIT])
        self._draw_view(current)

    def _draw_view(self, current):
        """枠、線、出口の目印、円、名前の順に描く（現在地につながるものを上に重ねる）"""
        view = look(
            self._drawn,
            self._news.edges,
            current,
            VIEW_HALF_WIDTH,
            VIEW_HALF_HEIGHT,
            center=self._scroll and self._scroll.center,
            visited=self._play.visited,
            browse=self._play.goal is None,
        )
        self._view.draw_frame(
            CENTER_X - VIEW_HALF_WIDTH,
            CENTER_Y - VIEW_HALF_HEIGHT,
            VIEW_HALF_WIDTH * 2 + 1,
            VIEW_HALF_HEIGHT * 2 + 1,
        )
        self._draw_edges(view)
        if self._scroll is None:  # 移動中は選べないので、? を出さない
            self._draw_marks(view)
        points = {word: to_screen(offset) for word, offset in view.points.items()}
        self._draw_nodes(current, points)

    def _draw_marks(self, view):
        """視界の外の移動先の候補に ? を描く"""
        for word, point in self._targets().items():
            if word not in view.points:
                visited = word in self._play.visited
                self._view.draw_mark(*point, visited=visited)

    def _draw_nodes(self, current, points):
        """灰色、移動済み、現在地とつながる語の順に描いて、後のものを上に重ねる"""
        linked = neighbors(self._news.edges, current) | {current}
        visited = self._play.visited - {current}
        others, passed, near = {}, {}, {}
        for word, point in points.items():
            group = passed if word in visited else near if word in linked else others
            group[word] = point
        for point in others.values():
            self._view.draw_other(*point, NODE_RADIUS)
        for point in passed.values():
            self._view.draw_visited(*point, NODE_RADIUS)
        for word, point in near.items():
            draw = (
                self._view.draw_current if word == current else self._view.draw_circle
            )
            draw(*point, NODE_RADIUS)
        for group, draw_text in (
            (others, self._view.draw_faded_text),
            (passed, self._view.draw_visited_text),
            (near, self._view.draw_text),
        ):
            for word, (x, y) in group.items():
                self._draw_name(draw_text, word[:NAME_LIMIT], x, y)

    def _draw_edges(self, view):
        """無効な道、暗い線、戻れる道、明るい線の順に描く"""
        lines = view.lines + view.exits
        for kind, draw in (
            (INVALID, self._view.draw_invalid_line),
            (OTHER, self._view.draw_line),
            (RETURN, self._view.draw_return_line),
            (OPEN, self._view.draw_current_line),
        ):
            for start, end, road in lines:
                if road == kind:
                    draw(*to_screen(start), *to_screen(end))

    def _draw_name(self, draw_text, name, x, y):
        """ノードの下に中央ぞろえで描く。画面の左右からは、はみ出さない"""
        width = len(name) * CHAR_WIDTH
        left = min(max(x - width // 2, 0), SCREEN_WIDTH - width)
        draw_text(left, y + NODE_RADIUS * 2, name)


class App:
    def __init__(self):
        import pyxel  # pylint: disable=W0621, C0415

        pyxel.init(SCREEN_WIDTH, SCREEN_HEIGHT, title="pyxel trend dive")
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
