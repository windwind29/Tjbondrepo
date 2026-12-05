from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Iterable

import QuantLib as ql


class CashFlowType(str, Enum):
    COUPON = "coupon"
    PRINCIPAL = "principal"


@dataclass(frozen=True)
class CashFlow:
    payment_date: date
    amount: float
    kind: CashFlowType
    accrual_start: date | None = None
    accrual_end: date | None = None


def extract_bond_cash_flows(
    leg: Iterable[ql.CashFlow], *, after: date | None = None
) -> tuple[CashFlow, ...]:
    """Convert a QuantLib fixed-rate bond leg into dated coupon and principal rows."""
    flows = []
    for payment in leg:
        payment_date = payment.date().to_date()
        if after is not None and payment_date <= after:
            continue
        coupon = ql.as_coupon(payment)
        if coupon is None:
            flows.append(CashFlow(payment_date, payment.amount(), CashFlowType.PRINCIPAL))
        else:
            flows.append(CashFlow(
                payment_date=payment_date,
                amount=payment.amount(),
                kind=CashFlowType.COUPON,
                accrual_start=coupon.accrualStartDate().to_date(),
                accrual_end=coupon.accrualEndDate().to_date(),
            ))
    return tuple(flows)
