"""Step 0.5: semantic similarity over character n-gram TF-IDF vectors.

Word tokens are blind to Russian morphology: "обработку" and "обработки" are
different strings, so the old overlap undercounted obvious matches. Character
n-grams (3–5) share the stem and survive inflection, typos and word order.

The vectorizer is fit on the candidate corpus of the current run: IDF reflects
the catalog, no model file is shipped, and the result is deterministic for the
same catalog. That keeps the engine runnable in an on-prem contour.
"""

from __future__ import annotations

from collections.abc import Sequence

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# 3–5 characters is the span that repeats across Russian word forms
# ("обработк" lives in "обработка", "обработки", "обработку").
_NGRAM_RANGE = (3, 5)

# (performer_profile_id, mentor_mentee_link_id) — the engine's candidate key.
CandidateKey = tuple


class CharNgramSimilarity:
    """Cosine similarity between TF-IDF vectors of character n-grams."""

    def similarities(
        self, query: str, documents: Sequence[tuple[CandidateKey, str]]
    ) -> dict[CandidateKey, float]:
        if not documents:
            return {}
        vectorizer = TfidfVectorizer(
            analyzer="char_wb", ngram_range=_NGRAM_RANGE, sublinear_tf=True
        )
        try:
            matrix = vectorizer.fit_transform([text for _, text in documents])
        except ValueError:
            # Every candidate text is shorter than a single n-gram: nothing to
            # compare, and an empty vocabulary is not an error for the engine.
            return dict.fromkeys((key for key, _ in documents), 0.0)

        if not query.strip():
            return dict.fromkeys((key for key, _ in documents), 0.0)

        scores = cosine_similarity(vectorizer.transform([query]), matrix).ravel()
        return {
            key: max(0.0, min(1.0, float(score)))
            for (key, _), score in zip(documents, scores, strict=True)
        }
