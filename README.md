# Jbond Library

QuantLib-backed Python analytics for fixed-rate U.S. Treasury and municipal
bonds. The **ORCA bond** dashboard includes single-bond analytics and a
municipal portfolio view.

## Treasury dashboard

The [dashboard folder](dashboard/) contains the web server, frontend, and sample
portfolio. It uses the analytics and pricing contracts in [the Jbond library](src/jbond/).

### Windows setup in VS Code

1. Install Python 3.10 or newer. Python 3.12 works with this project.
2. In GitHub, choose **Code → Download ZIP**, then extract the archive. In VS Code,
   open the extracted folder containing `pyproject.toml`.
3. In the VS Code PowerShell terminal, run:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e .
   .\.venv\Scripts\python.exe -m dashboard
   ```

4. Open [http://localhost:3000](http://localhost:3000). The preloaded Treasury
   should show **5.064212%** street yield. Press **Ctrl+C** in the terminal to stop
   the dashboard.

The install command includes QuantLib. If `py` is unavailable, use
`python -m venv .venv` with Python 3.10 or newer. The original
`python -m jbond.dashboard` command also works.

Open **Portfolio** for the 20-bond example, or select a CUSIP in
**Bond Analytics**. Selecting a bond loads its book terms and quote and runs
the calculation. You can change its price or yield, settlement, and face amount.
Select **Customized bond** to enter your own Treasury or municipal terms.
For a customized muni with calls, enter one `YYYY-MM-DD, price` pair per line.

## Run the Treasury example

The [Treasury example](validation/examples/treasury.py) shows how to call the Python API for
cash flows, clean and dirty price, and yield. Select the Jbond `.venv`
interpreter and click **Run Python File** in VS Code, or use PowerShell.

```powershell
.\.venv\Scripts\python.exe .\validation\examples\treasury.py
.\.venv\Scripts\python.exe -m unittest discover -s testing -v
```

## JSON contracts

### Get the input and graph

- **From the dashboard**: On **Analytics**, click **Calculate**. Open **JSON contracts**
  and click **Load form run**. Click **Download** next to **Input JSON** and
  **Graph JSON**, then save `input.json` and `graph.json` in a `contract-output`
  folder next to `pyproject.toml`.
- **From Python**: Open the [JSON generator](validation/examples/json_contracts.py) in
  VS Code and click **Run Python File**. It creates `contract-output` in the repo and writes
  `input.json`, `graph.json`, and `output.json` there. Rerunning it replaces
  those three files.

  ```powershell
  .\.venv\Scripts\python.exe .\validation\examples\json_contracts.py
  ```

### Run the Treasury example with those files

From the folder containing `pyproject.toml`, run:

```powershell
.\.venv\Scripts\python.exe .\validation\examples\treasury.py `
  --input .\contract-output\input.json `
  --graph .\contract-output\graph.json `
  --output .\contract-output\replayed-output.json
```

Open `contract-output\replayed-output.json` in VS Code. With the example
inputs, the street yield under `pricing` is about `0.05064212` (**5.064212%**).

**Input** contains the position, market quotes, and settlement date. **Graph**
lists the analytics nodes and their dependencies. **Output** contains the
results of `jbond.execute(input_document, graph_document)`, keyed by position
and node. Rates use decimals, prices are per $100 of face value, and dates use
`YYYY-MM-DD`. The input and graph can be pasted into the dashboard and run again.

For irregular coupon periods, pass `first_coupon_date` and/or
`penultimate_coupon_date` to `build_us_treasury`. The first date ends the opening
period, and the penultimate coupon date starts the final period.
The dashboard offers both fields, and JSON uses `firstCouponDate` and
`penultimateCouponDate` on the position. With both blank, the schedule runs backward
from maturity as before. A first date alone anchors forward generation. A
penultimate date anchors backward generation.

## Municipal bond batch example

The [sample Excel workbook](validation/examples/data/muni_book/muni_bond_book.xlsx)
contains 20 municipal bonds. Install the Excel extra from the repo folder
in VS Code PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[excel]"
```

Open [muni_book.py](validation/examples/muni_book.py) and click **Run Python File**
to price the bundled workbook and save results to `contract-output/muni/sample/`.
Use arguments to select a workbook and settlement date explicitly.

```powershell
.\.venv\Scripts\python.exe .\validation\examples\muni_book.py `
  --book .\validation\examples\data\muni_book\muni_bond_book.xlsx `
  --settlement 2026-12-07
