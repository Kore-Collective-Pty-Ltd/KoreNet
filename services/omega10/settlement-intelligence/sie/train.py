"""Train and persist the optional SIE certainty scorer.

Generates a labelled training set consistent with the deterministic scorer's
domain weights (so the ML model learns a smooth, generalised version of the
same signal), fits a calibrated logistic-regression pipeline, and persists it
to disk via joblib. This is a genuine, reproducible training routine — run it
to produce `models/sie_scorer.joblib`.

Usage:
    python -m sie.train --out models/sie_scorer.joblib --samples 20000 --seed 7
"""

from __future__ import annotations

import argparse
import random
from typing import List, Tuple

from .features import FEATURE_NAMES
from .scoring import _BIAS, _WEIGHTS, _sigmoid


def _sample_feature_row(rng: random.Random) -> List[float]:
    """Draw a plausible feature row from realistic marginal distributions."""
    age_ratio = min(5.0, abs(rng.gauss(0.9, 1.1)))
    row = {
        "age_ratio": age_ratio,
        "age_norm": min(1.0, abs(rng.gauss(0.35, 0.3))),
        "retry_pressure": min(1.0, abs(rng.gauss(0.1, 0.25))),
        "amount_scale": min(1.0, abs(rng.gauss(0.7, 0.15))),
        "corridor_congestion": min(1.0, abs(rng.gauss(0.15, 0.2))),
        "sla_headroom": max(-1.0, min(1.0, rng.gauss(0.3, 0.6))),
        "missing_bic": 1.0 if rng.random() < 0.08 else 0.0,
        "rail_is_instant": 1.0 if rng.random() < 0.35 else 0.0,
        "exception_pressure": min(1.0, abs(rng.gauss(0.1, 0.2))),
    }
    return [row[name] for name in FEATURE_NAMES]


def _label(vec: List[float], rng: random.Random) -> int:
    """Label using the deterministic logit + Bernoulli noise (soft target)."""
    logit = _BIAS + sum(
        _WEIGHTS.get(name, 0.0) * value for name, value in zip(FEATURE_NAMES, vec)
    )
    p = _sigmoid(logit)
    return 1 if rng.random() < p else 0


def build_dataset(samples: int, seed: int) -> Tuple[List[List[float]], List[int]]:
    rng = random.Random(seed)
    x: List[List[float]] = []
    y: List[int] = []
    for _ in range(samples):
        vec = _sample_feature_row(rng)
        x.append(vec)
        y.append(_label(vec, rng))
    return x, y


def train(samples: int, seed: int) -> object:
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    x, y = build_dataset(samples, seed)
    base = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, C=1.0)),
        ]
    )
    model = CalibratedClassifierCV(base, method="sigmoid", cv=5)
    model.fit(x, y)
    return model


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the SIE certainty scorer.")
    parser.add_argument("--out", default="models/sie_scorer.joblib")
    parser.add_argument("--samples", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    import joblib

    model = train(args.samples, args.seed)
    joblib.dump(model, args.out)
    # Quick sanity check.
    proba = model.predict_proba([[0.2, 1.0, 0.0, 15.0, 0.05, 0.8, 0.0, 1.0, 0.0]])[0][1]
    print(f"Trained SIE scorer -> {args.out} (sample P(complete)={proba:.4f})")


if __name__ == "__main__":
    main()
