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
    first_coupon_date: date | None = None,
    penultimate_coupon_date: date | None = None,
    last_coupon_date: date | None = None,
) -> FixedRateBond:
    """Build a U.S. Treasury with optional coupon anchors before maturity.

    first_coupon_date ends the first accrual period. penultimate_coupon_date
    starts the final accrual period, which ends at maturity.
    last_coupon_date is an alias for penultimate_coupon_date.
    """
    return FixedRateBond(
        issue_date,
        maturity_date,
        coupon_rate,
        calendar=ql.UnitedStates(ql.UnitedStates.GovernmentBond),
        frequency=ql.Semiannual,
        settlement_days=1,
        face_amount=face_amount,
        accrual_start=accrual_start,
        first_coupon_date=first_coupon_date,
        penultimate_coupon_date=penultimate_coupon_date,
        last_coupon_date=last_coupon_date,
        payment_convention=ql.Following,
        end_of_month=True,
        yield_payment_convention=ql.Unadjusted,
    )
