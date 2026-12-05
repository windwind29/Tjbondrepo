import unittest
from datetime import date

from jbond import build_us_treasury, price_from_yield, yield_from_price


class TreasuryPricingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bond = build_us_treasury(
            issue_date=date(2024, 5, 15),
            maturity_date=date(2025, 5, 15),
            coupon_rate=0.0425,
            face_amount=1_000.0,
        )

    def test_par_at_coupon_date(self) -> None:
        settlement = date(2024, 11, 15)
        prices = price_from_yield(self.bond, 0.0425, settlement)
        self.assertAlmostEqual(prices.clean, 100.0)
        self.assertAlmostEqual(prices.dirty, 100.0)
        self.assertAlmostEqual(prices.accrued, 0.0)

    def test_fractional_coupon_period_matches_hand_calculation(self) -> None:
        previous_coupon = date(2024, 11, 15)
        maturity = date(2025, 5, 15)
        settlement = date(2025, 3, 4)
        coupon = 2.125
        elapsed = (settlement - previous_coupon).days / (maturity - previous_coupon).days
        for annual_yield in (0.045, -0.005):
            with self.subTest(annual_yield=annual_yield):
                expected_dirty = (100 + coupon) / (1 + annual_yield / 2) ** (1 - elapsed)
                expected_accrued = coupon * elapsed
                prices = price_from_yield(self.bond, annual_yield, settlement)
                self.assertAlmostEqual(prices.dirty, expected_dirty, places=10)
                self.assertAlmostEqual(prices.accrued, expected_accrued, places=10)
                self.assertAlmostEqual(
                    prices.clean, expected_dirty - expected_accrued, places=10
                )
                self.assertAlmostEqual(
                    yield_from_price(self.bond, prices.clean, settlement),
                    annual_yield,
                    places=9,
                )

    def test_trade_to_yield_roundtrip(self) -> None:
        bond = build_us_treasury(
            issue_date=date(2024, 5, 15),
            maturity_date=date(2029, 5, 15),
            coupon_rate=0.0425,
        )
        settlement = bond.settlement_date(date(2025, 3, 3))
        prices = price_from_yield(bond, 0.045, settlement)
        self.assertAlmostEqual(prices.clean, 99.047461, places=6)
        self.assertAlmostEqual(prices.dirty, 100.327158, places=6)
        self.assertAlmostEqual(yield_from_price(bond, prices.clean, settlement), 0.045, places=9)

    def test_treasury_quotes_with_saturday_maturity(self) -> None:
        # Bloomberg BGN bid and ask for CUSIP 91282CRX1 on December 4, 2026.
        bond = build_us_treasury(
            issue_date=date(2026, 11, 16),
            accrual_start=date(2026, 11, 15),
            maturity_date=date(2036, 11, 15),
            coupon_rate=0.05,
        )
        settlement = bond.settlement_date(date(2026, 12, 4))
        self.assertEqual(settlement, date(2026, 12, 7))
        self.assertEqual(bond.cash_flows()[-1].payment_date, date(2036, 11, 17))
        self.assertAlmostEqual(bond.accrued_interest(settlement), 2.5 * 22 / 181)

        for clean_price, quoted_yield in ((99.890625, "5.014%"), (99.921875, "5.010%")):
            with self.subTest(clean_price=clean_price):
                ytm = yield_from_price(bond, clean_price, settlement)
                self.assertEqual(f"{ytm:.3%}", quoted_yield)
                prices = price_from_yield(bond, ytm, settlement)
                self.assertAlmostEqual(prices.clean, clean_price, delta=1e-6)

    def test_rejects_settlement_at_final_payment(self) -> None:
        with self.assertRaisesRegex(ValueError, "before final payment"):
            price_from_yield(self.bond, 0.04, date(2025, 5, 15))

    def test_long_first_and_final_periods_use_separate_reference_dates(self) -> None:
        issue = date(2024, 1, 15)
        first = date(2024, 11, 15)
        last = date(2025, 11, 15)
        maturity = date(2026, 8, 15)
        bond = build_us_treasury(
            issue_date=issue,
            maturity_date=maturity,
            coupon_rate=0.05,
            first_coupon_date=first,
            penultimate_coupon_date=last,
        )
        flows = bond.cash_flows()
        self.assertEqual(flows[0].accrual_end, first)
        self.assertEqual(flows[-2].accrual_start, last)
        self.assertEqual(flows[-2].accrual_end, maturity)
        self.assertEqual(flows[-1].amount, 100.0)

        first_fraction = 1 + (date(2024, 5, 15) - issue).days / 182
        last_fraction = 1 + (maturity - date(2026, 5, 15)).days / 184
        periods = (first_fraction, 1, 1, last_fraction)
        for flow, fraction in zip(flows[:-1], periods, strict=True):
            self.assertAlmostEqual(flow.amount, 2.5 * fraction)

        annual_yield = 0.045
        discount_base = 1 + annual_yield / 2
        expected_price = sum(
            2.5 * fraction / discount_base ** sum(periods[:index + 1])
            for index, fraction in enumerate(periods)
        ) + 100 / discount_base ** sum(periods)
        prices = price_from_yield(bond, annual_yield, issue)
        self.assertAlmostEqual(prices.clean, expected_price, places=8)
        self.assertAlmostEqual(yield_from_price(bond, prices.clean, issue), annual_yield, places=9)
