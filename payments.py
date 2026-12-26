"""Provider boundaries. No live transactions or credential discovery."""
import json
import hashlib
import hmac
import re
from types import MappingProxyType
import urllib.request

from adapters import stripe_test
import merchant
import settlement
from pricing import unique


class StripeTest:
    name = "stripe-test"

    def verify(self, raw, signature, secret):
        return stripe_test(raw, signature, secret)


def domain_for(secret):
    if isinstance(secret,str) and re.fullmatch("sk_test_[A-Za-z0-9]{20,}", secret):
        return "test"
    if isinstance(secret,str) and re.fullmatch("sk_live_[A-Za-z0-9]{20,}", secret):
        allowed = merchant.live()
        if allowed and hmac.compare_digest(secret,allowed):
            return "live"
        raise PermissionError("Live payments locked")
    raise ValueError("Invalid provider credential")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, currency, secret):
        self.currency = currency
        self.secret = secret

    def https_request(self, request):
        # Check again at the network boundary, even for direct adapter calls.
        allowed = merchant.live() if domain_for(self.secret) == "live" else merchant.current()
        if self.currency != "USD" or not allowed or not hmac.compare_digest(allowed, self.secret):
            raise PermissionError("Provider testing disabled")
        return request

    def redirect_request(self, *args):
        raise ValueError("Unexpected provider redirect")


class PaystackTest:
    name = "paystack-test"
    domain = "test"

    def verify(self, order, secret, *, transport=None):
        # Only server-created order IDs may serve as test checkout references.
        ref = order["id"]
        if (not re.fullmatch("[a-f0-9]{32}", ref) or order["currency"] not in ("NGN", "USD")
                or domain_for(secret) != self.domain
                or self.domain == "live" and order["currency"] != "USD"):
            raise ValueError("Expected test order")
        req = urllib.request.Request("https://api.paystack.co/transaction/verify/" + ref,
                                     headers={"Authorization": "Bearer " + secret})
        if transport is None:
            transport = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(order["currency"], secret)).open
        with transport(req, timeout=8) as response:
            raw = response.read(65537)
            if response.status != 200 or len(raw) > 65536:
                raise ValueError("Provider response invalid")
        return verified_receipt(order,raw,self.domain)


def verified_receipt(order, raw, domain):
    """Validate an independent lookup. No database writes or mode selection from the wire."""
    if domain not in ("live","test") or (domain == "live" and order["currency"] != "USD"):
        raise ValueError("Unsupported provider profile")
    if len(raw)>65536:
        raise ValueError("Oversized receipt")
    payload = json.loads(raw, object_pairs_hook=unique)
    data = payload["data"]
    if (payload["status"] is not True or data["domain"] != domain or data["status"] != "success"
            or data["currency"] != order["currency"] or data["reference"] != order["id"]
            or type(data["id"]) is not int or data["id"] <= 0 or type(data["amount"]) is not int
            or data["amount"] != order["amount"]):
        raise ValueError("Payment mismatch")
    return dict(id=f"paystack-{domain}-"+str(data["id"]),order_id=order["id"],
                amount=data["amount"],currency=order["currency"],status="verified")


def checkout_body(order, email):
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,180}",email):
        raise ValueError("Invalid email")
    return json.dumps(dict(email=email, amount=order["amount"], currency=order["currency"],
                           reference=order["id"])).encode()


class PaystackUSD(PaystackTest):
    """Production transport shares the validated HTTPS path. RC1 has no live credentials."""
    domain = "live"
    name = "paystack-live"

    @staticmethod
    def prepare(order, email):
        from production.portfolio import INDEX
        offer = INDEX.get((order["kind"],order["offer_id"]))
        if (not offer or order["status"] != "pending" or order["currency"] != "USD"
                or type(order["amount"]) is not int or order["amount"] != offer["amount"]
                or not re.fullmatch("[a-f0-9]{32}",order["id"])):
            raise ValueError("Expected a pending USD catalogue order")
        return checkout_body(order,email)

    @staticmethod
    def inspect_lookup(order,raw):
        # Return comparison information only. Never mint an accepted receipt here.
        receipt = verified_receipt(order,raw,"live")
        return {"reference":receipt["order_id"],"usd_cents":receipt["amount"]}

    def verify(self, order=None, secret=None, *, transport=None):
        if not merchant.live():
            raise PermissionError("Live payments are locked in this release")
        return super().verify(order, secret, transport=transport)


