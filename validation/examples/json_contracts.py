"""Write the Treasury example's input, calculation graph, and results as JSON."""

import argparse
import json
from pathlib import Path

from jbond import execute


SAMPLE_OUTPUT_DIR = Path(__file__).resolve().parents[2] / "contract-output"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=SAMPLE_OUTPUT_DIR)
    output_dir = parser.parse_args().output_dir

    # Prices are per $100 face value. Coupon rates and yields are decimals.
    input_document = {
        "schemaVersion": 1,
        "marketData": {
            "quotes": {"note": {"type": "price", "value": 99.5}},
            "benchmarks": {
                "note": {"type": "price", "value": 99.90625, "settlementDate": "2026-12-07"},
            },
        },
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
    graph_document = {
        "schemaVersion": 1,
        "nodes": [
            {"id": "pricing", "operation": "treasury.price"},
            {"id": "risk", "operation": "treasury.risk", "dependsOn": ["pricing"]},
            {"id": "invoice", "operation": "treasury.invoice", "dependsOn": ["pricing"]},
            {"id": "spread", "operation": "treasury.spread", "dependsOn": ["pricing"]},
            {"id": "cashFlows", "operation": "treasury.cashFlows"},
        ],
    }
    output_document = execute(input_document, graph_document)

    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, document in (
        ("input.json", input_document),
        ("graph.json", graph_document),
        ("output.json", output_document),
    ):
        path = output_dir / filename
        path.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
