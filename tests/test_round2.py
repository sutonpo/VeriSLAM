import unittest
from validation.tum import micros, oracle, scan, decimal_time


class RoundTwo(unittest.TestCase):
    def test_roundtrip(self):
        self.assertEqual(decimal_time(micros('1305031454.8395')), '1305031454.839500')
        with self.assertRaises(ValueError):
            micros('0.0000001')

    def test_inclusive(self):
        row = scan(['1000000000.000000'],['1000000000.001000'],1000)
        self.assertEqual(row['match']['disagreements'],0)
        self.assertEqual(row['reference_matches'],1)

    def test_order_and_reuse(self):
        self.assertEqual(oracle(['0.000','0.010'],['0.005','0.006','0.008'],5000),
                         [(0,0),(1,1)])

    def test_rejection(self):
        self.assertEqual(oracle(['1.0'],['1.000002'],1),[])
