"""Delta SkyMiles program calculations."""

from .models import (
    FlightOption, UserProfile, TripEarnings, AnnualProjection,
    StatusTier, STATUS_MQD_THRESHOLDS, STATUS_EARN_RATES, AmexDeltaGold,
)


def amex_mqd_boost(total_card_spend: float, card: AmexDeltaGold) -> int:
    """Return total bonus MQDs unlocked at the given card spend level."""
    boosts = 0
    if total_card_spend >= card.first_boost_spend_threshold:
        boosts += card.first_boost_mqds
    if total_card_spend >= card.second_boost_spend_threshold:
        boosts += card.second_boost_mqds
    return boosts


def amex_miles_earned(
    delta_spend: float,
    other_spend: float,
    card: AmexDeltaGold,
) -> int:
    """Return SkyMiles earned on the Amex Delta Gold for given spend split."""
    return int(
        delta_spend * card.delta_earn_rate
        + other_spend * card.other_earn_rate
    )


def resolve_status(total_mqds: float) -> StatusTier:
    tiers = [
        StatusTier.DIAMOND,
        StatusTier.PLATINUM,
        StatusTier.GOLD,
        StatusTier.SILVER,
    ]
    for tier in tiers:
        if total_mqds >= STATUS_MQD_THRESHOLDS[tier]:
            return tier
    return StatusTier.NONE


def calculate_trip_earnings(
    flight: FlightOption,
    user: UserProfile,
) -> TripEarnings:
    """
    Calculate all earnings from one round trip on Delta.
    Assumes both legs are on Delta, paid with the Amex Delta Gold card.
    """
    earn_rate = STATUS_EARN_RATES[user.current_status]

    # Flight miles: earn on both legs based on base fare
    flight_miles = int(flight.base_fare * earn_rate)  # base_fare already = RT total

    # Card miles: 2x on Delta purchases (full ticket price)
    card_miles = int(flight.total_price * user.card.delta_earn_rate)

    total_miles = flight_miles + card_miles

    # MQDs: $1 per $1 of base fare (both directions = already in base_fare if RT)
    mqds = flight.base_fare

    miles_value = total_miles * (user.miles_value_cents / 100)
    net_cost = flight.total_price - miles_value

    return TripEarnings(
        flight_miles=flight_miles,
        card_miles=card_miles,
        total_miles=total_miles,
        mqds_earned=mqds,
        miles_value_usd=miles_value,
        net_cost=net_cost,
    )


def project_annual(
    flight: FlightOption,
    user: UserProfile,
    projected_annual_amex_spend: float,
    trips: int | None = None,
) -> AnnualProjection:
    """
    Project full-year outcomes: status, miles, and cost for a given booking strategy.

    projected_annual_amex_spend: total Amex card spend for the full calendar year
    (flights on this card count toward this total).
    """
    n = trips if trips is not None else user.rt_trips_per_year
    earnings = calculate_trip_earnings(flight, user)

    total_flight_cost = flight.total_price * n
    total_flight_mqds = earnings.mqds_earned * n
    boost_mqds = amex_mqd_boost(projected_annual_amex_spend, user.card)
    total_mqds = user.current_mqds + total_flight_mqds + boost_mqds

    # SkyMiles from flying
    flight_skymiles = earnings.flight_miles * n

    # SkyMiles from Amex card (Delta purchases + rough estimate for rest)
    delta_amex_spend = flight.total_price * n
    non_delta_amex_spend = max(0, projected_annual_amex_spend - delta_amex_spend)
    total_card_miles = amex_miles_earned(delta_amex_spend, non_delta_amex_spend, user.card)

    welcome_bonus = 0
    welcome_notes = []
    if not user.welcome_bonus_earned:
        spend_toward_bonus = user.welcome_bonus_spend_so_far + projected_annual_amex_spend
        if spend_toward_bonus >= user.card.welcome_bonus_spend_required:
            welcome_bonus = user.card.welcome_bonus_miles
        else:
            remaining = user.card.welcome_bonus_spend_required - user.welcome_bonus_spend_so_far
            welcome_notes.append(
                f"Need ${remaining:,.0f} more spend to unlock {user.card.welcome_bonus_miles:,} welcome bonus miles"
            )

    total_skymiles = user.current_skymiles + flight_skymiles + total_card_miles + welcome_bonus
    total_miles_value = (flight_skymiles + total_card_miles + welcome_bonus) * (user.miles_value_cents / 100)

    achieved = resolve_status(total_mqds)
    gap_silver = max(0.0, STATUS_MQD_THRESHOLDS[StatusTier.SILVER] - total_mqds)
    gap_gold = max(0.0, STATUS_MQD_THRESHOLDS[StatusTier.GOLD] - total_mqds)

    notes: list[str] = welcome_notes[:]
    if boost_mqds > 0:
        thresholds_hit = []
        if projected_annual_amex_spend >= user.card.first_boost_spend_threshold:
            thresholds_hit.append(
                f"+{user.card.first_boost_mqds:,} MQDs at ${user.card.first_boost_spend_threshold:,.0f} Amex spend"
            )
        if projected_annual_amex_spend >= user.card.second_boost_spend_threshold:
            thresholds_hit.append(
                f"+{user.card.second_boost_mqds:,} MQDs at ${user.card.second_boost_spend_threshold:,.0f} Amex spend"
            )
        notes.extend(thresholds_hit)
    else:
        notes.append(
            f"Spend ${user.card.first_boost_spend_threshold:,.0f} on Amex to unlock "
            f"+{user.card.first_boost_mqds:,} MQD boost"
        )

    if gap_silver > 0:
        # How much more Amex spend would close the gap?
        additional_spend_needed = None
        if boost_mqds < user.card.first_boost_mqds:
            additional_after_first = total_mqds + user.card.first_boost_mqds
            if additional_after_first >= STATUS_MQD_THRESHOLDS[StatusTier.SILVER]:
                additional_spend_needed = user.card.first_boost_spend_threshold - projected_annual_amex_spend
        if additional_spend_needed is None and boost_mqds < (user.card.first_boost_mqds + user.card.second_boost_mqds):
            additional_after_both = total_mqds + (user.card.first_boost_mqds + user.card.second_boost_mqds) - boost_mqds
            if additional_after_both >= STATUS_MQD_THRESHOLDS[StatusTier.SILVER]:
                next_threshold = (
                    user.card.second_boost_spend_threshold
                    if projected_annual_amex_spend >= user.card.first_boost_spend_threshold
                    else user.card.first_boost_spend_threshold
                )
                additional_spend_needed = next_threshold - projected_annual_amex_spend
        if additional_spend_needed and additional_spend_needed > 0:
            notes.append(
                f"Spend ${additional_spend_needed:,.0f} more on Amex to unlock next MQD boost and reach Silver"
            )

    return AnnualProjection(
        strategy_label=flight.label,
        avg_rt_price=flight.total_price,
        avg_rt_base_fare=flight.base_fare,
        total_flight_cost=total_flight_cost,
        total_flight_mqds=total_flight_mqds,
        amex_boost_mqds=boost_mqds,
        total_mqds=total_mqds,
        total_skymiles=total_skymiles,
        welcome_bonus_miles=welcome_bonus,
        total_miles_value_usd=total_miles_value,
        achieved_status=achieved,
        mqds_gap_to_silver=gap_silver,
        mqds_gap_to_gold=gap_gold,
        projected_amex_spend=projected_annual_amex_spend,
        notes=notes,
    )
