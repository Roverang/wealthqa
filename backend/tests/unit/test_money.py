from datetime import date
from decimal import Decimal as D

import pytest

from app.money import accrued_fee, cost_released, money, redemption_amount, units_issued
from app.services.onboarding import kyc_decision


@pytest.mark.parametrize(
    "raw,expected",
    [("2.005", "2.01"), ("2.004999", "2.00"), ("-2.005", "-2.01"), ("0.005", "0.01")],
)
def test_money_rounds_half_up(raw, expected):
    assert money(D(raw)) == D(expected)


def test_units_round_down_and_never_exceed_cash_paid():
    units = units_issued(D("5000.00"), D("110.000000"))  # 45.4545454545...
    assert units == D("45.454545")
    assert units * D("110") <= D("5000")


def test_redemption_amount_rounds_half_up():
    assert redemption_amount(D("0.500000"), D("10.010000")) == D("5.01")  # 5.005


def test_partial_redemption_releases_average_cost():
    assert cost_released(D("10000.00"), D("40"), D("100")) == D("4000.00")


def test_full_redemption_releases_entire_cost_without_residue():
    assert cost_released(D("100.00"), D("3"), D("3")) == D("100.00")


def test_fee_act_365_hand_calculation():
    # 100,000 x 1.2% x 30/365 = 98.630136...
    assert accrued_fee([D("100000")] * 30, D("0.012")) == D("98.63")


def test_fee_is_rounded_once_not_daily():
    # Each day is 0.0041095...; rounding daily would give 0.00, the period total is 0.12.
    assert accrued_fee([D("150")] * 30, D("0.01")) == D("0.12")


@pytest.mark.parametrize(
    "born,status",
    [(date(2008, 6, 15), "VERIFIED"), (date(2008, 6, 16), "REJECTED")],
)
def test_kyc_age_boundary_at_18(born, status):
    assert kyc_decision(born, "GB", "SYN-00000001", date(2026, 6, 15))[0] == status


@pytest.mark.parametrize(
    "country,document",
    [("XX", "SYN-00000001"), ("GB", "SYN-1234567"), ("GB", "PASSPORT1"), ("GB", "SYN-123456789")],
)
def test_kyc_rejections(country, document):
    status, reason = kyc_decision(date(1990, 1, 1), country, document, date(2026, 1, 1))
    assert status == "REJECTED" and reason
