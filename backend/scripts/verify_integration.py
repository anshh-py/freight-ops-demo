"""Temporary integration check: exercises the endpoints the frontend calls.

Fictional demo. This script is for local verification only.
"""

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("FLEETPARTS_BASE", "http://127.0.0.1:8000")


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

    _, metrics = call("GET", "/dashboard/metrics", token)
    _, customers = call("GET", "/customers?page_size=5", token)
    _, products = call("GET", "/products?page_size=5", token)
    _, inventory = call("GET", "/inventory/summary", token)
    _, sales = call("GET", "/sales?page_size=5", token)
    _, activity = call("GET", "/activity?page_size=5", token)

    print(f"USER={login['user']['username']}")
    print(
        "METRICS customers=%s products=%s lowstock=%s orders=%s revenue=%s categories=%s"
        % (
            metrics["total_customers"],
            metrics["total_products"],
            metrics["low_stock_products"],
            metrics["total_sales_orders"],
            metrics["total_sales_revenue"],
            len(metrics["category_summary"]),
        )
    )
    print(f"CUSTOMERS total={customers['total']} first={customers['items'][0]['name']}")
    print(f"PRODUCTS total={products['total']} first={products['items'][0]['name']} lowstock={products['items'][0]['is_low_stock']}")
    print(f"INVENTORY total_value={inventory['total_value']} lowstock_count={inventory['low_stock_count']} categories={len(inventory['categories'])}")
    print(f"SALES total={sales['total']} first={sales['items'][0]['order_number']} amount={sales['items'][0]['total_amount']}")
    print(f"ACTIVITY total={activity['total']} recent={activity['items'][0]['description']}")

    # Unauthenticated requests must be rejected.
    unauth_status, _ = call("GET", "/dashboard/metrics")
    assert unauth_status == 401, f"expected 401, got {unauth_status}"
    print(f"UNAUTHENTICATED rejected with {unauth_status}")
    print("INTEGRATION_OK")


if __name__ == "__main__":
    main()
    sys.exit(0)
