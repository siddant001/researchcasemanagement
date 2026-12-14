"""Health endpoint works with a live database."""
from django.test import Client


def test_health_ok(db):
    response = Client().get("/health/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "ok"


def test_health_rejects_post(db):
    response = Client().post("/health/")
    assert response.status_code == 405
