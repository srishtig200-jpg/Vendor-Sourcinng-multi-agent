"""
RFP Document Builder -- turns the RFP Drafting Agent's Gemini output (scope, key_questions,
evaluation_criteria, compliance_clauses) into an actual .docx RFP document, formatted after the
real-world sample at reference/rfp_samples/Freight_Logistics_RFP_Simple.docx.

One category-parameterized generator, not three copy-pasted templates -- the three categories
share the same shell (ref-number table, confidentiality banner, section structure, submission
instructions, contact footer); only a handful of descriptor phrases differ per category.

Section mapping (all four Gemini fields appear verbatim, in full):
  1. Company Information       -- generic boilerplate, category-flavored
  2. Scope of Requirement      <- rfp_result["scope"]
  3. Proposed Solution         -- generic ask, category-flavored
  4. Key Questions for Vendors <- rfp_result["key_questions"]        (full list)
  5. Commercial Quotation      -- generic boilerplate
  6. Timeline                  -- generic boilerplate
  7. Evaluation Criteria       <- rfp_result["evaluation_criteria"]  (full list)
  8. Contract Adherence        -- generic boilerplate + rfp_result["compliance_clauses"] (full list)
  9. Submission Instructions   -- generic boilerplate, category-flavored
"""
import io
import uuid
from datetime import date, timedelta

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

CATEGORY_CONFIG = {
    "IT hardware/equipment": {
        "solution_title": "IT Hardware & Equipment Procurement",
        "industry_phrase": "IT hardware, equipment, or workplace technology",
        "needs_phrase": "IT hardware provisioning, installation, and support needs",
    },
    "Freight/logistics/transport": {
        "solution_title": "Freight Logistics Digital Solution",
        "industry_phrase": "freight, logistics, transportation, or supply chain",
        "needs_phrase": "freight visibility, tracking, or logistics management needs",
    },
    "Packaging/materials": {
        "solution_title": "Packaging & Materials Sourcing",
        "industry_phrase": "packaging, materials, or industrial supply",
        "needs_phrase": "packaging specification, sourcing, and supply continuity needs",
    },
}


def _make_ref_no() -> str:
    return f"RFP-{uuid.uuid4().hex[:8].upper()}"


def _heading(doc, text, level=1):
    doc.add_heading(text, level=level)


