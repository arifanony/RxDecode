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


# --- Gemini fallback tests (FR-26, GEMINI task) ---

class _ChatResp:
    """Fake httpx response for the chat path (raise_for_status included)."""

    def __init__(self, status_code, text=""):
        self.status_code = status_code
        self.text = text

    def raise_for_status(self):
        if self.status_code != 200:
            import httpx
            req = httpx.Request("POST", "https://example.invalid")
            resp = httpx.Response(self.status_code, request=req, text=self.text)
            raise httpx.HTTPStatusError(f"{self.status_code}", request=req, response=resp)

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": "Metformin is cleared by the kidneys. [gen_metformin]"}]}}]}


def _set_chat_keys(monkeypatch, primary="free-key", fallback=None):
    monkeypatch.setenv("GEMINI_API_KEY", primary)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    if fallback is None:
        monkeypatch.delenv("GEMINI_API_KEY_FALLBACK", raising=False)
        monkeypatch.delenv("GOOGLE_API_KEY_FALLBACK", raising=False)
    else:
        monkeypatch.setenv("GEMINI_API_KEY_FALLBACK", fallback)


def test_gemini_answer_falls_back_to_paid_key_on_429(monkeypatch):
    """FR-26: a 429 on the free key retries the chat call with the paid key."""
    from rxdecode.chat import _gemini_answer
    _set_chat_keys(monkeypatch, primary="free-key", fallback="paid-key")
    calls = []

    def fake_post(url, params=None, json=None, timeout=None, trust_env=None):
        calls.append(params["key"])
        if params["key"] == "free-key":
            return _ChatResp(429, '{"error": {"message": "quota exceeded"}}')
        return _ChatResp(200)

    monkeypatch.setattr("httpx.post", fake_post)
    out = _gemini_answer("How is metformin cleared?", [{"record_id": "gen_metformin",
                                                         "text": "Metformin is cleared by the kidneys.",
                                                         "source": "test"}])
    assert calls == ["free-key", "paid-key"]
    assert out is not None and "kidneys" in out


def test_gemini_answer_no_fallback_on_auth_error(monkeypatch):
    """FR-26: a 401 on the free key never triggers the paid fallback."""
    from rxdecode.chat import _gemini_answer
    _set_chat_keys(monkeypatch, primary="free-key", fallback="paid-key")
    calls = []

    def fake_post(url, params=None, json=None, timeout=None, trust_env=None):
        calls.append(params["key"])
        return _ChatResp(401, '{"error": {"message": "bad key"}}')

    monkeypatch.setattr("httpx.post", fake_post)
    out = _gemini_answer("How is metformin cleared?", [{"record_id": "gen_metformin",
                                                         "text": "x", "source": "test"}])
    assert calls == ["free-key"]
    assert out is None


def test_gemini_answer_429_without_fallback_returns_none(monkeypatch):
    """FR-26: with no fallback configured, a 429 returns None (keyless path)."""
    from rxdecode.chat import _gemini_answer
    _set_chat_keys(monkeypatch, primary="free-key", fallback=None)
    calls = []

    def fake_post(url, params=None, json=None, timeout=None, trust_env=None):
        calls.append(params["key"])
        return _ChatResp(429, '{"error": {"message": "quota exceeded"}}')

    monkeypatch.setattr("httpx.post", fake_post)
    out = _gemini_answer("How is metformin cleared?", [{"record_id": "gen_metformin",
                                                         "text": "x", "source": "test"}])
    assert calls == ["free-key"]
    assert out is None
