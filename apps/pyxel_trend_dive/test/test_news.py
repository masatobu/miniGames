import gzip
import json
import sys
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from src.news import NewsRanking

BASE = "https://data.gdeltproject.org/gdeltv5/weblegacy/ngrams/"
NOW = datetime(2026, 12, 30, 0, 7, 42, tzinfo=timezone.utc)

TOC = gzip.compress(json.dumps({"ID": 1, "lang": "en"}).encode())
NGRAMS = gzip.compress(b"1\tParis summit\t2\n")


class FakeBuffer:
    """JavaScript の ArrayBuffer の代わり"""

    def __init__(self, data):
        self.data = data

    def to_bytes(self):
        return self.data


class FakePromise:
    def __init__(self):
        self.callback = None

    def then(self, callback):
        self.callback = callback


class FakeJs:
    """ブラウザの js モジュールの代わり。取得の関数は Function.new で作る"""

    def __init__(self):
        self.urls = []
        self.requests = []
        self.source = ""
        self.Function = self  # pylint: disable=invalid-name  # js.Function

    def new(self, _argument, source):
        self.source = source
        return self.fetch

    def fetch(self, url):
        self.urls.append(url)
        self.requests.append(FakePromise())
        return self.requests[-1]

    def respond(self, data):
        """最後の要求に応答する。失敗は空のデータになる"""
        self.requests[-1].callback(FakeBuffer(data))


def fake_extractor():
    """固有名詞の抽出の代わり。タイトルの語を、そのまま固有名詞にする"""
    return str.split


class NewsTestCase(unittest.TestCase):
    """js をモックにした取得の準備と操作"""

    def setUp(self):
        self.js = FakeJs()
        patcher = patch.dict(sys.modules, {"js": self.js})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.news = NewsRanking.create(lambda: NOW, budget=0)  # 1 ファイルで超える

    def download(self, toc=TOC, ngrams=NGRAMS):
        self.news.start()
        self.respond_file(toc, ngrams)

    def respond_file(self, toc=TOC, ngrams=NGRAMS):
        """1 分ぶんの TOC と ngrams に応答する"""
        self.js.respond(toc)
        self.js.respond(ngrams)

    def count(self):
        """集計中の画面の 1 フレームと、集計の 1 フレーム"""
        self.news.update()
        self.news.update()


