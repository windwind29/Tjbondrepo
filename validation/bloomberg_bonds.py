"""Pull fixed-income validation data from a local Bloomberg Desktop API session."""

import argparse
from collections.abc import Iterable
import csv
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timezone
import json
from math import isfinite
from pathlib import Path
import re
import sys
from time import monotonic
from zipfile import BadZipFile


VALIDATION_DIR = Path(__file__).resolve().parent
SAMPLE_ARGS = [
    "--cusips", str(VALIDATION_DIR / "treasury_cusips.xlsx"),
    "--output-dir", str(VALIDATION_DIR / "output" / "treasury-sample"),
]

SNAPSHOT_FIELDS = (
    "ID_CUSIP", "NAME", "CRNCY", "ISSUE_DT", "INT_ACC_DT", "FIRST_CPN_DT",
    "MATURITY", "CPN", "CPN_FREQ", "DAY_CNT_DES", "CALLABLE", "NXT_CALL_DT",
    "NXT_CALL_PX", "PX_BID", "PX_ASK", "PX_LAST", "PX_DEC_MID",
    "YLD_YTM_BID", "YLD_YTM_ASK", "YLD_YTM_MID",
    "YLD_YTW_MID", "YLD_YTC_MID", "YAS_BOND_PX", "YAS_BOND_YLD", "YAS_MOD_DUR",
)
CALCULATION_FIELDS = ("YAS_BOND_PX", "YAS_BOND_YLD", "YAS_MOD_DUR", "YLD_YTC_MID")
YELLOW_KEYS = {"govt": "Govt", "muni": "Muni", "corp": "Corp", "mtge": "Mtge", "pfd": "Pfd"}


@dataclass(frozen=True)
class BondRequest:
    cusip: str
    security: str
    clean_price: float | None = None
    settlement_date: str | None = None

    def overrides(self) -> dict[str, str]:
        values = {}
        if self.clean_price is not None:
            values["YAS_BOND_PX"] = str(self.clean_price)
        if self.settlement_date is not None:
            values["SETTLE_DT"] = self.settlement_date.replace("-", "")
        return values


def input_headers(values: Iterable[object], source: str) -> list[str]:
    headers = [str(value or "").strip().lower().replace(" ", "_") for value in values]
    if "cusip" not in headers:
        raise ValueError(f"{source} needs a cusip column in the first row.")
    named = [header for header in headers if header]
    if len(set(named)) != len(named):
        raise ValueError(f"{source} contains duplicate column names.")
    return headers


def excel_records(path: Path, sheet: str | None) -> list[tuple[int, dict]]:
    try:
        from openpyxl import load_workbook
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError as error:
        raise RuntimeError("Install openpyxl to read Excel workbooks. See validation/README.md.") from error
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except (InvalidFileException, BadZipFile) as error:
        raise ValueError(f"{path} is not a readable .xlsx workbook.") from error
    try:
        if sheet is not None and sheet not in workbook.sheetnames:
            raise ValueError(f"Worksheet {sheet!r} was not found in {path}.")
        worksheet = workbook[sheet] if sheet is not None else workbook.worksheets[0]
        rows = worksheet.iter_rows(values_only=True)
        headers = input_headers(next(rows, ()), f"Worksheet {worksheet.title!r}")
        return [
            (number, {header: value for header, value in zip(headers, row) if header})
            for number, row in enumerate(rows, start=2)
        ]
    finally:
        workbook.close()


