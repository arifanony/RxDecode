"""M3 API + chat gates (API + CHAT tasks), AC-5."""
from fastapi.testclient import TestClient

from rxdecode.api import create_app
from rxdecode.data import DISCLAIMER, Dataset
from rxdecode.memory_client import RxMemoryClient

client = TestClient(create_app(dataset=Dataset(), memory=RxMemoryClient(mode="mock")))


def test_health_and_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["counts"]["generics"] == 30


def test_search_and_detail():
    r = client.get("/v1/medicines", params={"q": "glycomet"}).json()
    assert any(x["name"].startswith("Glycomet") for x in r["results"])
    d = client.get("/v1/medicines/glycomet_gp1").json()
    assert d["medicine"]["brand"] == "Glycomet-GP 1"
    assert client.get("/v1/medicines/nope").status_code == 404


def test_check_endpoint_demo_case():
    r = client.post("/v1/check", json={"medicines": ["Glycomet-GP 1", "Amaryl 2mg"]}).json()
    assert any(d["type"] == "same_generic" and d["generics"] == ["glimepiride"]
               for d in r["duplications"])
    assert r["disclaimer"] == DISCLAIMER


def test_check_rejects_more_than_six():
    r = client.post("/v1/check", json={"medicines": ["Glycomet"] * 7})
    assert r.status_code == 422


def test_ask_grounded_with_citations():
    r = client.post("/v1/ask", json={"question": "How is metformin cleared from the body?"}).json()
    assert r["abstained"] is False
    assert r["citations"] and r["disclaimer"] == DISCLAIMER
    assert "kidney" in r["answer"].lower() or "urine" in r["answer"].lower()


def test_ask_abstains_out_of_scope():
    r = client.post("/v1/ask", json={"question": "What is the dose of methotrexate for rheumatoid arthritis?"}).json()
    assert r["abstained"] is True
    assert r["disclaimer"] == DISCLAIMER


def test_demo_mode_keyless():
    r = client.get("/v1/demo").json()
    assert len(r["cases"]) == 3
    assert r["cases"][0]["report"]["duplications"]


def test_report_export_html():
    r = client.post("/v1/report", json={"medicines": ["Janumet 50/1000", "Galvus Met 50/1000"],
                                        "format": "html"})
    assert "RxDecode check report" in r.text and DISCLAIMER in r.text


def test_memory_endpoints_roundtrip():
    client.post("/v1/memory/medicines", json={"user_id": "api-user",
                                               "medicines": ["Glycomet-GP 1"]})
    r = client.get("/v1/memory/medicines", params={"user_id": "api-user"}).json()
    assert r["medicines"] == ["Glycomet-GP 1"]
    chk = client.post("/v1/memory/check", json={"user_id": "api-user",
                                                "new_medicine": "Amaryl 2mg"}).json()
    assert chk["report"]["duplications"]
    exp = client.get("/v1/memory/export", params={"user_id": "api-user"}).json()
    assert exp["memories"]
    client.post("/v1/memory/forget", json={"user_id": "api-user"})
    assert client.get("/v1/memory/medicines",
                      params={"user_id": "api-user"}).json()["medicines"] == []


def test_ui_served():
    r = client.get("/")
    assert r.status_code == 200 and "RxDecode" in r.text
