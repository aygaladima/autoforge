"""In-memory payment transport used only in isolated tests."""
from io import BytesIO
import json

receipts = {}


def transport(req, timeout):
    if req.data:
        order = json.loads(req.data)
        oid = order["reference"]
        assert oid not in receipts and order["email"] == "fixture@example.invalid"
        receipts[oid] = dict(order, id=len(receipts)+1, domain="test", status="success")
        data = dict(reference=oid, authorization_url="https://checkout.paystack.com/fixture")
    else:
        data = receipts[req.full_url.split("/")[-1]]
    response = BytesIO(json.dumps(dict(status=True, data=data)).encode())
    response.status = 200
    return response
