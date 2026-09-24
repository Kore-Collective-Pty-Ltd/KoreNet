import os

from flask import Flask

os.environ.setdefault("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")

from app import app, search_live_routes


def test_search_indexes_only_real_navigable_get_routes():
    test_app = Flask(__name__)

    @test_app.get("/command-center")
    def command_center():
        return "ok"

    @test_app.get("/api/ai/memory/search")
    def memory_search():
        return {}

    @test_app.get("/api/items/<item_id>")
    def item(item_id):
        return item_id

    @test_app.post("/api/ai/execute")
    def execute():
        return {}

    results = search_live_routes(test_app, "search", 10)

    assert [result["href"] for result in results] == ["/api/ai/memory/search"]
    assert results[0]["group"] == "APIs"
    assert search_live_routes(test_app, "execute", 10) == []
    assert search_live_routes(test_app, "items", 10) == []


def test_benjii_search_endpoint_uses_live_application_routes():
    app.config["TESTING"] = True
    client = app.test_client()
    with client.session_transaction() as session:
        session["user"] = {
            "sub": "test-operator",
            "email": "operator@korenet.cloud",
            "auth_method": "session",
        }
    response = client.get("/api/portal/search?q=memory&limit=8")

    assert response.status_code == 200
    body = response.get_json()
    assert any(
        result["href"] == "/api/ai/memory/search"
        for result in body["results"]
    )