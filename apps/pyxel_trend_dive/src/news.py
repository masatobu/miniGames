"""GDELT Web NGrams を新しい順に取得して、固有名詞のネットワークを作る（ブラウザ版だけ）"""

from collections import Counter
from datetime import datetime, timedelta, timezone

try:
    import nlp  # パッケージ版
    from cooccurrence import Cooccurrence
    from layout import ForceLayout
    from ranking import (
        english_article_ids,
        english_dates,
        english_titles,
        ngram_lines,
        rank_words,
        sort_words,
    )
except ImportError:
    from src import nlp
    from src.cooccurrence import Cooccurrence
    from src.layout import ForceLayout
    from src.ranking import (
        english_article_ids,
        english_dates,
        english_titles,
        ngram_lines,
        rank_words,
        sort_words,
    )

FILE_URL = "https://data.gdeltproject.org/gdeltv5/weblegacy/ngrams/{}00.{}"
DELAY_MINUTES = 5  # ファイルは数分遅れて公開される
MAX_ATTEMPTS = 60  # 1 分ずつ遡る範囲。ファイルの無い時刻もある
DOWNLOAD_BUDGET = 10 * 1000 * 1000  # 受信量（圧縮）がこれを超えたら止める
MAX_FILES = 10  # 受信量が増えないときの予防の上限
RANKING_SIZE = 10
TITLE_BATCH = 25  # 1 フレームで固有名詞を抽出するタイトルの数
LINE_BATCH = 20000  # 1 フレームで照合する本文の行数（待ち時間はフレーム数で決まる）
MAP_BATCH = 10  # 1 フレームで進める配置の反復の回数
# 失敗は JavaScript 側で空のデータにする。Python に拒否が渡ると、
# 値の種類によっては Pyodide が例外を出し、失敗の処理が呼ばれない
FETCH_SOURCE = (
    "return fetch(url)"
    ".then(r => r.ok ? r.arrayBuffer() : new ArrayBuffer(0))"
    ".catch(e => { console.warn(url, String(e)); return new ArrayBuffer(0); });"
)


