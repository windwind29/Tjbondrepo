# Jbond Library

A QuantLib-backed Python library for generating fixed-rate bond cash flows and
converting between clean price and yield to maturity.

## Run the Treasury example

Start in the repository root, the folder containing `pyproject.toml`. Install
the project before running the example so Python can import `jbond` from the
`src` directory. The install also pulls in QuantLib.

### Windows PowerShell and VS Code

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe .\examples\treasury.py
.\.venv\Scripts\python.exe -m unittest discover -s testing -v
```

To use VS Code's **Run Python File** button, open the Command Palette
(`Ctrl+Shift+P`), choose **Python: Select Interpreter**, and select
`.venv\Scripts\python.exe`. If you see `ModuleNotFoundError: No module named
'jbond'`, check the selected interpreter and run the install command above.

### macOS or Linux

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/treasury.py
python -m unittest discover -s testing -v
```

### Expected result

The example uses an illustrative 4.25% Treasury note due May 15, 2029, with
$1,000 face value. The March 3, 2025 trade settles on March 4. At a 4.50% yield,
QuantLib returns the following figures.

| Measure | Result |
| --- | ---: |
| Clean price per $100 face value | 99.047461 |
| Accrued interest per $100 face value | 1.279696 |
| Dirty price per $100 face value | 100.327158 |
| Yield recovered from the clean price | 4.500000% |

The example prints nine remaining $21.25 coupons and the $1,000 principal
repayment as separate cash-flow rows.

## Python API

```python
from datetime import date

from jbond import build_us_treasury, format_cash_flows, price_from_yield, yield_from_price

bond = build_us_treasury(
    issue_date=date(2024, 5, 15),
    maturity_date=date(2029, 5, 15),
    coupon_rate=0.0425,
    face_amount=1_000,
)
settlement = bond.settlement_date(date(2025, 3, 3))
remaining_cash_flows = bond.cash_flows(after=settlement)
print(format_cash_flows(remaining_cash_flows))
prices = price_from_yield(bond, 0.045, settlement)
ytm = yield_from_price(bond, prices.clean, settlement)
```

Pass annual rates as decimals and settlement dates explicitly. Cash-flow amounts
use the supplied face amount. Prices and accrued interest are per $100 face
value. Multiply the dirty price by face amount divided by 100 to obtain the
settlement amount. The cash-flow cutoff excludes payments on the cutoff date.
Omit it to see the full schedule, or supply `accrual_start` when the interest
accrual start predates the issue date. `format_cash_flows` returns a text table
with payment dates, coupon accrual dates, and amounts in the bond's currency.
Principal rows have blank accrual dates and appear separately from coupons.

The Treasury builder uses semiannual coupons and yield compounding, Actual/Actual
(Bond), T+1 settlement, and QuantLib's U.S. Government Bond calendar. Treasury
street-convention pricing and accrued interest use scheduled coupon and
maturity dates. The cash-flow schedule shows when money is actually paid,
rolling non-business payment dates forward.

## Architecture

| Module | Role |
| --- | --- |
| `instrument/` | Defines the base instrument, the fixed-rate bond, and the Treasury builder. |
| `cash_flow_generation/` | Generates the coupon schedule and exposes the QuantLib payment leg as coupon and principal rows. |
| `pricing_models/pricing_engines/` | Wraps QuantLib's yield discounting and yield solver. |
| `testing/` | Checks payment schedules, settlement, and pricing against a hand calculation. |

## Treasury dashboard

### Windows setup in VS Code

1. Install Python 3.10 or newer. Python 3.12 works with this project.
2. On GitHub, choose **Code → Download ZIP** and extract the archive. Open the
   extracted folder containing `pyproject.toml` in VS Code.
3. Open **Terminal → New Terminal** in VS Code and run these PowerShell commands
   from that folder.

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e .
   .\.venv\Scripts\python.exe -m jbond.dashboard
   ```

   The install command installs Jbond and QuantLib. If `py` is unavailable and
   `python --version` shows Python 3.10 or newer, use `python -m venv .venv`
   for the first command.

4. Open [http://localhost:3000](http://localhost:3000). The preloaded example
   should display a **5.064212%** street yield. Keep the terminal running while
   using the dashboard. Press **Ctrl+C** to stop it.

On later runs, open a terminal in the same folder and repeat the launch
command. If port 3000 is already in use, add `--port 3001` to the launch
command and open [http://localhost:3001](http://localhost:3001).

The dashboard starts with CUSIP 91282CRX1 from the Treasury validation case.
It solves yield from a clean price or clean price from a yield, and it accepts
decimal prices and Treasury quotes such as `99-16` or `99-29+`. Use an
alternate quote on the same bond or enter a benchmark yield for another bond.
The dashboard reports the yield difference in basis points, a price–yield
curve, modified duration, convexity, position DV01, the settlement invoice,
and future cash flows. Convexity is shown divided by 100 to match the scale
in the reference screen. Position DV01 uses the price derivative at the
calculated yield. Market data and curve-based spreads require separate inputs
and are outside this dashboard's scope.

## JSON contracts

The **JSON contracts** view shows the form's input, the calculation graph, and
the results. Edit the input and graph to run a separate calculation, or use
**Load form run** to refresh the editors from the latest form calculation.
Each document can be downloaded as JSON. Contract results stay in the output
editor so the form retains its own inputs and results.

The same executor is available directly in Python.

```python
from jbond import execute

input_document = {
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
graph_document = {
    "schemaVersion": 1,
    "nodes": [
        {"id": "pricing", "operation": "treasury.price", "dependsOn": []},
        {"id": "risk", "operation": "treasury.risk", "dependsOn": ["pricing"]},
    ],
}
output_document = execute(input_document, graph_document)
print(output_document["results"]["note"]["pricing"]["yield"])
```

Both contracts use `schemaVersion: 1`. Rates are decimals, prices are per
$100 face, face amounts are in USD, and dates use `YYYY-MM-DD`.
`accrualStart` is optional. Quotes and optional benchmark quotes are keyed by
`positionId` under `marketData.quotes` and `marketData.benchmarks`.
A price benchmark uses the same bond terms and requires its own
`settlementDate`. A yield benchmark takes a decimal yield directly.

The executor runs the graph for each position and returns results keyed by
position ID and node ID. The available operations are `treasury.price`,
`treasury.risk`, `treasury.invoice`, `treasury.spread`,
`treasury.priceYieldCurve`, and `treasury.cashFlows`. Risk, invoice, spread,
and the price–yield curve each depend on one pricing node. Cash flows can run
by themselves. Use `jbond.default_graph()` for the full dashboard graph.
