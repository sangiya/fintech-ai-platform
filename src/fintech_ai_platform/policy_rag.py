"""Retrieval over bundled compliance policy documents.

Deterministic TF-IDF cosine-similarity retrieval, not an LLM call: an
investigator's question about procedure gets back the actual policy passage
it matched, so an answer can never be a hallucinated paraphrase of a policy
that does not exist. This is the same tradeoff made in ``ai-rag-engine`` and
``ai-nlp-toolkit`` -- extractive retrieval is grounded by construction.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from importlib import resources

__all__ = ["PolicyAnswer", "PolicyIndex", "load_default_index"]

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

#: High-frequency function words that carry no distinguishing signal in a
#: small, domain-specific corpus like this one -- left in, their near-zero
#: IDF still lets them dilute cosine similarity against genuinely rare terms.
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "of",
        "to",
        "in",
        "on",
        "at",
        "for",
        "with",
        "as",
        "by",
        "or",
        "and",
        "this",
        "that",
        "these",
        "those",
        "it",
        "its",
        "if",
        "should",
        "must",
        "not",
        "no",
        "any",
        "all",
        "such",
        "may",
        "will",
        "shall",
        "than",
        "what",
        "when",
        "which",
        "who",
        "does",
        "do",
    }
)


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_PATTERN.findall(text.lower()) if t not in _STOPWORDS]


def _split_passages(document_text: str) -> list[str]:
    """Split a document into retrievable passages.

    The first paragraph of each bundled document is a short title heading
    (e.g. "Fraud Case Escalation Procedure"). Indexed on its own, its few
    words dominate its term-frequency vector and it out-scores genuinely
    informative passages for any query sharing one of those words -- so it
    is merged into the following paragraph instead of standing alone.
    """
    raw = [p.strip() for p in document_text.split("\n\n") if p.strip()]
    if len(raw) >= 2:
        raw = [f"{raw[0]}\n\n{raw[1]}", *raw[2:]]
    return raw


@dataclass(frozen=True, slots=True)
class PolicyAnswer:
    source: str
    passage: str
    score: float

    def as_dict(self) -> dict[str, object]:
        return {"source": self.source, "passage": self.passage, "score": round(self.score, 4)}


class PolicyIndex:
    """A TF-IDF index over a fixed set of (source, passage) pairs."""

    def __init__(self, passages: list[tuple[str, str]]) -> None:
        self._passages = passages
        self._tokenized = [_tokenize(text) for _, text in passages]
        self._df: dict[str, int] = {}
        for tokens in self._tokenized:
            for term in set(tokens):
                self._df[term] = self._df.get(term, 0) + 1
        self._n_docs = len(passages)
        self._vectors = [self._tfidf_vector(tokens) for tokens in self._tokenized]

    def _idf(self, term: str) -> float:
        df = self._df.get(term, 0)
        return math.log((self._n_docs + 1) / (df + 1)) + 1.0

    def _tfidf_vector(self, tokens: list[str]) -> dict[str, float]:
        if not tokens:
            return {}
        counts: dict[str, int] = {}
        for term in tokens:
            counts[term] = counts.get(term, 0) + 1
        return {term: (count / len(tokens)) * self._idf(term) for term, count in counts.items()}

    @staticmethod
    def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
        shared = set(a) & set(b)
        numerator = sum(a[t] * b[t] for t in shared)
        norm_a = math.sqrt(sum(v * v for v in a.values()))
        norm_b = math.sqrt(sum(v * v for v in b.values()))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return numerator / (norm_a * norm_b)

    def query(self, question: str, top_k: int = 1) -> list[PolicyAnswer]:
        query_vector = self._tfidf_vector(_tokenize(question))
        scored = [
            PolicyAnswer(source=source, passage=passage, score=self._cosine(query_vector, vector))
            for (source, passage), vector in zip(self._passages, self._vectors, strict=True)
        ]
        scored.sort(key=lambda a: a.score, reverse=True)
        return scored[:top_k]


def load_default_index() -> PolicyIndex:
    """Load the bundled compliance policy documents into a fresh index."""
    passages: list[tuple[str, str]] = []
    package = resources.files("fintech_ai_platform.policy_docs")
    for entry in sorted(package.iterdir(), key=lambda p: p.name):
        if entry.name.endswith(".txt"):
            text = entry.read_text(encoding="utf-8")
            for passage in _split_passages(text):
                passages.append((entry.name, passage))
    return PolicyIndex(passages)
