"""Provider boundaries. No live transactions or credential discovery."""
import json
import re
import urllib.request

from adapters import stripe_test


class StripeTest:
    name = "stripe-test"

    def verify(self, raw, signature, secret):
        return stripe_test(raw, signature, secret)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected provider redirect")


class PaystackTest:
    name = "paystack-test"

    def verify(self, order, secret, *, transport=None):
        # Only server-created order IDs may serve as test checkout references.
        ref = order["id"]
        if (not re.fullmatch("[a-f0-9]{32}", ref) or order["currency"] != "NGN"
                or not re.fullmatch("sk_test_[A-Za-z0-9]{20,}", secret)):
            raise ValueError("Expected NGN test order")
        req = urllib.request.Request("https://api.paystack.co/transaction/verify/" + ref,
                                     headers={"Authorization": "Bearer " + secret})
        if transport is None:
            transport = urllib.request.build_opener(NoRedirect()).open
        with transport(req, timeout=8) as response:
            raw = response.read(65537)
            if response.status != 200 or len(raw) > 65536:
                raise ValueError("Provider response invalid")
        payload = json.loads(raw)
        data = payload["data"]
        if (payload["status"] is not True or data["domain"] != "test" or data["status"] != "success"
                or data["currency"] != "NGN" or data["reference"] != ref or type(data["id"]) is not int
                or data["id"] <= 0 or type(data["amount"]) is not int or data["amount"] != order["amount"]):
            raise ValueError("Payment mismatch")
        return dict(id="paystack-test-"+str(data["id"]), order_id=ref, amount=data["amount"],
                    currency="NGN", status="verified")


def reconcile(store, provider, *args, **kwargs):
    return store.record_verified(provider.verify(*args, **kwargs), provider.name)
