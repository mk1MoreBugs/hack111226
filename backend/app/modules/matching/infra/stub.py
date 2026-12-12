"""Reputation stub.

The ranking engine lives in :mod:`app.modules.matching.infra.engine`. This module
only keeps the reputation calibration stub, which is a separate port.
"""

from __future__ import annotations


class StubReputation:
    async def calibrate(self, profile_cases: int, capabilities: dict) -> dict:
        verified = profile_cases >= 1
        return {
            "verified": verified,
            "cases": profile_cases,
            "checks": [
                {
                    "name": "case",
                    "passed": profile_cases >= 1,
                    "detail": f"подтверждённых кейсов: {profile_cases}",
                },
                {
                    "name": "capability",
                    "passed": bool(capabilities.get("industries")),
                    "detail": "заполнены отрасли",
                },
            ],
        }
