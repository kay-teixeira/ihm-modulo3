"""Janelas de percentis de latência (seção 8.4)."""

from __future__ import annotations

from collections import deque
from typing import Any


class LatencyWindow:
    def __init__(self, maxlen: int = 2048) -> None:
        self._samples: deque[float] = deque(maxlen=maxlen)

    def add(self, value_ms: float) -> None:
        self._samples.append(float(value_ms))

    def reset(self) -> None:
        self._samples.clear()

    def summary(self) -> dict[str, float | int]:
        if not self._samples:
            return {"n": 0, "p50": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
        ordered = sorted(self._samples)
        n = len(ordered)

        def pct(p: float) -> float:
            if n == 1:
                return ordered[0]
            idx = min(n - 1, max(0, int(round(p * (n - 1)))))
            return ordered[idx]

        return {
            "n": n,
            "p50": pct(0.50),
            "p95": pct(0.95),
            "p99": pct(0.99),
            "max": ordered[-1],
        }


class MetricsRegistry:
    def __init__(self) -> None:
        self.lat_proc_ms = LatencyWindow()
        self.lat_rx_ws_ms = LatencyWindow()
        self.lat_ui_ms = LatencyWindow()
        self.lat_e2e_ms = LatencyWindow()
        self.loop_lag_samples: deque[float] = deque(maxlen=2048)
        self.violacoes_deadline = 0

    def reset(self) -> None:
        self.lat_proc_ms.reset()
        self.lat_rx_ws_ms.reset()
        self.lat_ui_ms.reset()
        self.lat_e2e_ms.reset()
        self.loop_lag_samples.clear()
        self.violacoes_deadline = 0

    def note_loop_lag(self, lag_ms: float) -> None:
        self.loop_lag_samples.append(lag_ms)

    def loop_lag_summary(self) -> dict[str, float]:
        if not self.loop_lag_samples:
            return {"p99": 0.0, "max": 0.0}
        ordered = sorted(self.loop_lag_samples)
        idx = max(0, int(len(ordered) * 0.99) - 1)
        return {"p99": ordered[idx], "max": ordered[-1]}

    def as_dict(self) -> dict[str, Any]:
        return {
            "lat_proc_ms": self.lat_proc_ms.summary(),
            "lat_rx_ws_ms": self.lat_rx_ws_ms.summary(),
            "lat_ui_ms": self.lat_ui_ms.summary(),
            "lat_e2e_ms": self.lat_e2e_ms.summary(),
            "loop_lag_ms": self.loop_lag_summary(),
            "violacoes_deadline": self.violacoes_deadline,
        }
