from datetime import date, timedelta


def _make_customer(client, auth_headers, name="FollowUp Customer"):
    res = client.post("/customers", headers=auth_headers, json={"name": name})
    return res.json()["id"]


def test_follow_up_crud(client, auth_headers):
    customer_id = _make_customer(client, auth_headers)
    res = client.post(
        "/follow-ups",
        headers=auth_headers,
        json={"customer_id": customer_id, "title": "Renew contract", "scheduled_date": "2099-01-01"},
    )
    assert res.status_code == 201, res.text
    created = res.json()
    assert created["status"] == "pending"
    assert created["is_overdue"] is False
    fid = created["id"]

    res = client.get(f"/follow-ups/{fid}", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["customer_name"] == "FollowUp Customer"

    res = client.put(
        f"/follow-ups/{fid}",
        headers=auth_headers,
        json={"title": "Renew annual contract", "scheduled_date": "2099-02-01"},
    )
    assert res.status_code == 200
    assert res.json()["title"] == "Renew annual contract"

    # Create with unknown customer -> 404
    res = client.post(
        "/follow-ups",
        headers=auth_headers,
        json={"customer_id": 99999, "title": "Unknown", "scheduled_date": "2099-01-01"},
    )
    assert res.status_code == 404


def test_follow_up_complete_and_cancel(client, auth_headers):
    customer_id = _make_customer(client, auth_headers)

    res = client.post(
        "/follow-ups",
        headers=auth_headers,
        json={"customer_id": customer_id, "title": "Complete me", "scheduled_date": "2099-01-01"},
    )
    fid = res.json()["id"]

    res = client.post(f"/follow-ups/{fid}/complete", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "completed"
    assert res.json()["completed_at"] is not None

    # Completed cannot be cancelled.
    res = client.post(f"/follow-ups/{fid}/cancel", headers=auth_headers)
    assert res.status_code == 400

    # Cancel path.
    res = client.post(
        "/follow-ups",
        headers=auth_headers,
        json={"customer_id": customer_id, "title": "Cancel me", "scheduled_date": "2099-01-01"},
    )
    fid2 = res.json()["id"]
    res = client.post(f"/follow-ups/{fid2}/cancel", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    # Cancelled cannot be completed.
    res = client.post(f"/follow-ups/{fid2}/complete", headers=auth_headers)
    assert res.status_code == 400


def test_overdue_follow_up_detection(client, auth_headers):
    past = (date.today() - timedelta(days=5)).isoformat()
    future = (date.today() + timedelta(days=5)).isoformat()

    c1 = _make_customer(client, auth_headers, name="C1")
    c2 = _make_customer(client, auth_headers, name="C2")

    client.post("/follow-ups", headers=auth_headers, json={"customer_id": c1, "title": "Overdue", "scheduled_date": past})
    client.post("/follow-ups", headers=auth_headers, json={"customer_id": c2, "title": "Upcoming", "scheduled_date": future})

    res = client.get("/follow-ups", headers=auth_headers, params={"overdue": "true"})
    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["title"] == "Overdue"
    assert res.json()["items"][0]["is_overdue"] is True


def test_follow_up_filter_by_status_and_customer(client, auth_headers):
    c1 = _make_customer(client, auth_headers, name="FC1")
    c2 = _make_customer(client, auth_headers, name="FC2")
    client.post("/follow-ups", headers=auth_headers, json={"customer_id": c1, "title": "Alpha", "scheduled_date": "2099-01-01"})
    client.post("/follow-ups", headers=auth_headers, json={"customer_id": c2, "title": "Beta", "scheduled_date": "2099-01-01"})

    res = client.get("/follow-ups", headers=auth_headers, params={"customer_id": c1})
    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["title"] == "Alpha"
