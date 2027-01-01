import gzip
import json
import unittest

from src.ranking import english_article_ids, english_titles, rank_words


def toc(*records):
    return gzip.compress("\n".join(json.dumps(r) for r in records).encode())


def ngrams(*rows):
    return gzip.compress("\n".join(f"{i}\t{p}\t{c}" for i, p, c in rows).encode())


class TestEnglishArticleIds(unittest.TestCase):
    def test_only_the_english_articles_are_chosen(self):
        """TOC の言語が英語の記事 ID を選ぶ"""
        data = toc(
            {"ID": 1, "lang": "en"}, {"ID": 2, "lang": "es"}, {"ID": 3, "lang": "en"}
        )
        self.assertEqual({1, 3}, english_article_ids(data))

    def test_broken_data_is_an_error(self):
        """gzip でない、または形の違うデータは ValueError"""
        for data in (b"<html>", gzip.compress(b"not json"), gzip.compress(b"[1]")):
            with self.subTest(data=data), self.assertRaises(ValueError):
                english_article_ids(data)


class TestRankWords(unittest.TestCase):
    def test_words_are_counted_by_articles_not_occurrences(self):
        """同じ記事に何度出ても 1 件。件数の多い順、同数は語の順"""
        data = ngrams(
            (1, "climate climate summit opens", 9),
            (1, "the climate summit today", 1),
            (2, "Climate talks in Paris", 1),
            (3, "Paris summit ends early", 1),
        )
        self.assertEqual(
            [("CLIMATE", 2), ("PARIS", 2), ("SUMMIT", 2)],
            rank_words(data, {1, 2, 3}, 3),
        )

    def test_other_articles_are_ignored(self):
        """対象でない記事の語は数えない"""
        data = ngrams((1, "Paris", 1), (2, "Madrid", 1))
        self.assertEqual([("PARIS", 1)], rank_words(data, {1}, 10))

    def test_common_words_numbers_and_symbols_are_not_ranked(self):
        """よくある語、数字を含む語、記号、短い語は除く。前後の記号と 's は外す"""
        data = ngrams((1, "The said Dec 2026 — of , (Paris's) “China” 5th UK café", 1))
        self.assertEqual([("CHINA", 1), ("PARIS", 1)], rank_words(data, {1}, 10))

    def test_a_broken_line_is_skipped(self):
        """列の足りない行は読み飛ばす"""
        data = gzip.compress(b"broken\n1\tParis\t1\n")
        self.assertEqual([("PARIS", 1)], rank_words(data, {1}, 10))

    def test_data_that_is_not_gzip_is_an_error(self):
        with self.assertRaises(ValueError):
            rank_words(b"<html>", {1}, 10)


class TestEnglishTitles(unittest.TestCase):
    def test_returns_every_title_of_english_articles(self):
        records = [
            {"ID": 1, "lang": "es", "title": "Hola"},
            {"ID": 2, "lang": "en", "title": "First"},
            {"ID": 3, "lang": "en"},
            {"ID": 4, "lang": "en", "title": "Second"},
            {"ID": 5, "lang": "en", "title": "Third"},
        ]
        data = gzip.compress("\n".join(json.dumps(r) for r in records).encode())

        self.assertEqual(["First", "Second", "Third"], english_titles(data))


if __name__ == "__main__":
    unittest.main()
