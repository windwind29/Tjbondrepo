from dataclasses import dataclass
from datetime import date

import QuantLib as ql

from ..bond import Bond


@dataclass(frozen=True)
class YieldRisk:
    """Modified duration and conventional convexity at the supplied yield."""

    modified_duration: float
    convexity: float


def yield_based_risk(bond: Bond, yield_rate: float, settlement: date) -> YieldRisk:
    day = bond._pricing_settlement(settlement)
    rate = ql.InterestRate(yield_rate, bond._day_count, ql.Compounded, bond._frequency)
    instrument = bond._pricing_instrument
    return YieldRisk(
        modified_duration=ql.BondFunctions.duration(instrument, rate, ql.Duration.Modified, day),
        convexity=ql.BondFunctions.convexity(instrument, rate, day),
    )
