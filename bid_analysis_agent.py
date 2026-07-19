"""
Gemini-powered Bid Analysis Agent -- the one agent in the 6-agent pipeline that gets
rigorously benchmarked (see data/ground_truth_bids.json for the ground-truth set and
baseline_bid_extraction.py for the non-AI comparison point).

Batches all bids within one RFP event into a single prompt (one call per event, 6 calls
total for 23 bids) to conserve Gemini free-tier daily quota, rather than one call per bid.
No web search grounding needed -- this is pure extraction/reasoning over text already
provided in the prompt, not a research task.
"""
import json
import os
import sys
import time

from google import genai
from google.genai import types

from config import get_secret

RESULTS_PATH = "data/agent_results.json"
MAX_ATTEMPTS = 4
RETRY_WAIT_SECONDS = 20

MODEL_NAME = "gemini-2.5-flash"

PROMPT_TEMPLATE = """You are the Bid Analysis Agent in a procurement vendor-sourcing pipeline.
You are given {n_bids} vendor bids submitted for the same RFP event: "{tender_title}".

For EACH bid, extract the vendor's actual total bid price. Follow these rules:

1. If the bid states an all-in lump-sum total, use that number.
2. If the bid lists line items (unit price x quantity, or separate cost components) WITHOUT
   stating a grand total, compute the sum of those line items yourself. Apply any explicitly
   stated discount (e.g. "5% off hardware subtotal", "2% of subtotal") by subtracting it from
   the relevant subtotal, exactly as described in the text.
3. IGNORE any dollar figures that are NOT the vendor's bid price, including but not limited to:
   penalty clauses / liquidated damages caps, the buying agency's budget ceiling, insurance or
   damage-coverage caps, and reference/quotation/PO numbers (which may not even have a $ sign).
   These are mentioned in the text but are NOT what the vendor is charging.
4. Show your reasoning briefly, and list any figures you deliberately excluded and why.

Bids:
{bids_block}

Return ONLY valid JSON, no markdown fences, no commentary, matching exactly this shape:
{{
  "bids": [
    {{
      "vendor_name": "...",
      "extracted_total": <number>,
      "reasoning": "...",
      "excluded_figures": ["..."]
    }}
  ]
}}
The order of "bids" in your response must match the order the bids were given above.
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def analyze_event(event: dict) -> list:
    api_key = get_secret("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)

    bids_block = "\n\n".join(
        f"--- Bid {i+1}: {b['vendor_name']} ---\n{b['raw_text']}"
        for i, b in enumerate(event["bids"])
    )
    prompt = PROMPT_TEMPLATE.format(
        n_bids=len(event["bids"]),
        tender_title=event["tender_title"],
        bids_block=bids_block,
    )

    last_exc = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            result = _extract_json(response.text)
            bids = result["bids"]
            if len(bids) != len(event["bids"]):
                raise ValueError(
                    f"{event['event_id']}: expected {len(event['bids'])} bid results, got {len(bids)}"
                )
            return bids
        except Exception as exc:
            last_exc = exc
            is_quota_error = "RESOURCE_EXHAUSTED" in str(exc) or "quota" in str(exc).lower()
            if is_quota_error or attempt == MAX_ATTEMPTS:
                raise
            wait = RETRY_WAIT_SECONDS * attempt
            print(f"  attempt {attempt} failed ({exc}); retrying in {wait}s...")
            time.sleep(wait)
    raise last_exc


def is_match(guess, truth, tolerance=0.005):
    if guess is None:
        return False
    return abs(guess - truth) <= tolerance * truth


def _save(all_results):
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with open("data/ground_truth_bids.json", encoding="utf-8") as f:
        data = json.load(f)

    all_results = []
    done_events = set()
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH, encoding="utf-8") as f:
            all_results = json.load(f)
        by_event = {}
        for r in all_results:
            by_event.setdefault(r["event_id"], []).append(r["agent_guess"] is not None)
        done_events = {eid for eid, flags in by_event.items() if all(flags)}
        if done_events:
            print(f"Resuming: {len(done_events)} event(s) already completed -- {sorted(done_events)}")

    for ev in data["events"]:
        if ev["event_id"] in done_events:
            print(f"Skipping {ev['event_id']} (already done).")
            continue

        # drop any stale failed rows for this event before retrying it
        all_results = [r for r in all_results if r["event_id"] != ev["event_id"]]

        print(f"Analyzing {ev['event_id']} ({len(ev['bids'])} bids)...")
        try:
            agent_bids = analyze_event(ev)
        except Exception as exc:
            print(f"  FAILED: {exc}")
            for b in ev["bids"]:
                all_results.append({
                    "event_id": ev["event_id"], "category": ev["category"],
                    "vendor_name": b["vendor_name"], "pricing_format": b["pricing_format"],
                    "has_decoy": bool(b.get("decoys")), "ground_truth_total": b["ground_truth_total"],
                    "agent_guess": None, "reasoning": f"AGENT CALL FAILED: {exc}",
                    "excluded_figures": [], "correct": False,
                })
            _save(all_results)
            continue

        for b, agent_b in zip(ev["bids"], agent_bids):
            guess = agent_b.get("extracted_total")
            truth = b["ground_truth_total"]
            all_results.append({
                "event_id": ev["event_id"], "category": ev["category"],
                "vendor_name": b["vendor_name"], "pricing_format": b["pricing_format"],
                "has_decoy": bool(b.get("decoys")), "ground_truth_total": truth,
                "agent_guess": guess, "reasoning": agent_b.get("reasoning", ""),
                "excluded_figures": agent_b.get("excluded_figures", []),
                "correct": is_match(guess, truth),
            })
        _save(all_results)
        print(f"  OK (saved)")

    n_correct = sum(r["correct"] for r in all_results)
    print(f"\nBid Analysis Agent (Gemini): {n_correct}/{len(all_results)} correct "
          f"({n_correct/len(all_results):.1%})\n")

    by_format = {}
    for r in all_results:
        by_format.setdefault(r["pricing_format"], []).append(r["correct"])
    for fmt, vals in by_format.items():
        print(f"  {fmt}: {sum(vals)}/{len(vals)} correct")

    print()
    print(f"{'Event':<10} {'Vendor':<38} {'Format':<10} {'Decoy':<6} {'Truth':>12} {'Guess':>12} {'OK'}")
    for r in all_results:
        guess_str = f"{r['agent_guess']:,.2f}" if r["agent_guess"] is not None else "none"
        print(f"{r['event_id']:<10} {r['vendor_name']:<38} {r['pricing_format']:<10} "
              f"{'yes' if r['has_decoy'] else 'no':<6} {r['ground_truth_total']:>12,.2f} {guess_str:>12} "
              f"{'✓' if r['correct'] else '✗'}")

    print(f"\nResults are saved incrementally at {RESULTS_PATH}.")