def _para(doc, text, italic=False, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.italic = italic
    run.bold = bold
    return p


def _bullets(doc, items):
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def build_rfp_document(category: str, requirement: dict, rfp_result: dict) -> docx.Document:
    """Builds a filled-in RFP .docx Document for the given category, using the structured
    requirement (from the Intake Agent) and the RFP Drafting Agent's Gemini output."""
    config = CATEGORY_CONFIG.get(category, CATEGORY_CONFIG["IT hardware/equipment"])

    doc = docx.Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    issue_date = date.today()
    due_date = issue_date + timedelta(weeks=3)

    ref_table = doc.add_table(rows=1, cols=4)
    ref_table.style = "Light Grid Accent 1"
    ref_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = ref_table.rows[0].cells
    hdr[0].text, hdr[1].text, hdr[2].text, hdr[3].text = (
        "RFP Reference No.", "Issue Date", "Proposal Due Date", "Issued By",
    )
    row = ref_table.add_row().cells
    row[0].text = _make_ref_no()
    row[1].text = issue_date.isoformat()
    row[2].text = due_date.isoformat()
    row[3].text = "Group C-3 Procurement"

    doc.add_paragraph()
    banner = doc.add_paragraph()
    banner.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = banner.add_run("REQUEST FOR PROPOSAL — CONFIDENTIAL")
    run.bold = True
    run.font.size = Pt(14)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    trun = title.add_run(config["solution_title"])
    trun.bold = True
    trun.font.size = Pt(12)

    doc.add_paragraph()
    _para(
        doc,
        "Vendors are invited to submit a proposal in response to this RFP. Please respond to "
        "every section below, following the same structure and numbering, and submit by the "
        "due date indicated above.",
    )

    _heading(doc, "1. Company Information")
    _para(doc, "Please provide the following details about your organization:")
    _bullets(doc, [
        "Annual revenue (most recent two to three financial years).",
        f"Total employee headcount, and headcount specifically in {config['industry_phrase']} "
        "practice areas.",
        "Headquarters location and other relevant global/regional office locations.",
        f"Relevant experience in {config['industry_phrase']} (number of years and number of "
        "engagements).",
        "Clientele: list of key clients served in this industry, including at least two "
        "references we may contact.",
    ])

    _heading(doc, "2. Scope of Requirement")
    _para(doc, rfp_result["scope"])
    if requirement.get("budget"):
        _para(doc, f"Indicative budget: {requirement['budget']}", italic=True)
    if requirement.get("timeline"):
        _para(doc, f"Required timeline: {requirement['timeline']}", italic=True)

    _heading(doc, "3. Proposed Solution")
    _para(
        doc,
        f"Please describe the solution you are proposing, including how it addresses our "
        f"{config['needs_phrase']}:",
    )
    _bullets(doc, [
        "Overview of the solution and how it addresses the requirement described above.",
        "Key features and capabilities included in the proposed solution.",
        "Underlying technology/platform or delivery model, as applicable.",
        "High-level implementation approach and key milestones.",
        "Any assumptions or dependencies underlying your proposed solution.",
    ])

    _heading(doc, "4. Key Questions for Vendors")
    _para(doc, "Please answer each of the following questions directly in your proposal:")
    _bullets(doc, rfp_result["key_questions"])

    _heading(doc, "5. Commercial Quotation")
    _para(doc, "Please provide a detailed, itemized quotation, including:")
    _bullets(doc, [
        "One-time implementation/setup costs, broken down by phase or workstream.",
        "Recurring costs (e.g., licensing, hosting, support & maintenance), and the basis on "
        "which they are calculated.",
        "Any third-party or pass-through costs included in the quotation.",
        "Payment terms and proposed payment schedule.",
        "Validity period of the quotation.",
    ])

    _heading(doc, "6. Timeline")
    _para(doc, "Please provide your proposed project timeline and confirm your ability to meet "
                "our target dates:")
    _bullets(doc, [
        "Proposed timeline from contract signature to delivery/go-live, with key milestones.",
        f"Confirmation of whether you can meet the required timeline"
        + (f" ({requirement['timeline']})" if requirement.get("timeline") else "")
        + ". If not, please state the earliest achievable date and reason for any deviation.",
        "Any factors that could affect the proposed timeline (e.g., dependencies on our team, "
        "third parties, or data/materials readiness).",
    ])

    _heading(doc, "7. Evaluation Criteria")
    _para(doc, "Your proposal will be evaluated against the following criteria:")
    _bullets(doc, rfp_result["evaluation_criteria"])

    _heading(doc, "8. Contract Adherence & Compliance")
    _para(doc, "Please confirm your agreement to the following, or clearly flag any exceptions:")
    _bullets(doc, [
        "Agreement to our standard contract terms and conditions (to be shared separately, if "
        "not already provided).",
        "Agreement to proposed service level agreements (SLAs) for delivery, support, and "
        "incident resolution.",
        "Confirmation of contract duration and any renewal/termination terms you propose.",
    ])
    _para(doc, "In addition, the following compliance clauses apply to this RFP:")
    _bullets(doc, rfp_result["compliance_clauses"])

    _heading(doc, "9. Submission Instructions")
    _bullets(doc, [
        "Please submit your proposal in PDF format, following the section order above "
        "(Sections 1-8).",
        "Commercial quotation (Section 5) should be submitted as a separate, clearly labeled "
        "document.",
        "Submit your proposal to the contact below by the due date stated at the top of this "
        "document.",
        "For any clarification questions, please reach out to the contact below.",
    ])
    doc.add_paragraph()
    _para(doc, "Contact:", bold=True)
    _para(doc, "Group C-3, AI & Analytics for Managers")
    _para(doc, "Reply to this email thread with any questions.")
    doc.add_paragraph()
    _para(
        doc,
        "This RFP and any information exchanged in connection with it are confidential and "
        "intended solely for the purpose of preparing a proposal.",
        italic=True,
    )

    return doc


def build_rfp_document_bytes(category: str, requirement: dict, rfp_result: dict) -> bytes:
    """Same as build_rfp_document, but returns the .docx as raw bytes -- for attaching to an
    email or offering as a Streamlit download without writing to disk."""
    doc = build_rfp_document(category, requirement, rfp_result)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def rfp_filename(category: str) -> str:
    slug = category.split("/")[0].strip().replace(" ", "_")
    return f"RFP_{slug}_{date.today().isoformat()}.docx"


if __name__ == "__main__":
    import json
    import sys

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with open("data/intake_output_sample.json", encoding="utf-8") as f:
        requirement = json.load(f)
    with open("data/rfp_output_sample.json", encoding="utf-8") as f:
        rfp_result = json.load(f)

    for category in CATEGORY_CONFIG:
        req = dict(requirement, category=category)
        doc = build_rfp_document(category, req, rfp_result)
        out_path = f"data/{rfp_filename(category)}"
        doc.save(out_path)
        print(f"Saved {out_path}")
