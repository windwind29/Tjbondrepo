"""Compatibility imports for callers of the original dashboard module."""

from dashboard.calculations import (
    analyze_treasury,
    call_schedule,
    clean_price,
    dashboard_run,
    municipal_graph,
    number,
    portfolio_run,
)

__all__ = [
    "analyze_treasury",
    "call_schedule",
    "clean_price",
    "dashboard_run",
    "municipal_graph",
    "number",
    "portfolio_run",
]
