# Jbond Library

QuantLib-backed Python analytics for fixed-rate U.S. Treasury and municipal
bonds. The **ORCA bond** dashboard includes single-bond analytics and a
municipal portfolio view.

## Treasury dashboard

### Windows setup in VS Code

1. Install Python 3.10 or newer. Python 3.12 works with this project.
2. In GitHub, choose **Code → Download ZIP**, then extract the archive. In VS Code,
   open the extracted folder containing `pyproject.toml`.
3. In the VS Code PowerShell terminal, run:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e .
   .\.venv\Scripts\python.exe -m jbond.dashboard
   ```

4. Open [http://localhost:3000](http://localhost:3000). The preloaded Treasury
   should show **5.064212%** street yield. Press **Ctrl+C** in the terminal to stop
   the dashboard.

The install command includes QuantLib. If `py` is unavailable, use
`python -m venv .venv` with Python 3.10 or newer.

Open **Portfolio** for the 20-bond example, or select a CUSIP in
**Bond Analytics**. Selecting a bond loads its book terms and quote and runs
the calculation. You can change its price or yield, settlement, and face amount.
Select **Customized bond** to enter your own Treasury or municipal terms.
For a customized muni with calls, enter one `YYYY-MM-DD, price` pair per line.

## Run the Treasury example

The [Treasury example](examples/treasury.py) shows how to call the Python API for
cash flows, clean and dirty price, and yield.

```powershell
.\.venv\Scripts\python.exe .\examples\treasury.py
.\.venv\Scripts\python.exe -m unittest discover -s testing -v
```

## JSON contracts

### Get the input and graph

- **From the dashboard**: On **Analytics**, click **Calculate**. Open **JSON contracts**
  and click **Load form run**. Click **Download** next to **Input JSON** and
  **Graph JSON**, then save `input.json` and `graph.json` in a `contract-output`
  folder next to `pyproject.toml`.
- **From Python**: Run the [JSON generator](examples/json_contracts.py) in the
  VS Code PowerShell terminal. It creates `contract-output` and writes
  `input.json`, `graph.json`, and `output.json` there. Rerunning it replaces
  those three files.

  ```powershell
  .\.venv\Scripts\python.exe .\examples\json_contracts.py
  ```

### Run the Treasury example with those files

From the folder containing `pyproject.toml`, run:

```powershell
.\.venv\Scripts\python.exe .\examples\treasury.py `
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

The [sample Excel workbook](examples/data/muni_book/muni_bond_book.xlsx)
contains 20 municipal bonds. From the repo folder in VS Code PowerShell, run:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[excel]"
.\.venv\Scripts\python.exe .\examples\muni_book.py `
  --book .\examples\data\muni_book\muni_bond_book.xlsx `
  --settlement 2026-12-07
```

The batch writes the same three JSON files as a single-bond run, all in
`contract-output\muni`. The repository includes a completed sample run.

| File | Contents |
| --- | --- |
| [input.json](examples/data/muni_book/input.json) | All 20 bonds, their clean prices, call schedules, and a shared settlement date |
| [graph.json](examples/data/muni_book/graph.json) | One `muni.price` calculation applied to every position |
| [output.json](examples/data/muni_book/output.json) | All 20 results in one file, keyed by CUSIP |

Open `contract-output\muni\results.xlsx` for the Excel results. The **Summary**
sheet has one row per CUSIP with prices, yields, workout, and settlement. The
**Call Yields** sheet lists the yield for each remaining call date. The
repository includes a [sample results workbook](examples/data/muni_book/results.xlsx)
and a flat [summary CSV](examples/data/muni_book/summary.csv).

This example uses semiannual coupons and 30/360 Bond Basis. It uses the dated
date as the issue date because the sheet has no separate issue date, and
reports prices and accrued interest per $100 face. Use the settlement date
that applies to your own quotes.

## Bloomberg validation

The [Windows validation guide](validation/README.md) shows how to pull Bloomberg
bond terms, quotes, and analytics from a CUSIP list into CSV and JSON.
