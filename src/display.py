"""Rich terminal display functions."""

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import BarColumn, Progress, TextColumn
from rich.text import Text
from rich import box

from .models import (
    FlightOption, TripEarnings, AnnualProjection, UserProfile,
    StatusTier, STATUS_MQD_THRESHOLDS,
)

console = Console()

STATUS_COLORS = {
    StatusTier.NONE: "dim",
    StatusTier.SILVER: "bright_white",
    StatusTier.GOLD: "yellow",
    StatusTier.PLATINUM: "cyan",
    StatusTier.DIAMOND: "bright_blue",
}

STATUS_EMOJI = {
    StatusTier.NONE: "—",
    StatusTier.SILVER: "⬜ Silver",
    StatusTier.GOLD: "🟡 Gold",
    StatusTier.PLATINUM: "🔷 Platinum",
    StatusTier.DIAMOND: "💎 Diamond",
}


def _fmt_usd(v: float) -> str:
    return f"${v:,.0f}"


def _fmt_miles(v: int) -> str:
    return f"{v:,}"


def print_header():
    console.print(Panel.fit(
        "[bold blue]FlightOptimizer[/bold blue]  ·  SFO ↔ NYC Strategy\n"
        "[dim]Amex Delta Gold  ·  70K welcome bonus  ·  Every 6–8 weeks[/dim]",
        box=box.DOUBLE,
    ))
    console.print()


def print_trip_comparison(
    ranked: list[tuple[FlightOption, object]],
    user: UserProfile,
):
    """Display a ranked comparison table for a single round trip."""
    console.print("[bold]Single Round Trip  (SFO ↔ JFK, nonstop)[/bold]")
    table = Table(box=box.MINIMAL, padding=(0, 1), expand=False)
    table.add_column("Option", style="bold", min_width=22, no_wrap=True)
    table.add_column("Price", justify="right", min_width=6)
    table.add_column("MQDs", justify="right", min_width=5)
    table.add_column("Miles", justify="right", min_width=6)
    table.add_column("Δ Value", justify="right", min_width=6, style="green")
    table.add_column("Net Cost", justify="right", min_width=8, style="bold")

    for i, (flight, earnings) in enumerate(ranked):
        star = "★ " if i == 0 else "  "
        color = "green" if flight.airline == "Delta" else "dim"
        mqd_str = f"{earnings.mqds_earned:,.0f}" if flight.airline == "Delta" else "—"

        table.add_row(
            f"[{color}]{star}{flight.label}[/{color}]",
            _fmt_usd(flight.total_price),
            mqd_str,
            _fmt_miles(earnings.total_miles),
            f"[green]−{_fmt_usd(earnings.miles_value_usd)}[/green]",
            f"[bold]{_fmt_usd(earnings.net_cost)}[/bold]",
        )

    console.print(table)
    console.print(
        f"[dim]Miles @ {user.miles_value_cents}¢ each · Net = price − miles value · "
        "Delta miles include 2x Amex card earn[/dim]\n"
    )


def print_annual_strategy(
    projections: list[AnnualProjection],
    user: UserProfile,
    trips: int,
):
    """Display annual strategy comparison across cabins."""
    console.print(f"[bold]Annual Strategy  ({trips} round trips)[/bold]")
    table = Table(box=box.MINIMAL, padding=(0, 1), expand=False)
    table.add_column("Strategy", style="bold", min_width=18, no_wrap=True)
    table.add_column("Annual $", justify="right", min_width=8)
    table.add_column("MQDs", justify="right", min_width=6)
    table.add_column("+Amex", justify="right", min_width=6)
    table.add_column("Total MQDs", justify="right", min_width=10, style="bold")
    table.add_column("Status", min_width=14)
    table.add_column("Amex Spend", justify="right", min_width=10, style="dim")

    for proj in projections:
        status_color = STATUS_COLORS[proj.achieved_status]
        status_label = STATUS_EMOJI[proj.achieved_status]
        silver_threshold = STATUS_MQD_THRESHOLDS[StatusTier.SILVER]
        mqd_color = "green" if proj.total_mqds >= silver_threshold else "yellow"

        table.add_row(
            proj.strategy_label,
            _fmt_usd(proj.total_flight_cost),
            f"{proj.total_flight_mqds:,.0f}",
            f"+{proj.amex_boost_mqds:,}",
            f"[{mqd_color}]{proj.total_mqds:,.0f}[/{mqd_color}]",
            f"[{status_color}]{status_label}[/{status_color}]",
            _fmt_usd(proj.projected_amex_spend),
        )

    console.print(table)
    console.print(
        f"[dim]Silver = 5,000 MQDs · +Amex = card-spend MQD bonus milestones · "
        f"{trips} trips[/dim]\n"
    )


def print_silver_paths(paths: list[dict], trips: int):
    """Display all routes to Silver Medallion, ranked by net cost."""
    if not paths:
        console.print("[yellow]No Silver path found with current parameters.[/yellow]\n")
        return

    console.print(f"[bold]Paths to Silver Medallion  ({trips} Round Trips)[/bold]")
    table = Table(
        box=box.MINIMAL,
        padding=(0, 1),
        caption="Net cost = annual flights − miles value. Lowest = best value.",
        expand=False,
    )
    table.add_column("", justify="right", style="dim", width=2)
    table.add_column("Cabin", style="bold", min_width=18, no_wrap=True)
    table.add_column("RT $", justify="right", min_width=5)
    table.add_column("Annual $", justify="right", min_width=8)
    table.add_column("MQDs", justify="right", min_width=6)
    table.add_column("Amex Spend", justify="right", min_width=10)
    table.add_column("Net Cost", justify="right", min_width=9, style="bold")

    for i, path in enumerate(paths, 1):
        rank = "[bold green]→[/bold green]" if i == 1 else f"{i}"
        table.add_row(
            rank,
            path["cabin"],
            _fmt_usd(path["flight"].total_price),
            _fmt_usd(path["flight_cost"]),
            f"{path['total_mqds']:,.0f}",
            _fmt_usd(path["amex_spend"]),
            f"[bold]{_fmt_usd(path['net_flight_cost'])}[/bold]",
        )

    console.print(table)
    console.print()


