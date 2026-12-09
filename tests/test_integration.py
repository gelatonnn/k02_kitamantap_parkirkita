import sys
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from test_api import api

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integration-service"))
from adapters import Settings
import cache
from main import create_app


def integration(settings=None, handler=None):
    transport = httpx.MockTransport(handler) if handler else None
    return TestClient(create_app(settings or Settings(), transport=transport))


def test_mock_destination_with_actual_parkirkita_api(api):
    def forward_parking(request):
        assert request.url.path == "/api/public/parking/nearby"
        assert dict(request.url.params) == {"lat": "-6.8915", "lon": "107.6107", "radius_km": "1.5"}
        response = api.get(request.url.path, params=request.url.params, headers=request.headers)
        assert response.status_code == 200
        return httpx.Response(response.status_code, json=response.json())

    with integration(Settings(parkirkita_api_key="unit-test-key"), forward_parking) as client:
        branches = client.get("/integration/branches?q=GANESHA").json()
        assert branches["source"] == "mock"
        assert [branch["id"] for branch in branches["data"]] == ["mock-ganesha"]
        assert client.get("/integration/branches?q=surabaya").json()["data"] == []
        detail = client.get("/integration/branches/mock-ganesha?radius_km=1.5").json()
        assert detail["branch"]["source"] == "mock"
        assert detail["reviews"]["source"] == "mock"
        assert detail["reviews"]["data"]["demo_data"] is True
        assert detail["reviews"]["data"]["rating"] == 4.8
        assert [entry["rating"] for entry in detail["reviews"]["data"]["items"]] == [5, 4.6]
        assert detail["parking"]["source"] == "live"
        catalog = detail["parking"]["data"]
        assert catalog["demo_data"] is True
        distances = [item["distance_km"] for item in catalog["items"]]
        assert distances and distances == sorted(distances) and max(distances) <= 1.5
        assert "occupancy" in catalog["items"][0]


def test_live_adapters_use_configured_contract_and_isolated_credentials():
    settings = Settings(
        jalurbelajar_mode="live", jalurbelajar_branches_path="/offices",
        jalurbelajar_branch_path="/offices/{id}", jalurbelajar_list_field="items",
        jalurbelajar_detail_field="item", jalurbelajar_api_key="test-jalur",
        spillspot_rating_divisor=1, spillspot_api_key="test-spill",
        parkirkita_api_key="test-parking",
    )
    branch = {"id": 42, "nama": "Bandung", "lat": -6.9, "lng": 107.6, "place_id": "here"}

    def upstream(request):
        path = request.url.path
        expected_key, payload = {
            "/api/offices": ("test-jalur", {"items": [branch]}),
            "/api/offices/42": ("test-jalur", {"item": branch}),
            "/api/review/here": ("test-spill", {"rating": 4.8, "jumlah": 2, "konten": []}),
            "/api/public/parking/nearby": ("test-parking", {"total": 0, "items": [], "demo_data": True}),
        }[path]
        assert request.headers["X-API-Key"] == expected_key
        return httpx.Response(200, json=payload)

    with integration(settings, upstream) as client:
        branches = client.get("/integration/branches").json()
        assert branches["source"] == "live"
        assert branches["data"][0]["id"] == "42"
        detail = client.get("/integration/branches/42").json()
        assert detail["reviews"]["data"]["rating"] == 4.8
        assert detail["parking"]["data"]["items"] == []


def test_sample_reviews_call_spillspot_while_branches_remain_mock():
    def upstream(request):
        assert request.url.host == "spillspot.alsy.online"
        assert request.url.path == "/api/review/test"
        assert "X-API-Key" not in request.headers
        return httpx.Response(200, json={
            "rating": 48, "jumlah": 1, "konten": [
                {"nama": "Contoh", "judul": "Oke", "deskripsi": "Ulasan uji", "rating": 50}
            ],
        })

    with integration(Settings(spillspot_mode="sample"), upstream) as client:
        detail = client.get("/integration/branches/mock-ganesha").json()
        assert detail["branch"]["source"] == "mock"
        reviews = detail["reviews"]
        assert reviews["source"] == "live"
        assert reviews["data"]["demo_data"] is True
        assert reviews["data"]["rating"] == 4.8
        assert reviews["data"]["items"][0]["name"] == "Contoh"
        dago = client.get("/integration/branches/mock-dago").json()
        assert dago["reviews"]["reason"] == "missing_place_id"


def test_live_demo_branches_use_coordinates_without_spillspot_place_id():
    settings = Settings(
        jalurbelajar_mode="live", jalurbelajar_list_field="items",
        spillspot_mode="sample", parkirkita_mode="public",
    )
    branch = {
        "id": 1, "name": "Cabang Demo Ganesha", "latitude": -6.8915,
        "longitude": 107.6107, "data_source": "demo", "booking_available": False,
    }

    def upstream(request):
        assert "X-API-Key" not in request.headers
        path = request.url.path
        if path == "/api/parking":
            assert request.url.params["lat"] == "-6.8915"
            assert request.url.params["lon"] == "107.6107"
        payload = {
            "/api/branches": {"items": [branch], "total": 1, "demo_data": True},
            "/api/branches/1": branch,
            "/api/review/test": {"rating": 48, "jumlah": 0, "konten": []},
            "/api/parking": {"items": [], "total": 0, "demo_data": True},
        }[path]
        return httpx.Response(200, json=payload)

    with integration(settings, upstream) as client:
        result = client.get("/integration/branches?q=Ganesha").json()
        assert result["source"] == "live"
        assert result["data"][0]["id"] == "1"
        detail = client.get("/integration/branches/1").json()
        assert detail["branch"]["data"]["booking_available"] is False
        assert detail["branch"]["data"]["data_source"] == "demo"
        assert detail["branch"]["data"]["place_id"] is None
        assert detail["reviews"]["source"] == detail["parking"]["source"] == "live"
        assert detail["reviews"]["data"]["demo_data"] is True