def read_requests(path: Path, default_key: str | None, sheet: str | None = None) -> list[BondRequest]:
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        records = excel_records(path, sheet)
    else:
        if sheet is not None:
            raise ValueError("--sheet requires an .xlsx workbook.")
        if suffix in {".xls", ".xlsm", ".xlsb"}:
            raise ValueError("Save the Excel workbook as .xlsx before running the script.")
        with path.open(encoding="utf-8-sig", newline="") as source:
            if suffix == ".csv":
                reader = csv.DictReader(source)
                reader.fieldnames = input_headers(reader.fieldnames or (), "The CSV")
                records = list(enumerate(reader, start=2))
            else:
                records = [
                    (number, {"cusip": value}) for number, value in enumerate(source, start=1)
                ]

    requests = []
    seen = set()
    for line, row in records:
        if None in row:
            raise ValueError(f"Line {line}: too many CSV columns.")
        raw_cusip = row.get("cusip")
        if raw_cusip is not None and not isinstance(raw_cusip, str):
            raise ValueError(f"Line {line}: store the nine-character CUSIP as text in Excel.")
        cusip = (raw_cusip or "").strip().upper()
        if not cusip and not any(value is not None and str(value).strip() for value in row.values()):
            continue
        if not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip):
            raise ValueError(f"Line {line}: expected a nine-character CUSIP.")
        if cusip in seen:
            raise ValueError(f"Line {line}: duplicate CUSIP {cusip}.")
        seen.add(cusip)
        key = str(row.get("yellow_key") or default_key or "").strip().lower()
        if key and key not in YELLOW_KEYS:
            raise ValueError(f"Line {line}: yellow_key must be Govt, Muni, Corp, Mtge or Pfd.")
        security = f"{cusip} {YELLOW_KEYS[key]}" if key else f"/cusip/{cusip}"
        price = row.get("clean_price")
        settlement = row.get("settlement_date")
        try:
            value = float(price) if price is not None and str(price).strip() else None
            if value is not None and (not isfinite(value) or value <= 0):
                raise ValueError("clean_price must be finite and positive")
            if isinstance(settlement, datetime):
                settlement = settlement.date()
            settlement_text = str(settlement).strip() if settlement is not None else ""
            day = date.fromisoformat(settlement_text).isoformat() if settlement_text else None
        except ValueError as error:
            raise ValueError(f"Line {line} ({cusip}): {error}") from error
        requests.append(BondRequest(cusip, security, value, day))
    if not requests:
        raise ValueError("Provide at least one CUSIP.")
    return requests


def empty_result(fields: tuple[str, ...]) -> dict:
    return {
        "fields": dict.fromkeys(fields),
        "field_errors": {},
        "security_error": None,
    }


def reference_data(
    sdk, session, service, securities: list[str], fields: tuple[str, ...],
    timeout: float, overrides: dict[str, str] | None = None,
) -> list[dict]:
    request = service.createRequest("ReferenceDataRequest")
    for security in securities:
        request.getElement("securities").appendValue(security)
    for field in fields:
        request.getElement("fields").appendValue(field)
    for field, value in (overrides or {}).items():
        override = request.getElement("overrides").appendElement()
        override.setElement("fieldId", field)
        override.setElement("value", value)

    queue = sdk.EventQueue()
    session.sendRequest(request, eventQueue=queue)
    deadline = monotonic() + timeout
    results = [empty_result(fields) for _ in securities]
    requested_indices = {security.casefold(): index for index, security in enumerate(securities)}
    found = set()

    try:
        while (remaining := deadline - monotonic()) > 0:
            event = queue.nextEvent(max(1, int(remaining * 1000)))
            event_type = event.eventType()
            if event_type == sdk.Event.TIMEOUT:
                break
            for message in event:
                payload = message.toPy()
                if event_type == sdk.Event.REQUEST_STATUS or payload.get("responseError"):
                    reason = payload.get("responseError") or payload.get("reason") or payload
                    raise RuntimeError(f"Bloomberg request failed: {reason}")
                for entry in payload.get("securityData", ()):
                    index = requested_indices.get(entry.get("security", "").casefold())
                    if index is None:
                        index = entry.get("sequenceNumber")
                    if not isinstance(index, int) or not 0 <= index < len(results):
                        raise RuntimeError(f"Could not match Bloomberg response: {entry.get('security')}")
                    found.add(index)
                    result = results[index]
                    if entry.get("securityError"):
                        result["security_error"] = entry["securityError"]
                    result["fields"].update(entry.get("fieldData") or {})
                    for error in entry.get("fieldExceptions", ()):
                        result["field_errors"][error["fieldId"]] = error["errorInfo"]
            if event_type == sdk.Event.RESPONSE:
                for index in range(len(results)):
                    if index not in found:
                        results[index]["security_error"] = {"message": "No response for this security"}
                return results
        raise RuntimeError(f"Bloomberg request timed out after {timeout:g} seconds.")
    finally:
        queue.purge()


def collect(
    sdk, requests: list[BondRequest], fields: tuple[str, ...],
    calculation_fields: tuple[str, ...], port: int, timeout: float,
) -> list[dict]:
    options = sdk.SessionOptions()
    options.setServerHost("localhost")
    options.setServerPort(port)
    options.setConnectTimeout(int(timeout * 1000))
    session = sdk.Session(options)
    try:
        if not session.start():
            raise RuntimeError("Could not start the Desktop API session. Check that Bloomberg Terminal is signed in.")
        if not session.openService("//blp/refdata"):
            raise RuntimeError("Could not open Bloomberg's //blp/refdata service.")
        service = session.getService("//blp/refdata")
        results = []
        for start in range(0, len(requests), 50):
            batch = requests[start:start + 50]
            snapshots = reference_data(sdk, session, service, [item.security for item in batch], fields, timeout)
            for item, snapshot in zip(batch, snapshots, strict=True):
                calculation = None
                overrides = item.overrides()
                if overrides and not snapshot["security_error"]:
                    try:
                        calculation, = reference_data(
                            sdk, session, service, [item.security], calculation_fields, timeout, overrides
                        )
                    except RuntimeError as error:
                        calculation = empty_result(calculation_fields)
                        calculation["security_error"] = {"message": str(error)}
                results.append({
                    **asdict(item), "snapshot": snapshot,
                    "calculation": calculation, "overrides": overrides,
                })
        return results
    finally:
        session.stop()


