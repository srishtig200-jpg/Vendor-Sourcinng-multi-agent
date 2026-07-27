"""
Streamlit UI for the vendor-sourcing agent pipeline. Every "Run" button calls the real
agent function from the corresponding module -- no mock data, no pre-written outputs.
Bid Analysis and Recommendation make live Gemini calls when their Run buttons are clicked;
Vendor Shortlisting and Distribution & Follow-up are pure Python (no API calls).
"""
import json

import streamlit as st

from intake_agent import parse_sourcing_request
from rfp_drafting_agent import draft_rfp
from vendor_shortlisting_agent import shortlist_vendors, _rejection_reason
from distribution_followup_agent import build_distribution_status, send_rfp_email, fetch_rfp_reply
from bid_analysis_agent import analyze_event, is_match
from recommendation_agent import recommend
from rfp_document_builder import build_rfp_document_bytes, rfp_filename
from config import get_secret_optional
from market_benchmark import check_against_market

DEMO_PASSCODE = get_secret_optional("DEMO_PASSCODE")

st.set_page_config(page_title="Vendor Sourcing Pipeline", page_icon="\U0001F9ED", layout="wide")

CSS = """
<style>
html, body, [class*="css"] {
  font-family: -apple-system, "Segoe UI", Inter, system-ui, sans-serif !important;
}
[data-testid="stSidebar"] { border-right: 1px solid #E5E7EB; }
.eyebrow {
  font-size: 11px; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
  color: #6B7280; margin-bottom: 4px;
}
.page-title { font-size: 22px; font-weight: 650; margin: 0 0 6px 0; letter-spacing: -0.01em; color: #1F2430; }
.lede { color: #5B6472; font-size: 13.5px; margin: 0 0 20px 0; max-width: 72ch; line-height: 1.55; }
.card {
  background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 6px;
  padding: 18px 20px; margin-bottom: 14px; box-shadow: 0 1px 2px rgba(16,24,40,0.04);
}
.card-title {
  font-size: 11px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase;
  color: #6B7280; margin-bottom: 10px;
}
.field-label { font-size: 11.5px; color: #6B7280; font-weight: 600; }
.field-value { font-size: 13.5px; color: #1F2430; line-height: 1.5; }
.pill { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 600;
  padding: 2px 9px; border-radius: 20px; }
.pill.responded { background: rgba(30,158,108,0.12); color: #1E9E6C; }
.pill.declined { background: rgba(107,114,128,0.12); color: #6B7280; }
.pill.noresponse { background: rgba(196,131,31,0.12); color: #C4831F; }
.risk-box { display: flex; gap: 10px; padding: 12px 14px; background: rgba(196,131,31,0.08);
  border: 1px solid rgba(196,131,31,0.28); border-radius: 4px; margin-top: 12px; }
.risk-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
  color: #C4831F; flex-shrink: 0; }
.risk-text { font-size: 12.5px; color: #5B6472; line-height: 1.5; }
.sim-banner { color: #C4831F; font-size: 12.5px; font-weight: 600; margin-bottom: 14px; }
.real-banner { color: #1E9E6C; font-size: 12.5px; font-weight: 600; margin-bottom: 14px; }
.rank-num { font-size: 18px; font-weight: 700; color: #1E9E6C; }
.stat-num { font-size: 30px; font-weight: 700; font-variant-numeric: tabular-nums; }
.mono-num { font-variant-numeric: tabular-nums; }
div.stButton > button { border-radius: 4px; font-weight: 600; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data
def load_ground_truth():
    with open("data/ground_truth_bids.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_vendor_master():
    with open("data/vendor_master.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_saved_benchmark():
    with open("data/agent_results.json", encoding="utf-8") as f:
        agent_results = json.load(f)
    with open("data/baseline_results.json", encoding="utf-8") as f:
        baseline_results = json.load(f)
    return agent_results, baseline_results


ground_truth = load_ground_truth()
vendor_master = load_vendor_master()
EVENTS_BY_ID = {e["event_id"]: e for e in ground_truth["events"]}

if "requirement" not in st.session_state:
    st.session_state.requirement = None
if "rfp" not in st.session_state:
    st.session_state.rfp = None
if "rfp_ai_draft" not in st.session_state:
    st.session_state.rfp_ai_draft = None
if "shortlist" not in st.session_state:
    st.session_state.shortlist = None
if "manual_vendors" not in st.session_state:
    st.session_state.manual_vendors = []
if "rfp_sends" not in st.session_state:
    st.session_state.rfp_sends = {}
if "rfp_replies" not in st.session_state:
    st.session_state.rfp_replies = {}
if "real_bid_analysis" not in st.session_state:
    st.session_state.real_bid_analysis = {}
if "real_recommendation" not in st.session_state:
    st.session_state.real_recommendation = None
if "distribution" not in st.session_state:
    st.session_state.distribution = None
if "bid_analysis" not in st.session_state:
    st.session_state.bid_analysis = {}
if "recommendation" not in st.session_state:
    st.session_state.recommendation = {}
if "view" not in st.session_state:
    st.session_state.view = "dashboard"


def eyebrow(text):
    st.markdown(f'<div class="eyebrow">{text}</div>', unsafe_allow_html=True)


def card_start(title):
    st.markdown(f'<div class="card"><div class="card-title">{title}</div>', unsafe_allow_html=True)


def card_end():
    st.markdown("</div>", unsafe_allow_html=True)


def field(label, value):
    st.markdown(f'<div class="field-label">{label}</div><div class="field-value">{value}</div>',
                unsafe_allow_html=True)


def pill(text, kind):
    return f'<span class="pill {kind}">{text}</span>'


def full_shortlist():
    """Auto-shortlisted vendors plus any manually added real vendors."""
    return (st.session_state.shortlist or []) + st.session_state.manual_vendors


def live_calls_unlocked():
    """Gate for the four stages that make real Gemini calls. Only active when DEMO_PASSCODE
    is configured (i.e. on the public deployment) -- local runs with no passcode set are
    never gated. Returns True if the Run button below should be shown."""
    if not DEMO_PASSCODE:
        return True
    if st.session_state.get("passcode_ok"):
        return True
    st.markdown('<div class="sim-banner" style="color:#6B7280;">This stage makes a live Gemini '
                'call. This is a public demo sharing a limited daily quota, so a passcode is '
                'required to run it.</div>', unsafe_allow_html=True)
    entered = st.text_input("Demo passcode", type="password", key="passcode_input")
    if entered:
        if entered == DEMO_PASSCODE:
            st.session_state.passcode_ok = True
            st.rerun()
        else:
            st.error("Incorrect passcode.")
    return False


NAV_SECTIONS = [
    ("intake", "\U0001F4DD", "Sourcing Requests"),
    ("rfp", "\U0001F4C4", "RFPs"),
    ("shortlist", "\U0001F3E2", "Vendors"),
    ("outreach_bids", "\U0001F4EC", "Outreach & Bids"),
    ("recommendation", "✅", "Recommendations"),
]


def stage_done(key):
    if key == "intake":
        return st.session_state.requirement is not None
    if key == "rfp":
        return st.session_state.rfp is not None
    if key == "shortlist":
        return st.session_state.shortlist is not None
    if key == "distribution":
        return st.session_state.distribution is not None
    if key == "bid_analysis":
        return len(st.session_state.bid_analysis) > 0
    if key == "outreach_bids":
        return (st.session_state.distribution is not None
                or len(st.session_state.bid_analysis) > 0
                or len(st.session_state.real_bid_analysis) > 0)
    if key == "recommendation":
        return len(st.session_state.recommendation) > 0 or st.session_state.real_recommendation is not None
    return False


with st.sidebar:
    st.markdown(
        '<div style="font-size:11px;font-weight:700;letter-spacing:0.14em;text-transform:uppercase;'
        'color:#1E9E6C;">Procurement &middot; Group C-3</div>'
        '<div style="font-size:15px;font-weight:600;margin-top:2px;">Vendor Sourcing Platform</div>'
        '<div style="font-size:12px;color:#6B7280;margin-top:4px;margin-bottom:20px;">'
        'AI Automation of RFI/RFP</div>',
        unsafe_allow_html=True,
    )

    if st.button("\U0001F3E0  Dashboard", key="nav_dashboard", use_container_width=True,
                 type="primary" if st.session_state.view == "dashboard" else "secondary"):
        st.session_state.view = "dashboard"
        st.rerun()

    st.markdown("<hr style='border-color:#E5E7EB;'>", unsafe_allow_html=True)

    for key, icon, name in NAV_SECTIONS:
        done = stage_done(key)
        label = f"{icon}  {name}" + (" ✓" if done else "")
        btn_type = "primary" if st.session_state.view == key else "secondary"
        if st.button(label, key=f"nav_{key}", use_container_width=True, type=btn_type):
            st.session_state.view = key
            st.rerun()

    st.markdown("<hr style='border-color:#E5E7EB;'>", unsafe_allow_html=True)
    if st.button("\U0001F4CA  Benchmark Results", key="nav_benchmark", use_container_width=True,
                 type="primary" if st.session_state.view == "benchmark" else "secondary"):
        st.session_state.view = "benchmark"
        st.rerun()


DEFAULT_REQUEST = (
    "Hi team, our regional office needs new desktop computers and monitors for about 120 staff "
    "who are moving into the new building next quarter. We'd like to keep this under S$200,000 "
    "if possible, and we need everything delivered and set up within 8 weeks of placing the order. "
    "Whatever we buy needs at least a 3-year onsite warranty, and the vendor should have prior "
    "experience supplying government agencies."
)

view = st.session_state.view

if view == "dashboard":
    eyebrow("Overview")
    st.markdown('<div class="page-title">Vendor Sourcing Platform</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">AI-assisted RFI/RFP workflow -- from a plain-language sourcing '
                'request through to a ranked vendor recommendation. Use the sidebar to move between '
                'sections; each stays available once its inputs are ready.</div>', unsafe_allow_html=True)

    dash_rows = [
        ("\U0001F4DD Sourcing Requests", stage_done("intake"),
         f"Category: {st.session_state.requirement['category']}" if st.session_state.requirement
         else "No request parsed yet."),
        ("\U0001F4C4 RFPs", stage_done("rfp"),
         "RFP drafted." if st.session_state.rfp else "Not drafted yet."),
        ("\U0001F3E2 Vendors", stage_done("shortlist") or st.session_state.manual_vendors,
         f"{len(st.session_state.shortlist or [])} auto-shortlisted, "
         f"{len(st.session_state.manual_vendors)} added manually."),
        ("\U0001F4EC Outreach & Bids", stage_done("outreach_bids"),
         f"{len(st.session_state.rfp_sends)} real RFP(s) sent, "
         f"{len(st.session_state.bid_analysis)} benchmark event(s) analyzed, "
         f"{len(st.session_state.real_bid_analysis)} real repl(y/ies) analyzed."),
        ("✅ Recommendations", stage_done("recommendation"),
         "Recommendation(s) generated." if stage_done("recommendation") else "Not generated yet."),
    ]
    for name, done, detail in dash_rows:
        card_start(name + ("  " + pill("Done", "responded") if done else "  " + pill("Pending", "noresponse")))
        st.markdown(f'<div class="field-value">{detail}</div>', unsafe_allow_html=True)
        card_end()

elif view == "intake":
    eyebrow("Sourcing Requests")
    st.markdown('<div class="page-title">Parse plain-language sourcing request</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">Extracts a structured requirement object -- category, budget, '
                'timeline, must-have specs -- from a business user\'s free-text request. '
                'One live Gemini call, no search grounding.</div>', unsafe_allow_html=True)

    request_text = st.text_area("Sourcing request", value=DEFAULT_REQUEST, height=140)
    if live_calls_unlocked():
        if st.button("Run Intake Agent", type="primary"):
            with st.spinner("Calling Gemini..."):
                st.session_state.requirement = parse_sourcing_request(request_text)
            st.rerun()

    if st.session_state.requirement:
        card_start("Extracted Requirement")
        req = st.session_state.requirement
        field("Category", req["category"])
        field("Budget", req["budget"] or "—")
        field("Timeline", req["timeline"] or "—")
        field("Must-have specs", "")
        for s in req["must_have_specs"]:
            st.markdown(f"- {s}")
        field("Summary", req["summary"])
        card_end()
        st.code(json.dumps(req, indent=2, ensure_ascii=False), language="json")

elif view == "rfp":
    eyebrow("RFPs")
    st.markdown('<div class="page-title">Draft scope, questions, evaluation criteria, clauses</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede"><b>Deviation from mid-term design:</b> the original design called '
                'for RAG grounding against an agency RFP template library. No template corpus was '
                'available, so this drafts directly from the structured requirement instead -- a '
                'deliberate scoping decision, disclosed here and in the write-up.</div>',
                unsafe_allow_html=True)

    if not st.session_state.requirement:
        st.warning("Run the Intake Agent first -- this stage drafts from its structured requirement.")
    else:
        card_start("Input: structured requirement from Intake Agent")
        st.json(st.session_state.requirement)
        card_end()

        if live_calls_unlocked():
            if st.button("Run RFP Drafting Agent", type="primary"):
                with st.spinner("Calling Gemini..."):
                    result = draft_rfp(st.session_state.requirement)
                st.session_state.rfp = json.loads(json.dumps(result))
                st.session_state.rfp_ai_draft = json.loads(json.dumps(result))
                st.rerun()

    if st.session_state.rfp:
        rfp = st.session_state.rfp
        is_edited = rfp != st.session_state.rfp_ai_draft

        st.write("")
        if is_edited:
            st.caption("This RFP has been edited and no longer matches the original AI draft.")
            if st.button("Reset to AI draft"):
                st.session_state.rfp = json.loads(json.dumps(st.session_state.rfp_ai_draft))
                st.rerun()

        with st.form("edit_rfp_form"):
            st.markdown('<div class="field-label">Edit RFP content</div>', unsafe_allow_html=True)
            scope = st.text_area("Scope", value=rfp["scope"], height=120)
            key_questions = st.text_area(
                "Key Questions for Vendors (one per line)",
                value="\n".join(rfp["key_questions"]), height=160,
            )
            evaluation_criteria = st.text_area(
                "Evaluation Criteria (one per line)",
                value="\n".join(rfp["evaluation_criteria"]), height=120,
            )
            compliance_clauses = st.text_area(
                "Compliance Clauses (one per line)",
                value="\n".join(rfp["compliance_clauses"]), height=120,
            )
            if st.form_submit_button("Save changes", type="primary"):
                st.session_state.rfp = {
                    "scope": scope.strip(),
                    "key_questions": [q.strip() for q in key_questions.split("\n") if q.strip()],
                    "evaluation_criteria": [c.strip() for c in evaluation_criteria.split("\n") if c.strip()],
                    "compliance_clauses": [c.strip() for c in compliance_clauses.split("\n") if c.strip()],
                }
                st.rerun()

elif view == "shortlist":
    eyebrow("Vendors")
    st.markdown('<div class="page-title">Filter vendor master by category, compliance, risk</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Rule-based, no LLM call. Filters to category match + compliant '
                '+ risk score &le; 5, sorted by rating.</div>', unsafe_allow_html=True)

    if not st.session_state.requirement:
        st.warning("Run the Intake Agent first -- this stage filters by its extracted category.")
    else:
        category = st.session_state.requirement["category"]
        st.markdown(f'<div class="field-label">Category (from Intake Agent)</div>'
                    f'<div class="field-value">{category}</div>', unsafe_allow_html=True)
        st.write("")
        if st.button("Run Vendor Shortlisting Agent", type="primary"):
            st.session_state.shortlist = shortlist_vendors(category, vendor_master)
            st.rerun()

    if st.session_state.shortlist is not None:
        category = st.session_state.requirement["category"]
        card_start(f"Vendor master for {category} (pass / reject)")
        rows = [v for v in vendor_master if v["category"] == category]
        for v in sorted(rows, key=lambda v: v["rating"], reverse=True):
            reason = _rejection_reason(v, category, max_risk_score=5)
            badge = pill("Shortlisted", "responded") if not reason else pill(reason, "noresponse")
            st.markdown(
                f'<div style="display:flex;justify-content:space-between;align-items:center;'
                f'padding:6px 0;border-bottom:1px solid #E5E7EB;">'
                f'<span class="field-value">{v["vendor_name"]}</span>'
                f'<span style="display:flex;gap:16px;align-items:center;">'
                f'<span class="field-label mono-num">rating {v["rating"]}</span>'
                f'<span class="field-label mono-num">risk {v["risk_score"]}</span>{badge}</span></div>',
                unsafe_allow_html=True,
            )
        card_end()

        st.write("")
        with st.expander("+ Add a vendor manually"):
            st.markdown('<div class="lede" style="margin-bottom:10px;">Adds a vendor outside the '
                        'vendor master, with a real email address -- lets you send it an actual RFP '
                        'and receive/analyze a real reply later in the pipeline.</div>',
                        unsafe_allow_html=True)
            mv_name = st.text_input("Vendor name", key="mv_name")
            mv_email = st.text_input("Vendor email (real address)", key="mv_email")
            mv_col1, mv_col2 = st.columns(2)
            with mv_col1:
                mv_rating = st.number_input("Rating (1-5)", min_value=1.0, max_value=5.0,
                                            value=4.0, step=0.1, key="mv_rating")
            with mv_col2:
                mv_risk = st.number_input("Risk score (0-10)", min_value=0, max_value=10,
                                          value=3, step=1, key="mv_risk")
            if st.button("Add vendor", key="add_manual_vendor"):
                existing_names = {v["vendor_name"] for v in st.session_state.manual_vendors}
                if not mv_name.strip() or not mv_email.strip():
                    st.error("Vendor name and email are both required.")
                elif mv_name.strip() in existing_names:
                    st.error(f"A manually added vendor named '{mv_name.strip()}' already exists -- "
                             "use a distinct name (vendor names are used to track emails/bids).")
                else:
                    st.session_state.manual_vendors.append({
                        "vendor_name": mv_name.strip(),
                        "category": category,
                        "email": mv_email.strip(),
                        "compliant": True,
                        "risk_score": mv_risk,
                        "rating": mv_rating,
                        "source": "manual",
                    })
                    st.rerun()

        if st.session_state.manual_vendors:
            card_start("Manually added vendors")
            for v in st.session_state.manual_vendors:
                row_left, row_right = st.columns([5, 1])
                with row_left:
                    st.markdown(
                        f'<div style="display:flex;justify-content:space-between;align-items:center;'
                        f'padding:6px 0;border-bottom:1px solid #E5E7EB;">'
                        f'<span class="field-value">{v["vendor_name"]} '
                        f'<span class="field-label">({v["email"]})</span></span>'
                        f'<span style="display:flex;gap:16px;align-items:center;">'
                        f'<span class="field-label mono-num">rating {v["rating"]}</span>'
                        f'<span class="field-label mono-num">risk {v["risk_score"]}</span>'
                        f'{pill("Manual", "responded")}</span></div>',
                        unsafe_allow_html=True,
                    )
                with row_right:
                    if st.button("Delete", key=f"delete_mv_{v['vendor_name']}"):
                        st.session_state.manual_vendors = [
                            mv for mv in st.session_state.manual_vendors
                            if mv["vendor_name"] != v["vendor_name"]
                        ]
                        st.session_state.rfp_sends.pop(v["vendor_name"], None)
                        st.session_state.rfp_replies.pop(v["vendor_name"], None)
                        st.session_state.real_bid_analysis.pop(v["vendor_name"], None)
                        st.rerun()
            card_end()

elif view == "outreach_bids":
    eyebrow("Outreach & Bids")
    st.markdown('<div class="page-title">Vendor responses and bid analysis</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Track who was sent the RFP and who responded, then reconcile '
                'each bid to a single normalized total.</div>', unsafe_allow_html=True)

    tab1, tab2 = st.tabs(["Vendor Responses", "Bid Analysis"])

    with tab1:
        st.markdown('<div class="sim-banner">SIMULATED -- no real email is sent, no external service is '
                    'called. Demonstrates the tracking logic only.</div>', unsafe_allow_html=True)

        if not st.session_state.shortlist:
            st.warning("Shortlist vendors first (Vendors section) -- this tracks responses from the shortlist.")
        else:
            if st.button("Run Distribution & Follow-up Agent", type="primary"):
                st.session_state.distribution = build_distribution_status(st.session_state.shortlist)
                st.rerun()

        if st.session_state.distribution:
            n_responded = sum(1 for r in st.session_state.distribution if r["response_status"] == "Responded")
            card_start(f"Response Status &mdash; {n_responded} of {len(st.session_state.distribution)} responded on time")
            for r in st.session_state.distribution:
                kind = {"Responded": "responded", "Declined": "declined"}.get(r["response_status"], "noresponse")
                st.markdown(
                    f'<div style="display:flex;justify-content:space-between;align-items:center;'
                    f'padding:6px 0;border-bottom:1px solid #E5E7EB;">'
                    f'<span class="field-value">{r["vendor_name"]}</span>'
                    f'<span style="display:flex;gap:16px;align-items:center;">'
                    f'<span class="field-label">{r["response_date"] or "—"}</span>'
                    f'{pill(r["response_status"], kind)}</span></div>',
                    unsafe_allow_html=True,
                )
            card_end()

        if st.session_state.manual_vendors:
            st.write("")
            st.markdown('<div class="real-banner">REAL -- these vendors were '
                        'added manually and get an actual email sent/received, not simulated data.</div>',
                        unsafe_allow_html=True)

            default_tender_title = (
                f"{st.session_state.requirement['category']} sourcing"
                if st.session_state.requirement else "Vendor sourcing RFP"
            )

            for v in st.session_state.manual_vendors:
                vname = v["vendor_name"]
                card_start(f"{vname} &mdash; {v['email']}")

                send_record = st.session_state.rfp_sends.get(vname)
                if not send_record:
                    attachment_bytes = None
                    attachment_filename = None
                    if st.session_state.rfp:
                        category = st.session_state.requirement["category"]
                        attachment_bytes = build_rfp_document_bytes(
                            category, st.session_state.requirement, st.session_state.rfp,
                        )
                        attachment_filename = rfp_filename(category)
                        default_body = (
                            f"Dear {vname},\n\nWe would like to invite you to respond to the "
                            f"attached RFP document ({attachment_filename}), covering scope, key "
                            f"questions, evaluation criteria, and compliance requirements.\n\n"
                            f"Please reply to this email with your proposal by the due date "
                            f"stated in the attached document.\n\nRegards"
                        )
                        st.download_button(
                            "Download RFP (.docx) — preview before sending",
                            data=attachment_bytes,
                            file_name=attachment_filename,
                            key=f"download_rfp_{vname}",
                        )
                    else:
                        default_body = (
                            f"Dear {vname},\n\nWe would like to invite you to submit a bid for "
                            f"our sourcing request. Please reply to this email with your quotation.\n\nRegards"
                        )
                    body_text = st.text_area("Email body", value=default_body, height=180,
                                             key=f"body_{vname}")
                    confirm = st.checkbox("I've reviewed this and want to send it for real",
                                          key=f"confirm_{vname}")
                    if st.button(f"Send RFP to {vname}", type="primary", key=f"send_{vname}",
                                disabled=not confirm):
                        with st.spinner(f"Sending real email to {v['email']}..."):
                            try:
                                result = send_rfp_email(
                                    v["email"], vname, default_tender_title, body_text,
                                    attachment_bytes=attachment_bytes,
                                    attachment_filename=attachment_filename,
                                )
                                st.session_state.rfp_sends[vname] = result
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Send failed: {exc}")
                else:
                    attachment_note = (
                        f' &mdash; attached: {send_record["attachment_filename"]}'
                        if send_record.get("attachment_filename") else ""
                    )
                    st.markdown(f'<div class="field-label">Sent</div>'
                                f'<div class="field-value">{send_record["sent_at"]} &mdash; '
                                f'subject: {send_record["subject"]}{attachment_note}</div>',
                                unsafe_allow_html=True)

                    reply = st.session_state.rfp_replies.get(vname)
                    if not reply:
                        if st.button(f"Check inbox for reply from {vname}", key=f"check_{vname}"):
                            with st.spinner("Checking inbox..."):
                                try:
                                    fetched = fetch_rfp_reply(send_record["tracking_token"])
                                    if fetched:
                                        st.session_state.rfp_replies[vname] = fetched
                                        st.rerun()
                                    else:
                                        st.info("No reply yet -- try again once the vendor has responded.")
                                except Exception as exc:
                                    st.error(f"Inbox check failed: {exc}")
                    else:
                        st.markdown(f'<div class="field-label">Reply received</div>'
                                    f'<div class="field-value">{reply["date"]} &mdash; from {reply["from"]}</div>',
                                    unsafe_allow_html=True)
                        st.code(reply["raw_text"][:1000], language=None)
                        st.caption("Analyze this reply in the Bid Analysis tab above.")

                card_end()

    with tab2:
        st.markdown('<div class="lede">The one agent rigorously benchmarked against a non-AI baseline '
                    '(see Benchmark Results). Handles lump-sum, itemized, and matrix pricing, and excludes '
                    'decoy figures.</div>', unsafe_allow_html=True)

        event_ids = list(EVENTS_BY_ID.keys())
        default_category = st.session_state.requirement["category"] if st.session_state.requirement else None
        default_idx = 0
        if default_category:
            matches = [i for i, eid in enumerate(event_ids) if EVENTS_BY_ID[eid]["category"] == default_category]
            if matches:
                default_idx = matches[0]

        event_id = st.selectbox("RFP event", event_ids, index=default_idx,
                                format_func=lambda eid: f"{eid} -- {EVENTS_BY_ID[eid]['tender_title']}")

        if live_calls_unlocked():
            if st.button("Run Bid Analysis Agent (live Gemini call)", type="primary"):
                event = EVENTS_BY_ID[event_id]
                with st.spinner("Calling Gemini..."):
                    agent_bids = analyze_event(event)
                rows = []
                for b, agent_b in zip(event["bids"], agent_bids):
                    guess = agent_b.get("extracted_total")
                    truth = b["ground_truth_total"]
                    rows.append({
                        "vendor_name": b["vendor_name"], "ground_truth_total": truth,
                        "agent_guess": guess, "reasoning": agent_b.get("reasoning", ""),
                        "excluded_figures": agent_b.get("excluded_figures", []),
                        "correct": is_match(guess, truth),
                    })
                st.session_state.bid_analysis[event_id] = rows
                st.rerun()

        if event_id in st.session_state.bid_analysis:
            rows = st.session_state.bid_analysis[event_id]
            n_correct = sum(r["correct"] for r in rows)
            card_start(f"{event_id} &mdash; {n_correct}/{len(rows)} correct")
            for r in rows:
                mark = "✅" if r["correct"] else "❌"
                market = check_against_market(EVENTS_BY_ID[event_id]["category"], r["agent_guess"])
                market_html = ""
                if market:
                    caveat = " (thin comparison sample)" if market["low_confidence"] else ""
                    icon = "⚠️ " if market["position"] != "within_typical" else ""
                    market_html = (
                        f'<div class="field-label" style="margin-top:3px;">'
                        f'{icon}{market["label"]}{caveat}</div>'
                    )
                st.markdown(
                    f'<div style="padding:8px 0;border-bottom:1px solid #E5E7EB;">'
                    f'<div style="display:flex;justify-content:space-between;">'
                    f'<span class="field-value">{r["vendor_name"]}</span>'
                    f'<span class="field-value mono-num">{mark} S${r["agent_guess"]:,.2f}</span></div>'
                    f'<div class="field-label" style="margin-top:3px;">{r["reasoning"]}</div>'
                    f'{market_html}</div>',
                    unsafe_allow_html=True,
                )
            card_end()

        if st.session_state.rfp_replies:
            st.write("")
            st.markdown('<div class="real-banner">REAL -- analyze an actual '
                        'reply received from a manually added vendor (Vendor Responses tab), not the '
                        'fixed benchmark set above.</div>', unsafe_allow_html=True)

            reply_vendor = st.selectbox("Vendor reply", list(st.session_state.rfp_replies.keys()),
                                        key="real_reply_vendor")
            reply = st.session_state.rfp_replies[reply_vendor]
            card_start(f"Received reply -- {reply_vendor}")
            st.code(reply["raw_text"][:1000], language=None)
            card_end()

            if live_calls_unlocked():
                if st.button(f"Run Bid Analysis Agent on {reply_vendor}'s real reply", type="primary",
                            key="run_real_bid_analysis"):
                    send_record = st.session_state.rfp_sends[reply_vendor]
                    synthetic_event = {
                        "tender_title": send_record.get("tender_title", "Vendor RFP"),
                        "bids": [{"vendor_name": reply_vendor, "raw_text": reply["raw_text"]}],
                    }
                    with st.spinner("Calling Gemini..."):
                        agent_bids = analyze_event(synthetic_event)
                    st.session_state.real_bid_analysis[reply_vendor] = agent_bids[0]
                    st.rerun()

            if reply_vendor in st.session_state.real_bid_analysis:
                result = st.session_state.real_bid_analysis[reply_vendor]
                card_start(f"Extracted total -- {reply_vendor} (no ground truth to score against)")
                st.markdown(f'<div class="field-value mono-num" style="font-size:20px;">'
                            f'S${result.get("extracted_total", 0):,.2f}</div>'
                            f'<div class="field-label" style="margin-top:6px;">{result.get("reasoning", "")}</div>',
                            unsafe_allow_html=True)
                real_category = st.session_state.requirement["category"] if st.session_state.requirement else None
                market = check_against_market(real_category, result.get("extracted_total"))
                if market:
                    caveat = " (thin comparison sample)" if market["low_confidence"] else ""
                    icon = "⚠️ " if market["position"] != "within_typical" else ""
                    st.markdown(
                        f'<div class="field-label" style="margin-top:6px;">'
                        f'Market check (Singapore GeBIZ, {market["source"]}): {icon}{market["label"]}{caveat}</div>',
                        unsafe_allow_html=True,
                    )
                if result.get("excluded_figures"):
                    st.markdown('<div class="field-label" style="margin-top:8px;">Excluded figures:</div>',
                                unsafe_allow_html=True)
                    for fig in result["excluded_figures"]:
                        st.markdown(f"- {fig}")
                card_end()

elif view == "recommendation":
    eyebrow("Recommendations")
    st.markdown('<div class="page-title">Ranked shortlist with rationale, and a flagged risk</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="lede">Consumes the real Bid Analysis output plus each vendor\'s rating/risk '
                'profile. Recommends -- does not auto-award.</div>', unsafe_allow_html=True)

    event_ids_with_bids = list(st.session_state.bid_analysis.keys())
    if not event_ids_with_bids:
        st.warning("Run the Bid Analysis Agent first -- this stage recommends from its reconciled bid totals.")
    elif not st.session_state.rfp:
        st.warning("Run the RFP Drafting Agent first -- this stage needs the RFP's evaluation criteria.")
    else:
        event_id = st.selectbox("RFP event", event_ids_with_bids,
                                format_func=lambda eid: f"{eid} -- {EVENTS_BY_ID[eid]['tender_title']}")
        if live_calls_unlocked():
            if st.button("Run Recommendation Agent", type="primary"):
                rows = st.session_state.bid_analysis[event_id]
                bid_analysis_results = [
                    {"vendor_name": r["vendor_name"], "agent_guess": r["agent_guess"]} for r in rows
                ]
                with st.spinner("Calling Gemini..."):
                    result = recommend(
                        event_id=event_id,
                        tender_title=EVENTS_BY_ID[event_id]["tender_title"],
                        bid_analysis_results=bid_analysis_results,
                        vendor_master=vendor_master,
                        evaluation_criteria=st.session_state.rfp["evaluation_criteria"],
                        n_responded=len(rows),
                        n_shortlisted=len(st.session_state.shortlist) if st.session_state.shortlist else len(rows),
                        category=EVENTS_BY_ID[event_id]["category"],
                    )
                st.session_state.recommendation[event_id] = result
                st.rerun()

        if event_id in st.session_state.recommendation:
            result = st.session_state.recommendation[event_id]
            card_start(f"Ranked Shortlist &mdash; {event_id}")
            for entry in result["ranked_shortlist"]:
                st.markdown(
                    f'<div style="display:flex;gap:14px;padding:10px 0;border-bottom:1px solid #E5E7EB;">'
                    f'<div class="rank-num">{entry["rank"]}</div>'
                    f'<div><div class="field-value" style="font-weight:600;">{entry["vendor_name"]}</div>'
                    f'<div class="field-label" style="margin-top:2px;">{entry["rationale"]}</div></div></div>',
                    unsafe_allow_html=True,
                )
            st.markdown(
                f'<div class="risk-box"><div class="risk-label">Flag</div>'
                f'<div class="risk-text">{result["flagged_risk"]}</div></div>',
                unsafe_allow_html=True,
            )
            card_end()

    if st.session_state.real_bid_analysis:
        st.write("")
        st.markdown('<div class="real-banner">REAL -- rank manually added '
                    'vendors using their actual analyzed replies, with each vendor\'s rating/risk '
                    'from what you entered when adding them (they aren\'t in the vendor master).</div>',
                    unsafe_allow_html=True)

        if not st.session_state.rfp:
            st.warning("Run the RFP Drafting Agent first -- this stage needs the RFP's evaluation criteria.")
        else:
            real_vendor_names = list(st.session_state.real_bid_analysis.keys())
            st.markdown(f'<div class="field-label">Vendors with a real analyzed reply</div>'
                        f'<div class="field-value">{", ".join(real_vendor_names)}</div>',
                        unsafe_allow_html=True)

            if live_calls_unlocked():
                if st.button("Run Recommendation Agent on real replies", type="primary",
                            key="run_real_recommendation"):
                    bid_analysis_results = [
                        {"vendor_name": vname, "agent_guess": result.get("extracted_total")}
                        for vname, result in st.session_state.real_bid_analysis.items()
                    ]
                    send_records = [st.session_state.rfp_sends[v] for v in real_vendor_names
                                    if v in st.session_state.rfp_sends]
                    tender_title = send_records[0]["tender_title"] if send_records else "Vendor sourcing request"
                    with st.spinner("Calling Gemini..."):
                        result = recommend(
                            event_id="REAL",
                            tender_title=tender_title,
                            bid_analysis_results=bid_analysis_results,
                            vendor_master=st.session_state.manual_vendors,
                            evaluation_criteria=st.session_state.rfp["evaluation_criteria"],
                            n_responded=len(bid_analysis_results),
                            n_shortlisted=len(st.session_state.manual_vendors),
                            category=st.session_state.requirement["category"] if st.session_state.requirement else None,
                        )
                    st.session_state.real_recommendation = result
                    st.rerun()

            if st.session_state.real_recommendation:
                result = st.session_state.real_recommendation
                card_start("Ranked Shortlist -- real vendor replies")
                for entry in result["ranked_shortlist"]:
                    st.markdown(
                        f'<div style="display:flex;gap:14px;padding:10px 0;border-bottom:1px solid #E5E7EB;">'
                        f'<div class="rank-num">{entry["rank"]}</div>'
                        f'<div><div class="field-value" style="font-weight:600;">{entry["vendor_name"]}</div>'
                        f'<div class="field-label" style="margin-top:2px;">{entry["rationale"]}</div></div></div>',
                        unsafe_allow_html=True,
                    )
                st.markdown(
                    f'<div class="risk-box"><div class="risk-label">Flag</div>'
                    f'<div class="risk-text">{result["flagged_risk"]}</div></div>',
                    unsafe_allow_html=True,
                )
                card_end()

elif view == "benchmark":
    eyebrow("Benchmark")
    st.markdown('<div class="page-title">Bid Analysis Agent vs. non-AI baseline</div>', unsafe_allow_html=True)
    st.markdown('<div class="lede">23 synthetic bids across 6 RFP events, anchored to real GeBIZ '
                'awarded-amount ranges. Baseline: regex-extract the largest dollar figure in the '
                'document.</div>', unsafe_allow_html=True)

    agent_results, baseline_results = load_saved_benchmark()
    n_agent = sum(r["correct"] for r in agent_results)
    n_baseline = sum(r["correct"] for r in baseline_results)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f'<div class="stat-num" style="color:#1E9E6C;">{n_agent/len(agent_results):.1%}</div>'
                    f'<div class="field-label">Bid Analysis Agent ({n_agent}/{len(agent_results)})</div>',
                    unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="stat-num" style="color:#475569;">{n_baseline/len(baseline_results):.1%}</div>'
                    f'<div class="field-label">Non-AI baseline ({n_baseline}/{len(baseline_results)})</div>',
                    unsafe_allow_html=True)

    st.write("")
    st.progress(n_agent / len(agent_results), text=f"Bid Analysis Agent -- {n_agent/len(agent_results):.1%}")
    st.progress(n_baseline / len(baseline_results), text=f"Non-AI baseline -- {n_baseline/len(baseline_results):.1%}")

    st.write("")
    by_format_agent, by_format_baseline = {}, {}
    for r in agent_results:
        by_format_agent.setdefault(r["pricing_format"], []).append(r["correct"])
    for r in baseline_results:
        by_format_baseline.setdefault(r["pricing_format"], []).append(r["correct"])

    cols = st.columns(3)
    for col, fmt in zip(cols, ["lump_sum", "itemized", "matrix"]):
        with col:
            a = by_format_agent.get(fmt, [])
            b = by_format_baseline.get(fmt, [])
            card_start(fmt.replace("_", " ").title())
            st.markdown(f'<div class="field-value" style="color:#1E9E6C;font-weight:700;">'
                        f'{sum(a)}/{len(a)} agent</div>'
                        f'<div class="field-label">baseline: {sum(b)}/{len(b)}</div>', unsafe_allow_html=True)
            card_end()

    st.write("")
    card_start("Full results, per bid")
    table_rows = []
    baseline_by_key = {(r["event_id"], r["vendor_name"]): r for r in baseline_results}
    for r in agent_results:
        b = baseline_by_key.get((r["event_id"], r["vendor_name"]))
        market = check_against_market(r.get("category"), r.get("agent_guess"))
        if market:
            market_str = ("~in range" if market["position"] == "within_typical" else
                          ("low" if market["position"] == "below_typical" else "high"))
            if market["low_confidence"]:
                market_str += " (thin)"
        else:
            market_str = "--"
        table_rows.append({
            "Event": r["event_id"], "Vendor": r["vendor_name"], "Format": r["pricing_format"],
            "Decoy": "yes" if r["has_decoy"] else "no",
            "Ground Truth": f"S${r['ground_truth_total']:,.2f}",
            "Agent": "✅" if r["correct"] else "❌",
            "Baseline": "✅" if b and b["correct"] else "❌",
            "vs GeBIZ market": market_str,
        })
    st.dataframe(table_rows, use_container_width=True, hide_index=True)
    st.caption("\"vs GeBIZ market\" compares the agent's extracted total against real Singapore "
               "GeBIZ awarded-amount ranges for the category (advisory context, not part of the "
               "correctness score above).")
    card_end()
