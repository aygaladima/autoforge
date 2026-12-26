"""Single-host performance sample using the real ledger, quality checks and delivery."""
import json
import math
from pathlib import Path
import secrets
import statistics
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import access
from checks.rehearse import checkout, check
from growth.desk import USD
from integration import application
from production.demo import EXAMPLES
from production.portfolio import PRODUCTS, verify


def run():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"sample.db"
        api=application(path)
        worker=application(path)
        customer=access.enroll(api.db,"fixture","customer",secrets.token_urlsafe(24))
        for sku in USD:
            for prefix in ("offer.","auto."):
                access.control(api.db,dict(id="fixture",role="owner"),prefix+sku,True)
        durations=[]
        total=0
        started=time.perf_counter()
        for index,sku in enumerate(list(USD)*5,1):
            start=time.perf_counter()
            order=api.create({"id":customer},"service" if sku in EXAMPLES else "product",
                             sku,EXAMPLES.get(sku),output="zip" if sku in PRODUCTS else None)
            checkout(api,customer,order,index)
            check(worker.tick(),"Missing work")
            data=api.download(order["id"],"",customer,automatic=True)
            if sku in PRODUCTS:
                verify(sku,data)
            total+=len(data)
            durations.append(time.perf_counter()-start)
        elapsed=time.perf_counter()-started
        counts=dict(api.db.execute("SELECT status,count(*) FROM orders GROUP BY status"))
        check(counts=={"delivered":45} and not worker.tick(),"Incomplete or duplicated delivery")
        check(api.db.execute("""SELECT count(*) FROM orders o JOIN payments p ON p.order_id=o.id
          JOIN jobs j ON j.order_id=o.id JOIN artifacts a ON a.job=j.id
          WHERE p.currency=o.currency AND p.amount=o.amount AND a.customer=o.customer_id
          AND a.oid=o.id AND j.attempts=1""").fetchone()[0]==45,"Ledger divergence")
        worker.db.close()
        api.db.close()
        return dict(scope="local sequential, synthetic, flat originals and workbook ZIPs",
                    orders=len(durations),bytes=total,elapsed_s=round(elapsed,3),
                    median_ms=round(1000*statistics.median(durations),2),
                    p95_ms=round(1000*sorted(durations)[math.ceil(.95*len(durations))-1],2))


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
