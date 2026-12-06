def make_supplier(name="Westline Auto Parts", city="Pune"):
    return {
        "name": name,
        "contact_person": "Rohit Mehta",
        "phone": "+91 91000 00001",
        "email": "sales@westline.example.in",
        "city": city,
        "state": "MH",
        "gstin": "27AABCT1234F1Z2",
        "notes": "Fictional demo supplier.",
    }


def test_supplier_crud(client, auth_headers):
    res = client.post("/suppliers", headers=auth_headers, json=make_supplier())
    assert res.status_code == 201, res.text
    created = res.json()
    sid = created["id"]
    assert created["name"] == "Westline Auto Parts"

    res = client.get("/suppliers", headers=auth_headers, params={"search": "Westline"})
    assert res.status_code == 200
    assert res.json()["total"] == 1

    res = client.get(f"/suppliers/{sid}", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["city"] == "Pune"

    res = client.put(
        f"/suppliers/{sid}", headers=auth_headers, json={"city": "Mumbai", "phone": "+91 91000 00099"}
    )
    assert res.status_code == 200
    assert res.json()["city"] == "Mumbai"
    assert res.json()["phone"] == "+91 91000 00099"

    res = client.delete(f"/suppliers/{sid}", headers=auth_headers)
    assert res.status_code == 204


def test_supplier_list_pagination_and_validation(client, auth_headers):
    for i in range(5):
        client.post("/suppliers", headers=auth_headers, json=make_supplier(name=f"Supplier {i}", city=f"City {i}"))

    res = client.get("/suppliers", headers=auth_headers, params={"page": 1, "page_size": 3})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 5
    assert data["pages"] == 2
    assert len(data["items"]) == 3

    # Validation: empty name rejected.
    res = client.post("/suppliers", headers=auth_headers, json={"name": ""})
    assert res.status_code == 422

    # Auth required.
    res = client.get("/suppliers")
    assert res.status_code == 401
