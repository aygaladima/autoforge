"""Pricing estimates using integer minor units. No order or payment effects."""
from growth.views import form, page


def margin_form(token):
    return page("Target margin calculator", """<article class="reading">
        <a href="/tools">← Break-even calculator</a>
        <h1>Price for a target margin</h1>
        <p>Enter your direct cost per item in cents or kobo. Choose a gross margin
        between 0% and 99%. This estimate excludes overhead, tax and fees.</p>
        <p>For example, enter 400 for a unit cost of 4.00. At 20% margin the minimum
        price is 500 minor units, or 5.00.</p>""" +
        form("/tools/price", token, """<label>Unit cost in minor units
        <input name="cost" type="number" inputmode="numeric" min="1" max="99999999" required></label>
        <label>Target gross margin (%)<input name="percent" type="number" inputmode="numeric"
        min="0" max="99" required></label>""", "Calculate price") + "</article>",
        "Calculate the minimum selling price for your target gross margin. Includes a worked example.")


def margin_result(data, combined):
    if set(data) != {"cost", "percent"} or not all(s.isascii() and s.isdigit() for s in data.values()):
        raise ValueError
    cost, percent = int(data["cost"]), int(data["percent"])
    if not (1 <= cost <= 99999999 and 0 <= percent < 100):
        raise ValueError
    minimum = (cost * 100 + 99 - percent) // (100 - percent)
    related = ('<p><a href="/offers/pricing-v1?from=calculator">Compare six items in the planner →</a></p>'
               if combined else "")
    return page("Estimated selling price", f"""<small>Estimate · {percent}% target</small>
        <h1>{minimum:,} minor units</h1>
        <p>At a unit cost of {cost:,}, that leaves {minimum-cost:,} minor units in gross profit per sale.
        Divide cost by one minus the target margin and round up to the next whole minor unit.</p>
        <a class="button" href="/tools/price">Try another price</a>{related}""")
