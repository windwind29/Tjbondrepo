import copy
import json
import unittest

from jbond import default_graph, execute


class TreasuryContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.input = {
            "schemaVersion": 1,
            "marketData": {"quotes": {"note": {"type": "price", "value": 99.5}}},
            "positions": [{
                "positionId": "note",
                "instrumentType": "usTreasury",
                "issueDate": "2026-11-16",
                "accrualStart": "2026-11-15",
                "maturityDate": "2036-11-15",
                "couponRate": 0.05,
                "faceAmount": 1_000_000,
            }],
            "runConfig": {"settlementDate": "2026-12-08"},
        }

    def test_orders_dependencies_and_runs_for_each_position(self) -> None:
        graph = {
            "schemaVersion": 1,
            "nodes": [
                {"id": "risk", "operation": "treasury.risk", "dependsOn": ["valuation"]},
                {"id": "valuation", "operation": "treasury.price"},
            ],
        }
        self.input["positions"].append({**self.input["positions"][0], "positionId": "other"})
        self.input["marketData"]["quotes"]["other"] = {"type": "yield", "value": 0.045}

        output = execute(self.input, graph)
        results = json.loads(json.dumps(output, allow_nan=False))["results"]
        self.assertEqual(set(results["note"]), {"valuation", "risk"})
        self.assertEqual(f"{results['note']['valuation']['yield']:.6%}", "5.064212%")
        self.assertAlmostEqual(results["note"]["risk"]["dv01"], 771.03, places=2)
        self.assertEqual(results["other"]["valuation"]["yield"], 0.045)

    def test_cash_flows_can_execute_without_a_market_quote(self) -> None:
        self.input.pop("marketData")
        graph = {
            "schemaVersion": 1,
            "nodes": [{"id": "schedule", "operation": "treasury.cashFlows"}],
        }
        results = execute(self.input, graph)["results"]["note"]
        self.assertEqual(set(results), {"schedule"})
        self.assertEqual(results["schedule"]["cash_flows"][-1]["payment_date"], "2036-11-17")

    def test_old_last_coupon_date_matches_new_penultimate_coupon_date(self) -> None:
        position = self.input["positions"][0]
        position["lastCouponDate"] = "2035-11-15"
        graph = default_graph()
        legacy = execute(self.input, graph)
        position["penultimateCouponDate"] = position.pop("lastCouponDate")
        self.assertEqual(execute(self.input, graph), legacy)
        position["lastCouponDate"] = "2036-05-15"
        with self.assertRaisesRegex(ValueError, "coupon_date and last_coupon_date must agree"):
            execute(self.input, graph)

    def test_rejects_invalid_graph_references_and_cycles(self) -> None:
        graph = default_graph()
        graph["nodes"][1]["dependsOn"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown node missing"):
            execute(self.input, graph)

        graph["nodes"][1]["dependsOn"] = ["pricing"]
        graph["nodes"][0]["dependsOn"] = ["risk"]
        with self.assertRaisesRegex(ValueError, "dependency cycle"):
            execute(self.input, graph)

        graph["nodes"][0]["dependsOn"] = []
        graph["nodes"][1]["dependsOn"] = ["cashFlows"]
        with self.assertRaisesRegex(ValueError, "requires dependencies of type treasury.price"):
            execute(self.input, graph)

    def test_rejects_wrong_schema_version_and_invalid_rates(self) -> None:
        invalid = copy.deepcopy(self.input)
        invalid["schemaVersion"] = True
        with self.assertRaisesRegex(ValueError, "requires schemaVersion 1"):
            execute(invalid, default_graph())
        invalid["schemaVersion"] = 1
        invalid["positions"][0]["couponRate"] = "5%"
        with self.assertRaisesRegex(ValueError, "couponRate must be a finite JSON number"):
            execute(invalid, default_graph())
