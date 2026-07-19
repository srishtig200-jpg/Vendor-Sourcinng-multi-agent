"""
Non-AI baseline for the Bid Analysis Agent benchmark: no LLM calls.

Heuristic: extract every "S$X,XXX.XX"-style dollar figure from the raw bid text via regex,
and take the largest one as the guessed bid total. This mirrors a plausible manual/rule-based
shortcut (skim for the biggest number) rather than actually reconciling itemized or matrix
pricing -- it should do fine on lump-sum bids where the total is explicitly the largest figure
stated, but should fail on itemized/matrix bids that never state a grand total (nothing forces
the biggest single line item to equal the sum), and on the deliberate "budget ceiling" decoys
(designed to be larger than the vendor's actual bid).
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DOLLAR_RE = re.compile(r"S\$\s?([\d,]+\.\d{2})")


def extract_largest_dollar_figure(raw_text):
    matches = DOLLAR_RE.findall(raw_text)
    if not matches:
        return None
    values = [float(m.replace(",", "")) for m in matches]
    return max(values)


def is_match(guess, truth, tolerance=0.005):
    if guess is None:
        return False
    return abs(guess - truth) <= tolerance * truth


with open("data/ground_truth_bids.json", encoding="utf-8") as f:
    data = json.load(f)

results = []
for ev in data["events"]:
    for b in ev["bids"]:
        guess = extract_largest_dollar_figure(b["raw_text"])
        truth = b["ground_truth_total"]
        correct = is_match(guess, truth)
        results.append({
            "event_id": ev["event_id"],
            "category": ev["category"],
            "vendor_name": b["vendor_name"],
            "pricing_format": b["pricing_format"],
            "has_decoy": bool(b.get("decoys")),
            "ground_truth_total": truth,
            "baseline_guess": guess,
            "correct": correct,
        })

n_correct = sum(r["correct"] for r in results)
print(f"Baseline (largest-dollar-figure heuristic): {n_correct}/{len(results)} correct "
      f"({n_correct/len(results):.1%})\n")

by_format = {}
for r in results:
    by_format.setdefault(r["pricing_format"], []).append(r["correct"])
for fmt, vals in by_format.items():
    print(f"  {fmt}: {sum(vals)}/{len(vals)} correct")

print()
print(f"{'Event':<10} {'Vendor':<38} {'Format':<10} {'Decoy':<6} {'Truth':>12} {'Guess':>12} {'OK'}")
for r in results:
    guess_str = f"{r['baseline_guess']:,.2f}" if r["baseline_guess"] is not None else "none"
    print(f"{r['event_id']:<10} {r['vendor_name']:<38} {r['pricing_format']:<10} "
          f"{'yes' if r['has_decoy'] else 'no':<6} {r['ground_truth_total']:>12,.2f} {guess_str:>12} "
          f"{'✓' if r['correct'] else '✗'}")

with open("data/baseline_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
print("\nWrote data/baseline_results.json")
