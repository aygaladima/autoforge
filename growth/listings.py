"""Optional integration with the reviewed version of production/."""
from html import escape

from core import SAMPLES, Store
from growth.adapter import check, growth, sample
from growth.positioning import PITCH, RELATED
from production.portfolio import PRODUCTS, INDEX, ROOT
from growth.views import form, options, page, price

# ID, format, short copy and precise scope verified against the production templates.
COPY = {
    "pricing-v1": ("fods", "Compare prices across six items.",
                   "Edit units, cost and selling price in a sample USD workbook. "
                   "Review gross profit, margin and total gross profit. Fixed costs are excluded."),
    "planner-v1": ("fods", "Try a six-item planner for a sample business.",
                   "Choose a currency label for Sample Paper Co and its six sample items. "
                   "The template does not convert amounts."),
    "brief-v1": ("fodt", "Put a project scope and deadline in one document.",
                 "Review a synthetic print project with an objective, scope, acceptance criteria "
                 "and deadline. Choose a sample timeline."),
    "billing-v1": ("fodt", "Prepare a single-item quotation or invoice.",
                   "The sample shows USD 153.00 for 12 prints at USD 12.75 each. Recalculate manually after edits. "
                   "Taxes, discounts and fees are excluded. No document is sent."),
}


def combined_growth(samples):
    """Single Store callback for the legacy fixtures and Agent 2 templates."""
    from production import OFFERS

    records = growth(samples)
    seen = set()
    for kind in ("product", "service"):
        for row in OFFERS[kind]:
            check(kind, row)
            key = row["id"]
            expected = "product" if key == "pricing-v1" else "service"
            if key not in COPY or key in seen or kind != expected or row["currency"] != "USD":
                raise ValueError("Review new production metadata first")
            seen.add(key)
            records[kind].append(row.copy())
    if seen != set(COPY):
        raise ValueError("Incomplete production catalogue")
    return records


PREVIEWS = {
    "pricing-v1": [("pricing-v1", "USD planner · 366.00 gross profit")],
    "planner-v1": [("planner-v1", "Sample Paper Co · NGN")],
    "brief-v1": [("brief-v1", "Print project · 1 March 2027")],
    "billing-v1": [("quotation", "Quotation Q-017"), ("invoice", "Invoice I-017")],
}


SAMPLES_BY_NAME = {name: ROOT.parent / "previews" / (name + ".pdf")
                   for rows in PREVIEWS.values() for name, _ in rows}
for key, item in PRODUCTS.items():
    PREVIEWS[key] = []
    for part in item["components"] or [key]:
        slug = key + "-" + part if part != key else key
        PREVIEWS[key].append((slug, PRODUCTS[part]["title"]))
        SAMPLES_BY_NAME[slug] = ROOT / part / "Preview.pdf"


