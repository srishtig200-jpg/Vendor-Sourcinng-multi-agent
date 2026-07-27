"""
Compares an extracted bid total against real Singapore GeBIZ awarded-amount ranges, so the
Bid Analysis / Recommendation stages get market context, not just an extracted number.

Pure Python range check -- no LLM call, no added Gemini quota cost. The bands themselves were
derived once, offline, from data/government-procurement-via-gebiz.csv (p25-p75 awarded amount
per category); this module is the single place they're defined.
"""

CATEGORY_BANDS = {
    "IT hardware/equipment": {"p25": 8360, "p75": 352940, "source": "235 GeBIZ tenders"},
    "Freight/logistics/transport": {"p25": 11528, "p75": 570305, "source": "87 GeBIZ tenders"},
    "Packaging/materials": {"p25": 43812, "p75": 142099, "source": "8 GeBIZ tenders (thin sample)",
                            "low_confidence": True},
}


def check_against_market(category: str, amount) -> dict | None:
    band = CATEGORY_BANDS.get(category)
    if band is None or amount is None:
        return None

    lo, hi = band["p25"], band["p75"]
    range_str = f"S${lo:,.0f}-S${hi:,.0f}"

    if amount < lo:
        pct = (lo - amount) / lo * 100
        position = "below_typical"
        label = f"S${amount:,.2f} is {pct:.0f}% below the typical {range_str} range"
    elif amount > hi:
        pct = (amount - hi) / hi * 100
        position = "above_typical"
        label = f"S${amount:,.2f} is {pct:.0f}% above the typical {range_str} range"
    else:
        position = "within_typical"
        label = f"S${amount:,.2f} is within the typical {range_str} range"

    return {
        "position": position,
        "label": label,
        "band_low": lo,
        "band_high": hi,
        "source": band["source"],
        "low_confidence": band.get("low_confidence", False),
    }
