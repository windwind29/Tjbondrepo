"""Calculate Treasury analytics directly or run a pair of JSON contracts."""

import argparse
from datetime import date
import json
from pathlib import Path

from jbond import build_us_treasury, execute, format_cash_flows, price_from_yield, yield_from_price


def run_direct_example() -> None:
    face_amount = 1_000.0
    bond = build_us_treasury(
        issue_date=date(2024, 5, 15),
        maturity_date=date(2029, 5, 15),
        coupon_rate=0.0425,
        face_amount=face_amount,
    )
    settlement = bond.settlement_date(date(2025, 3, 3))
    input_yield = 0.045
    prices = price_from_yield(bond, input_yield, settlement)
    recovered_yield = yield_from_price(bond, prices.clean, settlement)

    print(f"4.25% Treasury note due 2029-05-15 | Face amount USD {face_amount:,.2f}")
    print(f"Settlement {settlement} | Input yield {input_yield:.4%}")
    print()
    print(format_cash_flows(bond.cash_flows(after=settlement)))
    print()

    print(f"Clean price per 100  {prices.clean:>10.6f}")
    print(f"Accrued per 100      {prices.accrued:>10.6f}")
    print(f"Dirty price per 100  {prices.dirty:>10.6f}")
    print(f"Yield from price     {recovered_yield:>10.6%}")


def run_json_example(input_path: Path, graph_path: Path, output_path: Path) -> None:
    if output_path.resolve() in (input_path.resolve(), graph_path.resolve()):
        raise ValueError("Choose an output path different from the input and graph paths.")
    input_document = json.loads(input_path.read_text(encoding="utf-8-sig"))
    graph_document = json.loads(graph_path.read_text(encoding="utf-8-sig"))
    output_document = execute(input_document, graph_document)
    content = json.dumps(output_document, indent=2, allow_nan=False) + "\n"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content, encoding="utf-8")
    print(f"Wrote {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Path to the input JSON document")
    parser.add_argument("--graph", type=Path, help="Path to the graph JSON document")
    parser.add_argument("--output", type=Path, help="Path for the output JSON document")
    args = parser.parse_args()
    paths = (args.input, args.graph, args.output)
    if not any(paths):
        run_direct_example()
        return
    if not all(paths):
        parser.error("provide --input, --graph, and --output together")
    try:
        run_json_example(*paths)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not run the JSON contracts: {error}\n")


if __name__ == "__main__":
    main()
