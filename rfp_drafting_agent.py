"""
RFP Drafting Agent -- stage 2 of the vendor-sourcing pipeline (demo only, not rigorously
benchmarked -- see bid_analysis_agent.py for the one agent that is).

Takes the structured requirement object produced by the Intake Agent and drafts a concise
RFP: Scope, Key Questions for Vendors, Evaluation Criteria, Compliance Clauses.

DEVIATION FROM MID-TERM DESIGN -- WRITE-UP MUST DISCLOSE THIS:
The mid-term design specified that this agent be RAG-grounded against the agency's own RFP
template library, to keep language compliant and avoid hallucinated requirements. This
prototype instead drafts directly from the structured requirement produced by the Intake
Agent, with no retrieval step, because no real template corpus was available to ground
against. This is a deliberate scoping decision for the prototype, not an oversight, and the
write-up must say so explicitly rather than let the RAG step look implemented.
"""
import json
import sys

from google import genai
from google.genai import types

from config import get_secret

MODEL_NAME = "gemini-2.5-flash"

PROMPT_TEMPLATE = """You are the RFP Drafting Agent in a procurement vendor-sourcing pipeline.
Draft a concise RFP (Request for Proposal) from the structured sourcing requirement below.

Structured requirement:
{requirement_json}

Draft exactly these four sections:
1. scope -- a short paragraph (3-5 sentences) describing what is being procured, quantities/scale
   if known, and the delivery/timeline expectation. Base this only on the requirement given.
2. key_questions -- a list of 5-8 specific questions vendors must answer in their proposal
   (e.g. about pricing structure, delivery timeline, warranty terms, compliance, references).
3. evaluation_criteria -- a list of 4-6 criteria this RFP will be scored against (e.g. price,
   technical fit, delivery timeline, vendor track record, compliance).
4. compliance_clauses -- a list of compliance/legal clauses derived from the requirement's
   must_have_specs (e.g. warranty terms, required certifications, prior-experience requirements).
   If must_have_specs is empty, include only generic standard clauses (e.g. standard payment terms).

Do not invent budget figures, quantities, or specs beyond what is in the structured requirement.

Return ONLY valid JSON, no markdown fences, no commentary, matching exactly this shape:
{{
  "scope": "...",
  "key_questions": ["...", "..."],
  "evaluation_criteria": ["...", "..."],
  "compliance_clauses": ["...", "..."]
}}
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def _validate(result: dict) -> None:
    for field in ["scope", "key_questions", "evaluation_criteria", "compliance_clauses"]:
        if field not in result:
            raise ValueError(f"Missing field in response: {field!r}")
    for field in ["key_questions", "evaluation_criteria", "compliance_clauses"]:
        if not isinstance(result[field], list) or not result[field]:
            raise ValueError(f"{field!r} should be a non-empty list: {result[field]!r}")
    if not isinstance(result["scope"], str) or not result["scope"].strip():
        raise ValueError(f"scope should be a non-empty string: {result['scope']!r}")


def draft_rfp(requirement: dict) -> dict:
    api_key = get_secret("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)

    prompt = PROMPT_TEMPLATE.format(
        requirement_json=json.dumps(requirement, indent=2, ensure_ascii=False),
    )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )

    result = _extract_json(response.text)
    _validate(result)
    return result


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with open("data/intake_output_sample.json", encoding="utf-8") as f:
        requirement = json.load(f)

    print("Structured requirement (actual output from Intake Agent's last run):")
    print(json.dumps(requirement, indent=2, ensure_ascii=False))
    print()

    result = draft_rfp(requirement)
    print("Drafted RFP:")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    with open("data/rfp_output_sample.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print("\nSaved to data/rfp_output_sample.json for downstream agents to consume.")