class Listings:
    def __init__(self, store=None):
        from production import make_production
        from production.demo import EXAMPLES
        from production.requirements import validate

        self.make = make_production
        self.validate = validate
        self.examples = EXAMPLES
        self.rows = {}
        self.bindings = {}
        self.tracker = sample()
        self.store = store or Store(":memory:", growth=combined_growth, production=self.make({}))
        for (kind, key), row in self.store.offers.items():
            if key in COPY:
                self.tracker.add(kind, row)
                self.rows[key] = kind, row.copy()

        for key in PRODUCTS:
            row = INDEX["product", key]
            self.tracker.add("product", row)
            self.rows[key] = "product", row.copy()

    def cards(self, category):
        cards = []
        for key, (kind, row) in self.rows.items():
            if category and category != kind:
                continue
            ext, summary = ("zip", PRODUCTS[key]["summary"]) if key in PRODUCTS else COPY[key][:2]
            cards.append(f"""<a class="card {kind}" href="/offers/{key}">
            <small>{kind} · .{ext}</small><h2>{escape(row['title'])} →</h2>
            <p>{summary}</p><strong>{price(row)}</strong></a>""")
        return '<div class="grid">' + "".join(cards) + "</div>"

    def choices(self, key):
        if key == "planner-v1":
            return "currency", ("NGN", "GBP", "EUR", "USD")
        if key == "billing-v1":
            return "type", ("Quotation", "Invoice")
        if key == "brief-v1":
            return "deadline", ("2027-03-01", "2027-04-01")
        return None, ()

    def detail(self, key, token, ordered=False):
        kind, row = self.rows[key]
        if key in PRODUCTS:
            title, buyer, example, scope, _ = PITCH[key]
            samples = "".join(f'<li><a href="/samples/{slug}.pdf">{caption} (PDF)</a></li>'
                              for slug, caption in PREVIEWS[key])
            related = RELATED.get(key)
            compare = ""
            if related:
                other = self.rows[related][1]
                compare = f'<a href="/offers/{related}">Compare {other["title"]} · {price(other)}</a>'
            return page(title, f"""<article><a href="/products">← Products</a>
                <h1>{row["title"]}</h1><p class="quote">{price(row)} · ZIP · Private review only</p>
                <p>{buyer} {PRODUCTS[key]["summary"]}</p>
                <section class="sample"><h2>Worked example</h2><p>{example}</p><ul>{samples}</ul></section>
                <details class="scope"><summary>What is included?</summary><p>{scope}</p>
                <p>Each workbook comes with blank and worked XLSX files, a PDF, instructions and proposed licence.
                Tested in LibreOffice Calc on Linux. Native Excel and mobile editing remain unverified.</p></details>
                <p>{compare}</p>Checkout unavailable in this demo. <a href="/support">Get help</a></article>""", buyer + " " + PRODUCTS[key]["summary"])
        ext, summary, scope = COPY[key]
        name, choices = self.choices(key)
        fields = ""
        if choices:
            fields = f'<label>Sample {name}<select name="{name}">{options(choices)}</select></label>'
        title = escape(row["title"])
        app = "Calc" if ext == "fods" else "Writer"
        schema = "Product" if kind == "product" else "Service"
        previews = "".join(f'<li><a href="/samples/{name}.pdf">{label} (PDF)</a></li>'
                           for name, label in PREVIEWS[key])
        checkout = form('/offers/' + key, token, fields, 'Review selection')
        if ordered:
            checkout = ('<p>You already placed an order in this session. <a href="/order">View my order →</a></p>'
                        '<fieldset disabled><legend>Checkout unavailable</legend>' + checkout + '</fieldset>')
        search, buyer, example, studio, _ = PITCH[key]
        return page(search, f"""<article itemscope itemtype="https://schema.org/{schema}">
        <a href="/{kind}s">← All {kind}s</a><br>
        <small>{kind} · Flat OpenDocument</small><h1 itemprop="name">{title}</h1>
        <p class="quote"><strong>{price(row)}</strong> · One sample order · No charge</p>
        <h2>{summary}</h2><p itemprop="description">{buyer} {scope}</p>
        <p>Requires a .{ext} editor such as LibreOffice {app}. Use synthetic data only.</p>
        <section class="sample"><h2>Sample preview</h2><p>{example}</p><ul>{previews}</ul>
        <p>These examples use fixed sample data. Your download is an editable .{ext} file.
        PDF, Office conversions and ZIP files are excluded.</p></section>
        <details class="scope"><summary>What can I customize?</summary><p>{studio}</p>
        <p>This demo uses fixed examples. The private studio is for testing only.
        <a href="/support">Get help</a> or <a href="/privacy">review data use</a>.</p></details>
        <h2>Demo checkout · {price(row)}</h2><p>One .{ext} file, one download, one order per session. No payment details or real charge. Check your selection before placing the order.</p>
        {checkout}<p><a href="/terms">Read demo terms</a></p></article>""", buyer + " " + summary)

    def requirements(self, key, data):
        name, choices = self.choices(key)
        if name:
            if set(data) != {name} or data[name] not in choices:
                raise ValueError
            fields = dict(self.examples[key], **data)
            if key == "billing-v1" and fields["type"] == "Invoice":
                fields["reference"] = "I-017"
            self.validate(key, fields)
        elif data:
            raise ValueError
        return fields if name else None

    def review(self, key, data, token):
        self.requirements(key, data)
        kind, _ = self.rows[key]
        offer = self.store.offers[kind, key]
        choice = "".join(f"<dt>Sample {name}</dt><dd>{escape(value)}</dd>" for name, value in data.items())
        return page("Review selection", f"""<small>Demo checkout</small><h1>Review selection</h1>
        <h2>{escape(offer['title'])}</h2><dl class="receipt">{choice}
        <dt>Format</dt><dd>.{COPY[key][0]}</dd><dt>Simulated total</dt><dd>{price(offer)}</dd></dl>
        <p>No charge or external payment. One download in this browser session.
        Check the file type and any sample choices before confirming. Save the file before editing. If the connection drops, check <a href="/order">My order</a> before trying again.</p>
        {form('/confirm', token, '', 'Place demo order')}
        <p><a href="/offers/{key}">Change selection</a> · <a href="/terms">Demo terms</a></p>""")

    def order(self, key, data, source, customer=None):
        kind, _ = self.rows[key]
        fields = self.requirements(key, data)
        if self.store.integrated:
            return self.tracker.checkout(self.store, kind, key, source, fields=fields, customer=customer)
        oid = self.tracker.checkout(self.store, kind, key, source)
        if fields is not None:
            self.bindings[oid, SAMPLES["customer"]["id"], key] = fields
            self.store.production = self.make(self.bindings)
        return oid


def preview(store, slug):
    """Only approved sample assets for currently enabled offers."""
    for key, samples in PREVIEWS.items():
        if any(name == slug for name, _ in samples) and store.offered(key):
            return SAMPLES_BY_NAME[slug].read_bytes()
    raise PermissionError
