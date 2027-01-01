"""タイトルごとの固有名詞から、表示する一覧を作る"""

import unittest

from src.proper_nouns import clean_token, count_proper_nouns, surface_forms


class TestCountProperNouns(unittest.TestCase):
    def test_drops_words_unsuitable_for_the_game(self):
        names = ["G7", "Zürich", "Monday", "New", "Says", "March", "New York", "A", "'"]

        # "New York" は一般的な語だけではないので残る
        self.assertEqual([("NEW YORK", 1)], count_proper_nouns([names]))

    def test_unifies_case_and_surrounding_marks(self):
        titles = [["Cuba"], ["CUBA."], ["'cuba"]]

        self.assertEqual([("CUBA", 3)], count_proper_nouns(titles))

    def test_counts_titles_and_sorts_by_count_then_word(self):
        titles = [["Rbc", "RBC", "India"], ["India", "Cuba"]]

        # RBC は 1 件目の中の重複なので 1 と数える。同数の CUBA と RBC は語の順
        self.assertEqual(
            [("INDIA", 2), ("CUBA", 1), ("RBC", 1)], count_proper_nouns(titles)
        )


class TestMatchingForms(unittest.TestCase):
    """本文と照合する表記"""

    def test_a_token_loses_the_marks_and_the_possessive_but_keeps_its_case(self):
        for token, expected in (("(Cuba's", "Cuba"), ("“US,”", "US"), ("us.", "us")):
            self.assertEqual(expected, clean_token(token))

    def test_the_forms_in_the_titles_lead_to_the_shown_word(self):
        forms = surface_forms([["New York", "Cuba"], ["CUBA", "Monday"]])

        self.assertEqual(
            {("New", "York"): "NEW YORK", ("Cuba",): "CUBA", ("CUBA",): "CUBA"}, forms
        )


if __name__ == "__main__":
    unittest.main()
