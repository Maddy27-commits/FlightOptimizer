"""Core data models for FlightOptimizer."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Cabin(str, Enum):
    BASIC_ECONOMY = "Basic Economy"
    MAIN_CABIN = "Main Cabin"
    COMFORT_PLUS = "Comfort+"
    FIRST_CLASS = "First Class"
    DELTA_ONE = "Delta One"


class StatusTier(str, Enum):
    NONE = "No Status"
    SILVER = "Silver Medallion"
    GOLD = "Gold Medallion"
    PLATINUM = "Platinum Medallion"
    DIAMOND = "Diamond Medallion"


# MQD thresholds (Delta 2024 program)
STATUS_MQD_THRESHOLDS: dict[StatusTier, int] = {
    StatusTier.SILVER: 5_000,
    StatusTier.GOLD: 10_000,
    StatusTier.PLATINUM: 15_000,
    StatusTier.DIAMOND: 28_000,
}

# SkyMiles earn rate per $1 of base fare by status
STATUS_EARN_RATES: dict[StatusTier, int] = {
    StatusTier.NONE: 5,
    StatusTier.SILVER: 7,
    StatusTier.GOLD: 8,
    StatusTier.PLATINUM: 9,
    StatusTier.DIAMOND: 11,
}

# Basic Economy earns miles on Delta but no seat selection / changes
BASIC_ECONOMY_MILE_MODIFIER = 1.0  # earns the same rate, just fewer perks


@dataclass
class FlightOption:
    """A specific flight option to evaluate."""
    label: str           # human-readable name, e.g. "Delta Main Cabin"
    airline: str
    cabin: Cabin
    total_price: float   # all-in price including taxes
    base_fare: float     # base fare only (earns MQDs and miles)
    nonstop: bool = True
    notes: str = ""

    @property
    def taxes_fees(self) -> float:
        return self.total_price - self.base_fare


@dataclass
class AmexDeltaGold:
    """Amex Delta Gold card configuration (verify current terms at delta.com)."""
    # Welcome bonus
    welcome_bonus_miles: int = 70_000
    welcome_bonus_spend_required: float = 3_000
    welcome_bonus_months: int = 6

    # Earn rates (SkyMiles per $1)
    delta_earn_rate: float = 2.0       # 2x on Delta purchases
    restaurant_earn_rate: float = 2.0  # 2x at restaurants
    grocery_earn_rate: float = 2.0     # 2x at US supermarkets
    other_earn_rate: float = 1.0       # 1x everywhere else

    # MQD boosts from card spend (2024 program — verify at delta.com)
    first_boost_spend_threshold: float = 10_000   # spend $10K → +2,500 MQDs
    first_boost_mqds: int = 2_500
    second_boost_spend_threshold: float = 25_000  # spend $25K → another +2,500 MQDs
    second_boost_mqds: int = 2_500


@dataclass
class UserProfile:
    """Your current status, goals, and card situation."""
    # Travel pattern
    rt_trips_per_year: int = 7          # round trips SFO ↔ NYC per year
    months_remaining_in_year: int = 6   # months left to earn status

    # Current balances
    current_status: StatusTier = StatusTier.NONE
    current_mqds: float = 0.0
    current_skymiles: int = 0

    # Amex card
    card: AmexDeltaGold = field(default_factory=AmexDeltaGold)
    amex_spend_ytd: float = 0.0         # total Amex spend so far this year
    welcome_bonus_earned: bool = False
    welcome_bonus_spend_so_far: float = 0.0  # spend toward the 3K threshold

    # Goals
    target_status: StatusTier = StatusTier.SILVER

    # Economics
    miles_value_cents: float = 1.2      # estimated ¢ per SkyMile (conservative)


@dataclass
class TripEarnings:
    """All earnings from a single round trip."""
    flight_miles: int         # SkyMiles from flying (both legs)
    card_miles: int           # SkyMiles from paying with Amex (2x)
    total_miles: int
    mqds_earned: float        # MQDs from base fare (both legs)
    miles_value_usd: float    # dollar value of miles earned
    net_cost: float           # total_price − miles_value_usd


@dataclass
class AnnualProjection:
    """Full-year projection given a booking strategy."""
    strategy_label: str
    avg_rt_price: float
    avg_rt_base_fare: float
    total_flight_cost: float     # cash outlay for the year
    total_flight_mqds: float     # MQDs earned from flying
    amex_boost_mqds: int         # MQDs from card spend milestones
    total_mqds: float
    total_skymiles: int
    welcome_bonus_miles: int     # 0 if already earned or can't hit spend
    total_miles_value_usd: float
    achieved_status: StatusTier
    mqds_gap_to_silver: float    # 0 if already at/past Silver
    mqds_gap_to_gold: float      # 0 if already at/past Gold
    projected_amex_spend: float  # assumed total annual card spend
    notes: list[str] = field(default_factory=list)
