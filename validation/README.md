# Bond validation

## Examples and saved results

Select the Jbond `.venv` interpreter in VS Code and click **Run Python File**
on any of these scripts. Running without arguments uses the bundled inputs.

| Script | Default result |
| --- | --- |
| [Treasury analytics](examples/treasury.py) | Prints cash flows, price, accrued interest, and yield in the terminal |
| [JSON contracts](examples/json_contracts.py) | Writes the Treasury input, graph, and results to `contract-output/` |
| [Municipal book](examples/muni_book.py) | Prices the 20-bond workbook with settlement on December 7, 2026 and writes JSON, CSV, and Excel to `contract-output/muni/sample/` |
| [Treasury curve](examples/treasury_curve.py) | Writes sample curve nodes and repricing to `curve-output/sample/` |

The [saved Treasury curve results](results/treasury_curve/) contain the
December 8, 2026 workbook and chart. The main run includes all 14 instruments
and uses December 15 when-issued settlement for the 3Y note.
