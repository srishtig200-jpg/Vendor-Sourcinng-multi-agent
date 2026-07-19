"""
Vendor Shortlisting Agent -- stage 3 of the vendor-sourcing pipeline (demo only, not
rigorously benchmarked -- see bid_analysis_agent.py for the one agent that is).

Plain rule-based filtering over the internal vendor master -- no LLM call. This step doesn't
need judgment or language generation, just a deterministic filter, which is also cheaper and
more auditable than routing it through an LLM (per the mid-term design: this agent "can
propose new vendors for human approval" but the core filtering is rule-based).

Filter rules: category must match, vendor must be marked compliant, and risk_score must be
at or below the threshold (default 5). Passing vendors are sorted by rating, highest first.
"""
import json
import sys


def shortlist_vendors(category: str, vendor_master: list, max_risk_score: int = 5) -> list:
    matches = [
        v for v in vendor_master
        if v["category"] == category and v["compliant"] and v["risk_score"] <= max_risk_score
    ]
    return sorted(matches, key=lambda v: v["rating"], reverse=True)


def _rejection_reason(v: dict, category: str, max_risk_score: int) -> str:
    if v["category"] != category:
        return f"wrong category ({v['category']})"
    if not v["compliant"]:
        return "not compliant"
    if v["risk_score"] > max_risk_score:
        return f"risk score {v['risk_score']} > {max_risk_score}"
    return ""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with open("data/intake_output_sample.json", encoding="utf-8") as f:
        requirement = json.load(f)
    category = requirement["category"]

    with open("data/vendor_master.json", encoding="utf-8") as f:
        vendor_master = json.load(f)

    print(f"Category from Intake Agent's actual output: {category!r}\n")

    print("Full vendor master for this category (pass/reject):")
    for v in vendor_master:
        if v["category"] != category:
            continue
        reason = _rejection_reason(v, category, max_risk_score=5)
        status = "REJECTED" if reason else "pass"
        print(f"  [{status:>8}] {v['vendor_name']:<38} risk={v['risk_score']} rating={v['rating']}"
              + (f"  -- {reason}" if reason else ""))

    shortlist = shortlist_vendors(category, vendor_master)

    print(f"\nShortlist ({len(shortlist)} vendors, sorted by rating):")
    for v in shortlist:
        print(f"  {v['rating']:.1f}  {v['vendor_name']}")

    with open("data/shortlist_output_sample.json", "w", encoding="utf-8") as f:
        json.dump(shortlist, f, indent=2, ensure_ascii=False)
    print("\nSaved to data/shortlist_output_sample.json for downstream agents to consume.")