def test_mapped_branch_uses_spillspot_identifier_from_place_catalog():
    settings = Settings(jalurbelajar_mode="live", spillspot_mode="mapped")
    branch = {"id": 1, "name": "Cabang Demo", "lat": -6.8915, "lon": 107.6107}
    requests = []

    def upstream(request):
        path = request.url.path
        requests.append(path)
        return httpx.Response(200, json={
            "/api/branches/1": branch,
            "/api/places": {"items": [
                {"branch_id": 2, "spillspot_place_id": "other"},
                {"branch_id": 1, "spillspot_place_id": "mapped-1", "data_source": "demo"},
            ]},
            "/api/review/mapped-1": {"rating": 48, "jumlah": 0, "konten": []},
        }[path])

    with integration(settings, upstream) as client:
        reviews = client.get("/integration/branches/1").json()["reviews"]
        assert requests == ["/api/branches/1", "/api/places", "/api/review/mapped-1"]
        assert reviews["data"]["provider_place_id"] == "mapped-1"
        assert reviews["data"]["demo_data"] is True
        assert reviews["stale"] is False


def test_last_successful_responses_are_labelled_and_expire(monkeypatch):
    current = 100.0
    offline = False
    branch = {"id": "1", "name": "Bandung", "lat": -6.9, "lon": 107.6, "place_id": "here"}
    monkeypatch.setattr(cache, "monotonic", lambda: current)
    settings = Settings(jalurbelajar_mode="live", parkirkita_mode="public", stale_cache_seconds=30)

    def upstream(request):
        if offline:
            return httpx.Response(503)
        return httpx.Response(200, json={
            "/api/branches": [branch],
            "/api/branches/1": branch,
            "/api/review/here": {"rating": 48, "jumlah": 0, "konten": []},
            "/api/parking": {"items": [], "total": 0, "demo_data": True},
        }[request.url.path])

    with integration(settings, upstream) as client:
        assert client.get("/integration/branches").json()["stale"] is False
        assert client.get("/integration/branches/1").json()["parking"]["stale"] is False
        offline = True
        current += 20
        assert client.get("/integration/branches").json()["stale"] is True
        cached = client.get("/integration/branches/1").json()
        assert all(cached[key]["stale"] for key in ("branch", "reviews", "parking"))
        different_radius = client.get("/integration/branches/1?radius_km=0.5").json()
        assert different_radius["parking"]["reason"] == "upstream_unavailable"
        current += 11
        assert client.get("/integration/branches").status_code == 502
        assert client.get("/integration/branches/1").status_code == 502


def test_public_parking_mode_works_without_a_partner_key(api):
    def forward_catalog(request):
        assert request.url.path == "/api/parking"
        assert "X-API-Key" not in request.headers
        assert dict(request.url.params) == {"lat": "-6.8915", "lon": "107.6107", "radius_km": "1.5"}
        response = api.get(request.url.path, params=request.url.params)
        assert response.status_code == 200
        return httpx.Response(200, json=response.json())

    with integration(Settings(parkirkita_mode="public"), forward_catalog) as client:
        detail = client.get("/integration/branches/mock-ganesha?radius_km=1.5").json()
        parking = detail["parking"]
        assert parking["source"] == "live"
        assert parking["data"]["demo_data"] is True
        assert parking["data"]["total"] == 3


def test_missing_data_and_invalid_inputs_do_not_call_upstreams():
    def no_upstream(request):
        raise AssertionError(f"Unexpected request to {request.url}")

    with integration(handler=no_upstream) as client:
        detail = client.get("/integration/branches/mock-dago").json()
        assert detail["reviews"]["reason"] == "missing_place_id"
        assert detail["parking"]["reason"] == "not_configured"
        assert detail["parking"]["data"] is None
        assert client.get("/integration/branches/missing").status_code == 404
        assert client.get("/integration/branches/mock-dago?radius_km=21").status_code == 422


def test_live_failures_return_partial_results_and_surface_missing_contract():
    settings = Settings(jalurbelajar_mode="live", parkirkita_api_key="test-parking")

    def upstream(request):
        match request.url.path:
            case "/api/branches/one":
                return httpx.Response(200, json={
                    "id": "one", "name": "Bandung", "lat": -6.9,
                    "lon": 107.6, "place_id": "here",
                })
            case "/api/review/here":
                raise httpx.ReadTimeout("unavailable", request=request)
            case "/api/public/parking/nearby":
                return httpx.Response(200, json={"items": "invalid"})
            case _:
                return httpx.Response(404)

    with integration(settings, upstream) as client:
        response = client.get("/integration/branches/one")
        assert response.status_code == 200
        detail = response.json()
        assert detail["branch"]["data"]["name"] == "Bandung"
        assert detail["reviews"]["reason"] == "upstream_unavailable"
        assert detail["parking"]["reason"] == "upstream_unavailable"
        assert client.get("/integration/branches").status_code == 502
        assert client.get("/integration/branches/missing").status_code == 404