def json_value(value):
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    raise TypeError(f"Unsupported Bloomberg value: {type(value).__name__}")


def csv_value(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=json_value, allow_nan=False)
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_outputs(
    directory: Path, rows: list[dict], fields: tuple[str, ...],
    calculation_fields: tuple[str, ...],
) -> None:
    payload = {
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "snapshot_fields": fields,
        "calculation_fields": calculation_fields,
        "results": {row["cusip"]: row for row in rows},
    }
    content = json.dumps(payload, indent=2, default=json_value, allow_nan=False) + "\n"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "bloomberg.json").write_text(content, encoding="utf-8")
    with (directory / "bloomberg.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "CUSIP", "Bloomberg security", "Input clean price", "Input settlement date",
            *fields, *("CALC_" + field for field in calculation_fields),
            "Snapshot security error", "Snapshot field errors",
            "Calculation security error", "Calculation field errors",
        ])
        for row in rows:
            snapshot = row["snapshot"]
            calc = row["calculation"] or empty_result(calculation_fields)
            writer.writerow(csv_value(value) for value in (
                row["cusip"], row["security"], row["clean_price"], row["settlement_date"],
                *(snapshot["fields"].get(field) for field in fields),
                *(calc["fields"].get(field) for field in calculation_fields),
                snapshot["security_error"], snapshot["field_errors"] or None,
                calc["security_error"], calc["field_errors"] or None,
            ))


def parse_fields(value: str) -> tuple[str, ...]:
    fields = tuple(dict.fromkeys(field.strip().upper() for field in value.split(",") if field.strip()))
    if not fields or not all(re.fullmatch(r"[A-Z][A-Z0-9_]*", field) for field in fields):
        raise argparse.ArgumentTypeError("Provide a comma-separated list of Bloomberg field mnemonics.")
    return fields


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Run without arguments to pull the bundled Treasury list."
    )
    parser.add_argument("--cusips", required=True, type=Path, help="Excel (.xlsx), CSV, or text file of CUSIPs")
    parser.add_argument("--sheet", help="Excel worksheet name (default: first worksheet)")
    parser.add_argument("--yellow-key", choices=tuple(YELLOW_KEYS.values()))
    parser.add_argument("--fields", type=parse_fields, default=SNAPSHOT_FIELDS)
    parser.add_argument(
        "--bill-discount-fields", type=parse_fields, default=(),
        help="Append comma-separated Bloomberg bank-discount mnemonics verified in FLDS",
    )
    parser.add_argument("--calculation-fields", type=parse_fields, default=CALCULATION_FIELDS)
    parser.add_argument("--port", type=int, default=8194)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--output-dir", type=Path, default=Path("validation/output"))
    cli_args = sys.argv[1:]
    args = parser.parse_args(cli_args or SAMPLE_ARGS)
    if not isfinite(args.timeout) or args.timeout < 0.001:
        parser.error("--timeout must be at least 0.001 seconds")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    if not cli_args:
        print(f"Requesting live Bloomberg data for {args.cusips.name}.", flush=True)

    try:
        requests = read_requests(args.cusips, args.yellow_key, args.sheet)
        try:
            import blpapi
        except ImportError as error:
            raise RuntimeError("Install the Bloomberg blpapi package. See validation/README.md.") from error
        fields = tuple(dict.fromkeys((*args.fields, *args.bill_discount_fields)))
        results = collect(blpapi, requests, fields, args.calculation_fields, args.port, args.timeout)
        write_outputs(args.output_dir, results, fields, args.calculation_fields)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Bloomberg validation failed: {error}\n")

    resolved = sum(not row["snapshot"]["security_error"] for row in results)
    errors = sum(
        bool(result["security_error"] or result["field_errors"])
        for row in results for result in (row["snapshot"], row["calculation"]) if result
    )
    print(f"Resolved {resolved}/{len(results)} CUSIPs. {errors} responses report errors.")
    print(f"Files saved to {args.output_dir}.")
    if not resolved:
        parser.exit(1)


if __name__ == "__main__":
    main()
