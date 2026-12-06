from datetime import date

from ..instrument.bond.api.yield_based_risk import yield_based_risk
from ..instrument.bond.bond import Bond


def risk_details(
    bond: Bond, yield_rate: float, settlement: date, dirty_price: float, face: float,
) -> dict:
    risk = yield_based_risk(bond, yield_rate, settlement)
    par_risk = dirty_price * risk.modified_duration / 100
    return {
        "modified_duration": risk.modified_duration,
        "convexity": risk.convexity,
        "par_risk": par_risk,
        "dv01": par_risk * face * 0.0001,
    }


def invoice_details(face: float, clean_price: float, accrued_price: float) -> dict:
    scale = face / 100
    principal = round(clean_price * scale, 2)
    accrued_cash = round(accrued_price * scale, 2)
    return {
        "face": face,
        "principal": principal,
        "accrued_cash": accrued_cash,
        "invoice": round(principal + accrued_cash, 2),
    }


def cash_flow_details(bond: Bond, settlement: date) -> dict:
    return {
        "cash_flows": [
            {
                "payment_date": flow.payment_date.isoformat(),
                "kind": flow.kind.value.title(),
                "accrual_start": str(flow.accrual_start or ""),
                "accrual_end": str(flow.accrual_end or ""),
                "amount": flow.amount,
            }
            for flow in bond.cash_flows(after=settlement)
        ],
    }