def print_status_progress(user: UserProfile, current_mqds: float):
    """Visual progress bar toward Silver and Gold."""
    console.print("[bold]Status Progress[/bold]")
    console.print()

    for tier, threshold in [
        (StatusTier.SILVER, STATUS_MQD_THRESHOLDS[StatusTier.SILVER]),
        (StatusTier.GOLD, STATUS_MQD_THRESHOLDS[StatusTier.GOLD]),
    ]:
        pct = min(1.0, current_mqds / threshold)
        bar_width = 40
        filled = int(bar_width * pct)
        bar = "█" * filled + "░" * (bar_width - filled)
        color = STATUS_COLORS[tier]
        label = STATUS_EMOJI[tier]
        console.print(
            f"  [{color}]{label:20s}[/{color}]  "
            f"[{color}]{bar}[/{color}]  "
            f"[bold]{current_mqds:,.0f}[/bold] / {threshold:,} MQDs  "
            f"({pct:.0%})"
        )

    console.print()


def print_amex_tracker(user: UserProfile):
    """Show welcome bonus progress and MQD boost milestones."""
    card = user.card
    console.print("[bold]Amex Delta Gold Card Tracker[/bold]")
    console.print()

    # Welcome bonus
    if not user.welcome_bonus_earned:
        spent = user.welcome_bonus_spend_so_far
        needed = card.welcome_bonus_spend_required
        remaining = max(0.0, needed - spent)
        pct = min(1.0, spent / needed)
        bar_width = 40
        filled = int(bar_width * pct)
        bar = "█" * filled + "░" * (bar_width - filled)
        status_str = (
            f"[green]UNLOCKED! {card.welcome_bonus_miles:,} miles incoming[/green]"
            if remaining == 0
            else f"[yellow]${remaining:,.0f} to go[/yellow]"
        )
        console.print(
            f"  Welcome Bonus ({card.welcome_bonus_miles:,} miles)   "
            f"[yellow]{bar}[/yellow]  "
            f"${spent:,.0f} / ${needed:,.0f}  {status_str}"
        )
    else:
        console.print(f"  [green]Welcome bonus earned: {card.welcome_bonus_miles:,} miles ✓[/green]")

    console.print()

    # MQD boosts
    console.print("  [bold]MQD Boost Milestones[/bold] (verify current terms at delta.com)")
    for threshold, boost in [
        (card.first_boost_spend_threshold, card.first_boost_mqds),
        (card.second_boost_spend_threshold, card.second_boost_mqds),
    ]:
        pct = min(1.0, user.amex_spend_ytd / threshold)
        bar_width = 30
        filled = int(bar_width * pct)
        bar = "█" * filled + "░" * (bar_width - filled)
        remaining = max(0.0, threshold - user.amex_spend_ytd)
        unlocked = user.amex_spend_ytd >= threshold
        status_str = (
            f"[green]+{boost:,} MQDs UNLOCKED[/green]"
            if unlocked
            else f"[dim]${remaining:,.0f} to unlock +{boost:,} MQDs[/dim]"
        )
        console.print(
            f"    Spend ${threshold:,.0f}   [cyan]{bar}[/cyan]  "
            f"${user.amex_spend_ytd:,.0f} / ${threshold:,.0f}  {status_str}"
        )

    console.print()


def print_insights(insights: list[str]):
    console.print(Panel(
        "\n".join(f"[bold cyan]•[/bold cyan] {tip}" for tip in insights),
        title="[bold]Key Insights & Recommendations[/bold]",
        box=box.ROUNDED,
        border_style="cyan",
    ))
    console.print()


def print_competitor_note():
    console.print(Panel(
        "[bold]Should you ever fly JetBlue or United instead?[/bold]\n\n"
        "• [bold]JetBlue Main Cabin[/bold] is slightly cheaper and has great legroom, "
        "but earns zero Delta miles/MQDs — hurts your status path.\n"
        "  [dim]Best used only when the price gap is >$80/trip AND you don't need the MQDs.[/dim]\n\n"
        "• [bold]JetBlue Mint (Business)[/bold] at ~$1,150 RT is exceptional value for a premium "
        "cabin and can be a great use of your Amex travel credit, but earns no Delta status.\n"
        "  [dim]Consider once you've already secured Silver for the year.[/dim]\n\n"
        "• [bold]United (EWR)[/bold] is competitive on price but lands in New Jersey (30-45 min "
        "to Midtown) vs JFK/LGA. Earns no Delta miles.\n"
        "  [dim]Not recommended unless United-specific reasons (Polaris upgrades, MileagePlus).[/dim]\n\n"
        "[bold green]Verdict:[/bold green] Stick with Delta while building status. "
        "Once you have Silver and the 70K bonus, you can occasionally defect for a great deal or "
        "a Mint upgrade without meaningful setback.",
        title="[bold]Competitor Airlines[/bold]",
        box=box.ROUNDED,
        border_style="dim",
    ))
    console.print()
