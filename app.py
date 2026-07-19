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
from distribution_followup_agent import build_distribution_status
from bid_analysis_agent import analyze_event, is_match
from recommendation_agent import recommend
from config import get_secret_optional

DEMO_PASSCODE = get_secret_optional("DEMO_PASSCODE")

st.set_page_config(page_title="Vendor Sourcing Pipeline", page_icon="\U0001F9ED", layout="wide")

CSS = """
<style>
html, body, [class*="css"] {
  font-family: -apple-system, "Segoe UI", Inter, system-ui, sans-serif !important;
}
[data-testid="stSidebar"] { border-right: 1px solid #223049; }
.eyebrow {
  font-size: 11px; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
  color: #7B87A0; margin-bottom: 4px;
}
.page-title { font-size: 22px; font-weight: 650; margin: 0 0 6px 0; letter-spacing: -0.01em; }
.lede { color: #97A3B8; font-size: 13.5px; margin: 0 0 20px 0; max-width: 72ch; line-height: 1.55; }
.card {
  background: #121B2E; border: 1px solid #223049; border-radius: 4px;
  padding: 18px 20px; margin-bottom: 14px;
}
.card-title {
  font-size: 11px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase;
  color: #7B87A0; margin-bottom: 10px;
}
.field-label { font-size: 11.5px; color: #7B87A0; font-weight: 600; }
.field-value { font-size: 13.5px; color: #E7EAF2; line-height: 1.5; }
.pill { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 600;
  padding: 2px 9px; border-radius: 20px; }
.pill.responded { background: rgba(63,168,115,0.15); color: #3FA873; }
.pill.declined { background: rgba(151,163,184,0.12); color: #97A3B8; }
.pill.noresponse { background: rgba(224,161,107,0.14); color: #E0A16B; }
.risk-box { display: flex; gap: 10px; padding: 12px 14px; background: rgba(224,161,107,0.08);
  border: 1px solid rgba(224,161,107,0.28); border-radius: 4px; margin-top: 12px; }
.risk-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
  color: #E0A16B; flex-shrink: 0; }
.risk-text { font-size: 12.5px; color: #97A3B8; line-height: 1.5; }
.sim-banner { color: #E0A16B; font-size: 12.5px; font-weight: 600; margin-bottom: 14px; }
.rank-num { font-size: 18px; font-weight: 700; color: #B8862E; }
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
if "shortlist" not in st.session_state:
    st.session_state.shortlist = None
if "distribution" not in st.session_state:
    st.session_state.distribution = None
if "bid_analysis" not in st.session_state:
    st.session_state.bid_analysis = {}
if "recommendation" not in st.session_state:
    st.session_state.recommendation = {}
if "view" not in st.session_state:
    st.session_state.view = "intake"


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


def live_calls_unlocked():
    """Gate for the four stages that make real Gemini calls. Only active when DEMO_PASSCODE
    is configured (i.e. on the public deployment) -- local runs with no passcode set are
    never gated. Returns True if the Run button below should be shown."""
    if not DEMO_PASSCODE:
        return True
    if st.session_state.get("passcode_ok"):
        return True
    st.markdown('<div class="sim-banner" style="color:#7B87A0;">This stage makes a live Gemini '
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


STAGES = [
    ("intake", "Intake Agent"),
    ("rfp", "RFP Drafting Agent"),
    ("shortlist", "Vendor Shortlisting"),
    ("distribution", "Distribution & Follow-up"),
    ("bid_analysis", "Bid Analysis Agent"),
    ("recommendation", "Recommendation Agent"),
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
    if key == "recommendation":
        return len(st.session_state.recommendation) > 0
    return False


with st.sidebar:
    st.markdown(
        '<div style="font-size:11px;font-weight:700;letter-spacing:0.14em;text-transform:uppercase;'
        'color:#B8862E;">Procurement &middot; Group C-3</div>'
        '<div style="font-size:15px;font-weight:600;margin-top:2px;">Vendor Sourcing Pipeline</div>'
        '<div style="font-size:12px;color:#7B87A0;margin-top:4px;margin-bottom:20px;">'
        'AI Automation of RFI/RFP &mdash; Prototype</div>',
        unsafe_allow_html=True,
    )
    for i, (key, name) in enumerate(STAGES, start=1):
        done = stage_done(key)
        icon = "✅" if done else f"{i}."
        label = f"{icon}  {name}"
        btn_type = "primary" if st.session_state.view == key else "secondary"
        if st.button(label, key=f"nav_{key}", use_container_width=True, type=btn_type):
            st.session_state.view = key
            st.rerun()

    st.markdown("<hr style='border-color:#223049;'>", unsafe_allow_html=True)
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

if view == "intake":
    eyebrow("Stage 1 &middot; Intake Agent")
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
    eyebrow("Stage 2 &middot; RFP Drafting Agent")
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
                    st.session_state.rfp = draft_rfp(st.session_state.requirement)
                st.rerun()

    if st.session_state.rfp:
        rfp = st.session_state.rfp
        card_start("Scope")
        st.markdown(f'<div class="field-value">{rfp["scope"]}</div>', unsafe_allow_html=True)
        card_end()
        card_start("Key Questions for Vendors")
        for q in rfp["key_questions"]:
            st.markdown(f"- {q}")
        card_end()
        card_start("Evaluation Criteria")
        for c in rfp["evaluation_criteria"]:
            st.markdown(f"- {c}")
        card_end()
        card_start("Compliance Clauses")
        for c in rfp["compliance_clauses"]:
            st.markdown(f"- {c}")
        card_end()

elif view == "shortlist":
    eyebrow("Stage 3 &middot; Vendor Shortlisting Agent")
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
                f'padding:6px 0;border-bottom:1px solid #223049;">'
                f'<span class="field-value">{v["vendor_name"]}</span>'
                f'<span style="display:flex;gap:16px;align-items:center;">'
                f'<span class="field-label mono-num">rating {v["rating"]}</span>'
                f'<span class="field-label mono-num">risk {v["risk_score"]}</span>{badge}</span></div>',
                unsafe_allow_html=True,
            )
        card_end()

elif view == "distribution":
    eyebrow("Stage 4 &middot; Distribution & Follow-up Agent")
    st.markdown('<div class="page-title">Track RFP delivery and vendor responses</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="sim-banner">SIMULATED -- no real email is sent, no external service is '
                'called. Demonstrates the tracking logic only.</div>', unsafe_allow_html=True)

    if not st.session_state.shortlist:
        st.warning("Run the Vendor Shortlisting Agent first -- this stage tracks responses from the shortlist.")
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
                f'padding:6px 0;border-bottom:1px solid #223049;">'
                f'<span class="field-value">{r["vendor_name"]}</span>'
                f'<span style="display:flex;gap:16px;align-items:center;">'
                f'<span class="field-label">{r["response_date"] or "—"}</span>'
                f'{pill(r["response_status"], kind)}</span></div>',
                unsafe_allow_html=True,
            )
        card_end()

elif view == "bid_analysis":
    eyebrow("Stage 5 &middot; Bid Analysis Agent")
    st.markdown('<div class="page-title">Normalize vendor bids to a single reconciled total</div>',
                unsafe_allow_html=True)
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
            st.markdown(
                f'<div style="padding:8px 0;border-bottom:1px solid #223049;">'
                f'<div style="display:flex;justify-content:space-between;">'
                f'<span class="field-value">{r["vendor_name"]}</span>'
                f'<span class="field-value mono-num">{mark} S${r["agent_guess"]:,.2f}</span></div>'
                f'<div class="field-label" style="margin-top:3px;">{r["reasoning"]}</div></div>',
                unsafe_allow_html=True,
            )
        card_end()

elif view == "recommendation":
    eyebrow("Stage 6 &middot; Recommendation Agent")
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
                    )
                st.session_state.recommendation[event_id] = result
                st.rerun()

        if event_id in st.session_state.recommendation:
            result = st.session_state.recommendation[event_id]
            card_start(f"Ranked Shortlist &mdash; {event_id}")
            for entry in result["ranked_shortlist"]:
                st.markdown(
                    f'<div style="display:flex;gap:14px;padding:10px 0;border-bottom:1px solid #223049;">'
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
        st.markdown(f'<div class="stat-num" style="color:#B8862E;">{n_agent/len(agent_results):.1%}</div>'
                    f'<div class="field-label">Bid Analysis Agent ({n_agent}/{len(agent_results)})</div>',
                    unsafe_allow_html=True)
    with col2:
        st.markdown(f'<div class="stat-num" style="color:#3D72B0;">{n_baseline/len(baseline_results):.1%}</div>'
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
            st.markdown(f'<div class="field-value" style="color:#3FA873;font-weight:700;">'
                        f'{sum(a)}/{len(a)} agent</div>'
                        f'<div class="field-label">baseline: {sum(b)}/{len(b)}</div>', unsafe_allow_html=True)
            card_end()

    st.write("")
    card_start("Full results, per bid")
    table_rows = []
    baseline_by_key = {(r["event_id"], r["vendor_name"]): r for r in baseline_results}
    for r in agent_results:
        b = baseline_by_key.get((r["event_id"], r["vendor_name"]))
        table_rows.append({
            "Event": r["event_id"], "Vendor": r["vendor_name"], "Format": r["pricing_format"],
            "Decoy": "yes" if r["has_decoy"] else "no",
            "Ground Truth": f"S${r['ground_truth_total']:,.2f}",
            "Agent": "✅" if r["correct"] else "❌",
            "Baseline": "✅" if b and b["correct"] else "❌",
        })
    st.dataframe(table_rows, use_container_width=True, hide_index=True)
    card_end()
