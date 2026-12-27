from unittest import TestCase
from datetime import date
from calendar_book import calendar
from lesson import card, symbols


class February(TestCase):
    def test_daily_cards(self):
        rows = calendar()
        for day in range(1, 29):
            self.assertEqual(len(rows[date(2027, 2, day)][2]), 6)
            for i in range(6):
                self.assertEqual(card(day, i).size, (900, 288))

    def test_counts(self):
        for number in range(11):
            self.assertEqual(len(symbols(14 + number, 4)), number)
        self.assertEqual([len(symbols(27, i)) for i in range(4)], [3, 2, 1, 0])
        self.assertEqual(symbols(28, 4), "CTTSSS")
        self.assertEqual(symbols(11, 5), "CSCSC")
