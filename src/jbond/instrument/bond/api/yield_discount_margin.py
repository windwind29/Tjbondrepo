from datetime import date

from ....pricing_models.pricing_engines.analytic import BondPrices, YieldPricingEngine
from ..bond import Bond


def price_from_yield(bond: Bond, yield_rate: float, settlement: date) -> BondPrices:
    """Price from annual yield as a decimal, quoted per 100 of par."""
    return YieldPricingEngine.price(bond, yield_rate, settlement)


def yield_from_price(bond: Bond, clean_price: float, settlement: date) -> float:
    """Solve for annual yield as a decimal from a clean price per 100 of par."""
    return YieldPricingEngine.yield_rate(bond, clean_price, settlement)
