import csv
from datetime import date
from pathlib import Path

from ....instrument.bond.api.bond_builder import build_us_treasury
from ....instrument.bond.treasury_bill import TreasuryBill
from .bootstrap import TreasuryQuote


def read_bloomberg_quotes(
    path: Path, settlement: date, quote_field: str, *, bill_discount_field: str | None = None,
) -> list[TreasuryQuote]:
    """Read clean prices or, for Treasury bills, bank discount rates in percent."""
    quotes = []
    quote_field = quote_field.strip().upper()
    if bill_discount_field is not None:
        bill_discount_field = bill_discount_field.strip().upper()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        headers = [key.strip().upper() for key in reader.fieldnames or ()]
        required = {"CUSIP", "ISSUE_DT", "MATURITY", "CPN", quote_field}
        if bill_discount_field is not None:
            required.add(bill_discount_field)
        if missing := sorted(required.difference(headers)):
            raise ValueError(f"Bloomberg CSV is missing columns: {', '.join(missing)}.")
        reader.fieldnames = headers
        for line, row in enumerate(reader, start=2):
            fields = {key: (value or "").strip() for key, value in row.items() if key is not None}
            flag = fields.get("USE", "").lower()
            if flag in ("0", "false", "no"):
                continue
            if flag not in ("", "1", "true", "yes"):
                raise ValueError(f"CSV row {line}: Use must be true or false.")
            identifier = fields["CUSIP"]
            try:
                if not identifier:
                    raise ValueError("CUSIP is required.")
                if fields.get("SNAPSHOT SECURITY ERROR"):
                    raise ValueError("Bloomberg returned a security error.")
                issue = date.fromisoformat(fields["ISSUE_DT"])
                maturity = date.fromisoformat(fields["MATURITY"])
                coupon = float(fields["CPN"]) / 100
                if coupon == 0:
                    bond = TreasuryBill(issue_date=issue, maturity_date=maturity)
                else:
                    accrual = fields.get("INT_ACC_DT")
                    first = fields.get("FIRST_CPN_DT")
                    penultimate = fields.get("PENULTIMATE_COUPON_DATE")
                    bond = build_us_treasury(
                        issue_date=issue,
                        maturity_date=maturity,
                        accrual_start=date.fromisoformat(accrual) if accrual else None,
                        first_coupon_date=date.fromisoformat(first) if first else None,
                        penultimate_coupon_date=date.fromisoformat(penultimate) if penultimate else None,
                        coupon_rate=coupon,
                    )
                if isinstance(bond, TreasuryBill) and bill_discount_field is not None:
                    if not fields[bill_discount_field]:
                        raise ValueError(f"{bill_discount_field} is blank.")
                    rate = float(fields[bill_discount_field]) / 100
                    clean = bond.price_from_discount_rate(rate, settlement)
                else:
                    if not fields[quote_field]:
                        raise ValueError(f"{quote_field} is blank.")
                    clean = float(fields[quote_field])
                slope = fields.get("LINEAR_SLOPE")
                quotes.append(TreasuryQuote(
                    identifier, bond, settlement, clean,
                    segment_type=fields.get("SEGMENTTYPE", "").lower() or None,
                    linear_slope=float(slope) if slope else None,
                ))
            except (ValueError, RuntimeError) as error:
                raise ValueError(f"CSV row {line} ({identifier}): {error}") from error
    return quotes
