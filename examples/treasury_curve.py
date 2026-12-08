"""Bootstrap a Treasury curve from the Bloomberg validation CSV."""

import argparse
import csv
from datetime import date
from pathlib import Path

from jbond.market_data.curve.construction import bootstrap_treasury_curve
from jbond.market_data.curve.construction.bloomberg import read_bloomberg_quotes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quotes", type=Path, required=True)
    parser.add_argument("--quote-field", required=True, help="Bloomberg clean price column, e.g. PX_BID")
    parser.add_argument("--base-date", type=date.fromisoformat, required=True)
    parser.add_argument("--settlement", type=date.fromisoformat, required=True)
    parser.add_argument("--segment-type", choices=("constant", "linear", "quadratic", "cubic"), default="constant")
    parser.add_argument("--connect-method", choices=("segmentRatio", "midPoint"), default="segmentRatio")
    parser.add_argument("--output-dir", type=Path, default=Path("curve-output"))
    args = parser.parse_args()

    try:
        quotes = read_bloomberg_quotes(args.quotes, args.settlement, args.quote_field)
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
            ])
            for row in result.repricing:
                writer.writerow([
                    row.identifier, args.settlement, row.pillar, args.quote_field, row.market_clean_price,
                    row.model_clean_price, row.error,
                ])
    except (OSError, ValueError, RuntimeError, ArithmeticError) as error:
        parser.exit(1, f"Could not build the Treasury curve: {error}\n")

    maximum_error = max(abs(row.error) for row in result.repricing)
    print(f"Calibrated {len(result.repricing)} pillars. Max clean price error: {maximum_error:.8g} per $100.")
    print(f"Wrote {curve_path} and {repricing_path}.")


if __name__ == "__main__":
    main()
