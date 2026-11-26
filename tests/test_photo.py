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


def test_image_vision_failure_is_reported_not_mislabelled(monkeypatch):
    """Regression (2026-11-25): a failed Gemini call must not be reported
    as 'no key configured'; and the key must go in the x-goog-api-key
    header, not a ?key= query param."""
    import rxdecode.photo as photo
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    seen = {}
    class FakeResp:
        status_code = 402
        text = '{"error": {"message": "prepayment credits are depleted"}}'
    def fake_post(url, headers=None, json=None, timeout=None):
        seen["headers"] = headers
        seen["url"] = url
        return FakeResp()
    monkeypatch.setattr("httpx.post", fake_post)
    out = identify(DS, image_bytes=b"\xff\xd8\xff fake jpeg")
    assert out["candidates"] == []
    assert "402" in out["message"] and "No vision key" not in out["message"]
    assert seen["headers"] == {"x-goog-api-key": "test-key"}
    assert "key=" not in seen["url"]


# --- Gemini vision fallback tests (FR-26, GEMINI task) ---

class _VisionResp:
    """Fake httpx response for the vision path."""

    def __init__(self, status_code, text="", extracted="Glycomet-GP 1"):
        self.status_code = status_code
        self.text = text
        self._extracted = extracted

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": self._extracted}]}}]}


def _set_vision_keys(monkeypatch, primary="free-key", fallback=None):
    monkeypatch.setenv("GEMINI_API_KEY", primary)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    if fallback is None:
        monkeypatch.delenv("GEMINI_API_KEY_FALLBACK", raising=False)
        monkeypatch.delenv("GOOGLE_API_KEY_FALLBACK", raising=False)
    else:
        monkeypatch.setenv("GEMINI_API_KEY_FALLBACK", fallback)


def test_vision_falls_back_to_paid_key_on_429(monkeypatch):
    """FR-26: a 429 on the free key retries the vision call with the paid key."""
    _set_vision_keys(monkeypatch, primary="free-key", fallback="paid-key")
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["x-goog-api-key"])
        if headers["x-goog-api-key"] == "free-key":
            return _VisionResp(429, '{"error": {"message": "quota exceeded"}}')
        return _VisionResp(200)

    monkeypatch.setattr("httpx.post", fake_post)
    out = identify(DS, image_bytes=b"\xff\xd8\xff fake jpeg")
    assert calls == ["free-key", "paid-key"]
    assert out["candidates"] and out["candidates"][0]["id"] == "glycomet_gp1"
    assert out["source"] == "gemini_vision"


def test_vision_no_fallback_on_auth_error(monkeypatch):
    """FR-26: a 401 never triggers the fallback key."""
    _set_vision_keys(monkeypatch, primary="free-key", fallback="paid-key")
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["x-goog-api-key"])
        return _VisionResp(401, '{"error": {"message": "bad key"}}')

    monkeypatch.setattr("httpx.post", fake_post)
    out = identify(DS, image_bytes=b"\xff\xd8\xff fake jpeg")
    assert calls == ["free-key"]
    assert out["candidates"] == []
    assert "401" in out["message"]


def test_vision_fallback_identical_to_primary_ignored(monkeypatch):
    """FR-26: a fallback key identical to the primary is never tried twice."""
    _set_vision_keys(monkeypatch, primary="same-key", fallback="same-key")
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["x-goog-api-key"])
        return _VisionResp(429, '{"error": {"message": "quota exceeded"}}')

    monkeypatch.setattr("httpx.post", fake_post)
    out = identify(DS, image_bytes=b"\xff\xd8\xff fake jpeg")
    assert calls == ["same-key"]
    assert out["candidates"] == []
    assert "429" in out["message"]
