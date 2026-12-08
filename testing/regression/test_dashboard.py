import json
from pathlib import Path
import unittest

from jbond.dashboard.calculations import analyze_treasury, clean_price, dashboard_run, portfolio_run


class TreasuryDashboardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fields = {
            "issue": "2026-11-16",
            "accrual_start": "2026-11-15",
            "maturity": "2036-11-15",
            "settlement": "2026-12-08",
            "coupon": "5",
            "face": "1000000",
            "solve": "yield",
            "quote": "99-16",
            "benchmark_mode": "same_bond",
            "benchmark_quote": "99-29",
            "benchmark_settlement": "2026-12-07",
        }

    def test_matches_the_screen_yields_spread_invoice_and_risk(self) -> None:
        result = analyze_treasury(self.fields)
        self.assertEqual(f"{result['yield']:.6%}", "5.064212%")
        self.assertEqual(f"{result['benchmark']:.6%}", "5.011666%")
        self.assertEqual(f"{result['spread_bp']:.2f}", "5.25")
        self.assertEqual(f"{result['annual_yield']:.6%}", "5.128328%")
        self.assertEqual(f"{result['modified_duration']:.3f}", "7.724")
        self.assertEqual(f"{result['par_risk']:.3f}", "7.710")
        self.assertEqual(f"{result['convexity'] / 100:.3f}", "0.725")
        self.assertEqual(round(result["dv01"]), 771)
        self.assertEqual(result["principal"], 995_000)
        self.assertEqual(result["invoice"], 998_176.80)
        self.assertEqual(result["cash_flows"][-1]["payment_date"], "2036-11-17")
        self.assertGreater(result["chart"][0][1], result["chart"][-1][1])

    def test_solves_price_with_an_entered_benchmark_yield(self) -> None:
        self.fields.update(solve="price", benchmark_mode="yield", benchmark_yield="5.011666")
        self.fields["yield"] = "5.064212"
        result = analyze_treasury(self.fields)
        self.assertAlmostEqual(result["clean"], 99.50, places=6)
        self.assertEqual(f"{result['spread_bp']:.2f}", "5.25")

    def test_form_run_includes_risk_and_cash_flows_without_a_price_curve(self) -> None:
        run = dashboard_run(self.fields)
        self.assertNotIn("chart", run["summary"])
        self.assertEqual(f"{run['summary']['yield']:.6%}", "5.064212%")
        self.assertEqual(round(run["summary"]["dv01"]), 771)
        self.assertEqual(len(run["summary"]["cash_flows"]), 21)

    def test_blank_coupon_dates_keep_the_existing_run(self) -> None:
        expected = dashboard_run(self.fields)
        self.fields.update(first_coupon_date="", penultimate_coupon_date="")
        self.assertEqual(dashboard_run(self.fields), expected)

    def test_coupon_dates_reach_the_contract_and_change_cash_flows(self) -> None:
        self.fields.update(first_coupon_date="2027-11-15", penultimate_coupon_date="2035-11-15")
        run = dashboard_run(self.fields)
        position = run["input"]["positions"][0]
        self.assertEqual(position["firstCouponDate"], "2027-11-15")
        self.assertEqual(position["penultimateCouponDate"], "2035-11-15")
        first, *_, final, principal = run["summary"]["cash_flows"]
        self.assertEqual(first["accrual_end"], "2027-11-15")
        self.assertEqual(final["accrual_start"], "2035-11-15")
        self.assertAlmostEqual(first["amount"], 50_000)
        self.assertAlmostEqual(final["amount"], 50_000)
        self.assertEqual(principal["amount"], 1_000_000)

    def test_portfolio_matches_the_published_book_and_workouts(self) -> None:
        folder = Path(__file__).resolve().parents[2] / "validation" / "examples" / "data" / "muni_book"
        book = json.loads((folder / "input.json").read_text(encoding="utf-8"))
        recorded = json.loads((folder / "output.json").read_text(encoding="utf-8"))["results"]
        portfolio = portfolio_run()
        self.assertEqual(portfolio["positions"], book["positions"])
        self.assertEqual(portfolio["quotes"], book["marketData"]["quotes"])
        self.assertEqual(portfolio["settlementDate"], book["runConfig"]["settlementDate"])
        self.assertEqual(len(portfolio["results"]), 20)
        for cusip, nodes in portfolio["results"].items():
            with self.subTest(cusip=cusip):
                pricing = nodes["pricing"]
                expected = recorded[cusip]["pricing"]
                self.assertEqual(pricing["workout_date"], expected["workout_date"])
                self.assertEqual(pricing["workout_type"], expected["workout_type"])
                self.assertAlmostEqual(pricing["yield_to_worst"], expected["yield_to_worst"], places=8)

    def test_custom_municipal_run_keeps_workouts_and_maturity_cash_flows(self) -> None:
        self.fields.update(
            position_id="test-note", instrument_type="usMunicipal",
            issue="2025-05-01", accrual_start="", maturity="2027-05-01",
            settlement="2025-05-01", quote="103", coupon="5", face="1000",
            call_schedule="2026-05-01, 100",
        )
        run = dashboard_run(self.fields)
        summary = run["summary"]
        self.assertEqual(run["input"]["positions"][0]["positionId"], "test-note")
        self.assertEqual([node["operation"] for node in run["graph"]["nodes"]], ["muni.price", "muni.details"])
        self.assertEqual(summary["workout_date"], "2026-05-01")
        self.assertEqual(summary["workout_type"], "call")
        self.assertAlmostEqual(summary["invoice"], 1030)
        self.assertEqual(summary["cash_flows"][-1]["payment_date"], "2027-05-03")

    def test_accepts_half_and_eighth_ticks_and_rejects_invalid_quotes(self) -> None:
        self.assertEqual(clean_price("99-29+", "Price"), 99.921875)
        self.assertEqual(clean_price("99-293", "Price"), 99 + 29 / 32 + 3 / 256)
        for invalid in ("99-32", "0", "NaN", "99-298"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                clean_price(invalid, "Price")
