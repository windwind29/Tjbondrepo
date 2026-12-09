import csv
from datetime import date
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, call, patch

from validation.bloomberg_bonds import main, read_requests, reference_data, write_outputs


class BloombergValidationTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("openpyxl"), "openpyxl is required for .xlsx input")
    def test_cli_without_arguments_uses_bundled_treasury_workbook(self) -> None:
        sdk = Mock()
        row = {"snapshot": {"security_error": None, "field_errors": {}}, "calculation": None}
        with (
            patch.dict("sys.modules", {"blpapi": sdk}),
            patch("sys.argv", ["bloomberg_bonds.py"]),
            patch("builtins.print"),
            patch("validation.bloomberg_bonds.collect", return_value=[row]) as collect,
            patch("validation.bloomberg_bonds.write_outputs") as write_outputs,
        ):
            main()
        requests = collect.call_args.args[1]
        self.assertEqual(len(requests), 14)
        self.assertEqual(requests[0].security, "912797WN3 Govt")
        output_dir = write_outputs.call_args.args[0]
        self.assertEqual(output_dir.parts[-3:], ("validation", "output", "treasury-sample"))

    @unittest.skipUnless(find_spec("openpyxl"), "openpyxl is required for .xlsx input")
    def test_excel_reads_named_sheet_and_keeps_text_ids_and_overrides(self) -> None:
        from openpyxl import Workbook

        with TemporaryDirectory() as folder:
            path = Path(folder) / "cusips.xlsx"
            workbook = Workbook()
            sheet = workbook.create_sheet("Watchlist")
            sheet.append(("CUSIP", "Yellow Key", "Clean Price", "Settlement Date"))
            sheet.append(("011432BU4", "Muni", 81.922, date(2026, 12, 7)))
            sheet.append((None, None, None, None))
            sheet.append(("912797WS2", None, None, None))
            workbook.save(path)
            muni, bill = read_requests(path, "Govt", "Watchlist")
        self.assertEqual(muni.security, "011432BU4 Muni")
        self.assertEqual(muni.overrides(), {"YAS_BOND_PX": "81.922", "SETTLE_DT": "20261207"})
        self.assertEqual(bill.security, "912797WS2 Govt")
        self.assertEqual(bill.overrides(), {})

    @unittest.skipUnless(find_spec("openpyxl"), "openpyxl is required for .xlsx input")
    def test_treasury_workbook_reaches_cli_with_requested_discount_fields(self) -> None:
        workbook = Path(__file__).resolve().parents[2] / "validation" / "treasury_cusips.xlsx"
        sdk = Mock()
        with TemporaryDirectory() as folder, patch.dict("sys.modules", {"blpapi": sdk}):
            args = [
                "bloomberg_bonds.py", "--cusips", str(workbook), "--output-dir", folder,
                "--bill-discount-fields", "TEST_DISCOUNT_BID,TEST_DISCOUNT_ASK",
            ]
            with patch("sys.argv", args), patch("builtins.print"):
                with patch("validation.bloomberg_bonds.collect") as collect:
                    collect.return_value = [{
                        "cusip": "912797WS2", "security": "912797WS2 Govt",
                        "clean_price": None, "settlement_date": None, "calculation": None,
                        "snapshot": {
                            "fields": {"TEST_DISCOUNT_BID": 4.16}, "field_errors": {},
                            "security_error": None,
                        },
                    }]
                    main()
            requests, fields = collect.call_args.args[1:3]
            with (Path(folder) / "bloomberg.csv").open(encoding="utf-8-sig", newline="") as file:
                row, = csv.DictReader(file)
        self.assertEqual(len(requests), 14)
        self.assertEqual(len({item.cusip for item in requests}), 14)
        self.assertIn("91282CSB8 Govt", [item.security for item in requests])
        self.assertIn("PX_DEC_MID", fields)
        self.assertEqual(fields[-2:], ("TEST_DISCOUNT_BID", "TEST_DISCOUNT_ASK"))
        self.assertEqual(row["TEST_DISCOUNT_BID"], "4.16")

    def test_csv_preserves_cusips_and_builds_calculation_overrides(self) -> None:
        with TemporaryDirectory() as folder:
            path = Path(folder) / "cusips.csv"
            path.write_text(
                "CUSIP,yellow_key,clean_price,settlement_date\n"
                "011432BU4,Muni,81.922,2026-12-07\n"
                "91282CRX1,,,\n",
                encoding="utf-8-sig",
            )
            muni, treasury = read_requests(path, None)
        self.assertEqual(muni.security, "011432BU4 Muni")
        self.assertEqual(muni.overrides(), {"YAS_BOND_PX": "81.922", "SETTLE_DT": "20261207"})
        self.assertEqual(treasury.security, "/cusip/91282CRX1")
        self.assertEqual(treasury.overrides(), {})

    def test_reference_request_retains_partial_response_data_and_errors(self) -> None:
        def event(kind, payload):
            result = MagicMock()
            result.eventType.return_value = kind
            result.__iter__.return_value = iter([Mock(toPy=Mock(return_value=payload))])
            return result

        queue = Mock()
        queue.nextEvent.side_effect = [
            event(1, {"securityData": [{
                "security": "canonical-name-returned-by-bloomberg",
                "sequenceNumber": 1,
                "fieldData": {"MATURITY": date(2047, 6, 15)},
                "fieldExceptions": [{"fieldId": "PX_LAST", "errorInfo": {"category": "NOT_ENTITLED"}}],
            }]}),
            event(2, {"securityData": [{
                "security": "91282CRX1 Govt",
                "sequenceNumber": 0,
                "securityError": {"message": "Example security error"},
            }]}),
        ]
        sdk = SimpleNamespace(
            EventQueue=lambda: queue,
            Event=SimpleNamespace(PARTIAL_RESPONSE=1, RESPONSE=2, TIMEOUT=3, REQUEST_STATUS=4),
        )
        session, service = Mock(), Mock()
        results = reference_data(
            sdk, session, service, ["91282CRX1 Govt", "011432BU4 Muni"],
            ("MATURITY", "PX_LAST"), 5, {"SETTLE_DT": "20261207"},
        )
        request = service.createRequest.return_value
        self.assertIn(call.getElement("securities"), request.mock_calls)
        self.assertIn(call.getElement().appendValue("011432BU4 Muni"), request.mock_calls)
        self.assertIn(
            call.getElement().appendElement().setElement("value", "20261207"), request.mock_calls
        )
        self.assertEqual(results[0]["security_error"]["message"], "Example security error")
        self.assertEqual(results[1]["fields"], {"MATURITY": date(2047, 6, 15), "PX_LAST": None})
        self.assertEqual(results[1]["field_errors"]["PX_LAST"]["category"], "NOT_ENTITLED")
        queue.purge.assert_called_once()

    def test_exports_snapshot_and_calculation_in_distinct_columns(self) -> None:
        rows = [{
            "cusip": "011432BU4", "security": "011432BU4 Muni", "clean_price": 81.922,
            "settlement_date": "2026-12-07", "overrides": {"YAS_BOND_PX": "81.922"},
            "snapshot": {
                "fields": {"MATURITY": date(2047, 6, 15), "YAS_BOND_YLD": 5.5},
                "field_errors": {}, "security_error": None,
            },
            "calculation": {
                "fields": {"YAS_BOND_YLD": 5.47763},
                "field_errors": {}, "security_error": None,
            },
        }]
        with TemporaryDirectory() as folder:
            path = Path(folder)
            write_outputs(path, rows, ("MATURITY", "YAS_BOND_YLD"), ("YAS_BOND_YLD",))
            payload = json.loads((path / "bloomberg.json").read_text(encoding="utf-8"))
            with (path / "bloomberg.csv").open(encoding="utf-8-sig", newline="") as source:
                row, = csv.DictReader(source)
        self.assertEqual(row["CUSIP"], "011432BU4")
        self.assertEqual(row["MATURITY"], "2047-06-15")
        self.assertEqual(row["YAS_BOND_YLD"], "5.5")
        self.assertEqual(row["CALC_YAS_BOND_YLD"], "5.47763")
        self.assertEqual(payload["results"]["011432BU4"]["overrides"], {"YAS_BOND_PX": "81.922"})
