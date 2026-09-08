"""Backend tests for Ocean Forensic 7-component scoring + MAERSK KIERA real case upgrade."""
import os
import pytest
import requests
from pathlib import Path

# Load frontend/.env explicitly for REACT_APP_BACKEND_URL
_env = Path("/app/frontend/.env")
if _env.exists():
    for line in _env.read_text().splitlines():
        if line.startswith("REACT_APP_BACKEND_URL="):
            os.environ.setdefault("REACT_APP_BACKEND_URL", line.split("=", 1)[1].strip())

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")

SCORE_KEYS = ["spatial_score", "temporal_score", "trajectory_score",
              "drift_score", "heading_score", "behaviour_score", "ais_continuity_score"]
WEIGHT_KEYS = ["spatial", "temporal", "trajectory", "drift", "heading", "behaviour", "ais_continuity"]


@pytest.fixture(scope="module")
def s():
    return requests.Session()


# ---------------- /api/cases ----------------
def test_cases_endpoint_real_and_simulated(s):
    r = s.get(f"{BASE_URL}/api/cases")
    assert r.status_code == 200
    data = r.json()
    assert "real" in data and "simulated" in data
    real_ids = [x["id"] for x in data["real"]]
    sim_ids = [x["id"] for x in data["simulated"]]
    assert "MK-2012" in real_ids
    assert "OF-2026-001" in sim_ids
    # 8 simulated (OF-2026-001..008)
    assert len([i for i in sim_ids if i.startswith("OF-2026-")]) == 8


# ---------------- /api/spills ----------------
def test_spills_includes_mk2012_plus_8_simulated(s):
    r = s.get(f"{BASE_URL}/api/spills")
    assert r.status_code == 200
    items = r.json()
    ids = [x["id"] for x in items]
    assert "MK-2012" in ids
    of = [i for i in ids if i.startswith("OF-2026-")]
    assert len(of) == 8
    assert len(items) == 9
    mk = next(x for x in items if x["id"] == "MK-2012")
    assert mk["case_type"] == "real"


# ---------------- /api/investigation/MK-2012 ----------------
@pytest.fixture(scope="module")
def mk_inv(s):
    r = s.get(f"{BASE_URL}/api/investigation/MK-2012")
    assert r.status_code == 200
    return r.json()


def test_mk_investigation_metadata(mk_inv):
    spill = mk_inv["spill"]
    assert spill["case_type"] == "real"
    assert len(spill.get("verified_facts", [])) >= 5
    layers = spill.get("data_layers") or {}
    assert layers.get("sar") == "real"
    assert layers.get("ais") == "real"
    assert layers.get("wind") == "simulated"
    assert layers.get("current") == "simulated"
    win = spill.get("spill_window") or {}
    assert win.get("start") and win.get("end")
    assert len(mk_inv["timeline"]) == 5


def test_mk_top_candidate_and_evidence(mk_inv):
    cands = mk_inv["attribution"]["candidates"]
    assert cands, "expected at least one accepted candidate"
    top = cands[0]
    assert top["vessel"] == "Maersk Kiera"
    assert isinstance(top.get("supporting_evidence"), list) and len(top["supporting_evidence"]) >= 1
    assert isinstance(top.get("contradicting_evidence"), list)


def test_mk_rejected_populated(mk_inv):
    rej = mk_inv["attribution"]["rejected"]
    assert len(rej) >= 3
    for r in rej:
        assert isinstance(r.get("rejection_reason"), str) and r["rejection_reason"]


def test_mk_candidates_have_7_score_fields(mk_inv):
    all_c = mk_inv["attribution"]["candidates"] + mk_inv["attribution"]["rejected"]
    assert all_c
    for c in all_c:
        for k in SCORE_KEYS:
            assert k in c, f"missing {k} in candidate {c.get('vessel')}"


# ---------------- /api/reports/MK-2012/pdf ----------------
def test_mk_pdf(s):
    r = s.get(f"{BASE_URL}/api/reports/MK-2012/pdf")
    assert r.status_code == 200
    assert r.headers.get("content-type", "").startswith("application/pdf")
    assert r.content[:4] == b"%PDF"


# ---------------- Settings persistence with 7-component weights ----------------
def test_settings_persist_7_components(s):
    payload = {"spatial": 25, "temporal": 20, "trajectory": 20,
               "drift": 15, "heading": 8, "behaviour": 7, "ais_continuity": 5}
    r = s.post(f"{BASE_URL}/api/investigations/MK-2012/settings", json=payload)
    assert r.status_code == 200
    saved = r.json()["weights"]
    for k in WEIGHT_KEYS:
        assert k in saved
        assert saved[k] == payload[k]
    # GET returns same
    r2 = s.get(f"{BASE_URL}/api/investigations/MK-2012/settings")
    assert r2.status_code == 200
    got = r2.json()["weights"]
    for k in WEIGHT_KEYS:
        assert got[k] == payload[k]


def test_settings_legacy_distance_alias(s):
    # spatial omitted -> defaults to 20 -> distance should override
    payload = {"distance": 30, "temporal": 20, "trajectory": 20,
               "drift": 15, "heading": 10, "behaviour": 10, "ais_continuity": 5}
    r = s.post(f"{BASE_URL}/api/investigations/OF-2026-002/settings", json=payload)
    assert r.status_code == 200
    saved = r.json()["weights"]
    assert saved.get("spatial") == 30
    assert "distance" not in saved


# ---------------- Regression: OF-2026-001 unchanged ----------------
def test_regression_bay_of_bengal(s):
    r = s.get(f"{BASE_URL}/api/investigation/OF-2026-001")
    assert r.status_code == 200
    d = r.json()
    assert d["spill"]["case_type"] == "simulated"
    assert d["attribution"]["candidates"][0]["vessel"] == "MT Ocean Star"
    tl = d["timeline"]
    assert len(tl) == 6
    times = [e["time"] for e in tl]
    assert "06:40 UTC" in times


def test_regression_statistics(s):
    r = s.get(f"{BASE_URL}/api/statistics")
    assert r.status_code == 200
    d = r.json()
    # MK-2012 + 8 OF simulated = 9
    assert d["active_spills"] == 9


def test_regression_login(s):
    r = s.post(f"{BASE_URL}/api/auth/login",
               json={"email": "admin@oceanforensic.ai", "password": "Ocean@123"})
    assert r.status_code == 200
    assert r.json().get("token")


def test_regression_search_maersk(s):
    r = s.get(f"{BASE_URL}/api/search", params={"q": "maersk"})
    assert r.status_code == 200
    d = r.json()
    vessel_names = [v["name"] for v in d["vessels"]]
    assert "Maersk Kiera" in vessel_names
    # Spill search matches by id/region_name/status; MK-2012 region_name contains no 'maersk',
    # but let's check if spill list includes it via any means -- if not, at least vessel side is fine.
    # Requirement says search returns MK-2012 spill; check spill list
    spill_ids = [x["id"] for x in d["spills"]]
    assert "MK-2012" in spill_ids
