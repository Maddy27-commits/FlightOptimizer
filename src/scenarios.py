"""
Pre-built SFO → NYC flight scenarios with realistic pricing.

Prices reflect nonstop SFO-JFK round trips on Delta (mid-2024 typical range).
Base fare is estimated after stripping ~$55-70 in taxes/fees for a domestic RT nonstop.
These are examples — always enter your actual quoted prices for precise analysis.

Tax estimation used here:
  Fixed fees (RT nonstop): ~$39 (9/11 fee $11.20 + segment fees $9.40 + PFC ~$18)
  Federal excise: 7.5% of base fare
  Formula: base_fare ≈ (total − $39) / 1.075
"""

from .models import FlightOption, Cabin

# ── Delta options ──────────────────────────────────────────────────────────────

DELTA_BASIC = FlightOption(
    label="Delta Basic Economy",
    airline="Delta",
    cabin=Cabin.BASIC_ECONOMY,
    total_price=295,
    base_fare=238,
    nonstop=True,
    notes="Cheapest seat, no changes/cancellations, last boarding, no complimentary upgrades",
)

DELTA_MAIN = FlightOption(
    label="Delta Main Cabin",
    airline="Delta",
    cabin=Cabin.MAIN_CABIN,
    total_price=355,
    base_fare=294,
    nonstop=True,
    notes="Changeable/refundable options available, eligible for Comfort+ upgrades with status",
)

DELTA_COMFORT_PLUS = FlightOption(
    label="Delta Comfort+",
    airline="Delta",
    cabin=Cabin.COMFORT_PLUS,
    total_price=465,
    base_fare=398,
    nonstop=True,
    notes="Extra legroom, dedicated overhead bin, earlier boarding, dedicated flight attendant",
)

DELTA_FIRST = FlightOption(
    label="Delta First Class",
    airline="Delta",
    cabin=Cabin.FIRST_CLASS,
    total_price=795,
    base_fare=703,
    nonstop=True,
    notes="Lie-flat-style seat on select SFO-JFK aircraft, meals, premium service",
)

# ── Competitor benchmarks (for reference — no Delta miles/MQDs earned) ────────

JETBLUE_MAIN = FlightOption(
    label="JetBlue Main Cabin",
    airline="JetBlue",
    cabin=Cabin.MAIN_CABIN,
    total_price=320,
    base_fare=265,
    nonstop=True,
    notes="Good legroom (most legroom in coach), free WiFi, Mint Business available separately",
)

JETBLUE_MINT = FlightOption(
    label="JetBlue Mint (Business)",
    airline="JetBlue",
    cabin=Cabin.DELTA_ONE,
    total_price=1_150,
    base_fare=1_060,
    nonstop=True,
    notes="Lie-flat suite, best-in-class transcon biz, no status program on JetBlue like Delta",
)

UNITED_MAIN = FlightOption(
    label="United Main Cabin (EWR)",
    airline="United",
    cabin=Cabin.MAIN_CABIN,
    total_price=335,
    base_fare=277,
    nonstop=True,
    notes="SFO hub, lands at EWR (Manhattan ~45 min). No Delta miles earned.",
)

ALL_SCENARIOS: dict[str, FlightOption] = {
    "delta_basic": DELTA_BASIC,
    "delta_main": DELTA_MAIN,
    "delta_comfort_plus": DELTA_COMFORT_PLUS,
    "delta_first": DELTA_FIRST,
    "jetblue_main": JETBLUE_MAIN,
    "jetblue_mint": JETBLUE_MINT,
    "united_main": UNITED_MAIN,
}

DELTA_SCENARIOS: dict[str, FlightOption] = {
    k: v for k, v in ALL_SCENARIOS.items() if v.airline == "Delta"
}
