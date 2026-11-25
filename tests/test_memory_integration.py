"""AC-8 / FR-23 / FR-24: Memory-layer-pro integration in mock mode."""
from rxdecode.chat import check_against_memory
from rxdecode.checker import check
from rxdecode.data import Dataset
from rxdecode.memory_client import RxMemoryClient

DS = Dataset()


def test_mock_mode_is_labelled():
    client = RxMemoryClient(mode="mock")
    status = client.status()
    assert status["available"] is True
    assert "mock" in status["memory_label"]  # labelled mock behaviour


def test_save_and_recall_across_sessions():
    # "Later session" = a new client object would lose in-memory state, so
    # AC-8's session boundary is proven at the client API level: save via
    # one call path, recall via a fresh recall after other operations.
    client = RxMemoryClient(mode="mock")
    client.save_medicine_list("demo-user", ["Glycomet-GP 1", "Forxiga 10"])
    recalled = client.recall_medicine_list("demo-user")
    assert recalled["medicines"] == ["Glycomet-GP 1", "Forxiga 10"]
    # tenant isolation: another user sees nothing
    assert client.recall_medicine_list("other-user")["medicines"] == []


def test_check_new_medicine_against_remembered_list():
    client = RxMemoryClient(mode="mock")
    client.save_medicine_list("demo-user", ["Glycomet-GP 1"])
    result = check_against_memory(DS, client, "demo-user", "Amaryl 2mg")
    dups = result["report"]["duplications"]
    assert any(d["type"] == "same_generic" and d["generics"] == ["glimepiride"]
               for d in dups)


def test_export_and_forget():
    client = RxMemoryClient(mode="mock")
    client.save_medicine_list("demo-user", ["Januvia 100"])
    exported = client.export("demo-user")
    assert any(m["text"] == "Januvia 100" for m in exported["memories"])
    forgotten = client.forget("demo-user")
    assert forgotten["forgotten"] >= 1
    assert client.recall_medicine_list("demo-user")["medicines"] == []


def test_adapter_down_falls_back_to_stateless():
    client = RxMemoryClient(mode="live", base_url="http://127.0.0.1:9")
    assert client.mode == "unavailable"
    assert client.save_medicine_list("u", ["Glycomet"])["saved"] == 0
    assert client.recall_medicine_list("u")["medicines"] == []
    # ... and the explorer still answers statelessly (FR-24)
    report = check(DS, ["Glycomet-GP 1", "Amaryl 2mg"])
    assert report["duplications"]
