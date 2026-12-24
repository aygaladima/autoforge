from html import escape

from core import SAMPLES, mock_produce
from growth.support import ANSWERS, ESCALATE, FEEDBACK, FORMATS, REQUIREMENTS


def price(offer):
    return f'{offer["currency"]} {offer["amount"] // 100}.{offer["amount"] % 100:02}'


def options(items):
    return "".join(f"<option>{escape(item)}</option>" for item in items)


def form(path, token, fields, label):
    return f"""<form method="post" action="{path}">
    <input type="hidden" name="token" value="{token}">{fields}
    <button>{label} →</button></form>"""


def page(title, content, description=None):
    description = description or f"{title} in the private AutoForge sandbox. No real charges."
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex,nofollow">
    <meta name="description" content="{escape(description)}">
    <title>{escape(title)} · AutoForge</title><link rel="stylesheet" href="/style.css"></head>
    <body><a class="skip" href="#content">Skip to content</a><aside>Private demo · Sample offers only · No real charges</aside>
    <header><a class="logo" href="/"><i></i>AutoForge</a><nav aria-label="Main">
    <a href="/products">Products</a><a href="/services">Services</a>
    <a href="/tools">Calculator</a><a href="/learn">Guides</a><a href="/support">Support</a></nav>
    <a class="order" href="/order">My order →</a></header>
    <main id="content" tabindex="-1">{content}</main><footer>AutoForge &nbsp; / &nbsp; Sandbox
    <a href="/faq">FAQ</a><a href="/preferences">Preferences</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a></footer>
    </body></html>"""


def card(kind):
    product = kind == "product"
    row = SAMPLES[kind]
    title = escape(row["title"])
    detail = "Try a one-time text download." if product else "Prepare a sample review brief."
    label = "Digital product" if product else "Service enquiry"
    return f"""<a class="card {kind}" href="/{kind}"><small>{label}</small>
    <h2>{title} <span>→</span></h2><p>{detail}</p><strong>{price(row)}</strong></a>"""


def render(path, token, order, *, integrated=False):
    if path == "/":
        return page("Home", """<section class="hero"><div><small>01 &nbsp; / &nbsp; Digital product</small>
        <h1>From checkout<br>to <em>download.</em></h1>
        <p>Try the full journey with a sample guide. Preview the file, place a demo order and download your copy.</p>
        <a class="button" href="/product">Explore the guide →</a></div>
        <div class="art" aria-hidden="true"><div class="book"><b>AutoForge</b>
        <div class="lines"></div><strong>Guide</strong><small>Sample edition &nbsp; / &nbsp; 01</small></div></div></section>
        <h2>Explore the catalogue</h2><div class="grid">""" + card("product") + card("service") + "</div>")
    if path in ("/products", "/services"):
        title = path[1:].title()
        return page(title, f"<h1>{title}</h1>" + card(path[1:-1]))
    if path == "/product":
        preview = escape(mock_produce({"order_id": "[your reference]"}).decode())
        return page("Guide", f"""<article itemscope itemtype="https://schema.org/Product">
        <small>Digital product &nbsp; / &nbsp; UTF-8 text</small><h1 itemprop="name">Guide</h1>
        <p itemprop="description">Test the delivery process with a two-line sample file.
        Open it in any plain text editor.</p><h2>File preview</h2><pre>{preview}</pre>
        <p>{price(SAMPLES['product'])} · Simulated price</p>
        <a class="button" href="/checkout">Review checkout →</a></article>""")
    if path == "/checkout":
        return page("Checkout", "<h1>Review checkout</h1><h2>Guide · " + price(SAMPLES["product"]) +
                    "</h2><p>One sample text file. Payment is simulated. No billing details required.</p>" +
                    form("/checkout", token, '<input type="hidden" name="offer" value="p1">', "Place demo order"))
    if path == "/order":
        if not order:
            return page("My order", '<h1>No order yet</h1><a href="/product">Explore the guide →</a>')
        status = escape(order["status"])
        title = escape(order["title"])
        content = f"""<h1>My order</h1><h2>{title} · {status}</h2><p>Reference {escape(order['id'])}</p>"""
        if order["verified_minor_units"] is not None:
            amount = price(dict(amount=order["verified_minor_units"], currency=order["currency"]))
            content += f"<p>Simulated receipt · {escape(amount)} · No real charge</p>"
        if status == "pending":
            content += "<p>Waiting for payment verification. Check again before retrying.</p>"
        elif status == "ready":
            content += "<p>Simulated payment verified. Your file is ready for one download.</p>"
            content += form("/download", token, "", "Download file")
        elif status == "paid":
            content += '<p>Preparing your file. <a href="/order">Refresh status →</a></p>'
        elif status == "exception":
            content += "<p>File preparation failed. Contact the local operator with your reference.</p>"
        elif status == "delivered":
            content += '<p>Your one-time download has been used. If it was interrupted, choose Download failure in Support.</p>'
        return page("My order", content + '<p><a href="/support">Get support →</a></p>')
    if path == "/service":
        return page("Review", f"""<h1>Review</h1><p>{price(SAMPLES['service'])} · Sample price.
        Save a brief to try the sample checkout. The file contains a heading and order ID only. No actual review takes place.</p>""" +
                    form(path, token, f"""<label>Material<select name="material">{options(FORMATS)}</select></label>
                    <label>Focus<select name="topic">{options(REQUIREMENTS)}</select></label>""", "Save demo brief"))
    if path == "/support":
        return page("Support", """<h1>Support</h1><p>Choose a question or leave feedback.
        Requests for review stay in this demo. Nobody is contacted.</p>""" + form(path, token,
            f'<label>Topic<select name="topic">{options((*ANSWERS, *ESCALATE, *FEEDBACK))}</select></label>',
            "Submit") + '<p><a href="/faq">Browse answers →</a></p>')
    if path == "/faq":
        return page("FAQ", "<h1>Common questions</h1>" + "".join(
            f"<h2>{topic}</h2><p>{answer}</p>" for topic, answer in ANSWERS.items()))
    if path == "/tools":
        return page("Break-even calculator", """<h1>Break-even calculator</h1>
        <p><a href="/tools/price">Calculate a price from your target margin →</a></p>
        <p>Divide fixed costs by the contribution per sale, then round up. Subtract per-sale fees
        and delivery costs from your price before entering the contribution. Use the same currency throughout.</p>""" +
                    form(path, token, "".join(f'<label>{label}<input name="{key}" type="number" inputmode="numeric" min="1" max="99999999" required></label>'
                        for key, label in [("cost", "Fixed costs in minor units"), ("margin", "Contribution in minor units")]), "Calculate"))
    policies = {
        "/privacy": ("Privacy", "A temporary cookie links this browser to its demo order. Choices, events and orders stay in memory until shutdown. Optional demo preferences can be withdrawn at any time. No contact details or external analytics. The operator sees local review topics and aggregate totals at shutdown."),
        "/terms": ("Demo terms", "Use synthetic inputs only. Prices are examples. No purchase, service agreement or refund is created. Downloads are single use. Contact the local operator for help."),
    }
    if integrated:
        policies["/privacy"] = ("Privacy", "Your temporary browser cookie grants access to one order "
                                "for up to 30 minutes. This private sandbox stores synthetic orders, "
                                "requirements, files, support topics and activity in a local database. "
                                "Closing the browser does not delete these records. Optional tips can "
                                "be withdrawn in Preferences. Do not enter personal information.")
    if path in policies:
        title, body = policies[path]
        return page(title, f"<h1>{title}</h1><p>{body}</p>")
    raise LookupError


def service_confirmation(answer, token):
    return page("Review checkout", "<h1>Brief saved</h1><p>" + escape(answer) +
                "</p><h2>Review · " + price(SAMPLES["service"]) +
                "</h2><p>Optional simulation. The file does not use your brief.</p>" +
                form("/checkout", token, '<input type="hidden" name="offer" value="s1">', "Place demo order"))
