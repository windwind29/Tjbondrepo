from datetime import date

import QuantLib as ql


def coupon_schedule(
    accrual_start: date,
    maturity_date: date,
    calendar: ql.Calendar,
    frequency: int,
    end_of_month: bool,
) -> ql.Schedule:
    """Generate contractual accrual dates backward from maturity."""
    return ql.Schedule(
        ql.Date.from_date(accrual_start),
        ql.Date.from_date(maturity_date),
        ql.Period(frequency),
        calendar,
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        end_of_month,
    )