class TestNewsRanking(NewsTestCase):
    def test_the_file_of_five_minutes_ago_is_requested_first(self):
        """公開の遅れを見込んで、5 分前の TOC から取得する"""
        self.news.start()
        self.assertEqual([BASE + "20261230000200.toc.json.gz"], self.js.urls)
        self.assertEqual("loading", self.news.state)

    def test_the_ngrams_of_the_same_minute_follow_the_toc(self):
        """TOC と同じ時刻の ngrams を取得する"""
        self.download()
        self.assertEqual(BASE + "20261230000200.ngrams.txt.gz", self.js.urls[1])

    def test_a_missing_minute_is_skipped_to_the_one_before(self):
        """ファイルの無い時刻は、1 分ずつ遡る"""
        self.news.start()
        self.js.respond(b"")
        self.js.respond(TOC)
        self.js.respond(b"")
        self.assertEqual(BASE + "20261230000000.toc.json.gz", self.js.urls[-1])

    def test_it_gives_up_after_60_minutes(self):
        """60 分遡っても無ければエラー"""
        self.news.start()
        for _ in range(60):
            self.js.respond(b"")
        self.assertEqual(("error", "NO DATA"), (self.news.state, self.news.error))
        self.assertEqual(60, len(self.js.urls))

    def test_older_files_are_added_until_the_budget_is_exceeded(self):
        """受信量の合計が上限を超えるまで、古いファイルを順に足す"""
        size = len(TOC) + len(NGRAMS)
        self.news = NewsRanking.create(lambda: NOW, budget=size)  # ちょうどでは続ける
        self.download()
        self.count()
        self.assertEqual(("loading", size), (self.news.state, self.news.received))
        self.assertEqual(BASE + "20261230000100.toc.json.gz", self.js.urls[-1])
        self.respond_file()
        self.count()
        self.assertEqual(("done", size * 2), (self.news.state, self.news.received))
        # 記事 ID はファイルごとに振られるので、同じ ID でも別の記事として足す
        self.assertEqual({"PARIS": 2, "SUMMIT": 2}, self.news.dictionary)
        self.assertEqual(2, self.news.articles)
        self.assertEqual(("", ""), (self.news.oldest, self.news.newest))  # 日時なし

    def test_the_files_so_far_are_used_after_60_minutes(self):
        """上限に届かなくても、60 分ぶん遡ったら、取得できた分を使う"""
        self.news = NewsRanking.create(lambda: NOW, budget=10**9)
        self.download()
        self.count()
        for _ in range(59):
            self.js.respond(b"")
        self.assertEqual(("done", 1), (self.news.state, self.news.articles))
        self.assertEqual({"PARIS": 1, "SUMMIT": 1}, self.news.dictionary)

    def test_no_more_than_10_files_are_used(self):
        """上限に届かなくても、10 ファイルで止める"""
        self.news = NewsRanking.create(lambda: NOW, budget=10**9)
        self.news.start()
        for _ in range(10):
            self.respond_file()
            self.count()
        self.assertEqual(("done", 10), (self.news.state, self.news.articles))
        self.assertEqual(10 * 2, len(self.js.urls))  # TOC と ngrams の 10 組

    def test_the_first_and_last_dates_of_the_used_articles_are_kept(self):
        """使ったすべてのファイルの英語の記事から、最も古い日時と新しい日時を持つ"""

        def toc(*records):
            lines = [
                json.dumps({"ID": i, "lang": lang, "date": date})
                for i, (lang, date) in enumerate(records, 1)
            ]
            return gzip.compress("\n".join(lines).encode())

        newer = toc(("en", "2026-12-30T00:02:00.000Z"), ("es", "2026-12-31T00:00:00Z"))
        older = toc(("en", "2026-12-29T23:58:00.000Z"), ("en", None))
        self.news = NewsRanking.create(lambda: NOW, budget=len(newer) + len(NGRAMS))
        self.download(toc=newer)
        self.count()
        self.respond_file(toc=older)
        self.count()
        self.assertEqual(
            ("12-29 23:58", "12-30 00:02"), (self.news.oldest, self.news.newest)
        )

    def test_no_english_article_at_all_is_no_data(self):
        toc = gzip.compress(json.dumps({"ID": 1, "lang": "es"}).encode())
        self.news = NewsRanking.create(lambda: NOW, budget=0)
        self.download(toc=toc)
        self.count()
        self.assertEqual(("error", "NO DATA"), (self.news.state, self.news.error))

    def test_the_progress_is_the_received_share_of_the_budget(self):
        """進み具合は、上限に対する受信量の割合（切り捨て、100 まで）"""
        size = len(TOC) + len(NGRAMS)
        self.news = NewsRanking.create(lambda: NOW, budget=size * 3)
        self.assertEqual(0, self.news.progress)
        self.download()
        self.count()
        self.assertEqual(100 // 3, self.news.progress)  # 3 分の 1
        for _ in range(3):
            self.respond_file()
            self.count()
        self.assertEqual(100, self.news.progress)  # 上限を超えても 100

    def test_the_default_budget_is_10_megabytes(self):
        self.assertEqual(10 * 1000 * 1000, NewsRanking.create().budget)

    def test_a_failed_request_never_rejects_in_python(self):
        """失敗は JavaScript 側で受け、Python には空のデータを渡す"""
        self.news.start()
        self.assertIn(".catch(", self.js.source)

    def test_it_is_started_only_once(self):
        self.news.start()
        self.news.start()
        self.assertEqual(1, len(self.js.urls))

    def test_the_words_are_counted_on_the_frame_after_the_download(self):
        """集計中の画面を 1 回描いてから集計する"""
        self.download()
        self.news.update()
        self.assertEqual("counting", self.news.state)
        self.news.update()
        self.assertEqual("done", self.news.state)
        self.assertEqual([("PARIS", 1), ("SUMMIT", 1)], self.news.ranking)
        self.assertEqual(1, self.news.articles)

    def test_the_dictionary_holds_every_word_with_its_article_count(self):
        """辞書は上位 10 語に限らず、全部の語をワードスコアと一緒に持つ"""
        words = [f"word{letter}" for letter in "abcdefghijkl"]  # 12 語 > 上位 10
        rows = f"1\t{' '.join(words)}\t9\n2\tworda\t1\n".encode()
        toc = "\n".join(json.dumps({"ID": i, "lang": "en"}) for i in (1, 2))
        self.download(gzip.compress(toc.encode()), gzip.compress(rows))
        self.news.update()
        self.news.update()
        expected = {word.upper(): 1 for word in words}
        expected["WORDA"] = 2  # 2 つの記事に出る
        self.assertEqual(expected, self.news.dictionary)
        self.assertEqual(10, len(self.news.ranking))

    def test_broken_data_is_a_format_error(self):
        self.download(ngrams=b"<html>")
        self.news.update()
        self.news.update()
        self.assertEqual(("error", "FORMAT"), (self.news.state, self.news.error))

    def test_it_is_unavailable_outside_the_browser(self):
        with patch.dict(sys.modules, {"js": None}):
            self.news.start()
        self.assertEqual("unavailable", self.news.state)


class TitlesTestCase(NewsTestCase):
    """タイトルのあるファイルを取得する操作"""

    def download_titles(self, titles, loader=fake_extractor, ngrams=NGRAMS):
        """タイトルのある 1 ファイルを取得して、辞書ができるまで進める"""
        records = [
            {"ID": i, "lang": "en", "title": title} for i, title in enumerate(titles, 1)
        ]
        toc = "\n".join(json.dumps(record) for record in records)
        self.news = NewsRanking.create(lambda: NOW, budget=0, extractor=loader)
        self.download(toc=gzip.compress(toc.encode()), ngrams=ngrams)
        self.count()

    def finish(self):
        """抽出と照合を、終わるまで進める"""
        for _ in range(100):
            if self.news.state == "done":
                return
            self.news.update()
        self.fail(self.news.state)


class TestProperNounExtraction(TitlesTestCase):
    """タイトルからの固有名詞の抽出"""

    def test_names_are_extracted_after_a_frame_that_shows_the_progress(self):
        """抽出中の画面を 1 回描いてから抽出する"""
        self.download_titles(["Paris Cuba", "Cuba"])
        self.assertEqual("extracting", self.news.state)
        self.news.update()
        self.assertEqual("extracting", self.news.state)
        self.news.update()
        self.assertEqual("linking", self.news.state)
        self.finish()
        self.assertEqual([("CUBA", 2), ("PARIS", 1)], self.news.nodes)
        self.assertEqual(2, self.news.titles)

    def test_every_title_is_used_and_all_names_become_nodes(self):
        titles = [f"Town{chr(65 + i % 26)}{i // 26 * 'x'}" for i in range(40)]
        self.download_titles(titles)
        self.count()  # 表示の 1 フレームと、最初の 25 件
        self.news.update()  # 残りの 15 件
        self.assertEqual(40, self.news.titles)
        self.finish()
        self.assertEqual(40, len(self.news.nodes))

    def test_the_titles_of_every_file_are_used(self):
        old, new = (
            gzip.compress(json.dumps({"ID": 1, "lang": "en", "title": t}).encode())
            for t in ("Cuba", "Paris")
        )
        self.news = NewsRanking.create(
            lambda: NOW, budget=len(new) + len(NGRAMS), extractor=fake_extractor
        )
        self.download(toc=new)
        self.count()
        self.respond_file(toc=old)
        self.count()
        self.count()
        self.finish()
        self.assertEqual([("CUBA", 1), ("PARIS", 1)], self.news.nodes)

    def test_many_titles_are_extracted_over_several_frames_with_the_progress(self):
        """画面が固まらないように、1 フレームで 25 件ずつ抽出する"""
        self.download_titles(["Cuba"] * 60)
        self.count()  # 抽出中の画面の 1 フレームと、最初の 25 件
        self.assertEqual(("extracting", 25 * 100 // 60), self.progress_of_names())
        self.news.update()
        self.assertEqual(("extracting", 50 * 100 // 60), self.progress_of_names())
        self.news.update()
        self.finish()
        self.assertEqual([("CUBA", 60)], self.news.nodes)

    def progress_of_names(self):
        return self.news.state, self.news.name_progress

    def test_a_failure_to_load_the_library_is_an_nltk_error(self):
        def broken():
            raise ImportError("regex")

        self.download_titles(["Cuba"], loader=broken)
        with patch("builtins.print"):  # 原因はブラウザのコンソールに出る
            self.count()
        self.assertEqual(("error", "NLTK"), (self.news.state, self.news.error))


class LinkingTestCase(TitlesTestCase):
    """照合を始める準備"""

    ROWS = [f"{i}\tCuba and Paris talk\t1" for i in (1, 2, 3, 4)]

    def start_linking(self, rows):
        ngrams = gzip.compress("\n".join(rows).encode())
        self.download_titles(["Cuba", "Paris"] * 2, ngrams=ngrams)  # 英語の記事は 4 件
        self.count()  # 抽出中の画面と抽出
        self.assertEqual("linking", self.news.state)


class TestLinking(LinkingTestCase):
    """本文との照合と、エッジの集計"""

    def test_the_names_in_the_same_article_become_edges(self):
        self.start_linking(self.ROWS)
        self.finish()
        self.assertEqual([("CUBA", "PARIS", 4)], self.news.edges)

    def test_only_english_articles_are_linked(self):
        rows = self.ROWS[:3] + ["9\tCuba and Paris\t1", "broken"]  # 英語の記事は 3 件
        self.start_linking(rows)
        self.finish()
        self.assertEqual([], self.news.edges)

    def test_the_lines_are_matched_over_several_frames_with_the_progress(self):
        """画面が固まらないように、1 フレームで LINE_BATCH 行ずつ照合する"""
        rows = self.ROWS  # 4 行
        with patch("src.news.LINE_BATCH", 1):
            self.start_linking(rows)
            self.assertEqual(0, self.news.link_progress)
            self.news.update()  # 照合中の画面の 1 フレーム
            self.assertEqual(0, self.news.link_progress)
            for done in (1, 2, 3):
                self.news.update()
                self.assertEqual(
                    ("linking", done * 100 // len(rows)),
                    (self.news.state, self.news.link_progress),
                )
            self.news.update()
        self.finish()
        self.assertEqual([("CUBA", "PARIS", 4)], self.news.edges)

    def test_20000_lines_are_matched_in_one_frame(self):
        """待ち時間はフレーム数で決まるので、1 フレームで 20000 行まで進める"""
        self.start_linking(self.ROWS + ["broken"] * (20000 - len(self.ROWS) + 1))
        self.count()  # 照合中の画面の 1 フレームと、20000 行の照合
        lines = 20000 + 1  # 末尾の 1 行が次のフレームに残る
        self.assertEqual(
            ("linking", 20000 * 100 // lines),
            (self.news.state, self.news.link_progress),
        )

    def test_the_same_id_in_another_file_is_another_article(self):
        toc = "\n".join(
            json.dumps({"ID": i, "lang": "en", "title": t})
            for i, t in ((1, "Cuba"), (2, "Paris"))
        )
        rows = "\n".join(self.ROWS[:2])  # 1 ファイルに 2 記事
        files = gzip.compress(toc.encode()), gzip.compress(rows.encode())
        budget = len(files[0]) + len(files[1])  # 2 ファイル目で超える
        self.news = NewsRanking.create(
            lambda: NOW, budget=budget, extractor=fake_extractor
        )
        self.download(*files)
        self.count()
        self.respond_file(*files)
        self.count()
        self.finish()
        self.assertEqual([("CUBA", "PARIS", 4)], self.news.edges)


class TestMapping(LinkingTestCase):
    """エッジができた後の、ノードの配置"""

    def start_mapping(self, rows):
        self.start_linking(rows)
        self.count()  # 照合中の画面の 1 フレームと照合
        self.assertEqual("mapping", self.news.state)

    def test_the_nodes_on_edges_are_placed_before_the_start(self):
        self.start_mapping(self.ROWS)
        self.assertEqual(0, self.news.map_progress)
        self.finish()
        self.assertEqual({"CUBA", "PARIS"}, set(self.news.positions))

    def test_the_layout_advances_over_several_frames_with_the_progress(self):
        """画面が固まらないように、1 フレームで MAP_BATCH 回ずつ反復する"""
        self.start_mapping(self.ROWS)
        self.news.update()  # 配置中の画面の 1 フレーム
        self.assertEqual(0, self.news.map_progress)
        self.news.update()
        first = self.news.map_progress
        self.news.update()
        self.assertEqual("mapping", self.news.state)
        self.assertLess(0, first)
        self.assertLess(first, self.news.map_progress)
        self.assertEqual({}, self.news.positions)  # 完成するまで出さない

    def test_without_edges_the_map_is_empty(self):
        self.start_mapping(self.ROWS[:1])  # 1 記事だけではエッジにならない
        self.finish()
        self.assertEqual(([], {}), (self.news.edges, self.news.positions))


if __name__ == "__main__":
    unittest.main()
