"""Capture a real call trace of the matching pipeline (dev-only helper).

Run from ``backend/``:  PYTHONPATH=. .venv/bin/python scripts/trace_matching.py

Wraps the pipeline classes so every method entry is logged once (no async-resumption
noise) and dumps the Python stack at the first ``Scorer.score`` call.
"""

from __future__ import annotations

import asyncio
import inspect
import os
import sys
import traceback

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5433/app")

import httpx  # noqa: E402

from app.modules.matching.infra.calibrator import Calibrator  # noqa: E402
from app.modules.matching.infra.diversifier import Diversifier  # noqa: E402
from app.modules.matching.infra.engine import RuleHybridEngine  # noqa: E402
from app.modules.matching.infra.explainer import Explainer  # noqa: E402
from app.modules.matching.infra.filters import HardFilter  # noqa: E402
from app.modules.matching.infra.normalizer import Normalizer  # noqa: E402
from app.modules.matching.infra.scorer import Scorer  # noqa: E402
from app.modules.matching.infra.self_check import SelfChecker  # noqa: E402
from app.modules.matching.service import MatchingService  # noqa: E402

LEAD_ID = "8756fd75-483b-5d97-9757-e9d117b768d5"

TRACE: list[str] = []
DEPTH = 0
MAX_LINES = 400


def instrument(cls: type, methods: tuple[str, ...], label: str | None = None) -> None:
    for name in methods:
        raw = inspect.getattr_static(cls, name)
        is_static = isinstance(raw, staticmethod)
        original = raw.__func__ if is_static else getattr(cls, name)
        prefix = label or cls.__name__

        if inspect.iscoroutinefunction(original):

            async def async_wrapper(*args, _o=original, _n=name, _p=prefix, **kwargs):
                global DEPTH
                if len(TRACE) < MAX_LINES:
                    TRACE.append("  " * DEPTH + f"{_p}.{_n}")
                DEPTH += 1
                try:
                    return await _o(*args, **kwargs)
                finally:
                    DEPTH -= 1

            wrapper = async_wrapper
        else:

            def sync_wrapper(*args, _o=original, _n=name, _p=prefix, **kwargs):
                global DEPTH
                if len(TRACE) < MAX_LINES:
                    TRACE.append("  " * DEPTH + f"{_p}.{_n}")
                DEPTH += 1
                try:
                    return _o(*args, **kwargs)
                finally:
                    DEPTH -= 1

            wrapper = sync_wrapper

        setattr(cls, name, staticmethod(wrapper) if is_static else wrapper)


def instrument_all() -> None:
    instrument(
        MatchingService,
        (
            "generate_matching",
            "_load_candidates",
            "_to_candidate_profile",
            "_to_case_ref",
            "_to_lead_profile",
            "_compose_matching",
            "_compose_candidate",
        ),
    )
    instrument(RuleHybridEngine, ("rank", "_counterfactuals", "_score_rank"))
    instrument(Normalizer, ("normalize_lead", "normalize_candidate"))
    instrument(HardFilter, ("apply", "_reject"))
    instrument(
        Scorer,
        (
            "score",
            "_semantic",
            "_domain",
            "_evidence",
            "_systems",
            "_commercial",
            "_trust",
            "_availability",
            "_responsiveness",
        ),
    )
    instrument(Calibrator, ("calibrate", "_confidence"))
    instrument(Diversifier, ("diversify", "_mmr", "_apply_mentor_slot"))
    instrument(Explainer, ("rationale", "pros_and_cons"))
    instrument(SelfChecker, ("check",))


def main() -> None:
    instrument_all()

    original_score = Scorer.score
    dumped: list[bool] = []

    def score_with_stack(self, *args, **kwargs):
        if not dumped:
            dumped.append(True)
            print("\n=== STACK TRACE at the first Scorer.score() call ===")
            traceback.print_stack(limit=26)
            print("=== end of trace ===\n")
        return original_score(self, *args, **kwargs)

    Scorer.score = score_with_stack  # type: ignore[method-assign]

    from app.main import app

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://trace") as client:
            response = await client.post(
                f"/api/v1/customer/leads/{LEAD_ID}/matchings",
                json={"weights_profile": "balanced", "force": True},
                headers={"X-Demo-Persona": "decision_maker"},
            )
            print("HTTP", response.status_code)
            payload = response.json()
            print("candidates:", len(payload["candidates"]), "rejected:", len(payload["rejected"]))

    asyncio.run(run())

    print("\n=== CALL TREE (matching pipeline) ===")
    print("\n".join(TRACE))
    if len(TRACE) >= MAX_LINES:
        print(f"... truncated at {MAX_LINES} lines ...")


if __name__ == "__main__":
    main()
