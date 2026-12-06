from dataclasses import dataclass
from datetime import date
from math import isfinite

from ..instrument.bond.api.bond_builder import build_us_treasury
from ..instrument.bond.fixed_rate import FixedRateBond
from ..instrument.bond.municipal import Call, MunicipalBond


def _object(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object.")
    return value


def _identifier(value, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string.")
    return value


def _number(value, label: str) -> float:
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{label} must be a finite JSON number.")
    return float(value)


def read_date(value, label: str) -> date:
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        except ValueError:
            pass
    raise ValueError(f"{label} must be a date in YYYY-MM-DD format.")


def _versioned(value, label: str) -> dict:
    document = _object(value, label)
    version = document.get("schemaVersion")
    if type(version) is not int or version != 1:
        raise ValueError(f"{label} requires schemaVersion 1.")
    return document


def _optional_position_date(position: dict, field: str) -> date | None:
    value = position.get(field)
    return None if value in (None, "") else read_date(value, f"Position {field}")


@dataclass(frozen=True)
class TreasuryContext:
    bond: FixedRateBond
    settlement: date
    market_quote: object
    benchmark: object
    coupon: float
    face: float


@dataclass(frozen=True)
class MunicipalContext:
    bond: MunicipalBond
    settlement: date
    market_quote: object
    coupon: float
    face: float


def _context(position: dict, settlement: date, quote, benchmark) -> TreasuryContext | MunicipalContext:
    coupon = _number(position.get("couponRate"), "Position couponRate")
    face = _number(position.get("faceAmount"), "Position faceAmount")
    terms = dict(
        issue_date=read_date(position.get("issueDate"), "Position issueDate"),
        maturity_date=read_date(position.get("maturityDate"), "Position maturityDate"),
        accrual_start=_optional_position_date(position, "accrualStart"),
        first_coupon_date=_optional_position_date(position, "firstCouponDate"),
        penultimate_coupon_date=_optional_position_date(position, "penultimateCouponDate"),
        coupon_rate=coupon,
        face_amount=face,
    )
    instrument_type = position.get("instrumentType")
    if instrument_type == "usTreasury":
        bond = build_us_treasury(
            **terms, last_coupon_date=_optional_position_date(position, "lastCouponDate")
        )
        return TreasuryContext(bond, settlement, quote, benchmark, coupon, face)
    if instrument_type == "usMunicipal":
        entries = position.get("callSchedule", [])
        if not isinstance(entries, list):
            raise ValueError("Position callSchedule must be an array.")
        calls = []
        for value in entries:
            entry = _object(value, "Call entry")
            calls.append(Call(
                read_date(entry.get("date"), "Call date"),
                _number(entry.get("price"), "Call price"),
            ))
        return MunicipalContext(MunicipalBond(**terms, calls=calls), settlement, quote, coupon, face)
    raise ValueError("instrumentType must be usTreasury or usMunicipal.")
