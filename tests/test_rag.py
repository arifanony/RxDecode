"""M3R corpus + retrieval mechanics (RAG task), using the offline embedder."""
import json
from pathlib import Path

from rxdecode.data import Dataset
from rxdecode.rag import HashEmbedder, RetrievalIndex, build_corpus, load_config

DS = Dataset()
CORPUS = build_corpus(DS)
INDEX = RetrievalIndex(CORPUS, HashEmbedder())


def test_corpus_built_from_records():
    kinds = {c["kind"] for c in CORPUS}
    assert {"generic", "brand", "drug_drug"} <= kinds
    assert len(CORPUS) >= 600
    for c in CORPUS:
        assert c["source"] and c["record_id"]  # FR-18 traceability


def test_lexical_search_finds_brand():
    hits = INDEX.search("What is in Glycomet-GP?", mode="lexical", top_k=5)
    assert any(h["id"].startswith("brand_glycomet_gp") for h in hits)


def test_hybrid_search_returns_relevant_chunk():
    hits = INDEX.search("Does alcohol interact with metformin?", mode="hybrid", top_k=5)
    assert any(h["id"] == "rec_cur_met_alc" for h in hits)


def test_vector_search_runs():
    hits = INDEX.search("side effects of dapagliflozin", mode="vector", top_k=5)
    assert hits and all("score" in h for h in hits)


def test_retrieval_eval_set_wellformed():
    ev = json.loads((Path(__file__).parent.parent / "evaluation" / "retrieval_eval.json").read_text())
    chunk_ids = {c["id"] for c in CORPUS}
    assert len(ev["queries"]) >= 20
    for q in ev["queries"]:
        assert q["relevant"] and all(r in chunk_ids for r in q["relevant"]), q


def test_config_loads():
    cfg = load_config()
    assert "embedding_model" in cfg and "mode" in cfg
