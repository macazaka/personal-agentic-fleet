"""
Personal Agentic Fleet — Spec-Driven Development (SDD) Engine & Governance Suite.

Provides:
  - `@req("REQ-...")` bidirectional requirement traceability decorator (`REQ-CORE-003`)
  - `@contract(pre=..., post=..., invariant=...)` Design-by-Contract decorator (`REQ-SYS-002`)
  - Native Rust + PyO3 (`paf_sdd_core`) CPG, GNN, Diff Mutator & Design Token Scanner bridge
  - 10-Stage SDD + Lite-SDD lifecycle state machine, RL engine, 7 Intelligent Systems,
    Antigravity lifecycle hooks, and Weekly (`<= 7-Day`) Blocking Legal Disclaimer Gate.
"""

from __future__ import annotations

from typing import Any, Callable, Tuple

REGISTERED_REQ_FUNCTIONS: dict[str, list[str]] = {}


def req(*req_ids: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Tags a production symbol or test case with one or more atomic LLR `REQ-*` IDs."""
    cleaned: Tuple[str, ...] = tuple(str(r).strip() for r in req_ids if str(r).strip())

    def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        setattr(fn, "__sdd_reqs__", cleaned)
        qual = f"{getattr(fn, '__module__', '')}.{getattr(fn, '__qualname__', getattr(fn, '__name__', ''))}"
        for rid in cleaned:
            bucket = REGISTERED_REQ_FUNCTIONS.setdefault(rid, [])
            if qual not in bucket:
                bucket.append(qual)
        return fn

    return _decorator


__all__ = ["req", "REGISTERED_REQ_FUNCTIONS"]
