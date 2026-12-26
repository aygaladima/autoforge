"""Reviewed English copy shared by the offer pages and local editorial kit."""
# Search title, buyer task, worked example, private service scope, teaching post.
PITCH = {
    "pricing-v1": (
        "Six-item gross profit and margin spreadsheet for small shops",
        "For a shop owner comparing selling prices before restocking.",
        "Sell 20 notebooks at USD 7.50 with a USD 4.00 unit cost. Gross profit is USD 70.00 and gross margin is 46.7%.",
        "Start with the USD example and replace the values yourself. Choose the personalized planner for prefilled item names.",
        "Markup and margin use different denominators. On a $4 cost and a $7.50 price, the same $3.50 profit means 87.5% markup and about 46.7% margin. Which number are you using to price your next batch?"),
    "planner-v1": (
        "Personalized six-item pricing sheet with your product names",
        "For a maker preparing a price list for a small collection in one currency.",
        "A batch of ten costs 8,000 in your chosen currency. Enter 800 per item. At 1,200 each, ten sales leave 4,000 before overhead.",
        "The private studio prefills a business name, six item names and a currency label. Replace sample figures yourself. No exchange rates are applied.",
        "Divide batch cost by sellable units before pricing a collection. A batch costing 8,000 with ten sellable items costs 800 each. If only eight pass inspection, that becomes 1,000 each. Keep all amounts in one currency."),
    "brief-v1": (
        "Editable project brief template for freelance designers",
        "For a freelancer agreeing on deliverables before starting a client project.",
        "Replace “prepare prints” with “three A4 designs and one colour proof per design”. Name who approves colour and crop.",
        "The private studio fills your supplied objective, scope, acceptance criteria and deadline. It does not draft legal terms.",
        "Try this handover check before starting a design job. Pair every deliverable with a person who approves it and a visible acceptance criterion. For example, the gallery signs off the colour proof before printing."),
    "billing-v1": (
        "Single-item quotation and invoice templates for independent sellers",
        "For a supplier quoting one line item or invoicing an agreed quantity.",
        "The PDF shows 12 prints at USD 12.75 each. USD 153.00 is the example line total, separate from the template price.",
        "The private studio fills one quotation or one invoice. Check local tax requirements. Recalculate totals manually after editing.",
        "A quote expiry is the last day to accept a price. An invoice due date is the deadline for payment. Label the date before sending either document and verify quantity times unit price."),
}

PITCH.update({
    "cash13-v1": (
        "How to spot a cash shortfall in a 13-week forecast",
        "For small business owners deciding when to buy equipment or pay suppliers.",
        "A quarter ending at USD 1,935 can hide a weekly low of minus USD 180. Against a USD 500 reserve the gap is USD 680.",
        "Enter weekly flows in USD. Check daily deadlines separately because weekly totals can hide a midweek shortfall.",
        "Before signing a purchase order, move its payment forward one week in a copy of your forecast. Compare the lowest closing balance with the reserve you need."),
    "reorder-v1": (
        "How many units to reorder after counting incoming stock",
        "For retailers checking a supplier order against up to 20 stock lines.",
        "Eight on hand plus four incoming puts you below a trigger of 15. To reach 40, buy 28 at USD 2.50 each for USD 70.",
        "Use whole units and confirmed deliveries. Check freight and pack sizes before ordering manually.",
        "Count confirmed deliveries before replenishing stock. With eight in stock and eight coming, a trigger of 15 means you can hold off. With only four coming, check your target quantity."),
    "followup-v1": (
        "How to review unpaid invoices and expiring quotes together",
        "For consultants and service businesses reviewing up to 20 open documents.",
        "Invoice I-011 is USD 650. A USD 300 payment leaves USD 350 overdue on 4 January 2027. Enter 650 paid to clear it.",
        "Update the review date yourself. This tracker neither issues invoices nor sends reminders.",
        "Keep an expiring quote separate from an overdue invoice. Check the expiry with your prospect and reconcile partial payments before following up on a balance."),
    "collections-v1": (
        "How to turn an invoice review into a weekly cash forecast",
        "For freelancers planning expenses around uncertain client payment dates.",
        "An overdue balance of USD 350 is still outstanding. Copy it into the forecast once in the likely receipt week and test a one-week delay.",
        "Includes the follow-up tracker and 13-week forecast. Move values between files manually.",
        "An invoice due date is a starting assumption. Move the receipt one week later in a forecast copy and check whether you can still cover rent."),
    "operations-v1": (
        "How to check restocking costs against expected customer payments",
        "For small retailers coordinating stock, collections and weekly cash.",
        "Copy a USD 70 reorder into the payment week. Move a USD 350 expected receipt to the following week and check the reserve gap.",
        "Includes follow-up, reorder and cash workbooks. Transfer values manually and count each payment once.",
        "Before restocking, match supplier payment dates to expected receipts. Try a delayed receipt and compare the reserve gap before committing to a purchase.")
})

RELATED = {
    "pricing-v1": "operations-v1", "planner-v1": "operations-v1",
    "billing-v1": "collections-v1", "brief-v1": "collections-v1",
    "cash13-v1": "collections-v1", "followup-v1": "collections-v1",
    "reorder-v1": "operations-v1", "collections-v1": "operations-v1",
}


def enrich(offers):
    available = {o["id"]: o for o in offers}
    for key, offer in available.items():
        _, buyer, example, scope, _ = PITCH[key]
        offer.update(buyer=buyer, example=example, scope=scope)
        bundle = available.get(RELATED.get(key))
        if bundle:
            offer["compare"] = bundle["id"]
