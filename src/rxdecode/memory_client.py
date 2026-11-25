"""Memory-layer-pro integration (M3M, FR-23/FR-24).

RxDecode's memory client with three modes:
  - "mock": Memory-layer-pro's own labelled mock backend
    (InMemoryStore + fake embeddings from ~/workspace/Memory-layer-pro/
    mock_backend.py) — the dev/demo mode, clearly labelled in every
    response, exactly as MLP labels it.
  - "live": HTTP against a deployed MLP /v1 API (base URL + API key
    from the environment only).
  - "unavailable": the adapter cannot be reached — the explorer keeps
    answering statelessly and says memory is unavailable (FR-24).

A user's medicine list is stored as one memory per medicine with
category "medicine_list"; check reports as category "check_report".
Tenant scoping is inherited from MLP: user ids are prefixed with the
"rxdecode" tenant scope, as MLP's API does server-side in live mode.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

MLP_DIR = Path(os.environ.get("MEMORY_LAYER_PRO_DIR",
                              Path.home() / "workspace" / "Memory-layer-pro"))
TENANT_PREFIX = "rxdecode"
LIST_CATEGORY = "medicine_list"
REPORT_CATEGORY = "check_report"


def _scoped(user_id: str) -> str:
    return f"{TENANT_PREFIX}:{user_id}"


def _load_mlp_mock():
    """Import MLP's mock_backend.py by path (no package install needed).

    MLP's modules import each other by bare name, so its directory goes
    on sys.path first — the same way MLP's own app runs it.
    """
    import sys
    if str(MLP_DIR) not in sys.path:
        sys.path.insert(0, str(MLP_DIR))
    spec = importlib.util.spec_from_file_location(
        "mlp_mock_backend", MLP_DIR / "mock_backend.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RxMemoryClient:
    def __init__(self, mode: str | None = None, base_url: str | None = None,
                 api_key: str | None = None):
        self.requested_mode = mode or os.environ.get("RXDECODE_MEMORY_MODE", "mock")
        self.base_url = base_url or os.environ.get("MEMORY_LAYER_URL", "")
        self.api_key = api_key or os.environ.get("MEMORY_LAYER_API_KEY", "")
        self._store = None
        self._fake_embed = None
        self.mode = "unavailable"
        if self.requested_mode == "mock":
            try:
                mlp = _load_mlp_mock()
                self._store = mlp.InMemoryStore()
                self._fake_embed = mlp.fake_embed
                self.mode = "mock"
            except Exception:
                self.mode = "unavailable"
        elif self.requested_mode == "live":
            self.mode = "live" if self._live_health() else "unavailable"

    # -- live plumbing ------------------------------------------------------
    def _live_health(self) -> bool:
        try:
            import httpx
            r = httpx.get(f"{self.base_url.rstrip('/')}/healthz", timeout=3.0,
                          trust_env=False)
            return r.status_code == 200
        except Exception:
            return False

    def _live(self, method: str, path: str, **kwargs):
        import httpx
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        with httpx.Client(base_url=self.base_url.rstrip("/"), headers=headers,
                          timeout=10.0, trust_env=False) as client:
            r = client.request(method, path, **kwargs)
            r.raise_for_status()
            return r.json()

    # -- status -------------------------------------------------------------
    def status(self) -> dict:
        label = {
            "mock": "mock (Memory-layer-pro labelled mock backend — data is in-memory only)",
            "live": "live (Memory-layer-pro /v1 API)",
            "unavailable": "unavailable — answering statelessly (FR-24)",
        }[self.mode]
        return {"memory_mode": self.mode, "memory_label": label,
                "available": self.mode != "unavailable"}

    # -- medicine list --------------------------------------------------------
    def save_medicine_list(self, user_id: str, names: list[str]) -> dict:
        if self.mode == "unavailable":
            return {**self.status(), "saved": 0}
        scoped = _scoped(user_id)
        existing = {m["text"] for m in self._list(scoped, LIST_CATEGORY)}
        saved = 0
        for name in names:
            if name in existing:
                continue
            self._add(scoped, name, LIST_CATEGORY)
            saved += 1
        return {**self.status(), "saved": saved,
                "medicines": self.recall_medicine_list(user_id)["medicines"]}

    def recall_medicine_list(self, user_id: str) -> dict:
        if self.mode == "unavailable":
            return {**self.status(), "medicines": []}
        meds = [m["text"] for m in self._list(_scoped(user_id), LIST_CATEGORY)]
        return {**self.status(), "medicines": meds}

    def save_check_report(self, user_id: str, summary: str) -> dict:
        if self.mode == "unavailable":
            return {**self.status(), "saved": 0}
        self._add(_scoped(user_id), summary, REPORT_CATEGORY)
        return {**self.status(), "saved": 1}

    # -- export / forget (MLP user rights) ------------------------------------
    def export(self, user_id: str) -> dict:
        if self.mode == "unavailable":
            return {**self.status(), "memories": []}
        scoped = _scoped(user_id)
        if self.mode == "live":
            try:
                data = self._live("GET", f"/v1/users/{scoped}/export")
                return {**self.status(), "export": data}
            except Exception:
                return {**self.status(), "memories": []}
        return {**self.status(),
                "memories": self._list(scoped, None)}

    def forget(self, user_id: str) -> dict:
        if self.mode == "unavailable":
            return {**self.status(), "forgotten": 0}
        scoped = _scoped(user_id)
        if self.mode == "live":
            try:
                data = self._live("POST", f"/v1/users/{scoped}/forget")
                return {**self.status(), "forget": data}
            except Exception:
                return {**self.status(), "forgotten": 0}
        result = self._store.forget_user(scoped)
        return {**self.status(), "forgotten": result.get("memories", 0)}

    # -- storage primitives ---------------------------------------------------
    def _add(self, scoped_user: str, text: str, category: str) -> None:
        if self.mode == "mock":
            self._store.add(scoped_user, text, category, self._fake_embed(text))
        else:
            self._live("POST", "/v1/memories",
                       json={"user_id": scoped_user, "text": text, "category": category})

    def _list(self, scoped_user: str, category: str | None) -> list[dict]:
        if self.mode == "mock":
            rows = self._store.list_memories(scoped_user)
            out = [{"id": m.id, "text": m.text, "category": m.category} for m in rows]
        else:
            data = self._live("GET", "/v1/memories", params={"user_id": scoped_user})
            out = data.get("memories", data if isinstance(data, list) else [])
        if category:
            out = [m for m in out if m.get("category") == category]
        return out
