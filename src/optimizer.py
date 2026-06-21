"""
Core optimization logic: compare options, find best strategy for a given goal.
"""

from .models import (
    FlightOption, UserProfile, AnnualProjection,
    StatusTier, STATUS_MQD_THRESHOLDS, AmexDeltaGold,
)
from .delta import project_annual, calculate_trip_earnings


def compare_trip_options(
    options: list[FlightOption],
    user: UserProfile,
) -> list[tuple[FlightOption, object]]:
    """
    Rank flight options for a single trip by net cost (cheapest effective price
    after subtracting the dollar value of miles earned).
    Returns list of (FlightOption, TripEarnings) sorted by net_cost ascending.
    """
    results = []
    for opt in options:
        if opt.airline == "Delta":
            earnings = calculate_trip_earnings(opt, user)
        else:
            # Non-Delta: earns no Delta miles/MQDs (for simplicity; could add partner rates)
            from .models import TripEarnings
            earnings = TripEarnings(
                flight_miles=0,
                card_miles=int(opt.total_price * user.card.other_earn_rate),
                total_miles=int(opt.total_price * user.card.other_earn_rate),
                mqds_earned=0.0,
                miles_value_usd=int(opt.total_price * user.card.other_earn_rate) * (user.miles_value_cents / 100),
                net_cost=opt.total_price - int(opt.total_price * user.card.other_earn_rate) * (user.miles_value_cents / 100),
            )
        results.append((opt, earnings))
    results.sort(key=lambda x: x[1].net_cost)
    return results


def find_silver_paths(user: UserProfile, trips: int) -> list[dict]:
    """
    Given a trip count, enumerate Amex spend levels and Delta cabin options
    that get the user to Silver Medallion. Returns ranked paths by total cost.
    """
    from .scenarios import DELTA_SCENARIOS

    amex_spend_options = [10_000, 15_000, 20_000, 25_000, 30_000]
    silver_threshold = STATUS_MQD_THRESHOLDS[StatusTier.SILVER]
    paths = []

    for key, flight in DELTA_SCENARIOS.items():
        for amex_spend in amex_spend_options:
            proj = project_annual(flight, user, amex_spend, trips=trips)
            if proj.total_mqds >= silver_threshold:
                paths.append({
                    "cabin": flight.label,
                    "amex_spend": amex_spend,
                    "total_mqds": proj.total_mqds,
                    "flight_cost": proj.total_flight_cost,
                    "miles_value": proj.total_miles_value_usd,
                    "net_flight_cost": proj.total_flight_cost - proj.total_miles_value_usd,
                    "flight": flight,
                    "projection": proj,
                })
                break  # lowest qualifying amex spend for this cabin

    paths.sort(key=lambda p: p["net_flight_cost"])
    return paths


def recommend_strategy(user: UserProfile) -> dict:
    """
    High-level recommendation for the user's situation.
    Returns a dict with: best_path, runner_up, annual_projections, insights.
    """
    from .scenarios import DELTA_SCENARIOS

    # Project all Delta cabin options at two Amex spend levels
    amex_levels = [10_000, 25_000]
    projections: list[AnnualProjection] = []

    for key, flight in DELTA_SCENARIOS.items():
        for amex_spend in amex_levels:
            proj = project_annual(flight, user, amex_spend)
            projections.append(proj)

    silver_paths = find_silver_paths(user, user.rt_trips_per_year)
    best = silver_paths[0] if silver_paths else None

    # Projections for the display table (one per cabin, at the lower amex level first)
    cabin_projections: list[AnnualProjection] = []
    for key, flight in DELTA_SCENARIOS.items():
        # Use the lowest amex spend that achieves Silver, or $10K if none achieves it
        qualifying = [p for p in silver_paths if p["cabin"] == flight.label]
        spend = qualifying[0]["amex_spend"] if qualifying else 10_000
        proj = project_annual(flight, user, spend)
        cabin_projections.append(proj)

    insights = _build_insights(user, best, cabin_projections)

    return {
        "best_path": best,
        "silver_paths": silver_paths,
        "cabin_projections": cabin_projections,
        "insights": insights,
    }


def _build_insights(user: UserProfile, best_path, projections) -> list[str]:
    insights = []

    # Welcome bonus status
    if not user.welcome_bonus_earned:
        remaining = max(0, user.card.welcome_bonus_spend_required - user.welcome_bonus_spend_so_far)
        if remaining > 0:
            insights.append(
                f"Priority #1: Spend ${remaining:,.0f} more on your Amex Delta Gold within your first 6 months "
                f"to unlock {user.card.welcome_bonus_miles:,} welcome bonus miles "
                f"(worth ~${user.card.welcome_bonus_miles * user.miles_value_cents / 100:,.0f})."
            )
        else:
            insights.append(
                f"You've hit the spend threshold for {user.card.welcome_bonus_miles:,} welcome bonus miles — "
                "make sure they've posted to your account."
            )

    # Status path
    if best_path:
        insights.append(
            f"Fastest path to Silver Medallion: book {best_path['cabin']} for all {user.rt_trips_per_year} "
            f"RT trips and spend ${best_path['amex_spend']:,} on your Amex Delta Gold this year. "
            f"That yields {best_path['total_mqds']:,.0f} MQDs — enough for Silver."
        )
    else:
        insights.append(
            f"With {user.rt_trips_per_year} RT trips/year, reaching Silver Medallion through flying alone "
            "is challenging. Consider flying Comfort+ or Delta First on some trips to boost MQDs."
        )

    # Cabin upgrade advice
    insights.append(
        "Comfort+ is the sweet spot: meaningful MQD boost over Main Cabin (~35% more base fare), "
        "better seat (extra legroom, earlier boarding), and still reasonable cost vs First Class."
    )

    # Miles redemption advice
    insights.append(
        f"Your {user.card.welcome_bonus_miles:,} welcome bonus miles are best saved for a Delta One "
        "redemption on a premium transcon or international flight — redeeming at 1.5-2¢/mile beats "
        "the typical 1.0-1.2¢/mile economy value."
    )

    # Amex spend tip
    insights.append(
        "Maximize your Amex Delta Gold: it earns 2x miles at restaurants and US supermarkets too, "
        "not just Delta. Routing everyday spending here accelerates both your card miles and the "
        "$10K MQD boost milestone."
    )

    # Booking tip
    insights.append(
        "Book directly on delta.com (not Expedia/Google Flights) to ensure MQDs post correctly "
        "and keep full flexibility for changes."
    )

    return insights
