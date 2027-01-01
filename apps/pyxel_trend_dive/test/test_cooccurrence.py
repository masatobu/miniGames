"""固有名詞の共起から、ノードとエッジを作る"""

import unittest

from src.cooccurrence import EDGE_LIMIT, NODE_LIMIT, Cooccurrence


def graph(found_per_title, *articles):
    """記事ごとの本文のフレーズを渡した状態のグラフ"""
    cooccurrence = Cooccurrence(found_per_title)
    for article, phrases in enumerate(articles):
        for phrase in phrases:
            cooccurrence.add(article, phrase)
    return cooccurrence


class TestNodes(unittest.TestCase):
    def test_the_nodes_are_the_names_in_the_most_titles(self):
        """タイトル数の多い順（同数は語の順）の上位だけをノードにする"""
        names = [
            f"Town{chr(65 + i // 26)}{chr(65 + i % 26)}" for i in range(NODE_LIMIT)
        ]
        nodes = Cooccurrence([names + ["Zed"], ["Cuba"], ["Cuba"]]).nodes

        self.assertEqual(NODE_LIMIT, len(nodes))
        self.assertEqual(("CUBA", 2), nodes[0])
        self.assertNotIn("ZED", dict(nodes))  # 同数の最後の語は入らない


class TestEdges(unittest.TestCase):
    TITLES = [["Cuba", "US", "New York", "Trump"]]

    def test_an_edge_counts_the_articles_that_hold_both_names(self):
        """同じ記事の別のフレーズに出れば共起。何度出ても 1 件"""
        article = ["Trump visits", "in Cuba today", "Trump and Cuba"]
        cooccurrence = graph(self.TITLES, *[article] * 4)

        self.assertEqual([("CUBA", "TRUMP", 4)], cooccurrence.edges())

    def test_a_common_word_is_not_taken_for_a_name(self):
        """大文字小文字を区別するので、us は US ではない"""
        cooccurrence = graph(self.TITLES, *[["Cuba told us"]] * 4)

        self.assertEqual([], cooccurrence.edges())

    def test_marks_and_the_possessive_are_ignored(self):
        article = ["(Cuba's envoy", "“US,” he said"]
        cooccurrence = graph(self.TITLES, *[article] * 4)

        self.assertEqual([("CUBA", "US", 4)], cooccurrence.edges())

    def test_a_name_of_two_words_must_be_adjacent_whole_words(self):
        found = ["in New York, Cuban"]  # Cuban は Cuba ではない
        apart = ["New deal for York and Cuba"]
        self.assertEqual([], graph(self.TITLES, *[found] * 4).edges())
        self.assertEqual([], graph(self.TITLES, *[apart] * 4).edges())
        article = ["in New York, Trump"]
        self.assertEqual(
            [("NEW YORK", "TRUMP", 4)], graph(self.TITLES, *[article] * 4).edges()
        )

    def test_a_pair_in_fewer_than_4_articles_is_not_an_edge(self):
        self.assertEqual([], graph(self.TITLES, *[["Cuba and US"]] * 3).edges())

    def test_the_strongest_edges_come_first_and_are_limited(self):
        """記事数の多い順（同数は語の順）に、上限の本数まで"""
        names = [f"Town{chr(65 + i)}" for i in range(22)]  # 組は 231 > 上限
        everything = [" ".join(names)]
        edges = graph([names], *[everything] * 4, ["TownV TownU"]).edges()

        self.assertEqual(EDGE_LIMIT, len(edges))
        self.assertEqual(("TOWNU", "TOWNV", 5), edges[0])
        self.assertEqual(("TOWNA", "TOWNB", 4), edges[1])


if __name__ == "__main__":
    unittest.main()
