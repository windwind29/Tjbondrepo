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

After installing Jbond, launch the dashboard from the VS Code terminal.

```powershell
.\.venv\Scripts\python.exe -m jbond.dashboard
```

On macOS or Linux, run `python -m jbond.dashboard` with the project environment
active. Open `http://localhost:3000` in a browser. Use `--port 3001` to choose
another port if needed.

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
