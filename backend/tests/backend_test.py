"""Backend tests for Ocean Forensic API — global multi-region + auth extension."""
import os
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")


@pytest.fixture(scope="module")
def client():
    with requests.Session() as s:
        s.headers.update({"Content-Type": "application/json"})
        yield s


# ---------------- Health ----------------
def test_health(client):
    r = client.get(f"{BASE_URL}/api/")
    assert r.status_code == 200
    data = r.json()
    assert data["service"] == "Ocean Forensic API"
    assert data["status"] == "online"
    assert data["demo"] is True
    assert data.get("investigations", 0) >= 8


# ---------------- Auth ----------------
def test_login_success(client):
    r = client.post(f"{BASE_URL}/api/auth/login",
                    json={"email": "admin@oceanforensic.ai", "password": "Ocean@123"})
    assert r.status_code == 200
    d = r.json()
    assert d["token"]
    assert d["user"]["email"] == "admin@oceanforensic.ai"
    assert d["user"]["role"] == "analyst"


def test_login_invalid(client):
    r = client.post(f"{BASE_URL}/api/auth/login",
                    json={"email": "admin@oceanforensic.ai", "password": "wrong"})
    assert r.status_code == 401


def test_login_case_insensitive_email(client):
    r = client.post(f"{BASE_URL}/api/auth/login",
                    json={"email": "Admin@OceanForensic.AI", "password": "Ocean@123"})
    assert r.status_code == 200


# ---------------- Regions ----------------
def test_regions_list(client):
    r = client.get(f"{BASE_URL}/api/regions")
    assert r.status_code == 200
    regions = r.json()
    assert isinstance(regions, list)
    ids = {x["id"] for x in regions}
    assert len(regions) >= 14
    required = {"global", "bay_of_bengal", "gulf_of_mexico", "mediterranean",
                "pacific_ocean", "arctic_ocean", "southern_ocean"}
    assert required.issubset(ids)


def test_region_detail(client):
    r = client.get(f"{BASE_URL}/api/regions/gulf_of_mexico")
    assert r.status_code == 200
    assert r.json()["name"] == "Gulf of Mexico"


def test_region_detail_not_found(client):
    r = client.get(f"{BASE_URL}/api/regions/atlantis")
    assert r.status_code == 404


# ---------------- Spills ----------------
def test_spills_all(client):
    r = client.get(f"{BASE_URL}/api/spills")
    assert r.status_code == 200
    spills = r.json()
    assert len(spills) == 8
    for s in spills:
        assert "region" in s and "status" in s
    ids = {s["id"] for s in spills}
    assert "OF-2026-001" in ids and "OF-2026-003" in ids


def test_spills_filter_bay(client):
    r = client.get(f"{BASE_URL}/api/spills", params={"region": "bay_of_bengal"})
    assert r.status_code == 200
    spills = r.json()
    assert len(spills) == 1
    assert spills[0]["id"] == "OF-2026-001"


def test_spills_filter_gulf(client):
    r = client.get(f"{BASE_URL}/api/spills", params={"region": "gulf_of_mexico"})
    assert r.status_code == 200
    spills = r.json()
    assert len(spills) == 1
    assert spills[0]["region"] == "gulf_of_mexico"


# ---------------- Statistics ----------------
def test_statistics_global(client):
    r = client.get(f"{BASE_URL}/api/statistics", params={"region": "global"})
    assert r.status_code == 200
    d = r.json()
    assert d["active_spills"] == 8
    assert d["high_risk"] == 3
    assert d["vessels_analyzed"] == 56
    assert d["regions_monitored"] == 8


def test_statistics_gulf(client):
    r = client.get(f"{BASE_URL}/api/statistics", params={"region": "gulf_of_mexico"})
    assert r.status_code == 200
    d = r.json()
    assert d["active_spills"] == 1
    assert d["scope"] == "gulf_of_mexico"


