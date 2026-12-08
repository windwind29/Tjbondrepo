from datetime import date
import unittest

from jbond import CashFlowType, TreasuryBill


class TreasuryBillTests(unittest.TestCase):
    def setUp(self) -> None:
        self.issue = date(2026, 1, 8)
        self.maturity = date(2026, 4, 9)
        self.bill = TreasuryBill(issue_date=self.issue, maturity_date=self.maturity, face_amount=1000)

    def test_91_day_bill_uses_bank_discount_in_both_directions(self) -> None:
        self.assertAlmostEqual(self.bill.price_from_discount_rate(0.045, self.issue), 98.8625)
        self.assertAlmostEqual(self.bill.discount_rate_from_price(98.8625, self.issue), 0.045)
        self.assertEqual(self.bill.accrued_interest(self.issue), 0)
        payment, = self.bill.cash_flows(after=self.issue)
        self.assertEqual(payment.kind, CashFlowType.PRINCIPAL)
        self.assertEqual(payment.payment_date, self.maturity)
        self.assertEqual(payment.amount, 1000)

    def test_uses_remaining_days_and_supports_negative_discount_rates(self) -> None:
        settlement = date(2026, 4, 1)
        self.assertAlmostEqual(self.bill.price_from_discount_rate(0.045, settlement), 99.9)
        price = self.bill.price_from_discount_rate(-0.045, settlement)
        self.assertAlmostEqual(price, 100.1)
        self.assertAlmostEqual(self.bill.discount_rate_from_price(price, settlement), -0.045)

    def test_discount_counts_contractual_maturity_and_payment_can_roll(self) -> None:
        settlement, maturity = date(2026, 4, 9), date(2026, 4, 11)
        bill = TreasuryBill(issue_date=self.issue, maturity_date=maturity)
        self.assertAlmostEqual(bill.price_from_discount_rate(0.045, settlement), 99.975)
        self.assertEqual(bill.cash_flows()[0].payment_date, date(2026, 4, 13))
        with self.assertRaisesRegex(ValueError, "before maturity"):
            bill.discount_rate_from_price(100, maturity)

    def test_rejects_invalid_price_or_discount(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite and positive"):
            self.bill.discount_rate_from_price(0, self.issue)
        with self.assertRaisesRegex(ValueError, "positive price"):
            self.bill.price_from_discount_rate(4, self.issue)