class NewsRanking:
    """起動時に 1 回だけデータを取得して、辞書と固有名詞のネットワークを作る。

    新しいファイルから順に、受信量の合計が budget を超えるまで遡る（上限あり）。
    start() はすぐに戻る。呼び出し側は毎フレーム update() を呼び、state を読む。
    state: "idle" / "loading" / "counting" / "extracting" / "linking"
           / "mapping" / "done" / "error"
           / "unavailable"
    error: "NO DATA" / "FORMAT" / "NLTK"
    extractor は、固有名詞の抽出関数を返す関数（同梱した NLTK の読み込み）。
    """

    def __init__(self, clock, budget, extractor):
        self._clock = clock
        self._extractor = extractor
        self._titles = []  # 取得したすべてのファイルのタイトル
        self._extract_title = None  # 読み込んだ抽出関数
        self._found = []  # 抽出を終えたタイトルごとの固有名詞
        self._bodies = []  # ファイルごとの (圧縮した ngrams, 英語の記事の ID)
        self._graph = None  # 本文と照合して、共起を数えるもの
        self._lines = []  # 照合中のファイルの行
        self._position = 0  # 照合中のファイルで、次に読む行
        self._linked = 0  # 照合を終えたファイルの数
        self._layout = None  # ノードの配置を進めるもの
        self._fetch = None
        self._minute = None
        self._attempt = 0
        self._toc = b""
        self._ngrams = b""
        self._counts = Counter()  # 語 -> 語を含む記事の数
        self._dates = []  # 使った記事の中の、最も古い日時と新しい日時
        self._shown = False
        self._files = 0  # 数え終えたファイルの数
        self.budget = budget
        self.received = 0  # 使ったファイルの受信量（バイト）
        self.state = "idle"
        self.dictionary = {}  # 語 -> ワードスコア（語を含む記事の数）
        self.ranking = []
        self.nodes = []  # [(固有名詞, タイトルに出た記事数)]
        self.edges = []  # [(固有名詞, 固有名詞, 共起記事数)]
        self.positions = {}  # エッジのある固有名詞 -> (x, y)
        self.titles = 0  # 固有名詞を抽出したタイトルの数
        self.articles = 0
        self.oldest = ""  # 使った記事の最も古い日時（UTC）
        self.newest = ""
        self.error = None

    @classmethod
    def create(cls, clock=None, budget=DOWNLOAD_BUDGET, extractor=nlp.load):
        return cls(clock or (lambda: datetime.now(timezone.utc)), budget, extractor)

    @property
    def name_progress(self):
        """固有名詞の抽出の進み具合（%）"""
        if not self._titles:
            return 0
        return len(self._found) * 100 // len(self._titles)

    @property
    def link_progress(self):
        """本文との照合の進み具合（%）。ファイルごとの行の割合を平均する"""
        if not self._bodies:
            return 0
        current = self._position * 100 // len(self._lines) if self._lines else 0
        return (self._linked * 100 + current) // len(self._bodies)

    @property
    def map_progress(self):
        """配置の進み具合（%）"""
        return self._layout.progress if self._layout else 0

    @property
    def progress(self):
        """取得の進み具合（%）。上限に対する、数え終えたファイルの受信量の割合"""
        if self.received >= self.budget:
            return 100
        return self.received * 100 // self.budget

    def start(self):
        if self.state != "idle":
            return
        try:
            import js  # pylint: disable=C0415  # ブラウザ版の Pyxel だけにある
        except ImportError:
            self.state = "unavailable"
            return
        self._fetch = js.Function.new("url", FETCH_SOURCE)
        self._minute = self._clock() - timedelta(minutes=DELAY_MINUTES)
        self.state = "loading"
        self._request_toc()

    def update(self):
        """受信後の集計と抽出と照合と配置。処理中の画面が出るように、1 フレーム待つ"""
        steps = {
            "counting": self._count,
            "extracting": self._extract,
            "linking": self._link,
            "mapping": self._map,
        }
        if self.state not in steps:
            return
        if not self._shown:
            self._shown = True
            return
        self._shown = False
        steps[self.state]()

    def _count(self):
        """受信した 1 ファイルを数えて、次のファイルを取るか、まとめに進む"""
        try:
            self._count_file()
        except ValueError:
            self._fail("FORMAT")
            return
        if self.received > self.budget or self._files >= MAX_FILES:
            self._finish()
            return
        self.state = "loading"
        self._try_earlier()

    def _count_file(self):
        """1 ファイルを数えて足す。記事 ID はファイルごとに振られている"""
        ids = english_article_ids(self._toc)
        self._titles += english_titles(self._toc)
        self._counts.update(dict(rank_words(self._ngrams, ids, None)))
        self.received += len(self._toc) + len(self._ngrams)
        self.articles += len(ids)
        self._bodies.append((self._ngrams, {str(i) for i in ids}))
        self._files += 1
        dates = self._dates + english_dates(self._toc)
        self._dates = [min(dates), max(dates)] if dates else []
        self._toc = self._ngrams = b""

    def _finish(self):
        if not self.articles:
            self._fail("NO DATA")
            return
        words = sort_words(self._counts)
        self.dictionary = dict(words)
        self.ranking = words[:RANKING_SIZE]
        if self._dates:  # "2026-12-30T02:02..." を "12-30 02:02" にする
            self.oldest, self.newest = (d[5:16].replace("T", " ") for d in self._dates)
        self.state = "extracting" if self._titles else "done"

    def _extract(self):
        """タイトルを TITLE_BATCH 件ずつ抽出する。画面が固まらないようにする"""
        try:
            if self._extract_title is None:
                self._extract_title = self._extractor()
            done = len(self._found)
            batch = self._titles[done : done + TITLE_BATCH]
            self._found += [self._extract_title(title) for title in batch]
        # NLTK の読み込みと抽出の失敗は種類が決まらない。画面に出して開始しない
        except Exception as error:  # pylint: disable=W0718
            print(f"NLTK: {error!r}")
            self._fail("NLTK")
            return
        if len(self._found) < len(self._titles):
            self._shown = True  # 続きは、次のフレームからすぐに進める
            return
        self._graph = Cooccurrence(self._found)
        self.titles = len(self._titles)
        self._titles, self._found = [], []
        self.state = "linking"

    def _link(self):
        """本文を LINE_BATCH 行ずつ照合する。全部終えたら、ネットワークを確定する"""
        ngrams, ids = self._bodies[self._linked]
        if not self._lines:
            self._lines = ngram_lines(ngrams)
        end = self._position + LINE_BATCH
        for line in self._lines[self._position : end]:
            columns = line.split("\t")
            if len(columns) == 3 and columns[0] in ids:
                # 記事 ID はファイルごとに振られるので、ファイルの番号と組にする
                self._graph.add((self._linked, columns[0]), columns[1])
        self._position = end
        if end >= len(self._lines):
            self._lines, self._position = [], 0
            self._linked += 1
        if self._linked < len(self._bodies):
            self._shown = True  # 続きは、次のフレームからすぐに進める
            return
        self.nodes = self._graph.nodes
        self.edges = self._graph.edges()
        self._bodies, self._graph, self._linked = [], None, 0
        self._layout = ForceLayout(self.edges)
        self.state = "mapping"

    def _map(self):
        """配置を MAP_BATCH 回ずつ進める。画面が固まらないようにする"""
        self._layout.step(MAP_BATCH)
        if not self._layout.done:
            self._shown = True  # 続きは、次のフレームからすぐに進める
            return
        self.positions = self._layout.positions
        self.state = "done"

    def _download(self, extension, callback):
        url = FILE_URL.format(self._minute.strftime("%Y%m%d%H%M"), extension)
        self._fetch(url).then(lambda buffer: callback(buffer.to_bytes()))

    def _request_toc(self):
        self._attempt += 1
        self._download("toc.json.gz", self._on_toc)

    def _on_toc(self, data):
        if not data:
            self._try_earlier()
            return
        self._toc = data
        self._download("ngrams.txt.gz", self._on_ngrams)

    def _on_ngrams(self, data):
        if not data:
            self._try_earlier()
            return
        self._ngrams = data
        self.state = "counting"

    def _try_earlier(self):
        if self._attempt >= MAX_ATTEMPTS:
            self._finish()
            return
        self._minute -= timedelta(minutes=1)
        self._request_toc()

    def _fail(self, error):
        self.error = error
        self.state = "error"
