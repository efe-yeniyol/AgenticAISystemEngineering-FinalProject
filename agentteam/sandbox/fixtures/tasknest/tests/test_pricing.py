import unittest

from app.pricing import annual_price, apply_discount, monthly_price


class PricingTests(unittest.TestCase):
    def test_monthly_price(self):
        self.assertEqual(monthly_price("team", 5), 60.0)

    def test_unknown_plan(self):
        with self.assertRaises(ValueError):
            monthly_price("enterprise", 2)

    def test_apply_discount_twenty_percent(self):
        self.assertEqual(apply_discount(100.0, 20), 80.0)

    def test_apply_discount_zero(self):
        self.assertEqual(apply_discount(59.99, 0), 59.99)

    def test_annual_price(self):
        self.assertEqual(annual_price("business", 1), 240.0)


if __name__ == "__main__":
    unittest.main()
