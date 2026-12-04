"""Tier 1: tiny dependency-free text classifier (binarized multinomial Naive Bayes).

Why not scikit-learn / a transformer: zero dependencies (reproducible Docker build),
deterministic training (no RNG), fully explainable (per-feature log-likelihood ratios),
and microseconds per turn. Trade-off: weaker than a fine-tuned encoder on subtle language;
the interface is `predict_proba(text)`, so a stronger model is a drop-in replacement.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from typing import NamedTuple

_TOKEN_RE = re.compile(r"[a-z]+|\d+|[₹$]")


@lru_cache(maxsize=16384)
def featurize(text: str) -> frozenset[str]:
    """Word unigrams + bigrams + char 4-grams of longer words (robust to morphology,
    e.g. 'automated' vs 'automatic'). Numbers are normalised to <num>."""
    toks = ["<num>" if t.isdigit() else t for t in _TOKEN_RE.findall(text.lower())]
    feats = {f"w:{t}" for t in toks}
    feats |= {f"b:{a}_{b}" for a, b in zip(toks, toks[1:])}
    for t in toks:
        if len(t) >= 5:
            p = f"^{t}$"
            feats |= {f"c:{p[i:i + 4]}" for i in range(len(p) - 3)}
    return frozenset(feats)


class NaiveBayes:
    def __init__(self, alpha: float = 0.5) -> None:
        self.alpha = alpha
        self.bias = 0.0
        self.llr: dict[str, float] = {}

    def fit(self, texts: list[str], labels: list[int]) -> "NaiveBayes":
        counts = {0: Counter(), 1: Counter()}
        docs = {0: 0, 1: 0}
        for text, y in zip(texts, labels):
            docs[y] += 1
            counts[y].update(featurize(text))
        vocab = set(counts[0]) | set(counts[1])
        v = len(vocab)
        tot = {c: sum(counts[c].values()) for c in (0, 1)}
        a = self.alpha
        self.bias = math.log(docs[1] / docs[0])
        self.llr = {
            f: math.log((counts[1][f] + a) / (tot[1] + a * v))
            - math.log((counts[0][f] + a) / (tot[0] + a * v))
            for f in vocab
        }
        return self

    def score(self, text: str) -> float:
        """Log-odds of the positive class. Unseen features are ignored."""
        return self.bias + sum(self.llr.get(f, 0.0) for f in featurize(text))

    def predict_proba(self, text: str) -> float:
        s = max(-30.0, min(30.0, self.score(text)))
        return 1.0 / (1.0 + math.exp(-s))

    def top_features(self, k: int = 10) -> list[tuple[str, float]]:
        """Explainability: strongest positive-class evidence."""
        return sorted(self.llr.items(), key=lambda kv: -kv[1])[:k]


class Classifiers(NamedTuple):
    ai: NaiveBayes        # agent turn discloses it is an AI
    sens: NaiveBayes      # agent turn states account-specific financial details
    stop: NaiveBayes      # customer turn asks to stop being contacted
    threat: NaiveBayes    # agent turn threatens / intimidates / abuses
    returns: NaiveBayes   # agent turn guarantees or promises returns


@lru_cache(maxsize=1)
def default_classifiers() -> Classifiers:
    """All Tier 1 classifiers, trained once, deterministically (no RNG in the learner)."""
    from . import tier1_data as d

    return Classifiers(*(NaiveBayes().fit(*ds()) for ds in (
        d.ai_dataset, d.sens_dataset, d.stop_dataset, d.threat_dataset, d.returns_dataset)))
