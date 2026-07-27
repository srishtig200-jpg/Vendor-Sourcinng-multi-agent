"""
Recommendation Agent -- stage 6 (final) of the vendor-sourcing pipeline (demo only, not
rigorously benchmarked -- see bid_analysis_agent.py for the one agent that is).

Takes the ACTUAL output of the Bid Analysis Agent (data/agent_results.json, filtered to one
RFP event) -- not a hand-written example -- plus each vendor's rating/risk profile from the
vendor master and the RFP's own evaluation criteria, and produces a ranked shortlist of 1-3
vendors with a one-line rationale each, plus one flagged risk for human review. This is the
final human decision point in the pipeline; it recommends, it does not auto-award.
"""
import json
import sys

from google import genai
from google.genai import types

from config import get_secret
from market_benchmark import check_against_market

MODEL_NAME = "gemini-2.5-flash"

PROMPT_TEMPLATE = """You are the Recommendation Agent, the final stage of a procurement
vendor-sourcing pipeline. You do not award the contract -- you recommend a ranked shortlist
for a human procurement lead to make the final call.

Tender: "{tender_title}"

Evaluation criteria from the RFP:
{evaluation_criteria}

Normalized bid data (from the Bid Analysis Agent, already reconciled to a single bid price
per vendor):
{bids_block}

Context: only {n_responded} of {n_shortlisted} vendors originally shortlisted for this
category actually submitted a bid for this specific tender.

Produce:
1. ranked_shortlist -- 1 to 3 vendors, ranked best first. For each: vendor_name, rank, and a
   ONE-SENTENCE rationale that references the actual trade-off between price, rating, and
   risk score (do not just restate the lowest price -- weigh all three).
2. flagged_risk -- ONE sentence flagging a single concrete risk a human should look at before
   finalizing the award. This can be about the recommended vendor specifically, about the low
   response rate, or about anything else notable in the data given -- pick the single most
   important thing, not a generic disclaimer.

Return ONLY valid JSON, no markdown fences, no commentary, matching exactly this shape:
{{
  "ranked_shortlist": [
    {{"rank": 1, "vendor_name": "...", "rationale": "..."}}
  ],
  "flagged_risk": "..."
}}
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def _validate(result: dict, n_bids: int) -> None:
    shortlist = result.get("ranked_shortlist")
    if not isinstance(shortlist, list) or not (1 <= len(shortlist) <= 3):
        raise ValueError(f"ranked_shortlist should have 1-3 entries: {shortlist!r}")
    if len(shortlist) > n_bids:
        raise ValueError(f"ranked_shortlist has more entries than bids given ({len(shortlist)} > {n_bids})")
    for entry in shortlist:
        if not all(k in entry for k in ("rank", "vendor_name", "rationale")):
            raise ValueError(f"Malformed shortlist entry: {entry!r}")
    if not result.get("flagged_risk"):
        raise ValueError("Missing flagged_risk")


def recommend(event_id: str, tender_title: str, bid_analysis_results: list,
              vendor_master: list, evaluation_criteria: list,
              n_responded: int, n_shortlisted: int, category: str = None) -> dict:
    vendor_lookup = {v["vendor_name"]: v for v in vendor_master}

    def _bid_line(r):
        line = (
            f"- {r['vendor_name']}: bid price S${r['agent_guess']:,.2f} "
            f"(rating {vendor_lookup[r['vendor_name']]['rating']}/5, "
            f"risk score {vendor_lookup[r['vendor_name']]['risk_score']}/10)"
        )
        market = check_against_market(category, r.get("agent_guess"))
        if market:
            caveat = " -- thin comparison sample" if market["low_confidence"] else ""
            line += f"; market check: {market['label']}{caveat}"
        return line

    bids_block = "\n".join(_bid_line(r) for r in bid_analysis_results)

    prompt = PROMPT_TEMPLATE.format(
        tender_title=tender_title,
        evaluation_criteria="\n".join(f"- {c}" for c in evaluation_criteria),
        bids_block=bids_block,
        n_responded=n_responded,
        n_shortlisted=n_shortlisted,
    )

    api_key = get_secret("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )

    result = _extract_json(response.text)
    _validate(result, n_bids=len(bid_analysis_results))
    return result


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    EVENT_ID = "IT-EVT-01"

    with open("data/agent_results.json", encoding="utf-8") as f:
        all_results = json.load(f)
    event_bids = [r for r in all_results if r["event_id"] == EVENT_ID]

    with open("data/ground_truth_bids.json", encoding="utf-8") as f:
        gt = json.load(f)
    gt_event = next(e for e in gt["events"] if e["event_id"] == EVENT_ID)
    tender_title = gt_event["tender_title"]

    with open("data/vendor_master.json", encoding="utf-8") as f:
        vendor_master = json.load(f)

    with open("data/rfp_output_sample.json", encoding="utf-8") as f:
        rfp = json.load(f)

    with open("data/shortlist_output_sample.json", encoding="utf-8") as f:
        shortlist = json.load(f)

    print(f"Bid Analysis Agent's actual output for {EVENT_ID} (input to this agent):")
    for r in event_bids:
        print(f"  {r['vendor_name']}: S${r['agent_guess']:,.2f}")
    print()

    result = recommend(
        event_id=EVENT_ID,
        tender_title=tender_title,
        bid_analysis_results=event_bids,
        vendor_master=vendor_master,
        evaluation_criteria=rfp["evaluation_criteria"],
        n_responded=len(event_bids),
        n_shortlisted=len(shortlist),
        category=gt_event["category"],
    )

    print("Ranked shortlist:")
    for entry in result["ranked_shortlist"]:
        print(f"  #{entry['rank']} {entry['vendor_name']} -- {entry['rationale']}")
    print(f"\nFlagged risk for human review:\n  {result['flagged_risk']}")

    with open("data/recommendation_output_sample.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print("\nSaved to data/recommendation_output_sample.json")
