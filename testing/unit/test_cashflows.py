import unittest
from datetime import date

from jbond import CashFlowType, build_us_treasury, format_cash_flows


class TreasuryCashFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bond = build_us_treasury(
            issue_date=date(2024, 5, 15),
            maturity_date=date(2029, 5, 15),
            coupon_rate=0.0425,
            face_amount=1_000.0,
        )

    def test_cash_flows_and_principal(self) -> None:
        flows = self.bond.cash_flows()
        self.assertEqual(len(flows), 11)
        for coupon in flows[:-1]:
            self.assertEqual(coupon.kind, CashFlowType.COUPON)
            self.assertAlmostEqual(coupon.amount, 21.25)
        self.assertEqual(flows[-1].kind, CashFlowType.PRINCIPAL)
        self.assertEqual(flows[-1].amount, 1_000.0)
        self.assertEqual(flows[-1].payment_date, flows[-2].payment_date)

    def test_weekend_payment_and_cash_flow_cutoff(self) -> None:
        cutoff = date(2025, 11, 15)
        payment = self.bond.cash_flows(after=cutoff)[0]
        self.assertEqual(payment.accrual_end, cutoff)
        self.assertEqual(payment.payment_date, date(2025, 11, 17))
        self.assertEqual(
            self.bond.cash_flows(after=payment.payment_date)[0].payment_date,
            date(2026, 5, 15),
        )

    def test_t_plus_one_skips_holiday_and_weekend(self) -> None:
        self.assertEqual(
            self.bond.settlement_date(date(2025, 7, 3)), date(2025, 7, 7)
        )

    def test_display_preserves_coupon_and_principal_rows(self) -> None:
        flows = self.bond.cash_flows(after=date(2028, 11, 15))
        header, coupon, principal = format_cash_flows(iter(flows)).splitlines()

        self.assertIn("Accrual start", header)
        self.assertEqual(
            coupon.split(), ["2029-05-15", "Coupon", "2028-11-15", "2029-05-15", "21.25"]
        )
        self.assertEqual(principal.split(), ["2029-05-15", "Principal", "1,000.00"])
        self.assertEqual(len(header), len(coupon))
        self.assertEqual(len(header), len(principal))

    def test_display_empty_schedule(self) -> None:
        self.assertEqual(format_cash_flows(()), "No cash flows.")

    def test_first_coupon_can_be_the_only_coupon(self) -> None:
        maturity = date(2024, 7, 15)
        bond = build_us_treasury(
            issue_date=date(2024, 3, 15),
            maturity_date=maturity,
            coupon_rate=0.05,
            first_coupon_date=maturity,
        )
        coupon, principal = bond.cash_flows()
        self.assertEqual(coupon.accrual_end, maturity)
        self.assertAlmostEqual(coupon.amount, 2.5 * 122 / 182)
        self.assertEqual(principal.amount, 100.0)

    def test_rejects_coupon_anchors_in_reverse_order(self) -> None:
        with self.assertRaisesRegex(ValueError, "first_coupon_date must be on or before penultimate"):
            build_us_treasury(
                issue_date=date(2024, 3, 15),
                maturity_date=date(2026, 7, 15),
                coupon_rate=0.05,
                first_coupon_date=date(2025, 6, 15),
                penultimate_coupon_date=date(2025, 5, 15),
            )

    def test_reopening_accrues_from_the_original_coupon_date(self) -> None:
        reopening = build_us_treasury(
            issue_date=date(2025, 2, 18),
            accrual_start=date(2024, 11, 15),
            maturity_date=date(2025, 11, 15),
            coupon_rate=0.04,
        )
        first_coupon = reopening.cash_flows()[0]
        self.assertEqual(first_coupon.accrual_start, date(2024, 11, 15))
        self.assertAlmostEqual(first_coupon.amount, 2.0)
        self.assertGreater(reopening.accrued_interest(date(2025, 2, 18)), 0.0)
