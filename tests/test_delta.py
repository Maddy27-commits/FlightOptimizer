"""Tests for Delta program calculation logic."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.models import UserProfile, AmexDeltaGold, StatusTier
from src.delta import (
    amex_mqd_boost,
    amex_miles_earned,
    resolve_status,
    calculate_trip_earnings,
    project_annual,
)
from src.scenarios import DELTA_BASIC, DELTA_MAIN, DELTA_COMFORT_PLUS


def make_user(**kwargs) -> UserProfile:
    defaults = dict(
        rt_trips_per_year=7,
        current_status=StatusTier.NONE,
        current_mqds=0.0,
        current_skymiles=0,
        card=AmexDeltaGold(),
        amex_spend_ytd=0.0,
        welcome_bonus_earned=False,
        welcome_bonus_spend_so_far=0.0,
        miles_value_cents=1.2,
    )
    defaults.update(kwargs)
    return UserProfile(**defaults)


# ── amex_mqd_boost ────────────────────────────────────────────────────────────

def test_no_boost_below_threshold():
    card = AmexDeltaGold()
    assert amex_mqd_boost(5_000, card) == 0

def test_first_boost_at_exactly_10k():
    card = AmexDeltaGold()
    assert amex_mqd_boost(10_000, card) == 2_500

def test_both_boosts_at_25k():
    card = AmexDeltaGold()
    assert amex_mqd_boost(25_000, card) == 5_000

def test_both_boosts_above_25k():
    card = AmexDeltaGold()
    assert amex_mqd_boost(30_000, card) == 5_000


# ── amex_miles_earned ─────────────────────────────────────────────────────────

def test_delta_spend_earns_2x():
    card = AmexDeltaGold()
    miles = amex_miles_earned(delta_spend=1_000, other_spend=0, card=card)
    assert miles == 2_000

def test_non_delta_earns_1x():
    card = AmexDeltaGold()
    miles = amex_miles_earned(delta_spend=0, other_spend=500, card=card)
    assert miles == 500

def test_mixed_spend():
    card = AmexDeltaGold()
    miles = amex_miles_earned(delta_spend=500, other_spend=500, card=card)
    assert miles == 1_500  # 500*2 + 500*1


# ── resolve_status ────────────────────────────────────────────────────────────

def test_no_status_below_silver():
    assert resolve_status(4_999) == StatusTier.NONE

def test_silver_at_threshold():
    assert resolve_status(5_000) == StatusTier.SILVER

def test_gold_at_threshold():
    assert resolve_status(10_000) == StatusTier.GOLD

def test_diamond_above_threshold():
    assert resolve_status(30_000) == StatusTier.DIAMOND


# ── calculate_trip_earnings ───────────────────────────────────────────────────

def test_trip_earnings_main_cabin():
    user = make_user()
    earnings = calculate_trip_earnings(DELTA_MAIN, user)

    # MQDs = base_fare
    assert earnings.mqds_earned == DELTA_MAIN.base_fare

    # Flight miles = base_fare * 5 (no status, 5 miles/$1)
    assert earnings.flight_miles == int(DELTA_MAIN.base_fare * 5)

    # Card miles = total_price * 2 (2x on Delta)
    assert earnings.card_miles == int(DELTA_MAIN.total_price * 2)

    # Total miles
    assert earnings.total_miles == earnings.flight_miles + earnings.card_miles

    # Net cost = total_price - miles_value
    expected_value = earnings.total_miles * 0.012
    assert abs(earnings.miles_value_usd - expected_value) < 0.01
    assert abs(earnings.net_cost - (DELTA_MAIN.total_price - expected_value)) < 0.01


def test_comfort_plus_higher_mqds():
    user = make_user()
    main_e = calculate_trip_earnings(DELTA_MAIN, user)
    cp_e = calculate_trip_earnings(DELTA_COMFORT_PLUS, user)
    assert cp_e.mqds_earned > main_e.mqds_earned


# ── project_annual ────────────────────────────────────────────────────────────

def test_silver_with_comfort_plus_and_10k_amex():
    """Comfort+ + $10K Amex spend should reach Silver for 7 trips."""
    user = make_user(rt_trips_per_year=7)
    proj = project_annual(DELTA_COMFORT_PLUS, user, projected_annual_amex_spend=10_000)
    assert proj.achieved_status == StatusTier.SILVER
    assert proj.total_mqds >= 5_000

def test_silver_with_basic_eco_needs_25k_amex():
    """Basic Economy for 7 trips needs $25K Amex spend to hit Silver."""
    user = make_user(rt_trips_per_year=7)
    proj_10k = project_annual(DELTA_BASIC, user, projected_annual_amex_spend=10_000)
    proj_25k = project_annual(DELTA_BASIC, user, projected_annual_amex_spend=25_000)
    assert proj_10k.achieved_status == StatusTier.NONE
    assert proj_25k.achieved_status == StatusTier.SILVER

def test_welcome_bonus_included_in_total_miles():
    user = make_user(welcome_bonus_earned=False, welcome_bonus_spend_so_far=0)
    proj = project_annual(DELTA_MAIN, user, projected_annual_amex_spend=5_000)
    # 5K spend > 3K threshold → welcome bonus should be included
    assert proj.welcome_bonus_miles == 70_000
    assert proj.total_skymiles >= 70_000

def test_welcome_bonus_not_counted_if_already_earned():
    user = make_user(welcome_bonus_earned=True)
    proj = project_annual(DELTA_MAIN, user, projected_annual_amex_spend=5_000)
    assert proj.welcome_bonus_miles == 0

def test_mqds_accumulate_from_current_balance():
    user = make_user(current_mqds=2_000, rt_trips_per_year=7)
    proj = project_annual(DELTA_MAIN, user, projected_annual_amex_spend=10_000)
    # Should include the 2,000 existing MQDs
    assert proj.total_mqds > 2_000 + DELTA_MAIN.base_fare * 7

def test_more_trips_means_more_mqds():
    user_6 = make_user(rt_trips_per_year=6)
    user_8 = make_user(rt_trips_per_year=8)
    proj_6 = project_annual(DELTA_MAIN, user_6, projected_annual_amex_spend=10_000, trips=6)
    proj_8 = project_annual(DELTA_MAIN, user_8, projected_annual_amex_spend=10_000, trips=8)
    assert proj_8.total_mqds > proj_6.total_mqds
