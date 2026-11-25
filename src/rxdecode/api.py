"""RxDecode /v1 API (M3, FR-15) + demo/UI serving (M4/M5).

Every clinical response carries the platform-rendered disclaimer (I5).
Per-day request caps enforce the NFR-2 budget discipline: when the cap
is hit the API fails visibly with 429 rather than silently overspending.
"""
from __future__ import annotations

import base64
import datetime as dt
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from .chat import ask, check_against_memory
from .checker import check
from .data import DISCLAIMER, Dataset, get_dataset
from .memory_client import RxMemoryClient
from .photo import identify
from .rag import HashEmbedder, RetrievalIndex, build_corpus, load_config

WEB_DIR = Path(__file__).resolve().parents[2] / "web"
DAILY_CAP = int(os.environ.get("RXDECODE_DAILY_CAP", "1000"))

DEMO_CASES = [
    {"id": "demo1", "title": "FDC + standalone duplication",
     "medicines": ["Glycomet-GP 1", "Amaryl 2mg"], "context": []},
    {"id": "demo2", "title": "Two DPP-4 FDCs",
     "medicines": ["Janumet 50/1000", "Galvus Met 50/1000"], "context": []},
    {"id": "demo3", "title": "Beta-blocker masking flag",
     "medicines": ["Glycomet-GP 1", "Betaloc 50"], "context": []},
]


class _DailyCounter:
    def __init__(self) -> None:
        self.day = dt.date.today()
        self.count = 0

    def hit(self) -> bool:
        today = dt.date.today()
        if today != self.day:
            self.day, self.count = today, 0
        self.count += 1
        return self.count <= DAILY_CAP


class CheckRequest(BaseModel):
    medicines: list[str] = Field(min_length=1, max_length=6)
    context: list[str] = []


class AskRequest(BaseModel):
    question: str
    user_id: str | None = None


class IdentifyRequest(BaseModel):
    ocr_text: str | None = None
    image_base64: str | None = None
    media_type: str = "image/jpeg"


class MemorySaveRequest(BaseModel):
    user_id: str
    medicines: list[str]


class MemoryCheckRequest(BaseModel):
    user_id: str
    new_medicine: str
    context: list[str] = []


class UserRequest(BaseModel):
    user_id: str


class ReportRequest(BaseModel):
    medicines: list[str] = Field(min_length=1, max_length=6)
    context: list[str] = []
    format: str = "json"


def create_app(dataset: Dataset | None = None,
               memory: RxMemoryClient | None = None) -> FastAPI:
    dataset = dataset or get_dataset()
    memory = memory or RxMemoryClient()
    corpus = build_corpus(dataset)
    index = RetrievalIndex(corpus, HashEmbedder())
    counter = _DailyCounter()
    cfg = load_config()

    app = FastAPI(title="RxDecode", version="0.1.0")
    app.state.dataset = dataset
    app.state.memory = memory

    @app.middleware("http")
    async def cap_middleware(request, call_next):
        if request.url.path.startswith("/v1/") and not counter.hit():
            return JSONResponse(
                {"detail": f"Daily request cap reached ({DAILY_CAP}); "
                           "failing visibly per NFR-2 budget discipline.",
                 "disclaimer": DISCLAIMER}, status_code=429)
        return await call_next(request)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok", "service": "rxdecode"}

    @app.get("/readyz")
    def readyz():
        return {"status": "ready", "counts": dataset.counts(),
                "memory": memory.status(),
                "retrieval_config": cfg,
                "embedder_in_process": HashEmbedder.name,
                "note": "In-process retrieval uses the offline hash embedder "
                        "unless sentence-transformers is installed; the shipped "
                        "config records the benchmarked winner (FR-22)."}

    @app.get("/v1/medicines")
    def medicines(q: str = Query(default="")):
        return {"results": dataset.search(q) if q else
                [{"kind": "generic", "id": g["id"], "name": g["name"],
                  "company": g["class_label"]}
                 for g in list(dataset.generics.values())[:50]],
                "disclaimer": DISCLAIMER}

    @app.get("/v1/medicines/{item_id}")
    def medicine_detail(item_id: str):
        rec = dataset.brands.get(item_id) or dataset.substance(item_id)
        if rec is None:
            raise HTTPException(404, f"No medicine with id {item_id} in the dataset")
        return {"medicine": rec, "disclaimer": DISCLAIMER}

    @app.post("/v1/check")
    def run_check(body: CheckRequest):
        return check(dataset, body.medicines, context=body.context)

    @app.post("/v1/identify")
    def run_identify(body: IdentifyRequest):
        image = None
        if body.image_base64:
            try:
                image = base64.b64decode(body.image_base64)
            except Exception:
                raise HTTPException(400, "image_base64 is not valid base64")
        return {**identify(dataset, ocr_text=body.ocr_text, image_bytes=image,
                            media_type=body.media_type),
                "disclaimer": DISCLAIMER}

    @app.post("/v1/ask")
    def run_ask(body: AskRequest):
        return ask(dataset, index, body.question)

    @app.get("/v1/demo")
    def demo():
        return {"cases": [{**case, "report": check(dataset, case["medicines"],
                                                    context=case["context"])}
                          for case in DEMO_CASES],
                "note": "Demo mode runs keyless from the local dataset (FR-14).",
                "disclaimer": DISCLAIMER}

    @app.post("/v1/report")
    def report(body: ReportRequest):
        rep = check(dataset, body.medicines, context=body.context)
        if body.format == "html":
            items = "".join(
                f"<li><b>{i['severity']}</b>: {i['a']} + {i['b']} — {i['mechanism']}</li>"
                for i in rep["interactions"])
            dups = "".join(f"<li>{d['detail']}</li>" for d in rep["duplications"])
            html = (f"<html><body><h1>RxDecode check report</h1>"
                    f"<p>Medicines: {', '.join(body.medicines)}</p>"
                    f"<h2>Interactions</h2><ul>{items or '<li>None found in dataset</li>'}</ul>"
                    f"<h2>Duplications</h2><ul>{dups or '<li>None</li>'}</ul>"
                    f"<p><i>{DISCLAIMER}</i></p></body></html>")
            return HTMLResponse(html)
        return rep

    # -- memory (FR-23/24) --
    @app.post("/v1/memory/medicines")
    def memory_save(body: MemorySaveRequest):
        return memory.save_medicine_list(body.user_id, body.medicines)

    @app.get("/v1/memory/medicines")
    def memory_recall(user_id: str):
        return memory.recall_medicine_list(user_id)

    @app.post("/v1/memory/check")
    def memory_check(body: MemoryCheckRequest):
        return check_against_memory(dataset, memory, body.user_id,
                                    body.new_medicine, context=body.context)

    @app.get("/v1/memory/export")
    def memory_export(user_id: str):
        return memory.export(user_id)

    @app.post("/v1/memory/forget")
    def memory_forget(body: UserRequest):
        return memory.forget(body.user_id)

    @app.get("/", response_class=HTMLResponse)
    def ui():
        page = WEB_DIR / "index.html"
        if page.exists():
            return page.read_text()
        return "<html><body><h1>RxDecode</h1><p>UI not built.</p></body></html>"

    return app


app = create_app()
