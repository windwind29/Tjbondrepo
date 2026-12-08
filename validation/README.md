# Bloomberg bond validation

## Examples and saved results

- [Examples](examples/) contains the runnable Treasury, JSON, municipal batch,
  and curve scripts, along with their [sample data](examples/data/).
- [Treasury curve results](results/treasury_curve/) contains the December 8,
  2026 workbook and curve chart. The main run includes all 14 instruments and
  uses December 15 when-issued settlement for the 3Y note.

## Pull Bloomberg data

Run this script on the Windows computer where Bloomberg Terminal is signed in.
It connects to the Desktop API on `localhost:8194`. Install Bloomberg's Python
SDK in the same environment you use for the script. [Bloomberg API Library](https://professional.bloomberg.com/support/api-library/)

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url=https://blpapi.bloomberg.com/repository/releases/python/simple/ blpapi
.\.venv\Scripts\python.exe .\validation\bloomberg_bonds.py --cusips .\validation\cusips.example.csv
```

Use either a text file with one nine-character CUSIP per line or a CSV with
a `cusip` header. Keep the CUSIP column as text to preserve leading zeros.
For a text list of municipal bonds, add `--yellow-key Muni`. In a mixed CSV,
use the optional `yellow_key` column to identify each bond as Govt, Muni, Corp,
Mtge, or Pfd.

## Match a Jbond calculation

Add `clean_price` (decimal price per $100 face) and `settlement_date`
(`YYYY-MM-DD`) to a CSV row to request a separate calculation with
`YAS_BOND_PX` and `SETTLE_DT` overrides. The example CSV has the inputs used in
the Treasury comparison. Snapshot quotes and yields are collected separately.
Use `--fields` and `--calculation-fields` with comma-separated Bloomberg
mnemonics to choose other fields. Use **FLDS** in the Terminal to check field
availability, the workout basis, and which overrides apply. [Bloomberg Core User Guide](https://data.bloomberglp.com/professional/sites/4/BLPAPI-Core-User-Guide.pdf#page=31)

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
