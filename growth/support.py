"""Fixed choices only. Never collect contact details or free text."""
from core import uid

ANSWERS = {
    "Spreadsheet help": "Open .fods in LibreOffice Calc. Save a copy before editing. A zero selling price leaves margin blank.",
    "Billing totals": "After editing quantity or price in Writer, recalculate the document total manually.",
    "File formats": "Use LibreOffice Calc for .fods and Writer for .fodt. Check My order for the customer guide.",
    "Contents": "The sample guide contains a heading and your demo order reference.",
    "Compatibility": "Open the UTF-8 .txt file with a text editor. No installation is required.",
    "Order status": "Open My order in the browser session you used for checkout.",
    "Download help": "Use Download once on a ready order. For interrupted transfers choose Download failure.",
    "Service scope": "Select a review topic on the service page. No work is commissioned.",
}
ESCALATE = ("Download failure", "Complaint", "Refund or dispute", "Security incident",
            "Sensitive issue", "Legal or financial question", "Unsupported request", "Other")
FEEDBACK = ("Helpful", "Needs improvement")
REQUIREMENTS = ("Clarity", "Structure", "Formatting")
FORMATS = ("Document", "Presentation", "Spreadsheet")


def enquire(growth, queue, topic, material=None, *, context=None):
    review = topic in REQUIREMENTS
    if review:
        if material not in FORMATS:
            raise ValueError("Missing brief")
    elif material is not None or topic not in (*ANSWERS, *ESCALATE, *FEEDBACK):
        raise ValueError("Unknown request")
    ticket = uid()
    feedback = topic in FEEDBACK
    kind, key = context or ("product", "p1")
    if review or topic == "Service scope":
        kind, key = "service", "s1"
    growth.record(ticket, "feedback" if feedback else "enquiry", kind, key)
    if topic in ANSWERS:
        return ANSWERS[topic]
    priority = "urgent" if topic in ("Security incident", "Sensitive issue") else "normal"
    queue.append(dict(id=ticket, topic=topic, material=material, mode="demo",
                      kind=kind, offer_id=key, priority=priority, status="open"))
    return "Saved for local operator review. Demo reference " + ticket
