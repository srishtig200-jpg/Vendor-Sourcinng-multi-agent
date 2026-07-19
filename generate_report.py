import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

with open("data/ground_truth_bids.json", encoding="utf-8") as f:
    data = json.load(f)

lines = ["# Ground-Truth Bid Set — Arithmetic Check\n"]
lines.append("Anchored to real GeBIZ awarded-amount p25-p75 bands per category. "
              "Every total below is computed in code (see `generate_ground_truth_bids.py`), not hand-typed.\n")

for cat, band in data["category_bands"].items():
    lines.append(f"- **{cat}**: S${band['p25']:,} - S${band['p75']:,} (from {band['source']})")
lines.append("")

for ev in data["events"]:
    lines.append(f"## {ev['event_id']} — {ev['tender_title']}")
    lines.append(f"*Category: {ev['category']}*\n")
    for b in ev["bids"]:
        lines.append(f"### {b['vendor_name']} — {b['pricing_format']}")
        lines.append(f"**Ground truth total: S${b['ground_truth_total']:,.2f}**")
        lines.append(f"Arithmetic: `{b['arithmetic']}`")
        if b.get("discount"):
            lines.append(f"Discount applied: {b['discount']['description']} = S${b['discount']['amount']:,.2f}")
        if b.get("decoys"):
            for d in b["decoys"]:
                shown = f"S${d['amount']:,.2f}" if d["type"] != "reference_number" else f"{d['amount']} (no $ sign in source text)"
                lines.append(f"⚠️ Decoy figure ({d['type']}): {shown} — must NOT be included in the bid total.")
        lines.append("")
        lines.append("Raw bid text (what the Bid Analysis Agent will receive):")
        lines.append("```")
        lines.append(b["raw_text"])
        lines.append("```")
        lines.append("")
    lines.append("---\n")

with open("data/ground_truth_report.md", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("Wrote data/ground_truth_report.md")
