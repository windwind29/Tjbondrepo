from dataclasses import dataclass
from datetime import date
from math import isfinite

import QuantLib as ql

from ...instrument.bond.bond import Bond


@dataclass(frozen=True)
class BondPrices:
    """Clean price, accrued interest, and dirty price per 100 of par."""

    clean: float
    accrued: float
    dirty: float


class YieldPricingEngine:
    """Discount contractual cash flows using a single compounded yield."""

    @staticmethod
    def price(bond: Bond, yield_rate: float, settlement: date) -> BondPrices:
        day = bond._pricing_settlement(settlement)
        if not isfinite(yield_rate) or yield_rate <= -bond._frequency:
            raise ValueError("yield_rate must be finite with a positive discount base")
        clean = ql.BondFunctions.cleanPrice(
            bond._pricing_instrument, yield_rate, bond._day_count,
            ql.Compounded, bond._frequency, day,
        )
        accrued = ql.BondFunctions.accruedAmount(bond._pricing_instrument, day)
        return BondPrices(clean=clean, accrued=accrued, dirty=clean + accrued)

    @staticmethod
    def yield_rate(bond: Bond, clean_price: float, settlement: date) -> float:
        day = bond._pricing_settlement(settlement)
        if not isfinite(clean_price) or clean_price <= 0:
            raise ValueError("clean_price must be finite and positive")
        return ql.BondFunctions.bondYield(
            bond._pricing_instrument, ql.BondPrice(clean_price, ql.BondPrice.Clean),
            bond._day_count, ql.Compounded, bond._frequency, day,
        )
