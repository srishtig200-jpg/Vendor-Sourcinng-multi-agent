"""
Intake Agent -- stage 1 of the vendor-sourcing pipeline (demo only, not rigorously
benchmarked -- see bid_analysis_agent.py for the one agent that is).

Takes a plain-language sourcing request (as a business user might type it into a chat
or form) and extracts a structured requirement object: category, budget, timeline, and
must-have specs/qualifications. One Gemini call per request, no search grounding needed
(pure extraction over user-supplied text, not a research task).
"""
import json
import sys

from google import genai
from google.genai import types

from config import get_secret

MODEL_NAME = "gemini-2.5-flash"

CATEGORIES = ["IT hardware/equipment", "Freight/logistics/transport", "Packaging/materials", "Other"]

PROMPT_TEMPLATE = """You are the Intake Agent in a procurement vendor-sourcing pipeline. A business
user has described a sourcing need in plain language. Extract a structured requirement object
from it.

Sourcing request:
\"\"\"{request_text}\"\"\"

Extract:
1. category -- pick the single best fit from exactly these options: {categories}.
   Use "Other" only if none of the first three genuinely fit.
2. budget -- the rough budget or budget range mentioned, in the currency stated (e.g. "S$150,000",
   "S$50,000-70,000"). If no budget is mentioned, set this to null.
3. timeline -- the deadline or timeframe mentioned (e.g. "within 6 weeks", "Q3 2026"). If none is
   mentioned, set this to null.
4. must_have_specs -- a list of concrete required specs, qualifications, or compliance requirements
   mentioned (e.g. "ISO 9001 certified", "cold-chain capable", "3-year warranty"). Empty list if none.
5. summary -- a one-sentence plain-English restatement of the need.

Only extract what is actually stated or clearly implied in the request -- do not invent details,
budgets, or specs that are not mentioned.

Return ONLY valid JSON, no markdown fences, no commentary, matching exactly this shape:
{{
  "category": "...",
  "budget": "..." or null,
  "timeline": "..." or null,
  "must_have_specs": ["..."],
  "summary": "..."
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
    if result.get("category") not in CATEGORIES:
        raise ValueError(f"Unexpected category: {result.get('category')!r}")
    if not isinstance(result.get("must_have_specs"), list):
        raise ValueError(f"must_have_specs should be a list: {result.get('must_have_specs')!r}")
    if not result.get("summary"):
        raise ValueError("Missing summary")


def parse_sourcing_request(request_text: str) -> dict:
    api_key = get_secret("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)

    prompt = PROMPT_TEMPLATE.format(
        request_text=request_text,
        categories=", ".join(f'"{c}"' for c in CATEGORIES),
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

    sample_request = (
        "Hi team, our regional office needs new desktop computers and monitors for about 120 staff "
        "who are moving into the new building next quarter. We'd like to keep this under S$200,000 "
        "if possible, and we need everything delivered and set up within 8 weeks of placing the order. "
        "Whatever we buy needs at least a 3-year onsite warranty, and the vendor should have prior "
        "experience supplying government agencies."
    )

    print("Sourcing request (plain language):")
    print(sample_request)
    print()

    result = parse_sourcing_request(sample_request)
    print("Extracted structured requirement:")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    with open("data/intake_output_sample.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print("\nSaved to data/intake_output_sample.json for downstream agents to consume.")
