import os
import requests
import re
import zlib
import base64

import pytest


BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")


@pytest.fixture(scope="module")
def client():
    with requests.Session() as session:
        session.headers.update({"Content-Type": "application/json"})
        yield session


def test_health(client):
    response = client.get(f"{BASE_URL}/api/")
    assert response.status_code == 200
    assert response.json() == {"service": "Ocean Forensic API", "status": "online", "demo": True}


def test_investigation_has_complete_demo_payload(client):
    response = client.get(f"{BASE_URL}/api/investigation/OF-2026-001")
    assert response.status_code == 200
    payload = response.json()
    assert payload["demo"] is True
    assert len(payload["vessels"]) == 10
    assert len(payload["timeline"]) == 6
    assert payload["spill"]["id"] == "OF-2026-001"
    assert payload["attribution"]["candidates"][0]["vessel"] == "MT Ocean Star"
    assert payload["saved_at"]
    assert isinstance(payload["notes"], list)


def test_notes_persist_for_vessel_and_timeline(client):
    vessel_note = client.post(
        f"{BASE_URL}/api/investigations/OF-2026-001/notes",
        json={"target_type": "vessel", "target_id": "636019842", "text": "TEST retain vessel", "status": "retain"},
    )
    assert vessel_note.status_code == 200
    assert vessel_note.json()["status"] == "retain"
    event_note = client.post(
        f"{BASE_URL}/api/investigations/OF-2026-001/notes",
        json={"target_type": "timeline", "target_id": "06:40 UTC", "text": "TEST timeline annotation", "status": "review"},
    )
    assert event_note.status_code == 200
    notes = client.get(f"{BASE_URL}/api/investigations/OF-2026-001/notes")
    assert notes.status_code == 200
    by_key = {(n["target_type"], n["target_id"]): n for n in notes.json()}
    assert by_key[("vessel", "636019842")]["text"] == "TEST retain vessel"
    assert by_key[("timeline", "06:40 UTC")]["text"] == "TEST timeline annotation"


def test_spill_detection_returns_processed_demo_scene(client):
    response = client.post(f"{BASE_URL}/api/spills/detect")
    assert response.status_code == 200
    payload = response.json()
    assert payload["processed"] is True
    assert payload["source"] == "demo_sentinel_1_scene"
    assert payload["filename"]


def test_drift_reconstruction_returns_complete_model(client):
    response = client.post(f"{BASE_URL}/api/drift/reconstruct", json={"spill_id": "OF-2026-001"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "complete"
    assert payload["confidence"] == 82
    assert len(payload["trajectory"]) == 9
    assert payload["source_zone"]["latitude"] == 12.91


def test_vessels_and_detail_persist_expected_identity(client):
    response = client.get(f"{BASE_URL}/api/vessels")
    assert response.status_code == 200
    vessels = response.json()
    assert len(vessels) == 10
    vessel_id = vessels[0]["id"]
    detail = client.get(f"{BASE_URL}/api/vessels/{vessel_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "MT Ocean Star"
    assert len(client.get(f"{BASE_URL}/api/vessels/{vessel_id}/trajectory").json()) == 9


def test_attribution_is_ranked_and_explainable(client):
    response = client.post(f"{BASE_URL}/api/attribution/analyze", json={})
    assert response.status_code == 200
    payload = response.json()
    candidates = payload["candidates"]
    assert len(candidates) == 10
    assert [candidate["rank"] for candidate in candidates] == list(range(1, 11))
    assert candidates[0]["vessel"] == "MT Ocean Star"
    assert candidates[0]["explanation"]
    assert payload["confidence"] == candidates[0]["overall_score"]


def test_timeline_and_report_include_disclaimer(client):
    timeline = client.get(f"{BASE_URL}/api/evidence/timeline")
    assert timeline.status_code == 200
    assert len(timeline.json()) == 6
    report = client.post(f"{BASE_URL}/api/reports/generate")
    assert report.status_code == 200
    payload = report.json()
    assert payload["top_candidate"] == "MT Ocean Star"
    assert "not be treated as definitive proof" in payload["disclaimer"]


def test_pdf_report_is_downloadable_and_contains_report_sections(client):
    response = client.get(f"{BASE_URL}/api/reports/OF-2026-001/pdf")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert "attachment" in response.headers.get("content-disposition", "")
    assert "ocean-forensic-report.pdf" in response.headers.get("content-disposition", "")
    assert response.content.startswith(b"%PDF-")
    # ReportLab text is encoded in the PDF stream; section labels provide a lightweight contract check.
    streams = []
    for match in re.finditer(rb"stream\r?\n(.*?)~>endstream", response.content, re.S):
        try:
            encoded = match.group(1).strip()
            encoded = base64.a85decode(encoded, adobe=False)
            streams.append(zlib.decompress(encoded))
        except zlib.error:
            continue
    body = b"\n".join(streams)
    for marker in (b"OCEAN FORENSIC", b"MAP SNAPSHOT", b"Candidate ranking"):
        assert marker in body