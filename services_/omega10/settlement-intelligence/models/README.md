# SIE model directory

The Settlement Intelligence Engine's certainty scorer runs with a fully
functional **deterministic logistic scorer** by default (see
`sie/scoring.py`). No trained model is required for correct, explainable
operation.

Optionally, a trained scikit-learn model may be provided to override the
deterministic path. Point `SIE_MODEL_PATH` at a `joblib`-serialised estimator
exposing `predict_proba` over the ordered feature vector defined in
`sie/features.py::FEATURE_NAMES`.

Train and persist a model with:

```bash
python -m sie.train --out models/sie_scorer.joblib
```

The deterministic scorer is always retained as an interpretable fallback if the
model fails to load or raises at inference time.
