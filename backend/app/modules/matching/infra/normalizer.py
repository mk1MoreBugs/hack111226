"""Step 0: normalization of the lead and candidate profiles.

Everything here is deterministic and pure. The lead industry is canonicalized,
text is prepared for TF-IDF (lower-case, ё→е, punctuation dropped), tokenized
for the department check (short words and stop words removed), the dominant
task type is detected, and known systems are extracted from the text.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from app.modules.matching.domain.ports import CandidateProfile, CaseRef, LeadProfile
from app.modules.matching.infra import data

_TOKEN_RE = re.compile(r"[a-zа-я0-9]+")
_CLEAN_RE = re.compile(r"[^a-zа-я0-9]+")
_MIN_TOKEN_LEN = 3


@dataclass
class NormalizedLead:
    industry_canon: str = ""
    tokens: set[str] = field(default_factory=set)
    task_type: str = ""
    systems: set[str] = field(default_factory=set)
    text: str = ""


@dataclass
class NormalizedCandidate:
    text: str = ""
    industries_canon: set[str] = field(default_factory=set)
    department: str | None = None
    task_type_counts: Counter[str] = field(default_factory=Counter)
    systems: set[str] = field(default_factory=set)


class Normalizer:
    """Canonicalizes lead/candidate fields and prepares feature sets."""

    def normalize_lead(self, lead: LeadProfile) -> NormalizedLead:
        draft_tz = str(lead.diagnostic_profile.get("draft_tz") or "")
        text = " ".join([lead.title, lead.pain, draft_tz])
        return NormalizedLead(
            industry_canon=data.canonicalize_industry(lead.industry),
            tokens=tokenize(text),
            task_type=self.detect_dominant_task_type(text),
            systems=self.extract_systems(lead, text),
            text=prepare_text(text),
        )

    def normalize_candidate(self, candidate: CandidateProfile) -> NormalizedCandidate:
        capabilities = candidate.capabilities or {}
        industries = capabilities.get("industries") or []
        business_tasks = capabilities.get("business_tasks") or []
        ai_capabilities = capabilities.get("ai_capabilities") or []
        about = capabilities.get("about") or ""

        industries_canon = {data.canonicalize_industry(str(item)) for item in industries}

        systems: set[str] = set()
        for entry in capabilities.get("system_experience") or []:
            if isinstance(entry, dict) and entry.get("system"):
                systems.add(data.canonicalize_system(str(entry["system"])))
            elif isinstance(entry, str):
                systems.add(data.canonicalize_system(entry))
        for case in candidate.cases:
            for system in self._case_systems(case):
                systems.add(data.canonicalize_system(system))

        task_text = " ".join(
            [about]
            + [str(item) for item in business_tasks]
            + [str(item) for item in ai_capabilities]
            + [case.task for case in candidate.cases]
        )
        task_type_counts = self.count_task_types(task_text)
        # The semantic component compares the same rich text: the case tasks
        # carry evidence the short `about` paragraph does not.
        text = prepare_text(" ".join([candidate.search_text, task_text]))

        department = capabilities.get("department")
        if isinstance(department, str) and department.strip():
            department = department.strip()
        else:
            department = None

        return NormalizedCandidate(
            text=text,
            industries_canon=industries_canon,
            department=department,
            task_type_counts=task_type_counts,
            systems=systems,
        )

    @staticmethod
    def _case_systems(case: CaseRef) -> list[str]:
        # CaseRef does not carry delivered_systems directly; systems come from
        # capabilities.system_experience. Kept for the richer ORM mapping path.
        return []

    def detect_dominant_task_type(self, text: str) -> str:
        return dominant_task_type(self.count_task_types(text))

    @staticmethod
    def count_task_types(text: str) -> Counter[str]:
        normalized = text.lower().replace("ё", "е")
        counts: Counter[str] = Counter()
        for task_type in data.TASK_TYPE_ORDER:
            for pattern in data.TASK_TYPE_PATTERNS[task_type]:
                counts[task_type] += len(re.findall(pattern, normalized))
        return counts

    def extract_systems(self, lead: LeadProfile, text: str) -> set[str]:
        systems: set[str] = set()
        raw = lead.constraints.get("systems") or []
        if isinstance(raw, list):
            systems.update(data.canonicalize_system(str(item)) for item in raw)

        normalized = text.lower().replace("ё", "е")
        for canon, spellings in data.KNOWN_SYSTEMS.items():
            for spelling in sorted(spellings, key=len, reverse=True):
                if re.search(re.escape(spelling), normalized):
                    systems.add(canon)
                    break
        return systems


def dominant_task_type(counts: Counter[str]) -> str:
    if not counts:
        return ""
    return max(
        counts,
        key=lambda task: (counts[task], -data.TASK_TYPE_ORDER.index(task)),
    )


def prepare_text(text: str) -> str:
    """Lower-case, ё→е, punctuation → space: the form ingested by TF-IDF."""
    normalized = (text or "").lower().replace("ё", "е")
    return " ".join(_CLEAN_RE.sub(" ", normalized).split())


def tokenize(text: str) -> set[str]:
    normalized = (text or "").lower().replace("ё", "е")
    return {
        token
        for token in _TOKEN_RE.findall(normalized)
        if len(token) >= _MIN_TOKEN_LEN and token not in data.STOP_WORDS
    }
