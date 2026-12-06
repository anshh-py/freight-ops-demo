def test_create_list_update_delete_customer(client, auth_headers):
    # Create
    res = client.post(
        "/customers",
        headers=auth_headers,
        json={
            "name": "Test Customer",
            "phone": "+91 90000 99999",
            "email": "test@example.in",
            "company": "Test Co",
            "city": "Pune",
            "follow_up_status": "new",
        },
    )
    assert res.status_code == 201, res.text
    created = res.json()
    assert created["name"] == "Test Customer"
    cid = created["id"]

    # List + search
    res = client.get("/customers", headers=auth_headers, params={"search": "Test"})
    assert res.status_code == 200
    assert res.json()["total"] >= 1
    assert res.json()["items"][0]["name"] == "Test Customer"

    # Get by id
    res = client.get(f"/customers/{cid}", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["id"] == cid

    # Update
    res = client.put(
        f"/customers/{cid}",
        headers=auth_headers,
        json={"follow_up_status": "contacted", "city": "Mumbai"},
    )
    assert res.status_code == 200
    assert res.json()["follow_up_status"] == "contacted"
    assert res.json()["city"] == "Mumbai"

    # Delete
    res = client.delete(f"/customers/{cid}", headers=auth_headers)
    assert res.status_code == 204
    assert client.get(f"/customers/{cid}", headers=auth_headers).status_code == 404


def test_customer_validation(client, auth_headers):
    res = client.post("/customers", headers=auth_headers, json={"name": "A"})
    assert res.status_code == 422

    res = client.post(
        "/customers",
        headers=auth_headers,
        json={"name": "Valid Name", "email": "not-an-email"},
    )
    assert res.status_code == 422


def test_customer_not_found(client, auth_headers):
    assert client.get("/customers/9999", headers=auth_headers).status_code == 404
    assert client.put(
        "/customers/9999", headers=auth_headers, json={"name": "Missing", "city": "Pune"}
    ).status_code == 404


def test_auth_required(client):
    assert client.get("/customers").status_code == 401
