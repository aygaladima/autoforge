"""Local editorial pages with fixed, reviewed links. No external publication."""
from html import escape

from growth.views import page

GUIDES = {
    "/learn/pricing-currency": (
        "How to prepare a six-item pricing sheet in one currency",
        "Check costs and selling prices before comparing gross profit across six products.",
        "planner-v1", "Preview the personalized planner",
        """<h2>Start with a consistent unit</h2>
        <p>If ten prints cost 8,000 naira to produce, enter 800 as the cost of one print.
        At a selling price of 1,200 each, ten sales leave 4,000 before overheads.
        Entering the batch cost on every row would count the same expense ten times.</p>
        <h2>Check the currency before adding rows</h2>
        <p>A currency label cannot convert a supplier invoice. Convert foreign costs separately
        using a documented rate and date. Use the same currency for cost and price.
        The checkout currency pays for the template and is separate from those figures.</p>
        <h2>Review your six items</h2>
        <p>Choose distinct item names. Replace the sample units, costs and selling prices in Calc.
        Check one row by hand before relying on the total. A zero price leaves margin blank.</p>"""),
    "/learn/margin": (
        "How to calculate gross margin",
        "Compare gross margin and markup using the same notebook sale, then check whether a price covers direct costs.",
        "pricing-v1", "Try the price and profit planner",
        """<h2>Start with one sale</h2>
        <p>Imagine a notebook that costs 4.00 to make and sells for 7.50. Subtract the cost
        from the selling price to get 3.50 gross profit per notebook. Selling 20 gives 70.00
        before overheads and taxes.</p>
        <h2>Choose the right denominator</h2>
        <p>Gross margin divides 3.50 by 7.50, or about 46.7%. Markup divides the same
        3.50 by 4.00, or 87.5%. A 50% markup on a cost of 4.00 would give a price of
        6.00 and a margin of only 33.3%.</p>
        <h2>Check the next decision</h2>
        <p><a href="/tools/price">Find the price for a target margin →</a></p>
        <p>When price is zero, margin is undefined. For a mix of products, divide total
        gross profit by total sales revenue. An average of row percentages can hide which
        products sell most.</p><p><a href="/tools">Calculate your break-even volume →</a></p>"""),
    "/learn/project-brief": (
        "How to write a project brief",
        "Turn a vague print job into an editable brief with scope, acceptance criteria and a deadline.",
        "brief-v1", "Explore the editable project brief",
        """<h2>Define the handover</h2>
        <p>“Prepare prints” leaves the size, quantity and review process open. A more useful
        scope is “Supply three A4 designs and one colour proof per design.” List exclusions
        such as framing in the notes.</p>
        <h2>Make approval observable</h2>
        <p>Identify who checks the proof and what they check. For example, the gallery
        reviews colour and crop before printing. Agree on a calendar deadline and record
        the client reference so both parties can find the same version.</p>
        <h2>Before sharing</h2><p>Read the scope and acceptance criteria side by side.
        If a check has no matching deliverable, clarify it first. Use a separate quotation
        for pricing.</p>"""),
    "/learn/quotation-or-invoice": (
        "Quotation or invoice?",
        "Choose a document for a single item, check the dates and verify the line total before sharing.",
        "billing-v1", "Preview a quotation or invoice",
        """<h2>Before the customer agrees</h2>
        <p>A quotation describes the proposed price. Include the quantity, unit price and
        the date the quote expires. A validity date is different from a payment due date.</p>
        <h2>When requesting payment</h2>
        <p>Use the agreed terms to choose the invoice due date. For 12 prints at USD 12.75
        each, check that the document shows USD 153.00. This example excludes taxes and fees.</p>
        <h2>After editing</h2><p>The Writer document calculates its total at creation.
        Recalculate it manually after changing the quantity or price. Check local invoicing
        requirements before using any template.</p>"""),
}


from growth.positioning import PITCH
from production.portfolio import PRODUCTS

for key, item in PRODUCTS.items():
    title, buyer, example, scope, lesson = PITCH[key]
    GUIDES["/learn/" + key.removesuffix("-v1")] = (
        title, buyer, key, "Preview " + item["title"],
        f"<p>{lesson}</p><h2>Try the numbers</h2><p>{example}</p><p>{scope}</p>")


def learn(path, combined):
    if path == "/learn":
        cards = "".join(f'<a class="card" href="{url}"><h2>{escape(title)}</h2>'
                        f'<p>{escape(summary)}</p>Read guide →</a>'
                        for url, (title, summary, *_) in GUIDES.items())
        return page("Small business guides", '<small>Free resources</small><h1>Business guides</h1>'
                    f'<div class="grid">{cards}</div>', "Practical examples for pricing, planning and billing.")
    title, summary, key, label, body = GUIDES[path]
    target = f"/offers/{key}?from=guide" if combined else "/products"
    if not combined:
        label = "Explore the sandbox catalogue"
    return page(title, f"""<article class="reading"><a href="/learn">← All guides</a>
        <h1>{escape(title)}</h1><p>{escape(summary)}</p>{body}
        <a class="button" href="{target}">{label} →</a></article>""", summary)


def catalogue(path, listings):
    if path != "/":
        kind = path[1:-1]
        title = path[1:].title()
        return page(title, f"<h1>{title}</h1>" + listings.cards(kind) +
                    f'<p class="more"><a href="/{kind}">Try the original {kind} demo →</a></p>',
                    "Compare editable project briefs, billing documents and personalized pricing planners." if kind == "service" else
                    "Explore a six-item gross profit workbook and its spreadsheet requirements.")
    return page("Pricing and business templates", """<section class="hero">
        <div><small>Business templates / 01</small><h1>Find the margin<br>in <em>every sale.</em></h1>
        <p>Compare costs, selling prices and gross profit for six items in one editable spreadsheet.</p>
        <a class="button" href="/offers/pricing-v1">Explore the planner →</a>
        <p class="more"><a href="/tools">Try the free break-even calculator</a></p></div>
        <div class="art"><div class="sheet"><small>Sample calculation · USD</small>
        <h2>Notebook</h2><dl><dt>Units sold</dt><dd>20</dd><dt>Unit cost</dt><dd>4.00</dd>
        <dt>Unit price</dt><dd>7.50</dd><dt>Gross profit</dt><dd>70.00</dd></dl>
        <strong>46.7% margin</strong></div></div></section>
        <h2>Choose a template</h2>""" + listings.cards("") +
        '<p class="more"><a href="/learn">Read the free business guides →</a></p>',
        "Explore a six-item price planner, editable project briefs and single-item billing documents.")
