"""AC-7: the benchmark report and shipped config exist and are consistent."""
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_benchmark_report_exists_with_numbers():
    report = (ROOT / "docs" / "retrieval-benchmark.md").read_text()
    assert "Hit@1" in report and "MRR" in report
    results = json.loads((ROOT / "evaluation" / "benchmark_results.json").read_text())
    assert results["queries"] >= 20 and results["corpus_chunks"] >= 600
    measured = [m for m in results["models"].values() if "vector" in m]
    assert measured, "at least one embedding model must have been measured"


def test_shipped_config_recorded():
    cfg = json.loads((ROOT / "evaluation" / "retrieval_config.json").read_text())
    assert cfg["mode"] in {"vector", "hybrid"}
    assert isinstance(cfg["reranker"], bool)
    assert cfg["embedding_model"]
