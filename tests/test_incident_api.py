
import pytest

BASE_URL = "/api/v1/incidents"

INCIDENT_DATA = {
    "incident_id": 1,
    "title": "Database outage",
    "severity": "P1"
}


def test_health_check(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_create_incident(client):

    response = client.post(
        BASE_URL, json=INCIDENT_DATA
    )

    assert response.status_code == 201
    assert response.json()["id"] == 1
    assert response.json()["status"] == "OPEN"


def test_get_incident(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.get(f"{BASE_URL}/1")

    assert response.status_code == 200
    assert response.json()["title"] == "Database outage"


def test_get_all_incidents(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.get(BASE_URL)

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_update_incident(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.patch(
        f"{BASE_URL}/1",
        json={"status": "RESOLVED"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "RESOLVED"


def test_delete_incident(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.delete(f"{BASE_URL}/1")

    assert response.status_code == 204
    assert response.content == b""

    response = client.get(f"{BASE_URL}/1")

    assert response.status_code == 404


def test_incident_not_found(client):

    response = client.get(f"{BASE_URL}/999")

    assert response.status_code == 404

    assert response.json()["error"]["code"] == (
        "INCIDENT_NOT_FOUND"
    )


def test_duplicate_incident(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.post(
        BASE_URL, json=INCIDENT_DATA
    )

    assert response.status_code == 409

    assert response.json()["error"]["code"] == (
        "DUPLICATE_INCIDENT"
    )


@pytest.mark.parametrize(
    "payload",
    [
        {"incident_id": -1},
        {"title": ""},
        {"severity": "P5"}
    ]
)
def test_invalid_incident(client, payload):

    data = {**INCIDENT_DATA, **payload}

    response = client.post(BASE_URL, json=data)

    assert response.status_code == 422


def test_analyze_incident(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.post(
        f"{BASE_URL}/1/analyze"
    )

    assert response.status_code == 200

    assert response.json()["summary"] == (
        "Mock asynchronous analysis"
    )


def test_analyze_all_incidents(client):

    client.post(BASE_URL, json=INCIDENT_DATA)

    response = client.post(
        "/api/v1/analysis/incidents"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
