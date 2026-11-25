"""M4 photo identification gates (PHOTOUI task), AC-4 keyless path."""
from fastapi.testclient import TestClient

from rxdecode.api import create_app
from rxdecode.data import Dataset
from rxdecode.memory_client import RxMemoryClient
from rxdecode.photo import candidates_from_text, identify

DS = Dataset()
client = TestClient(create_app(dataset=DS, memory=RxMemoryClient(mode="mock")))

# Prepared strip set (Q3 default): OCR text as read from real strip prints.
STRIP_TEXTS = {
    "glycomet_gp1": "Glycomet-GP 1 Glimepiride 1mg Metformin 500mg USV",
    "janumet_50_1000": "JANUMET 50/1000 sitagliptin metformin MSD",
    "forxiga_10": "Forxiga 10 mg dapagliflozin AstraZeneca",
    "tenglyn_20": "Tenglyn 20 Teneligliptin Zydus",
    "lantus": "Lantus insulin glargine 100 units/ml Sanofi",
}


def test_prepared_strip_set_top_candidate():
    for expected_id, text in STRIP_TEXTS.items():
        cands = candidates_from_text(DS, text)
        assert cands, text
        assert cands[0]["id"] == expected_id, (text, cands)
        assert all(c["needs_confirmation"] for c in cands)


def test_identify_never_confirms_silently():
    out = identify(DS, ocr_text="Glycomet-GP 1")
    assert out["candidates"] and out["candidates"][0]["needs_confirmation"] is True


def test_identify_image_without_key_asks_for_text():
    out = identify(DS, image_bytes=b"\xff\xd8\xff fake jpeg")
    assert out["candidates"] == []
    assert "No guess was made" in out["message"]


def test_identify_endpoint():
    r = client.post("/v1/identify", json={"ocr_text": "Tenglyn 20 strip"}).json()
    assert r["candidates"] and r["candidates"][0]["id"] == "tenglyn_20"
    assert r["disclaimer"]
