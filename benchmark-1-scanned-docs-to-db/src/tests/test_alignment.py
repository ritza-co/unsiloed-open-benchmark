"""python -m unittest discover src/tests (from the benchmark folder)"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from score import align, align_scalar_list


class AlignmentTests(unittest.TestCase):
    def test_inserted_rate_does_not_shift_later_rate(self):
        self.assertEqual(align_scalar_list(['FREE', '6.9%'], [('FREE', .8), ('0.3000', .9), ('6.9%', .7)]), {0: 0, 1: 2})

    def test_substitution_is_still_compared(self):
        self.assertEqual(align_scalar_list(['A', 'B'], [('A', .8), ('C', .9)]), {0: 0, 1: 1})

    def test_missing_item_is_not_reused(self):
        self.assertEqual(align_scalar_list(['A', 'B', 'C'], [('A', .8), ('C', .9)]), {0: 0, 2: 1})

    def test_table_cells_keep_their_column(self):
        out = {}
        align(['1', '2'], [('2', .9), ('1', .8)], 'rows[0].values', out)
        self.assertEqual(out['rows[0].values[0]'], ('2', .9))
        self.assertEqual(out['rows[0].values[1]'], ('1', .8))

    def test_unmatched_returned_row_is_an_extra(self):
        out, extras = {}, []
        gt = {'holdings': [{'cusip': 'A1', 'market_value': 10}]}
        pr = {'holdings': [{'cusip': ('A1', .9), 'market_value': (10, .9)},
                           {'cusip': (None, None), 'market_value': (5, .9)}]}
        align(gt, pr, '', out, extras)
        self.assertEqual(out['holdings[0].cusip'], ('A1', .9))
        self.assertEqual([path for path, _ in extras], ['holdings'])


if __name__ == '__main__':
    unittest.main()