```

The batch writes the same three JSON files as a single-bond run. With explicit
arguments, the default output folder is `contract-output\muni`. The repository
includes a completed sample run.

| File | Contents |
| --- | --- |
| [input.json](validation/examples/data/muni_book/input.json) | All 20 bonds, their clean prices, call schedules, and a shared settlement date |
| [graph.json](validation/examples/data/muni_book/graph.json) | One `muni.price` calculation applied to every position |
| [output.json](validation/examples/data/muni_book/output.json) | All 20 results in one file, keyed by CUSIP |

Open `results.xlsx` in your output folder for the Excel results. The **Summary**
sheet has one row per CUSIP with prices, yields, workout, and settlement. The
**Call Yields** sheet lists the yield for each remaining call date. The
repository includes a [sample results workbook](validation/examples/data/muni_book/results.xlsx)
and a flat [summary CSV](validation/examples/data/muni_book/summary.csv).

This example uses semiannual coupons and 30/360 Bond Basis. It uses the dated
date as the issue date because the sheet has no separate issue date, and
reports prices and accrued interest per $100 face. Use the settlement date
that applies to your own quotes.

## Validation examples

The [validation guide](validation/README.md) lists the bundled examples and
where each script writes its results.

## Treasury bill pricing

`TreasuryBill` converts between an ACT/360 bank discount rate and a price per
$100 face using actual days from settlement to contractual maturity. A bill
has one principal payment and zero accrued interest.

```python
from datetime import date
from jbond import TreasuryBill

settlement = date(2026, 1, 8)
bill = TreasuryBill(issue_date=settlement, maturity_date=date(2026, 4, 9))
price = bill.price_from_discount_rate(0.045, settlement)  # 98.8625 per $100
rate = bill.discount_rate_from_price(price, settlement)  # 0.045, or 4.50%
```

## Treasury curve bootstrap

The [December 8, 2026 validation workbook](validation/results/treasury_curve/treasury_curve.xlsx)
contains the 14-instrument input, curve nodes, and per-bond repricing. The
[curve chart](validation/results/treasury_curve/treasury_curve.png) uses
December 15 when-issued settlement for the 3Y note and December 9 for the
other instruments.

Open [treasury_curve.py](validation/examples/treasury_curve.py) in VS Code and
click **Run Python File** with the Jbond virtual environment selected. With
no arguments, the script uses `SAMPLE_ARGS` and writes `curve.csv` and
`repricing.csv` to `curve-output/sample/`. The bundled quotes are synthetic.

To set the arguments explicitly, run this from VS Code PowerShell.

```powershell
.\.venv\Scripts\python.exe .\validation\examples\treasury_curve.py `
  --quotes .\validation\examples\data\treasury_curve_quotes.csv --quote-field PX_BID `
  --bill-discount-field BILL_DISCOUNT `
  --base-date 2025-12-05 --settlement 2025-12-08
```

To use quotes from Excel, save the quote sheet as **CSV UTF-8** and pass it as
`--quotes`. Use the [sample CSV](validation/examples/data/treasury_curve_quotes.csv)
as a template. Include `CUSIP`, `ISSUE_DT`, `MATURITY`, `CPN`, and a decimal
clean price column. Export dates as `YYYY-MM-DD` and enter coupons in
percentage points, such as `4.625` for 4.625%. Use `CPN=0` for bills.
`INT_ACC_DT` and `FIRST_CPN_DT` are optional. Set `--quote-field` to your
clean price column and use the as-of and settlement dates for your quotes.
Use one nominal Treasury per distinct pillar.
Use `--bill-discount-field` when bills are quoted as bank discount rates in
percent, such as `4.50`. The loader converts those quotes to prices before
calibration. Coupon Treasuries continue to use the clean-price column.

The first pass fits constant instantaneous forwards. Use `--segment-type`
to select `linear`, `quadratic`, or `cubic` for the second pass. Optional CSV
columns `SegmentType`, `Use`, and `Linear_Slope` control individual instruments.
Quadratic and cubic joins use `--connect-method segmentRatio` by default or
`midPoint` for equal weighting. At the ends, the bootstrap uses flat
extrapolation of the adjacent first-pass rates. Beyond the last pillar,
the calibrated main curve extends at its terminal forward rate.

Open `curve-output\curve.csv` for discount factors, continuous zero rates, and
instantaneous forward rates, and `curve-output\repricing.csv` for market and
model clean prices and bill discount rates. Curve time uses ACT/365 Fixed. Pillars use the latest
remaining payment or accrual end date. Calibration discounts the actual
payment dates and measures each price at its settlement date.

From Python, import `bootstrap_treasury_curve` from
`jbond.market_data.curve.construction`. Its result includes the initial and
final curves and per-instrument repricing. Use `ForwardJump` from
`jbond.market_data.curve` for additive turn and event shifts. Calibration
includes the fixed jumps. When segment types are mixed, the second pass
retains constant segments and reports any resulting clean-price residual.
