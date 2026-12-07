"""Per-job, thread-safe cost ledger with a hard cap.

Every paid call goes through the ledger of its own job (no shared out/v2_ledger.json):
  * fal calls have a known list price -> `reserve()` books it BEFORE the request and raises CostCapExceeded if the
    job would go over its cap (nothing is sent);
  * LLM calls are priced from the returned token usage -> `require(estimate)` before, `record()` after.
The ledger is mirrored to <work_dir>/out/ledger.json after every change (crash-safe audit trail)."""
from __future__ import annotations

import json
import os
import threading
import time
from typing import Optional


class CostCapExceeded(RuntimeError):
    pass


class Ledger:
    def __init__(self, cap_usd: float = 0.80, path: Optional[str] = None):
        self.cap_usd = float(cap_usd)
        self.path = path
        self._lock = threading.Lock()
        self._flush_lock = threading.Lock()
        self._items: list[dict] = []
        self._totals = {"fal": 0.0, "llm": 0.0}

    # ---- queries ----
    @property
    def total_usd(self) -> float:
        with self._lock:
            return round(sum(self._totals.values()), 6)

    def remaining(self) -> float:
        return round(self.cap_usd - self.total_usd, 6)

    def to_dict(self) -> dict:
        with self._lock:
            return {"cap_usd": self.cap_usd, "total_usd": round(sum(self._totals.values()), 6),
                    "fal_usd": round(self._totals["fal"], 6), "llm_usd": round(self._totals["llm"], 6),
                    "items": list(self._items)}

    # ---- mutations ----
    def require(self, usd: float, item: str = "") -> None:
        """raise if `usd` more would exceed the cap (does not book anything)"""
        with self._lock:
            if sum(self._totals.values()) + usd > self.cap_usd + 1e-9:
                raise CostCapExceeded(f"cost cap ${self.cap_usd:.2f} would be exceeded by {item or 'call'} (${usd:.4f})")

    def reserve(self, item: str, usd: float, kind: str = "fal", **meta) -> dict:
        """book a known price up front; raises CostCapExceeded (and books nothing) if it does not fit"""
        with self._lock:
            if sum(self._totals.values()) + usd > self.cap_usd + 1e-9:
                raise CostCapExceeded(f"cost cap ${self.cap_usd:.2f} would be exceeded by {item} (${usd:.4f})")
            rec = self._book(item, usd, kind, meta)
        self._flush()
        return rec

    def record(self, item: str, usd: float, kind: str = "llm", **meta) -> dict:
        """book an actual cost after the fact (token-priced calls); never raises"""
        with self._lock:
            rec = self._book(item, usd, kind, meta)
        self._flush()
        return rec

    def _book(self, item, usd, kind, meta):
        kind = kind if kind in self._totals else "fal"
        self._totals[kind] = self._totals[kind] + float(usd)
        rec = {"item": item, "usd": round(float(usd), 6), "kind": kind, "t": time.strftime("%Y-%m-%dT%H:%M:%S"), **meta}
        self._items.append(rec)
        return rec

    def _flush(self):
        if not self.path:
            return
        with self._flush_lock:                      # serialised writers: the file always holds the latest totals
            d = self.to_dict()
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(d, f, indent=1)
            os.replace(tmp, self.path)
