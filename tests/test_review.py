import unittest
from unittest.mock import patch
from validation import review


class LocalReview(unittest.TestCase):
    def test_independent_reference(self):
        q = 'References: ["1000000000.010","1000000000.020"]. Query: 1000000000.015. Limit in microseconds: '
        self.assertEqual(review.decimal_check(q+'5000.'), 0)
        self.assertEqual(review.decimal_check(q+'4999.'), -1)

    def test_invalid_answers(self):
        for raw in ['oops','[]','{"index":true}','{"index":4}','{"index":0,"extra":1}']:
            self.assertIsNone(review.prediction(raw))
        self.assertEqual(review.prediction('{"index": -1}'),-1)

    def test_partial_and_duplicate_reviews(self):
        with self.assertRaises(ValueError):
            review.score([],[])
        with self.assertRaises(ValueError):
            review.score([{'depth_row':44}]*12,[{}]*12)

    @patch('validation.review.ask')
    def test_only_local(self, ask):
        ask.return_value = {'models':[{'name':'qwen:cloud','digest':'1'},
                                      {'name':'qwen:latest','digest':'2','remote_host':'remote'},
                                      {'name':'qwen:local','digest':'3'}]}
        self.assertEqual(review.select_model(None)['digest'],'3')
        with self.assertRaises(SystemExit):
            review.select_model('qwen:latest')
