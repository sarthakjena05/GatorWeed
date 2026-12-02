from app import app


def test_index_and_traits_served():
    c = app.test_client()
    assert c.get("/").status_code == 200
    body = c.get("/api/traits").get_json()
    assert len(body["traits"]) == 12
    for t in body["traits"]:
        has_unknown = t["allowed_values"][-1]["value"] == "unknown"
        assert has_unknown == t["allow_unknown"]
