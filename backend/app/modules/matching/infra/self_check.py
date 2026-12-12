"""Step 6: self-check.

Runs invariant checks over a matching result and reports them as passed/failed.
A failed check becomes a report entry, never an exception.
"""

from __future__ import annotations

import re

from app.modules.matching.domain.ports import MatchingResult, SelfCheckReport


class SelfChecker:
    def check(self, result: MatchingResult) -> SelfCheckReport:
        report = SelfCheckReport()
        candidates = result.candidates
        rejected_ids = {self._key(c) for c in result.rejected}

        # 1. no duplicate performer_profile_id among candidates
        seen: set[tuple] = set()
        duplicates: list[tuple] = []
        for candidate in candidates:
            key = self._key(candidate)
            if key in seen:
                duplicates.append(key)
            seen.add(key)
        self._record(report, not duplicates, "no duplicate performer ids")

        # 2. no rejected candidate among candidates
        overlap = seen & rejected_ids
        self._record(report, not overlap, "rejected not present among candidates")

        # 3. evidence ids or a missing-cases warning
        for index, candidate in enumerate(candidates, start=1):
            has_evidence = bool(candidate.evidence_case_ids)
            has_warning = any("кейс" in warning for warning in candidate.warnings)
            self._record(
                report,
                has_evidence or has_warning,
                f"candidate {index} has evidence or a cases warning",
            )

        # 4. score in [0,1], fit == score*100, ranks sequential
        for index, candidate in enumerate(candidates, start=1):
            self._record(report, 0.0 <= candidate.score <= 1.0, f"candidate {index} score range")
            self._record(
                report, candidate.fit == round(candidate.score * 100), f"candidate {index} fit"
            )
            self._record(report, candidate.rank == index, f"candidate {index} rank")

        # 5. sum of contributions == score (within tolerance)
        for index, candidate in enumerate(candidates, start=1):
            total = sum(component.contribution for component in candidate.components)
            self._record(
                report,
                abs(total - candidate.score) <= 0.005,
                f"candidate {index} contributions sum",
            )

        # 6. rationale contains no numbers absent from components.details
        for index, candidate in enumerate(candidates, start=1):
            self._record(
                report,
                self._rationale_numbers_only_from_details(candidate),
                f"candidate {index} rationale numbers sourced",
            )

        return report

    @staticmethod
    def _key(candidate) -> tuple:
        return (candidate.performer_profile_id, candidate.mentor_mentee_link_id)

    @staticmethod
    def _record(report: SelfCheckReport, passed: bool, label: str) -> None:
        (report.passed if passed else report.failed).append(label)

    @staticmethod
    def _rationale_numbers_only_from_details(candidate) -> bool:
        details_text = " ".join(
            detail for component in candidate.components for detail in component.details
        )
        allowed = set(re.findall(r"\d+", details_text))
        # Percentages are derived from contributions/score, not raw data; they are
        # expected in the rationale and therefore allowed explicitly.
        allowed |= {
            str(round(component.contribution / candidate.score * 100))
            for component in candidate.components
            if candidate.score > 0
        }
        rationale_numbers = re.findall(r"\d+", candidate.rationale)
        return all(number in allowed for number in rationale_numbers)
