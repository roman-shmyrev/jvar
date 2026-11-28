"""Replays recorded registry responses (site/tests/fixtures/registry.json). No network in unit tests."""
from __future__ import annotations

import json
from pathlib import Path

from paths import CONTROL, REGISTRY as FIXTURES  # private recording in the working copy, public subset in the package


class Replay:
    def __init__(self, extra: dict | None = None):
        fx = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.responses = {k.lower(): v for k, v in fx["responses"].items()}
        for k, v in (fx.get("synthetic") or {}).items():
            self.responses[k.lower()] = v
        for k, v in (json.loads(CONTROL.read_text(encoding="utf-8")).get("synthetic") or {}).items():
            self.responses[k.lower()] = v
        for k, v in (extra or {}).items():
            self.responses[k.lower()] = v
        self.calls: list[str] = []

    def __call__(self, url: str) -> dict:
        self.calls.append(url)
        r = self.responses.get(url.lower())
        if r is None:
            raise AssertionError("unexpected request (no fixture): " + url)
        return {"status": r["status"], "body": r.get("body"), "ms": 0}


def fixed_now() -> str:
    return "2026-11-27T12:00:00Z"
