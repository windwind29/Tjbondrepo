from dataclasses import replace
from datetime import date
from math import exp
from pathlib import Path
import unittest

from jbond import TreasuryBill, build_us_treasury
from jbond.market_data.curve import ForwardCurve, ForwardJump, ForwardSegment
from jbond.market_data.curve.construction import TreasuryQuote, bootstrap_treasury_curve
from jbond.market_data.curve.construction.bloomberg import read_bloomberg_quotes


class TreasuryCurveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = date(2025, 12, 5)
        data_dir = Path(__file__).resolve().parents[2] / "validation" / "examples" / "data"
        self.fixture = data_dir / "treasury_curve_quotes.csv"
        self.settlement = date(2025, 12, 8)
        self.quotes = read_bloomberg_quotes(self.fixture, self.settlement, "PX_BID")

    def test_bill_discount_rate_and_coupon_clean_prices_can_share_a_run(self) -> None:
        mixed = read_bloomberg_quotes(
            self.fixture, self.settlement, "PX_BID", bill_discount_field="BILL_DISCOUNT",
        )
        self.assertIsInstance(mixed[0].bond, TreasuryBill)
        self.assertAlmostEqual(mixed[0].clean_price, self.quotes[0].clean_price, places=10)
        self.assertEqual([quote.clean_price for quote in mixed[1:]], [quote.clean_price for quote in self.quotes[1:]])
        result = bootstrap_treasury_curve(self.base, mixed)
        self.assertLess(max(abs(row.error) for row in result.repricing), 1e-8)
        model_bill_rate = mixed[0].bond.discount_rate_from_price(result.repricing[0].model_clean_price, self.settlement)
        self.assertAlmostEqual(model_bill_rate, 0.03750015353911579)

    def test_all_segment_types_reprice_the_same_quotes(self) -> None:
        for kind, degree in (("constant", 0), ("linear", 1), ("quadratic", 2), ("cubic", 3)):
            with self.subTest(kind=kind):
                result = bootstrap_treasury_curve(self.base, reversed(self.quotes), segment_type=kind)
                segments = result.curve.segments
                self.assertEqual(len(segments), 5)
                self.assertEqual(result.curve.discount(self.base), 1.0)
                self.assertEqual(segments[0].end, date(2026, 1, 15))
                self.assertEqual(segments[2].end, date(2027, 5, 17))  # Saturday maturity rolls to Monday.
                self.assertLess(max(abs(row.error) for row in result.repricing), 1e-8)
                self.assertTrue(all(len(segment.coefficients) == degree + 1 for segment in segments))
                if degree:
                    for left, right in zip(segments[:-1], segments[1:], strict=True):
                        self.assertAlmostEqual(left.rate(left.end), right.rate(right.start))
                        if degree == 3:
                            self.assertAlmostEqual(left.end_slope(), right.coefficients[1] / right.width)

    def test_quadratic_connection_uses_first_pass_adjacent_rates(self) -> None:
        for method in ("segmentRatio", "midPoint"):
            with self.subTest(method=method):
                result = bootstrap_treasury_curve(
                    self.base, self.quotes, segment_type="quadratic", connect_method=method,
                )
                first, second = result.initial_curve.segments[:2]
                initial, following = first.coefficients[0], second.coefficients[0]
                weight = first.width / (first.width + second.width) if method == "segmentRatio" else 0.5
                self.assertAlmostEqual(result.curve.segments[0].rate(first.end), initial + weight * (following - initial))

    def test_flat_forward_extrapolation_at_the_boundaries(self) -> None:
        result = bootstrap_treasury_curve(self.base, self.quotes, segment_type="cubic")
        first, last = result.curve.segments[0], result.curve.segments[-1]
        self.assertEqual(first.coefficients[0], result.initial_curve.segments[0].coefficients[0])
        self.assertEqual(first.coefficients[1], 0.0)
        tail = result.initial_curve.segments[-1].coefficients[0]
        self.assertAlmostEqual(last.rate(last.end), tail)
        beyond = date(2033, 5, 15)
        self.assertAlmostEqual(result.curve.forward_rate(beyond), tail)
        expected = result.curve.discount(last.end) * exp(-tail * (beyond - last.end).days / 365)
        self.assertAlmostEqual(result.curve.discount(beyond), expected, places=13)

    def test_constant_segment_is_retained_and_its_final_residual_is_reported(self) -> None:
        self.quotes[3] = replace(self.quotes[3], segment_type="constant")
        result = bootstrap_treasury_curve(self.base, self.quotes, segment_type="cubic")
        self.assertEqual(result.curve.segments[3], result.initial_curve.segments[3])
        self.assertGreater(abs(result.repricing[3].error), 1e-7)

    def test_known_turn_and_events_are_included_in_bootstrap(self) -> None:
        base, end = date(2026, 1, 1), date(2026, 7, 1)
        jumps = (
            ForwardJump(date(2026, 1, 9), 0.01, one_day=True),
            ForwardJump(date(2026, 2, 1), 0.003),
            ForwardJump(date(2026, 3, 1), -0.001),
        )
        curve = ForwardCurve(base, (ForwardSegment(base, end, (0.04,)),), jumps)
        expected = exp(-(0.04 * 181 + 0.01 + 0.003 * 150 - 0.001 * 122) / 365)
        self.assertAlmostEqual(curve.discount(end), expected, places=13)
        self.assertAlmostEqual(curve.forward_rate(date(2026, 1, 9)), 0.05)
        self.assertAlmostEqual(curve.forward_rate(date(2026, 1, 10)), 0.04)
        self.assertAlmostEqual(curve.forward_rate(end), 0.042)
        bond = build_us_treasury(issue_date=base, maturity_date=end, coupon_rate=0)
        quote = TreasuryQuote("bill", bond, base, 100 * expected)
        result = bootstrap_treasury_curve(base, [quote], jumps=jumps)
        self.assertAlmostEqual(result.curve.segments[0].coefficients[0], 0.04, places=10)

    def test_duplicate_pillars_are_rejected_and_disabled_quotes_skip_calibration(self) -> None:
        duplicate = replace(self.quotes[0], identifier="duplicate")
        with self.assertRaisesRegex(ValueError, "distinct pillar"):
            bootstrap_treasury_curve(self.base, [*self.quotes, duplicate])
        result = bootstrap_treasury_curve(self.base, [*self.quotes, replace(duplicate, use=False)])
        self.assertEqual(len(result.repricing), 5)
