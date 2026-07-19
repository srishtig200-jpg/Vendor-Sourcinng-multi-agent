"""
Distribution & Follow-up Agent -- stage 4 of the vendor-sourcing pipeline (demo only, not
rigorously benchmarked -- see bid_analysis_agent.py for the one agent that is).

*** ALL DATA IN THIS MODULE IS SIMULATED. NO REAL EMAIL IS SENT, NO EXTERNAL SERVICE IS
CALLED. *** Actually sending RFPs to vendors and tracking real inbox/reply state is out of
scope for this prototype -- there is no real vendor email list or mail-sending
infrastructure to wire up. What this demonstrates is the *tracking logic* the agent would
run once real send/response events existed: who was sent the RFP, who responded, who needs
a reminder. Every date/status below is a hand-authored mock, not a live measurement.

Continuity with the rest of the demo: the shortlist this reads is the actual output of
vendor_shortlisting_agent.py for the "IT hardware/equipment" category (7 vendors). Per our
ground-truth bid set (data/ground_truth_bids.json), only 4 of those 7 -- Meridian InfoTech,
Novatek Systems, Pinnacle Computing, Quantum Office Systems -- actually submitted a bid for
this specific tender (IT-EVT-01). The other 3 shortlisted vendors are simulated here as
realistic non-responders (they went on to bid on a different tender, IT-EVT-02, in the
same narrative), which is exactly the kind of case this agent exists to chase up.
"""
import json
import sys

RFP_SENT_DATE = "2026-06-01"

# SIMULATED outcomes, keyed by vendor name. Hand-authored to match the ground-truth bid set,
# not randomly generated -- this is mock tracking data, not a statistical sample.
SIMULATED_OUTCOMES = {
    "Meridian InfoTech Pte Ltd": {
        "response_status": "Responded", "reminder_sent": False, "reminder_date": None,
        "response_date": "2026-06-19", "notes": "Bid submitted ahead of deadline.",
    },
    "Novatek Systems Pte Ltd": {
        "response_status": "Responded", "reminder_sent": False, "reminder_date": None,
        "response_date": "2026-06-20", "notes": "Bid submitted ahead of deadline.",
    },
    "Pinnacle Computing Pte Ltd": {
        "response_status": "Responded", "reminder_sent": True, "reminder_date": "2026-06-17",
        "response_date": "2026-06-22", "notes": "Responded after one automated reminder.",
    },
    "Quantum Office Systems Pte Ltd": {
        "response_status": "Responded", "reminder_sent": True, "reminder_date": "2026-06-17",
        "response_date": "2026-06-21", "notes": "Responded after one automated reminder.",
    },
    "ServerLine Technologies Pte Ltd": {
        "response_status": "No Response", "reminder_sent": True, "reminder_date": "2026-06-17",
        "response_date": None, "notes": "No response after reminder; separately bid on a different tender.",
    },
    "DataCore Solutions Pte Ltd": {
        "response_status": "Declined", "reminder_sent": False, "reminder_date": None,
        "response_date": "2026-06-10", "notes": "Vendor declined, citing capacity constraints.",
    },
    "NetSecure Systems Pte Ltd": {
        "response_status": "Late Response (Excluded)", "reminder_sent": True, "reminder_date": "2026-06-17",
        "response_date": "2026-06-26", "notes": "Responded 4 days after the submission deadline; excluded per RFP terms.",
    },
}

DEFAULT_OUTCOME = {
    "response_status": "Pending", "reminder_sent": False, "reminder_date": None,
    "response_date": None, "notes": "SIMULATED: no scripted outcome for this vendor; defaulting to Pending.",
}


def build_distribution_status(shortlist: list) -> list:
    status_rows = []
    for v in shortlist:
        outcome = SIMULATED_OUTCOMES.get(v["vendor_name"], DEFAULT_OUTCOME)
        status_rows.append({
            "vendor_name": v["vendor_name"],
            "rfp_sent_date": RFP_SENT_DATE,
            **outcome,
            "data_source": "SIMULATED -- no real email sent",
        })
    return status_rows


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    with open("data/shortlist_output_sample.json", encoding="utf-8") as f:
        shortlist = json.load(f)

    print("*** SIMULATED DISTRIBUTION & FOLLOW-UP -- no real email sent, no external service called ***\n")
    print(f"RFP sent to {len(shortlist)} shortlisted vendors on {RFP_SENT_DATE} (simulated).\n")

    status_rows = build_distribution_status(shortlist)

    print(f"{'Vendor':<38} {'Status':<24} {'Reminder':<10} {'Response Date':<14} Notes")
    for r in status_rows:
        reminder = r["reminder_date"] if r["reminder_sent"] else "-"
        resp_date = r["response_date"] or "-"
        print(f"{r['vendor_name']:<38} {r['response_status']:<24} {reminder:<10} {resp_date:<14} {r['notes']}")

    n_responded = sum(1 for r in status_rows if r["response_status"] == "Responded")
    print(f"\n{n_responded}/{len(status_rows)} vendors responded on time (simulated).")

    with open("data/distribution_status_sample.json", "w", encoding="utf-8") as f:
        json.dump(status_rows, f, indent=2, ensure_ascii=False)
    print("\nSaved to data/distribution_status_sample.json for downstream agents to consume.")