class BachsDisabled:
    """Reserved only. No verified integration contract or credential handling."""
    name = "bachs"

    def verify(self, *args, **kwargs):
        raise PermissionError("Bachs unavailable")


# Server-side selection only. Never import an adapter named by a callback.
PROVIDERS = MappingProxyType({cls.name: cls for cls in
                              (PaystackTest, PaystackUSD, StripeTest, BachsDisabled)})


def adapter(name):
    if not isinstance(name, str) or name not in PROVIDERS:
        raise PermissionError("Unknown payment provider")
    return PROVIDERS[name]()


def reconcile(store, provider, *args, **kwargs):
    if type(provider) is not PROVIDERS.get(getattr(provider, "name", None)):
        raise PermissionError("Unregistered payment adapter")
    provider = adapter(provider.name)
    return store.record_verified(provider.verify(*args, **kwargs), provider.name)


def initialize(store, oid, customer, email, secret, *, transport=None):
    domain = domain_for(secret)
    provider = "paystack-"+domain
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s]{1,180}", email):
        raise ValueError("Invalid email")
    with store.db:
        store.db.execute("BEGIN IMMEDIATE")
        store.active()
        order = store.db.execute("""SELECT * FROM orders WHERE id=? AND customer_id=?
            AND status='pending' AND currency IN ('USD','NGN')""", (oid,customer)).fetchone()
        if not order or not store.offered(order["offer_id"]):
            raise PermissionError()
        if domain == "live" and order["currency"] != "USD":
            raise PermissionError("USD only")
        body = PaystackUSD.prepare(order,email) if order["currency"] == "USD" else checkout_body(order,email)
        if order["currency"] == "NGN":
            from pricing import prices
            if prices().get(order["offer_id"]) != order["amount"]:
                raise ValueError("NGN price needs review")
        if not store.db.execute("INSERT OR IGNORE INTO checkout VALUES(?, ?, 'initializing')",
                                (oid,provider)).rowcount:
            raise ValueError("Reconcile existing reference")
        store.log(oid,domain+"_checkout_requested")
    req = urllib.request.Request("https://api.paystack.co/transaction/initialize", data=body,
          headers={"Authorization":"Bearer "+secret,"Content-Type":"application/json"})
    if transport is None:
        transport = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(order["currency"], secret)).open
    with transport(req, timeout=8) as response:
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            raise ValueError("Provider rejected initialization")
    result = json.loads(raw, object_pairs_hook=unique)
    data = result["data"]
    if (result["status"] is not True or data["reference"] != oid
            or not re.fullmatch(r"https://checkout\.paystack\.com/[a-zA-Z0-9_-]+",data["authorization_url"])):
        raise ValueError("Invalid checkout")
    with store.db:
        store.db.execute("UPDATE checkout SET state='pending' WHERE oid=? AND state='initializing'",(oid,))
    return data["authorization_url"]


def verify_reference(store, oid, secret, *, transport=None, event=None):
    provider = adapter("paystack-" + domain_for(secret))
    order = store.db.execute("""SELECT o.* FROM orders o JOIN checkout c ON c.oid=o.id
        WHERE c.provider=? AND o.id=?""", (provider.name,oid)).fetchone()
    if not order:
        raise ValueError("Unknown payment reference")
    receipt = provider.verify(order, secret, transport=transport)
    if event is not None and (
            type(event["id"]) is not int or receipt["id"] != provider.name+"-"+str(event["id"])
            or type(event["amount"]) is not int or event["amount"] != receipt["amount"]
            or event["currency"] != receipt["currency"] or event["reference"] != receipt["order_id"]):
        raise ValueError("Signed event and provider receipt disagree")
    return store.record_verified(receipt, provider.name)


def webhook(store, raw, signature, secret, *, transport=None):
    domain = domain_for(secret)
    if len(raw)>65536 or not re.fullmatch("[a-f0-9]{128}",signature) or not hmac.compare_digest(
            hmac.new(secret.encode(),raw,hashlib.sha512).hexdigest(),signature):
        raise PermissionError()
    event = json.loads(raw, object_pairs_hook=unique)
    if event["event"] != "charge.success":
        return settlement.notice(store,event,domain)
    data = event["data"]
    if data["domain"] != domain or data["status"] != "success":
        raise ValueError("Unexpected payment event")
    return verify_reference(store,data["reference"],secret,transport=transport,event=data)
