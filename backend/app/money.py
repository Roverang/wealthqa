"""Rounding conventions. Every monetary rounding in the application goes through here.

Money (USD)        2 dp, ROUND_HALF_UP
NAV per unit       6 dp, ROUND_HALF_UP
Units issued       6 dp, ROUND_DOWN  (never issue units the client has not paid for)
Management fee     ACT/365 Fixed, accrued unrounded, rounded HALF_UP to 2 dp once per period
"""

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
MICRO = Decimal("0.000001")
DAY_COUNT = Decimal(365)


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def nav_price(value: Decimal) -> Decimal:
    return value.quantize(MICRO, rounding=ROUND_HALF_UP)


def units_issued(amount: Decimal, nav: Decimal) -> Decimal:
    return (amount / nav).quantize(MICRO, rounding=ROUND_DOWN)


def redemption_amount(units: Decimal, nav: Decimal) -> Decimal:
    return money(units * nav)


def cost_released(cost_basis: Decimal, units_redeemed: Decimal, units_held: Decimal) -> Decimal:
    """Average-cost method. A full redemption releases the whole basis (no residue)."""
    if units_redeemed == units_held:
        return cost_basis
    return money(cost_basis * units_redeemed / units_held)


def accrued_fee(daily_values: list[Decimal], annual_rate: Decimal) -> Decimal:
    """daily_values holds one unrounded market value per calendar day in the period."""
    return money(sum(daily_values, Decimal(0)) * annual_rate / DAY_COUNT)
