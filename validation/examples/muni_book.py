"""Read the municipal bond workbook and run one batch of price and yield analytics."""

import argparse
import csv
from datetime import date, datetime
import json
from pathlib import Path
import re
import sys

from jbond import execute


EXAMPLE_DIR = Path(__file__).resolve().parent
SAMPLE_ARGS = [
    "--book", str(EXAMPLE_DIR / "data" / "muni_book" / "muni_bond_book.xlsx"),
    "--settlement", "2026-12-07",
    "--output-dir", str(EXAMPLE_DIR.parents[1] / "contract-output" / "muni" / "sample"),
]

REQUIRED_COLUMNS = (
    "CUSIP", "MATURITY", "COUPON", "PRICE", "First Coupon",
    "Interest Accrual date", "Penultimate Coupon Date", "Call Schedule",
)
SUMMARY_HEADERS = (
    "CUSIP", "Clean price", "Accrued per 100", "Dirty price",
    "Yield to maturity (%)", "Yield to first call (%)", "Yield to worst (%)",
    "Workout date", "Workout type", "Workout price",
)


def date_cell(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def parse_calls(description: object) -> list[dict]:
    text = str(description or "").strip()
    if not text or text.casefold() == "none":
        return []
    dates, price = text.rsplit(",", 1)
    annual = re.fullmatch(r"(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2}) annually", dates)
    if annual:
        start, end = (date.fromisoformat(value) for value in annual.groups())
        if end < start or (start.month, start.day) != (end.month, end.day):
            raise ValueError("Annual call range requires an ordered pair of matching month and day")
        call_dates = [start.replace(year=year) for year in range(start.year, end.year + 1)]
    else:
        call_dates = [date.fromisoformat(value.strip()) for value in dates.split(" and ")]
    return [{"date": day.isoformat(), "price": float(price)} for day in call_dates]


def read_book(path: Path, settlement: date) -> dict:
    try:
        from openpyxl import load_workbook
    except ImportError as error:
        raise ValueError('Install the Excel extra with python -m pip install -e ".[excel]"') from error

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook["Test"] if "Test" in workbook.sheetnames else workbook.active
        rows = sheet.values
        header = next(rows, ())
        columns = {str(name).strip().casefold(): index for index, name in enumerate(header)}
        for label in REQUIRED_COLUMNS:
            if label.casefold() not in columns:
                raise ValueError(f"Missing column: {label}")
        indices = [columns[label.casefold()] for label in REQUIRED_COLUMNS]
        positions, quotes = [], {}
        for row_number, row in enumerate(rows, start=2):
            if all(value is None for value in row):
                continue
            try:
                cusip, maturity, coupon, price, first, accrual, penultimate, calls = (
                    row[index] for index in indices
                )
                if not isinstance(cusip, str) or not cusip.strip():
                    raise ValueError("CUSIP must be nonempty text to preserve leading zeros")
                position_id = cusip.strip()
                dated = date_cell(accrual).isoformat()
                positions.append({
                    "positionId": position_id,
                    "instrumentType": "usMunicipal",
                    "issueDate": dated,
                    "accrualStart": dated,
                    "maturityDate": date_cell(maturity).isoformat(),
                    "couponRate": float(coupon),
                    "faceAmount": 100,
                    "firstCouponDate": date_cell(first).isoformat() if first else None,
                    "penultimateCouponDate": date_cell(penultimate).isoformat() if penultimate else None,
                    "callSchedule": parse_calls(calls),
                })
                quotes[position_id] = {"type": "price", "value": float(price)}
            except (ValueError, TypeError) as error:
                raise ValueError(f"{sheet.title} row {row_number}: {error}") from error
    finally:
        workbook.close()

    return {
        "schemaVersion": 1,
        "marketData": {"quotes": quotes},
        "positions": positions,
        "runConfig": {"settlementDate": settlement.isoformat()},
    }


def summary_rows(output: dict):
    for cusip, nodes in output["results"].items():
        result = nodes["pricing"]
        yield (
            cusip, result["clean"], result["accrued"], result["dirty"],
            result["yield_to_maturity"], result["yield_to_call"], result["yield_to_worst"],
            result["workout_date"], result["workout_type"], result["workout_price"],
        )


def write_summary(path: Path, output: dict) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(SUMMARY_HEADERS)
        for (
            cusip, clean, accrued, dirty, ytm, ytc, ytw, workout_date, workout_type, workout_price,
        ) in summary_rows(output):
            writer.writerow([
                cusip, f"{clean:.6f}", f"{accrued:.6f}", f"{dirty:.6f}",
                f"{100 * ytm:.6f}", "" if ytc is None else f"{100 * ytc:.6f}",
                f"{100 * ytw:.6f}", workout_date, workout_type, workout_price,
            ])


def write_results_workbook(path: Path, output: dict, settlement: date) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    summary.append([*SUMMARY_HEADERS, "Settlement"])
    for (
        cusip, clean, accrued, dirty, ytm, ytc, ytw, workout_date, workout_type, workout_price,
    ) in summary_rows(output):
        summary.append([
            cusip, clean, accrued, dirty, ytm, ytc, ytw, date.fromisoformat(workout_date),
            workout_type, workout_price, settlement,
        ])

    calls = workbook.create_sheet("Call Yields")
    calls.append(["CUSIP", "Call date", "Call price", "Yield to call (%)"])
    for cusip, nodes in output["results"].items():
        for call in nodes["pricing"]["call_yields"]:
            calls.append([cusip, date.fromisoformat(call["date"]), call["price"], call["yield"]])

    price, percent, day = "0.000000", "0.000000%", "yyyy-mm-dd"
    formats = (
        (summary, ("@", price, price, price, percent, percent, percent, day, "General", price, day)),
        (calls, ("@", day, price, percent)),
    )
    for sheet, column_formats in formats:
        sheet.freeze_panes = "B2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor="193C60")
            cell.font = Font(bold=True, color="FFFFFF")
            sheet.column_dimensions[get_column_letter(cell.column)].width = max(16, len(cell.value) + 4)
        for row in sheet.iter_rows(min_row=2):
            row[0].data_type = "s"
            for cell, number_format in zip(row, column_formats, strict=True):
                cell.number_format = number_format
    workbook.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Run without arguments to price the bundled municipal book."
    )
    parser.add_argument("--book", required=True, type=Path, help="Path to the source XLSX workbook")
    parser.add_argument("--settlement", required=True, type=date.fromisoformat)
    parser.add_argument("--output-dir", type=Path, default=Path("contract-output/muni"))
    cli_args = sys.argv[1:]
    args = parser.parse_args(cli_args or SAMPLE_ARGS)
    if not cli_args:
        print("Running the bundled municipal book sample.")
    try:
        results_path = args.output_dir / "results.xlsx"
        if args.book.resolve() == results_path.resolve():
            raise ValueError("Choose an output folder that keeps results.xlsx separate from the source book.")
        input_document = read_book(args.book, args.settlement)
        graph = {"schemaVersion": 1, "nodes": [{"id": "pricing", "operation": "muni.price"}]}
        output = execute(input_document, graph)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, document in (("input", input_document), ("graph", graph), ("output", output)):
            path = args.output_dir / f"{name}.json"
            path.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        write_summary(args.output_dir / "summary.csv", output)
        write_results_workbook(results_path, output, args.settlement)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not run the municipal book: {error}\n")
    print(f"Priced {len(output['results'])} positions. Files written to {args.output_dir}")


if __name__ == "__main__":
    main()
