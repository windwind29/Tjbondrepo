from datetime import date
from math import isfinite

import QuantLib as ql

from ...cash_flow_generation.coupon_schedule import coupon_schedule
from .bond import Bond


class FixedRateBond(Bond):
    """Actual/Actual (Bond) bullet bond with unadjusted accrual dates and par redemption."""

    def __init__(
        self,
        issue_date: date,
        maturity_date: date,
        coupon_rate: float,
        *,
        calendar: ql.Calendar,
        frequency: int,
        settlement_days: int,
        face_amount: float = 100.0,
        accrual_start: date | None = None,
        payment_convention: int = ql.Following,
        end_of_month: bool = False,
    ) -> None:
        dated_date = issue_date if accrual_start is None else accrual_start
        if not dated_date <= issue_date < maturity_date:
            raise ValueError("accrual_start must be on or before issue, and issue before maturity")
        if not isfinite(coupon_rate) or coupon_rate < 0:
            raise ValueError("coupon_rate must be a finite nonnegative decimal")
        if not isfinite(face_amount) or face_amount <= 0:
            raise ValueError("face_amount must be finite and positive")
        if settlement_days < 0:
            raise ValueError("settlement_days must be nonnegative")
        if frequency not in (
            ql.Annual, ql.Semiannual, ql.EveryFourthMonth, ql.Quarterly, ql.Bimonthly, ql.Monthly
        ):
            raise ValueError("frequency must be an annual or whole-month coupon frequency")

        schedule = coupon_schedule(
            dated_date, maturity_date, calendar, frequency, end_of_month
        )
        day_count = ql.ActualActual(ql.ActualActual.Bond, schedule)
        instrument = ql.FixedRateBond(
            settlement_days,
            face_amount,
            schedule,
            [coupon_rate],
            day_count,
            payment_convention,
            100.0,
            ql.Date.from_date(issue_date),
            calendar,
        )
        super().__init__(instrument, day_count, frequency)
