from math import sqrt
import unittest

from jbond import execute


class MunicipalBatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.position = {
            "instrumentType": "usMunicipal", "issueDate": "2025-05-01",
            "maturityDate": "2027-05-01", "couponRate": 0.05, "faceAmount": 100,
        }
        self.graph = {"schemaVersion": 1, "nodes": [{"id": "pricing", "operation": "muni.price"}]}

    def test_prices_callable_and_noncallable_positions_in_one_batch(self) -> None:
        clean = 103.0
        document = {
            "schemaVersion": 1,
            "marketData": {"quotes": {
                "callable": {"type": "price", "value": clean},
                "plain": {"type": "yield", "value": 0.05},
            }},
            "positions": [
                dict(self.position, positionId="callable", callSchedule=[
                    {"date": "2026-05-01", "price": 100},
                    {"date": "2026-11-01", "price": 100},
                ]),
                dict(self.position, positionId="plain"),
            ],
            "runConfig": {"settlementDate": "2025-05-01"},
        }
        output = execute(document, self.graph)["results"]
        callable_result = output["callable"]["pricing"]
        plain = output["plain"]["pricing"]

        # The first call pays 2.50 after six months and 102.50 after a year.
        discount_base = (2.5 + sqrt(2.5 ** 2 + 4 * clean * 102.5)) / (2 * clean)
        expected_ytc = 2 * (discount_base - 1)
        self.assertAlmostEqual(callable_result["yield_to_call"], expected_ytc, places=8)
        self.assertAlmostEqual(callable_result["yield_to_worst"], expected_ytc, places=8)
        self.assertEqual(callable_result["workout_type"], "call")
        self.assertEqual(callable_result["workout_date"], "2026-05-01")
        self.assertEqual(len(callable_result["call_yields"]), 2)
        self.assertAlmostEqual(plain["clean"], 100)
        self.assertIsNone(plain["yield_to_call"])
        self.assertEqual(plain["yield_to_worst"], 0.05)
        self.assertEqual(plain["workout_type"], "maturity")

    def test_ignores_calls_on_or_before_settlement(self) -> None:
        document = {
            "schemaVersion": 1,
            "marketData": {"quotes": {"note": {"type": "price", "value": 103}}},
            "positions": [dict(self.position, positionId="note", callSchedule=[
                {"date": "2025-11-01", "price": 100},
                {"date": "2026-05-01", "price": 101},
                {"date": "2026-11-01", "price": 100},
            ])],
            "runConfig": {"settlementDate": "2026-05-01"},
        }
        result = execute(document, self.graph)["results"]["note"]["pricing"]
        self.assertEqual([call["date"] for call in result["call_yields"]], ["2026-11-01"])
