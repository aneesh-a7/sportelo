"""Backtest scoring: Brier score, log-loss, and calibration (reliability)
curves. Extracted from the World Cup backtest's methodology and
generalized away from three fixed outcomes (home/draw/away) to an
arbitrary set of outcome labels, so the same code scores a 2-outcome NBA
series prediction and a 3-outcome soccer match prediction.

The headline number here is deliberately not accuracy. Picking the
higher-rated side correctly most of the time is easy and mostly reflects
that the higher-rated side is usually better, not that the model's
probabilities mean anything. Calibration is the real test: of the matches
where the model said "70% chance", did that side win about 70% of the
time?
"""
import math
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class Prediction:
    """One scored prediction: probabilities the model assigned to each
    possible outcome, and which outcome actually happened."""

    probs: dict
    actual: str

    def __post_init__(self):
        total = sum(self.probs.values())
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"probabilities must sum to 1, got {total}")
        if self.actual not in self.probs:
            raise ValueError(f"actual outcome {self.actual!r} not in probs {list(self.probs)}")


def brier_score(predictions):
    """Multi-class Brier score: mean squared error between predicted
    probability and the 0/1 indicator of what happened, summed across
    outcomes. Lower is better; 0 is a perfect prediction."""
    if not predictions:
        raise ValueError("no predictions to score")
    total = 0.0
    for p in predictions:
        total += sum(
            (prob - (1.0 if outcome == p.actual else 0.0)) ** 2
            for outcome, prob in p.probs.items()
        )
    return total / len(predictions)


def log_loss(predictions, eps=1e-9):
    if not predictions:
        raise ValueError("no predictions to score")
    total = sum(-math.log(max(eps, p.probs.get(p.actual, 0.0))) for p in predictions)
    return total / len(predictions)


def accuracy(predictions):
    """Fraction of predictions where the model's top pick was correct."""
    if not predictions:
        raise ValueError("no predictions to score")
    correct = sum(1 for p in predictions if max(p.probs, key=p.probs.get) == p.actual)
    return correct / len(predictions)


def favorite_baseline(predictions):
    """Naive baseline: always be 100% certain the favorite (the model's
    top pick) wins. Brier score for this baseline shows what you'd get by
    just picking winners with no real probability estimate, so a model
    that only matches it isn't adding calibration value."""
    baseline = []
    for p in predictions:
        favorite = max(p.probs, key=p.probs.get)
        probs = {o: (1.0 if o == favorite else 0.0) for o in p.probs}
        baseline.append(Prediction(probs=probs, actual=p.actual))
    return baseline


def coin_flip_baseline(predictions):
    """Naive baseline: every outcome equally likely."""
    baseline = []
    for p in predictions:
        n = len(p.probs)
        probs = {o: 1.0 / n for o in p.probs}
        baseline.append(Prediction(probs=probs, actual=p.actual))
    return baseline


def calibration_curve(predictions, bucket_size=0.1, outcome_selector=None):
    """Bucket predictions by the probability assigned to a chosen outcome
    (default: the model's favorite pick) and compare against how often
    that outcome actually happened in each bucket. A well-calibrated model
    has `actual` tracking `predicted` down the table.
    """
    if outcome_selector is None:
        def outcome_selector(p):
            label = max(p.probs, key=p.probs.get)
            return label, p.probs[label]

    buckets = defaultdict(lambda: [0, 0])  # bucket floor -> [hits, total]
    for p in predictions:
        label, prob = outcome_selector(p)
        floor = min(int(prob / bucket_size) * bucket_size, 1 - bucket_size)
        floor = round(floor, 10)
        buckets[floor][1] += 1
        if p.actual == label:
            buckets[floor][0] += 1

    return [
        {
            "bucket_start": b,
            "bucket_end": round(b + bucket_size, 10),
            "predicted": round(b + bucket_size / 2, 4),
            "actual": hits / total,
            "n": total,
        }
        for b, (hits, total) in sorted(buckets.items())
        if total > 0
    ]


@dataclass
class BacktestReport:
    label: str
    predictions: list
    per_group: dict = field(default_factory=dict)  # e.g. per-season breakdown

    @property
    def n(self):
        return len(self.predictions)

    def brier(self):
        return brier_score(self.predictions)

    def log_loss(self):
        return log_loss(self.predictions)

    def accuracy(self):
        return accuracy(self.predictions)

    def favorite_baseline_brier(self):
        return brier_score(favorite_baseline(self.predictions))

    def coin_flip_brier(self):
        return brier_score(coin_flip_baseline(self.predictions))

    def calibration_curve(self, bucket_size=0.1):
        return calibration_curve(self.predictions, bucket_size=bucket_size)

    def as_dict(self):
        return {
            "label": self.label,
            "n": self.n,
            "brier": round(self.brier(), 4),
            "log_loss": round(self.log_loss(), 4),
            "accuracy": round(self.accuracy(), 4),
            "favorite_baseline_brier": round(self.favorite_baseline_brier(), 4),
            "coin_flip_brier": round(self.coin_flip_brier(), 4),
            "calibration_curve": self.calibration_curve(),
            "per_group": {
                k: round(v, 4) if isinstance(v, float) else v for k, v in self.per_group.items()
            },
        }
