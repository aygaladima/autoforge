"""Optional integration with the reviewed version of production/."""
from html import escape

from core import SAMPLES, Store
from growth.adapter import sample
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
                   "The example calculates a total for 12 prints at USD 12.75 each. "
                   "Taxes, discounts and fees are excluded. No document is sent."),
}


class Listings:
    def __init__(self):
        from production import catalog, make_production
        from production.demo import EXAMPLES
        from production.requirements import validate

        self.make = make_production
        self.validate = validate
        self.examples = EXAMPLES
        self.rows = {}
        self.bindings = {}
        self.tracker = sample()
        records = catalog(SAMPLES)
        for kind in ("product", "service"):
            for row in records[kind]:
                if row == SAMPLES[kind]:
                    continue
                key = row["id"]
                if key not in COPY or key in self.rows or row["currency"] != "USD":
                    raise ValueError("Review new production metadata first")
                self.tracker.add(kind, row)
                self.rows[key] = kind, row
        if set(self.rows) != set(COPY):
            raise ValueError("Incomplete production catalogue")
        self.store = Store(":memory:", growth=lambda _: records, production=self.make({}))

    def cards(self, category):
        cards = []
        for key, (kind, row) in self.rows.items():
            if category and category != kind:
                continue
            ext, summary, _ = COPY[key]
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

    def detail(self, key, token):
        kind, row = self.rows[key]
        ext, summary, scope = COPY[key]
        name, choices = self.choices(key)
        fields = ""
        if choices:
            fields = f'<label>Sample {name}<select name="{name}">{options(choices)}</select></label>'
        title = escape(row["title"])
        app = "Calc" if ext == "fods" else "Writer"
        return page(row["title"], f"""<article itemscope itemtype="https://schema.org/Product">
        <small>{kind} · Flat OpenDocument</small><h1 itemprop="name">{title}</h1>
        <h2>{summary}</h2><p itemprop="description">{scope}</p>
        <p>Requires a .{ext} editor such as LibreOffice {app}. Use synthetic data only.</p>
        <h2>Demo checkout · {price(row)}</h2><p>One file per browser session. No charge.</p>
        {form('/offers/' + key, token, fields, 'Place demo order')}</article>""")

    def order(self, key, data, source):
        kind, row = self.rows[key]
        name, choices = self.choices(key)
        if name:
            if set(data) != {name} or data[name] not in choices:
                raise ValueError
            fields = dict(self.examples[key], **data)
            self.validate(key, fields)
        elif data:
            raise ValueError
        oid = self.tracker.checkout(self.store, kind, key, source)
        if name:
            self.bindings[oid, SAMPLES["customer"]["id"], key] = fields
            self.store.production = self.make(self.bindings)
        return oid
