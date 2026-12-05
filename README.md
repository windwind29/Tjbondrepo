# Jbond Library

QuantLib-backed Python analytics for fixed-rate U.S. Treasuries. Calculate
price, yield, benchmark spread, risk, settlement amounts, and cash flows in
Python or in the **ORCA bond** dashboard.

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

## Run the Treasury example

The [Treasury example](examples/treasury.py) shows how to call the Python API for
cash flows, clean and dirty price, and yield.

```powershell
.\.venv\Scripts\python.exe .\examples\treasury.py
.\.venv\Scripts\python.exe -m unittest discover -s testing -v
```

## JSON contracts

Generate the same three documents used by the dashboard's **JSON contracts**
view with the [Python example](examples/json_contracts.py).

```powershell
.\.venv\Scripts\python.exe .\examples\json_contracts.py
```

The script writes `input.json`, `graph.json`, and `output.json` to
`contract-output\`. Use `--output-dir` to choose another folder. Rerunning the
script replaces those three files.

To run the Treasury example using JSON files from this generator or downloaded
from the dashboard, pass the input and graph paths and choose an output path.

```powershell
.\.venv\Scripts\python.exe .\examples\treasury.py --input .\contract-output\input.json --graph .\contract-output\graph.json --output .\contract-output\output.json
```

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
