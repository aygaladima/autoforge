"""Volatile, synthetic consent records for on-site recommendations only."""
from datetime import UTC, datetime

from growth.views import form, page

PURPOSE = "on-site pricing tips v1"


class Preferences:
    def __init__(self):
        self.history = []

    @property
    def allowed(self):
        return bool(self.history and self.history[-1]["allowed"])

    def change(self, choice):
        if choice not in ("allow", "withdraw"):
            raise ValueError("Unknown preference")
        enabled = choice == "allow"
        if self.allowed == enabled:
            return False
        self.history.append(dict(mode="demo", purpose=PURPOSE, allowed=enabled,
                                 recorded=datetime.now(UTC).isoformat()))
        return True

    def render(self, token):
        state = "On" if self.allowed else "Off"
        action, label = ("withdraw", "Withdraw consent") if self.allowed else ("allow", "Allow pricing tips")
        tip = ('<h2>Your pricing tip</h2><p>Compare margin using the selling price as the denominator. '
               '<a href="/learn/margin">See a worked example →</a></p>') if self.allowed else ""
        return page("Preferences", f"""<h1>Pricing tips</h1><p role="status">Current setting · {state}</p>
            <p>Optional recommendations appear here in this browser session only. No email,
            contact information or external messages. Checkout works with tips off.
            Withdraw at any time. The local consent record clears on server shutdown.</p>""" +
            form("/preferences", token, f'<input type="hidden" name="choice" value="{action}">', label) + tip)
