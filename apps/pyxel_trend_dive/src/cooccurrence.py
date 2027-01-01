"""固有名詞が同じ記事の本文に登場した数（共起記事数）から、ノードとエッジを作る"""

from collections import Counter
from itertools import combinations

try:
    from proper_nouns import clean_token, count_proper_nouns, surface_forms
    from ranking import sort_words  # パッケージ版は src/ が起点
except ImportError:
    from src.proper_nouns import clean_token, count_proper_nouns, surface_forms
    from src.ranking import sort_words

NODE_LIMIT = 100  # ノードはタイトル数の上位の語
EDGE_LIMIT = 200  # 処理の負荷を抑える保険。ふだんは MIN_ARTICLES で絞る
MIN_ARTICLES = 4  # これより少ない記事にしか出ない組は、エッジにしない


class Cooccurrence:
    """タイトルごとの固有名詞をノードにして、本文のフレーズから共起を数える。

    照合は、タイトルの表記のまま、大文字小文字を区別して語の単位で行う。
    """

    def __init__(self, found_per_title):
        self.nodes = count_proper_nouns(found_per_title)[:NODE_LIMIT]
        words = {word for word, _ in self.nodes}
        self._forms = {
            form: word
            for form, word in surface_forms(found_per_title).items()
            if word in words
        }
        self._longest = max(map(len, self._forms), default=0)
        self._articles = {}  # 記事 -> 登場したノード

    def add(self, article, phrase):
        """記事の本文の 1 フレーズに登場するノードを、その記事の集合に足す"""
        tokens = tuple(map(clean_token, phrase.split()))
        for start in range(len(tokens)):
            for end in range(start + 1, min(start + self._longest, len(tokens)) + 1):
                word = self._forms.get(tokens[start:end])
                if word is not None:
                    self._articles.setdefault(article, set()).add(word)

    def edges(self):
        """[(語, 語, 共起記事数)] を、記事数の多い順（同数は語の順）に返す"""
        counts = Counter()
        for words in self._articles.values():
            counts.update(combinations(sorted(words), 2))
        return [
            (first, second, articles)
            for (first, second), articles in sort_words(counts)[:EDGE_LIMIT]
            if articles >= MIN_ARTICLES
        ]