# ---------------- Investigation (regression BAY) ----------------
def test_investigation_bay_regression(client):
    r = client.get(f"{BASE_URL}/api/investigation/OF-2026-001")
    assert r.status_code == 200
    p = r.json()
    assert p["demo"] is True
    assert p["spill"]["id"] == "OF-2026-001"
    assert p["spill"]["region"] == "bay_of_bengal"
    assert len(p["vessels"]) == 10
    assert len(p["timeline"]) == 6
    assert p["attribution"]["candidates"][0]["vessel"] == "MT Ocean Star"
    assert p["region"]["id"] == "bay_of_bengal"


def test_investigation_gulf(client):
    r = client.get(f"{BASE_URL}/api/investigation/OF-2026-003")
    assert r.status_code == 200
    p = r.json()
    assert p["spill"]["region"] == "gulf_of_mexico"
    assert len(p["vessels"]) >= 6
    assert all(v["region"] == "gulf_of_mexico" for v in p["vessels"])
    assert p["attribution"]["candidates"]
    assert p["attribution"]["candidates"][0]["rank"] == 1


def test_investigation_not_found(client):
    r = client.get(f"{BASE_URL}/api/investigation/UNKNOWN")
    assert r.status_code == 404


# ---------------- Drift ----------------
def test_drift_non_bay(client):
    r = client.post(f"{BASE_URL}/api/drift/reconstruct",
                    json={"spill_id": "OF-2026-005"})
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "complete"
    assert len(d["trajectory"]) == 9
    assert d["spill_id"] == "OF-2026-005"


# ---------------- Reports ----------------
def test_report_pdf_gulf(client):
    r = client.get(f"{BASE_URL}/api/reports/OF-2026-003/pdf")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content.startswith(b"%PDF-")


def test_report_pdf_unknown(client):
    r = client.get(f"{BASE_URL}/api/reports/UNKNOWN/pdf")
    assert r.status_code == 404


# ---------------- Search ----------------
def test_search_gulf(client):
    r = client.get(f"{BASE_URL}/api/search", params={"q": "gulf"})
    assert r.status_code == 200
    d = r.json()
    # Should match regions like Gulf of Mexico + spill region names
    assert len(d["regions"]) >= 1
    assert len(d["spills"]) >= 1


def test_search_empty(client):
    r = client.get(f"{BASE_URL}/api/search", params={"q": ""})
    assert r.status_code == 200
    d = r.json()
    assert d == {"regions": [], "spills": [], "vessels": []}


# ---------------- Vessels ----------------
def test_vessels_filter_gulf(client):
    r = client.get(f"{BASE_URL}/api/vessels", params={"region": "gulf_of_mexico"})
    assert r.status_code == 200
    vessels = r.json()
    assert len(vessels) >= 6
    assert all(v["region"] == "gulf_of_mexico" for v in vessels)


def test_vessels_all_count(client):
    r = client.get(f"{BASE_URL}/api/vessels")
    assert r.status_code == 200
    assert len(r.json()) == 56


# ---------------- Notes & Settings regression (arbitrary spill_id) ----------------
def test_notes_arbitrary_spill(client):
    r = client.post(f"{BASE_URL}/api/investigations/OF-2026-003/notes",
                    json={"target_type": "vessel", "target_id": "TEST_v1",
                          "text": "TEST note gulf", "status": "review"})
    assert r.status_code == 200
    assert r.json()["text"] == "TEST note gulf"
    got = client.get(f"{BASE_URL}/api/investigations/OF-2026-003/notes")
    assert got.status_code == 200
    assert any(n["target_id"] == "TEST_v1" for n in got.json())


def test_settings_arbitrary_spill(client):
    r = client.post(f"{BASE_URL}/api/investigations/OF-2026-005/settings",
                    json={"distance": 25, "temporal": 20, "trajectory": 20,
                          "drift": 15, "heading": 10, "behaviour": 10})
    assert r.status_code == 200
    got = client.get(f"{BASE_URL}/api/investigations/OF-2026-005/settings")
    assert got.status_code == 200
    assert got.json()["weights"]["distance"] == 25
