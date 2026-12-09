"""Bootstrap a Treasury curve from a CSV. Run without arguments for the bundled sample."""

import argparse
import csv
from datetime import date
from pathlib import Path
import sys

from jbond import TreasuryBill
from jbond.market_data.curve.construction import bootstrap_treasury_curve
from jbond.market_data.curve.construction.bloomberg import read_bloomberg_quotes


EXAMPLE_DIR = Path(__file__).resolve().parent
SAMPLE_ARGS = [
    "--quotes", str(EXAMPLE_DIR / "data" / "treasury_curve_quotes.csv"),
    "--quote-field", "PX_BID",
    "--bill-discount-field", "BILL_DISCOUNT",
    "--base-date", "2025-12-05",
    "--settlement", "2025-12-08",
    "--output-dir", str(EXAMPLE_DIR.parents[1] / "curve-output" / "sample"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quotes", type=Path, required=True)
    parser.add_argument("--quote-field", required=True, help="Bloomberg clean price column, e.g. PX_BID")
    parser.add_argument("--bill-discount-field", help="Optional bill bank discount rate column in percent")
    parser.add_argument("--base-date", type=date.fromisoformat, required=True)
    parser.add_argument("--settlement", type=date.fromisoformat, required=True)
    parser.add_argument("--segment-type", choices=("constant", "linear", "quadratic", "cubic"), default="constant")
    parser.add_argument("--connect-method", choices=("segmentRatio", "midPoint"), default="segmentRatio")
    parser.add_argument("--output-dir", type=Path, default=Path("curve-output"))
    cli_args = sys.argv[1:]
    args = parser.parse_args(cli_args or SAMPLE_ARGS)
    if not cli_args:
        print("Running the bundled Treasury curve sample.")

    try:
        quotes = read_bloomberg_quotes(
            args.quotes, args.settlement, args.quote_field, bill_discount_field=args.bill_discount_field,
        )
        result = bootstrap_treasury_curve(
            args.base_date, quotes, segment_type=args.segment_type, connect_method=args.connect_method,
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        curve_path = args.output_dir / "curve.csv"
        repricing_path = args.output_dir / "repricing.csv"
        with curve_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["Date", "Discount factor", "Continuous zero rate", "Instantaneous forward rate"])
            for day in (result.curve.base_date, *(segment.end for segment in result.curve.segments)):
                writer.writerow([day, result.curve.discount(day), result.curve.zero_rate(day), result.curve.forward_rate(day)])
        with repricing_path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow([
                "CUSIP", "Settlement", "Pillar", "Quote field", "Market clean", "Model clean", "Price error",
                "Market bill discount rate (%)", "Model bill discount rate (%)",
            ])
            bonds = {quote.identifier: quote.bond for quote in quotes}
            for row in result.repricing:
                bond = bonds[row.identifier]
                source = args.quote_field
                bill_rates = (None, None)
                if isinstance(bond, TreasuryBill):
                    source = args.bill_discount_field or source
                    bill_rates = (
                        100 * bond.discount_rate_from_price(row.market_clean_price, args.settlement),
                        100 * bond.discount_rate_from_price(row.model_clean_price, args.settlement),
                    )
                writer.writerow([
                    row.identifier, args.settlement, row.pillar, source, row.market_clean_price,
                    row.model_clean_price, row.error, *bill_rates,
                ])
    except (OSError, ValueError, RuntimeError, ArithmeticError) as error:
        parser.exit(1, f"Could not build the Treasury curve: {error}\n")

    maximum_error = max(abs(row.error) for row in result.repricing)
    print(f"Calibrated {len(result.repricing)} pillars. Max clean price error: {maximum_error:.8g} per $100.")
    print(f"Wrote {curve_path} and {repricing_path}.")


if __name__ == "__main__":
    main()
