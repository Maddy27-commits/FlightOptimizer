#!/usr/bin/env python3
"""
FlightOptimizer — SFO ↔ NYC strategy for Delta status + Amex points.

Usage:
  python main.py                      # full analysis with your defaults
  python main.py --trips 6            # model fewer trips this year
  python main.py --amex-spend 12000   # set your projected annual Amex spend
  python main.py --mqds 800           # current MQD balance
  python main.py --skymiles 5000      # current SkyMiles balance
  python main.py --bonus-spent 1200   # Amex spend toward welcome bonus so far
  python main.py --compare-trip       # show single-trip comparison table
  python main.py --silver-paths       # show all paths to Silver Medallion
  python main.py --no-competitors     # skip competitor airline section
"""

import argparse
import sys

from src.models import UserProfile, AmexDeltaGold, StatusTier
from src.delta import project_annual
from src.optimizer import compare_trip_options, recommend_strategy, find_silver_paths
from src.scenarios import ALL_SCENARIOS, DELTA_SCENARIOS, DELTA_MAIN, DELTA_COMFORT_PLUS
from rich.panel import Panel
from rich import box as rich_box

from src.display import (
    console,
    print_header,
    print_trip_comparison,
    print_annual_strategy,
    print_silver_paths,
    print_status_progress,
    print_amex_tracker,
    print_insights,
    print_competitor_note,
)


def build_user(args) -> UserProfile:
    card = AmexDeltaGold(
        welcome_bonus_miles=70_000,
        welcome_bonus_spend_required=3_000,
        welcome_bonus_months=6,
    )
    return UserProfile(
        rt_trips_per_year=args.trips,
        months_remaining_in_year=args.months_remaining,
        current_status=StatusTier.NONE,
        current_mqds=args.mqds,
        current_skymiles=args.skymiles,
        card=card,
        amex_spend_ytd=args.amex_spend_ytd,
        welcome_bonus_earned=args.bonus_earned,
        welcome_bonus_spend_so_far=args.bonus_spent,
        target_status=StatusTier.SILVER,
        miles_value_cents=args.miles_value,
    )


def main():
    parser = argparse.ArgumentParser(
        description="SFO↔NYC flight cost + Delta status optimizer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # ── Your situation ────────────────────────────────────────────────────────
    parser.add_argument(
        "--trips", type=int, default=7, metavar="N",
        help="Expected round trips SFO↔NYC this year (default: 7)",
    )
    parser.add_argument(
        "--months-remaining", type=int, default=6, metavar="N",
        help="Months remaining in the calendar year (default: 6)",
    )
    parser.add_argument(
        "--mqds", type=float, default=0.0,
        help="Your current MQD balance (default: 0)",
    )
    parser.add_argument(
        "--skymiles", type=int, default=0,
        help="Your current SkyMiles balance (default: 0)",
    )

    # ── Amex card ─────────────────────────────────────────────────────────────
    parser.add_argument(
        "--amex-spend-ytd", type=float, default=0.0, metavar="$",
        help="Amex Delta Gold spend so far this year (default: 0)",
    )
    parser.add_argument(
        "--bonus-spent", type=float, default=0.0, metavar="$",
        help="Amex spend so far toward the 70K welcome bonus (default: 0)",
    )
    parser.add_argument(
        "--bonus-earned", action="store_true",
        help="Flag if you've already earned the 70K welcome bonus",
    )

    # ── Economics ─────────────────────────────────────────────────────────────
    parser.add_argument(
        "--amex-spend", type=float, default=12_000, metavar="$",
        help="Projected total annual Amex spend (default: 12,000)",
    )
    parser.add_argument(
        "--miles-value", type=float, default=1.2, metavar="CENTS",
        help="Estimated value of 1 SkyMile in cents (default: 1.2)",
    )

    # ── Display modes ─────────────────────────────────────────────────────────
    parser.add_argument(
        "--compare-trip", action="store_true",
        help="Show per-trip comparison table",
    )
    parser.add_argument(
        "--silver-paths", action="store_true",
        help="Show all paths to Silver Medallion",
    )
    parser.add_argument(
        "--no-competitors", action="store_true",
        help="Skip the competitor airline section",
    )

    args = parser.parse_args()
    user = build_user(args)

    # ── Run full analysis ─────────────────────────────────────────────────────
    print_header()

    # 1. Current status snapshot
    console.print(f"[bold]Your Situation[/bold]  ({args.trips} RT trips planned, "
                  f"{args.months_remaining} months remaining in year)\n")
    print_status_progress(user, user.current_mqds)
    print_amex_tracker(user)

    # 2. Single-trip comparison (Delta vs competitors)
    if args.compare_trip or True:  # always show; suppress with future flag
        all_options = list(ALL_SCENARIOS.values())
        ranked = compare_trip_options(all_options, user)
        print_trip_comparison(ranked, user)

    # 3. Annual strategy table
    reco = recommend_strategy(user)
    print_annual_strategy(reco["cabin_projections"], user, args.trips)

    # 4. Silver paths
    if args.silver_paths or True:
        paths = find_silver_paths(user, args.trips)
        print_silver_paths(paths, args.trips)

    # 5. Insights
    print_insights(reco["insights"])

    # 6. Competitor note
    if not args.no_competitors:
        print_competitor_note()

    # ── Summary ───────────────────────────────────────────────────────────────
    best = reco["best_path"]
    if best:
        console.print(Panel(
            f"[bold green]Recommended strategy to hit Silver Medallion this year:[/bold green]\n\n"
            f"  Book [bold]{best['cabin']}[/bold] for all {args.trips} trips  "
            f"({_fmt_usd(best['flight'].total_price)} RT avg)\n"
            f"  Put ${best['amex_spend']:,} through your Amex Delta Gold this year\n"
            f"  → Earns [bold]{best['total_mqds']:,.0f} MQDs[/bold] "
            f"(Silver = 5,000) + [bold]{best['projection'].total_skymiles:,} SkyMiles[/bold]\n\n"
            f"  Annual flight spend: {_fmt_usd(best['flight_cost'])}  |  "
            f"Miles value: {_fmt_usd(best['miles_value'])}  |  "
            f"Net: [bold green]{_fmt_usd(best['net_flight_cost'])}[/bold green]",
            title="[bold]Bottom Line[/bold]",
            box=rich_box.HEAVY,
            border_style="green",
        ))
    else:
        console.print("[yellow]Could not find a Silver path with current parameters. "
                      "Try --trips 8 or --amex-spend 25000.[/yellow]")

    console.print(
        "\n[dim]Rates shown are estimates based on mid-2024 pricing. "
        "Always verify Delta MQD rules, Amex card benefits, and status thresholds at "
        "delta.com and americanexpress.com before booking. "
        "Prices and program terms change.[/dim]\n"
    )


def _fmt_usd(v: float) -> str:
    return f"${v:,.0f}"


if __name__ == "__main__":
    main()
