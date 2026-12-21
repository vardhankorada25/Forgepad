import unittest
from orders import quantities


class OrderTests(unittest.TestCase):
    def test_duplicate_items(self):
        self.assertEqual(quantities([(' pen ',2),('PEN',4)]), {'PEN':6})

    def test_independent_items(self):
        self.assertEqual(quantities([('book',2),('pen',3)]), {'BOOK':2,'PEN':3})

    def test_empty_cart(self):
        self.assertEqual(quantities([]), {})

    def test_return(self):
        self.assertEqual(quantities([('book',3),('BOOK',-1)]), {'BOOK':2})
