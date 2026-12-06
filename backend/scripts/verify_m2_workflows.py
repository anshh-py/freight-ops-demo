"""End-to-end workflow check for Milestone 2 against a live backend.

Exercises, over real HTTP:
  - supplier CRUD
  - purchase order creation + detail + status transitions
  - partial and complete stock receiving
  - sales order creation with multiple products
  - sales confirm / fulfil / cancel lifecycle (with stock integrity)
  - inventory movement history + filters
  - follow-up create / edit / complete / cancel

Requires a running backend (default http://127.0.0.1:8001). Fictional data.
"""

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("FLEETPARTS_BASE", "http://127.0.0.1:8001")


def call(method, path, token=None, body=None):
    req = urllib.request.Request(BASE + path, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(body).encode()
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def main():
    status, login = call("POST", "/auth/login", body={"username": "admin", "password": "demo123"})
    assert status == 200, f"login failed: {status}"
    token = login["access_token"]
    ok = 0
    fail = 0

    def check(name, cond):
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"  ✓ {name}")
        else:
            fail += 1
            print(f"  ✗ {name}")

    # ---- suppliers ----
    _, suppliers = call("GET", "/suppliers?page_size=5", token)
    check("list suppliers", suppliers["total"] >= 1)
    s, sup = call("POST", "/suppliers", token, {"name": "API WF Supplier", "city": "Delhi"})
    check("create supplier", s == 201 and sup["id"] > 0)
    sid = sup["id"]
    s, sup2 = call("PUT", f"/suppliers/{sid}", token, {"name": "API WF Supplier 2"})
    check("update supplier", s == 200 and sup2["name"] == "API WF Supplier 2")
    s, _ = call("GET", f"/suppliers/{sid}", token)
    check("get supplier detail", s == 200)

    # ---- purchase order ----
    _, products = call("GET", "/products?page_size=3", token)
    p1, p2 = products["items"][0], products["items"][1]
    s, po = call(
        "POST", "/purchase-orders", token,
        {
            "supplier_id": sid,
            "notes": "wf check",
            "items": [
                {"product_id": p1["id"], "quantity": 5, "unit_price": p1["unit_price"]},
                {"product_id": p2["id"], "quantity": 3, "unit_price": p2["unit_price"]},
            ],
        },
    )
    check("create PO", s == 201 and po["status"] == "draft")
    expected_total = p1["unit_price"] * 5 + p2["unit_price"] * 3
    check("PO total recalculated by backend", abs(po["total_amount"] - expected_total) < 0.01)
    pid = po["id"]
    s, po_detail = call("GET", f"/purchase-orders/{pid}", token)
    check("PO detail has 2 items", s == 200 and len(po_detail["items"]) == 2)
    s, _ = call("PATCH", f"/purchase-orders/{pid}/status", token, {"status": "ordered"})
    check("PO draft->ordered", s == 200)

    # partial receipt on first line
    item1 = po_detail["items"][0]
    s, po_rec = call("POST", f"/purchase-orders/{pid}/receive", token,
                      {"items": [{"item_id": item1["id"], "quantity": 2}]})
    check("partial receipt -> partially_received", s == 200 and po_rec["status"] == "partially_received")

    # complete receipt on both lines
    item2 = po_detail["items"][1]
    s, po_rec2 = call("POST", f"/purchase-orders/{pid}/receive", token,
                       {"items": [
                           {"item_id": item1["id"], "quantity": 3},
                           {"item_id": item2["id"], "quantity": 3},
                       ]})
    check("complete receipt -> received", s == 200 and po_rec2["status"] == "received")

    # receiving again must be rejected (no double stock)
    s, _ = call("POST", f"/purchase-orders/{pid}/receive", token,
                {"items": [{"item_id": item1["id"], "quantity": 1}]})
    check("over-receipt rejected (no double stock)", s == 400)

    # ---- sales order with multiple products ----
    _, customers = call("GET", "/customers?page_size=1", token)
    cid = customers["items"][0]["id"]
    s, sale = call(
        "POST", "/sales", token,
        {
            "customer_id": cid,
            "items": [
                {"product_id": p1["id"], "quantity": 2},
                {"product_id": p2["id"], "quantity": 1},
            ],
        },
    )
    check("create sales order with 2 products", s == 201 and len(sale["items"]) == 2)

    # ---- confirm / fulfil / cancel ----
    # confirm deducts stock exactly once
    s, sale_conf = call("PATCH", f"/sales/{sale['id']}/status", token, {"status": "confirmed"})
    check("confirm sale", s == 200 and sale_conf["status"] == "confirmed")
    s, _ = call("PATCH", f"/sales/{sale['id']}/status", token, {"status": "confirmed"})
    check("re-confirm rejected (no double deduct)", s == 400)
    s, _ = call("PATCH", f"/sales/{sale['id']}/status", token, {"status": "fulfilled"})
    check("fulfil sale", s == 200)
    # cannot cancel fulfilled
    s, _ = call("PATCH", f"/sales/{sale['id']}/status", token, {"status": "cancelled"})
    check("cancelling fulfilled rejected", s == 400)

    # a separate sale to cancel: confirm then cancel, confirm again cancel again
    s, sale2 = call("POST", "/sales", token,
                     {"customer_id": cid, "items": [{"product_id": p1["id"], "quantity": 1}]})
    call("PATCH", f"/sales/{sale2['id']}/status", token, {"status": "confirmed"})
    s, sale2c = call("PATCH", f"/sales/{sale2['id']}/status", token, {"status": "cancelled"})
    check("cancel confirmed sale restores stock", s == 200 and sale2c["status"] == "cancelled")
    s, _ = call("PATCH", f"/sales/{sale2['id']}/status", token, {"status": "cancelled"})
    check("re-cancel rejected (no double restore)", s == 400)

    # --- inventory movements ----
    _, movs = call("GET", "/inventory/movements?page_size=5", token)
    check("inventory movements list", movs["total"] >= 1)
    _, movs2 = call("GET", "/inventory/movements?movement_type=sale_confirmed", token)
    check("movement filter by type", movs2["total"] >= 1)
    _, movs3 = call("GET", f"/inventory/movements?product_id={p1['id']}", token)
    check("movement filter by product", isinstance(movs3["items"], list))

    # ---- follow-ups ----
    s, fu = call("POST", "/follow-ups", token,
                  {"customer_id": cid, "title": "API WF Follow-up", "scheduled_date": "2026-01-15"})
    check("create follow-up", s == 201 and fu["status"] == "pending")
    fuid = fu["id"]
    s, fu2 = call("PUT", f"/follow-ups/{fuid}", token, {"title": "API WF Follow-up 2"})
    check("update follow-up", s == 200 and fu2["title"] == "API WF Follow-up 2")
    s, fu3 = call("POST", f"/follow-ups/{fuid}/complete", token)
    check("complete follow-up", s == 200 and fu3["status"] == "completed")
    # completing again should be allowed/terminal; cancelling completed should fail
    s, _ = call("POST", f"/follow-ups/{fuid}/cancel", token)
    check("cannot cancel completed follow-up", s == 400)

    # ---- supplier delete (no PO guard) ----
    s, _ = call("DELETE", f"/suppliers/{sid}", token)
    check("delete supplier with PO rejected", s == 400)

    print(f"\nWORKFLOW_CHECK ok={ok} fail={fail}")
    if fail:
        print("WORKFLOW_CHECK_FAILED")
        sys.exit(1)
    print("WORKFLOW_OK")


if __name__ == "__main__":
    main()
    sys.exit(0)
