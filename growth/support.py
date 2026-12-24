"""Fixed choices only. Never collect contact details or free text."""
from core import uid

ANSWERS = {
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


def enquire(growth, queue, topic, material=None):
    review = topic in REQUIREMENTS
    if review:
        if material not in FORMATS:
            raise ValueError("Missing brief")
    elif material is not None or topic not in (*ANSWERS, *ESCALATE, *FEEDBACK):
        raise ValueError("Unknown request")
    ticket = uid()
    feedback = topic in FEEDBACK
    growth.record(ticket, "feedback" if feedback else "enquiry",
                  "service" if review or topic == "Service scope" else "product",
                  "s1" if review or topic == "Service scope" else "p1")
    if topic in ANSWERS:
        return ANSWERS[topic]
    queue.append(dict(id=ticket, topic=topic, material=material, mode="demo"))
    return "Saved for local operator review. Demo reference " + ticket
