from datetime import date

import QuantLib as ql

from ..fixed_rate import FixedRateBond


def build_us_treasury(
    *,
    issue_date: date,
    maturity_date: date,
    coupon_rate: float,
    face_amount: float = 100.0,
    accrual_start: date | None = None,
) -> FixedRateBond:
    """Build a U.S. Treasury with street-convention yields and rolled payment dates."""
    return FixedRateBond(
        issue_date,
        maturity_date,
        coupon_rate,
        calendar=ql.UnitedStates(ql.UnitedStates.GovernmentBond),
        frequency=ql.Semiannual,
        settlement_days=1,
        face_amount=face_amount,
        accrual_start=accrual_start,
        payment_convention=ql.Following,
        end_of_month=True,
        yield_payment_convention=ql.Unadjusted,
    )
