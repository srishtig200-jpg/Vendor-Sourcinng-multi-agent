"""
Distribution & Follow-up Agent -- stage 4 of the vendor-sourcing pipeline.

The built-in vendor-master path below (build_distribution_status) is SIMULATED -- no real
email is sent, no external service is called. There is no real vendor email list for the 29
vendor_master.json entries, so this demonstrates the *tracking logic* only: who was sent the
RFP, who responded, who needs a reminder. Every date/status below is a hand-authored mock.

Continuity with the rest of the demo: the shortlist this reads is the actual output of
vendor_shortlisting_agent.py for the "IT hardware/equipment" category (7 vendors). Per our
ground-truth bid set (data/ground_truth_bids.json), only 4 of those 7 -- Meridian InfoTech,
Novatek Systems, Pinnacle Computing, Quantum Office Systems -- actually submitted a bid for
this specific tender (IT-EVT-01). The other 3 shortlisted vendors are simulated here as
realistic non-responders (they went on to bid on a different tender, IT-EVT-02, in the
same narrative), which is exactly the kind of case this agent exists to chase up.

For vendors added manually with a real email address (app.py's "Add a vendor manually"),
send_rfp_email() / fetch_rfp_reply() below send and receive REAL email via the account
configured in GMAIL_ADDRESS / GMAIL_APP_PASSWORD -- not simulated.
"""
import email
import imaplib
import io
import json
import smtplib
import sys
import uuid
from datetime import datetime, timezone
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import docx
from pypdf import PdfReader

from config import get_secret

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
IMAP_HOST = "imap.gmail.com"


def _make_tracking_token() -> str:
    return f"RFP-{uuid.uuid4().hex[:8].upper()}"


def send_rfp_email(
    to_email: str,
    vendor_name: str,
    tender_title: str,
    body_text: str,
    attachment_bytes: bytes | None = None,
    attachment_filename: str | None = None,
) -> dict:
    """Sends a REAL email via Gmail SMTP. Returns a dict with the tracking token used to
    later find the reply -- the subject carries this token so fetch_rfp_reply() can match it
    even across reply threads.

    If attachment_bytes is given (the generated RFP .docx from rfp_document_builder.py), it is
    attached as a real file attachment, alongside the plain-text covering message in body_text."""
    token = _make_tracking_token()
    subject = f"RFP: {tender_title} [{token}]"

    gmail_address = get_secret("GMAIL_ADDRESS")
    gmail_password = get_secret("GMAIL_APP_PASSWORD")

    if attachment_bytes is not None:
        msg = MIMEMultipart()
        msg.attach(MIMEText(body_text))
        part = MIMEApplication(
            attachment_bytes,
            _subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        part.add_header(
            "Content-Disposition", "attachment", filename=attachment_filename or "RFP.docx",
        )
        msg.attach(part)
    else:
        msg = MIMEText(body_text)
    msg["Subject"] = subject
    msg["From"] = gmail_address
    msg["To"] = to_email

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
        server.login(gmail_address, gmail_password)
        server.sendmail(gmail_address, [to_email], msg.as_string())

    return {
        "vendor_name": vendor_name,
        "to_email": to_email,
        "tender_title": tender_title,
        "tracking_token": token,
        "subject": subject,
        "body": body_text,
        "attachment_filename": attachment_filename,
        "sent_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _extract_inline_body(msg: "email.message.Message") -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                charset = part.get_content_charset() or "utf-8"
                return part.get_payload(decode=True).decode(charset, errors="replace")
        return ""
    charset = msg.get_content_charset() or "utf-8"
    return msg.get_payload(decode=True).decode(charset, errors="replace")


def _extract_docx_bytes(data: bytes) -> str:
    document = docx.Document(io.BytesIO(data))
    return "\n".join(p.text for p in document.paragraphs if p.text.strip())


def _extract_pdf_bytes(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _extract_attachments(msg: "email.message.Message") -> list[dict]:
    """Returns [{"filename": ..., "text": ...}] for each .txt/.docx/.pdf attachment,
    skipping anything else (images, unsupported formats) rather than failing the whole fetch."""
    attachments = []
    if not msg.is_multipart():
        return attachments
    for part in msg.walk():
        filename = part.get_filename()
        if not filename:
            continue
        data = part.get_payload(decode=True)
        if not data:
            continue
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        try:
            if ext == "txt":
                text = data.decode(part.get_content_charset() or "utf-8", errors="replace")
            elif ext == "docx":
                text = _extract_docx_bytes(data)
            elif ext == "pdf":
                text = _extract_pdf_bytes(data)
            else:
                continue
            attachments.append({"filename": filename, "text": text.strip()})
        except Exception as exc:
            attachments.append({"filename": filename, "text": f"[Could not read attachment: {exc}]"})
    return attachments


def _extract_bid_text(msg: "email.message.Message") -> str:
    """Combines the inline email body with any .txt/.docx/.pdf attachment text, so a bid
    can arrive either typed in the email or as an attached document."""
    sections = []
    body = _extract_inline_body(msg).strip()
    if body:
        sections.append(f"--- Email body ---\n{body}")
    for att in _extract_attachments(msg):
        sections.append(f"--- Attachment: {att['filename']} ---\n{att['text']}")
    return "\n\n".join(sections)


def fetch_rfp_reply(tracking_token: str) -> dict | None:
    """Searches the REAL inbox (via IMAP) for a reply whose subject carries tracking_token.
    Returns the most recent match's plain-text body, or None if no reply has arrived yet."""
    gmail_address = get_secret("GMAIL_ADDRESS")
    gmail_password = get_secret("GMAIL_APP_PASSWORD")

    with imaplib.IMAP4_SSL(IMAP_HOST) as imap:
        imap.login(gmail_address, gmail_password)
        imap.select("INBOX")
        status, data = imap.search(None, "SUBJECT", f'"{tracking_token}"')
        if status != "OK" or not data or not data[0]:
            return None
        msg_ids = data[0].split()
        latest_id = msg_ids[-1]
        status, msg_data = imap.fetch(latest_id, "(RFC822)")
        if status != "OK" or not msg_data or not msg_data[0]:
            return None
        raw_email = msg_data[0][1]

    msg = email.message_from_bytes(raw_email)
    return {
        "from": msg.get("From", ""),
        "subject": msg.get("Subject", ""),
        "date": msg.get("Date", ""),
        "raw_text": _extract_bid_text(msg).strip(),
    }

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
