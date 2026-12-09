# Bloomberg bond validation

## Examples and saved results

Select the Jbond `.venv` interpreter in VS Code and click **Run Python File**
on any of these scripts. Running without arguments uses the bundled inputs.

| Script | Default result |
| --- | --- |
| [Treasury analytics](examples/treasury.py) | Prints cash flows, price, accrued interest, and yield in the terminal |
| [JSON contracts](examples/json_contracts.py) | Writes the Treasury input, graph, and results to `contract-output/` |
| [Municipal book](examples/muni_book.py) | Prices the 20-bond workbook with settlement on December 7, 2026 and writes JSON, CSV, and Excel to `contract-output/muni/sample/` |
| [Treasury curve](examples/treasury_curve.py) | Writes sample curve nodes and repricing to `curve-output/sample/` |
| [Bloomberg bonds](bloomberg_bonds.py) | Requests live Bloomberg data for the 14 Treasury CUSIPs and writes CSV and JSON to `validation/output/treasury-sample/` |

The [saved Treasury curve results](results/treasury_curve/) contain the
December 8, 2026 workbook and chart. The main run includes all 14 instruments
and uses December 15 when-issued settlement for the 3Y note.

## Pull Bloomberg data

Run this script on the Windows computer where Bloomberg Terminal is signed in.
It connects to the Desktop API on `localhost:8194`. The Bloomberg mobile app
cannot host that connection. Sign in on the Windows computer and run these
commands in PowerShell from the repo root. The first command creates `.venv`
if you skipped the Jbond setup. [Bloomberg API Library](https://professional.bloomberg.com/support/api-library/)

```powershell
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3 -m venv .venv }
.\.venv\Scripts\python.exe -m pip install "openpyxl>=3.1,<4"
.\.venv\Scripts\python.exe -m pip install --index-url=https://blpapi.bloomberg.com/repository/releases/python/simple/ blpapi
```

In VS Code, select the `.venv` Python interpreter, open
[bloomberg_bonds.py](bloomberg_bonds.py), and click **Run Python File**.
With no arguments, the script reads `treasury_cusips.xlsx` next to it and
saves the exports to `validation/output/treasury-sample/`. To use your own
workbook, pass its name in PowerShell.

```powershell
.\.venv\Scripts\python.exe .\validation\bloomberg_bonds.py --cusips .\my-cusips.xlsx
```

The [example workbook](treasury_cusips.xlsx) lists the 14 securities used in the
December 2026 Treasury curve. The script requests a current snapshot, so prices
can differ from the saved curve and quotes for matured bills may be unavailable.
For your own `.xlsx` or CSV, put `CUSIP` in the first row and use one
nine-character CUSIP per row. Format the Excel column as **Text** before
entering CUSIPs to preserve leading zeros. Use `--sheet "Sheet name"` to select
a worksheet, or leave it out to use the first sheet. A text file with one
CUSIP per line also works. Use `--yellow-key Muni` for a list of munis, or
specify `yellow_key` per row in Excel or CSV for mixed lists.

The snapshot requests issue date (`ISSUE_DT`), maturity (`MATURITY`), coupon
(`CPN`), first coupon date (`FIRST_CPN_DT`), accrual start (`INT_ACC_DT`),
bid, ask, and last quotes, decimal mid price (`PX_DEC_MID`), and yield to
maturity where available. The exports retain Bloomberg's field names and units.

### Treasury-bill discount quotes

In the Terminal, open **FLDS** for a sample bill such as `912797WS2 Govt` and
look up the bid, ask, or mid **bank discount** fields for your quote source.
Append `--bill-discount-fields "FIELD1,FIELD2"` to the command using the exact
mnemonics from FLDS. They appear under their own field names in both exports.
Check the quote basis and units in FLDS before using a bill quote for
calibration. A bank discount quote of 4.16% is `4.16` in percentage points
and `0.0416` as a decimal rate. [Bloomberg Core User Guide](https://data.bloomberglp.com/professional/sites/4/BLPAPI-Core-User-Guide.pdf#page=31)

## Match a Jbond calculation

Add `clean_price` (decimal price per $100 face) and `settlement_date`
(`YYYY-MM-DD` or an Excel date) to an Excel or CSV row to request a separate calculation with
`YAS_BOND_PX` and `SETTLE_DT` overrides. The example CSV has the inputs used in
the Treasury comparison. Snapshot quotes and yields are collected separately.
Use `--fields` and `--calculation-fields` with comma-separated Bloomberg
mnemonics to choose other fields. Use **FLDS** in the Terminal to check field
availability, the workout basis, and which overrides apply.

Compare yields on the same price, settlement date, and workout basis. The
export keeps Bloomberg's values in their returned units. For example, convert a
Bloomberg yield quoted as `5.064212` percent to `0.05064212` before comparing it
with Jbond's decimal yield.

## Files

- `validation/output/bloomberg.csv` has one row per CUSIP. `CALC_` columns hold
  the separate calculation request results.
- `validation/output/bloomberg.json` includes input overrides, the retrieval
  time, and Bloomberg's per-security and per-field errors.

Blank fields stay blank in CSV and become `null` in JSON. Check the error
columns when a bond or field is unavailable under your Bloomberg permissions.
Use `--output-dir` to choose a different output folder. The default output
folder is ignored by Git.
