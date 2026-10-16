"""Combine detectors into one calibrated probability, and fix the decision threshold.

1. Each detector's raw score is calibrated to P(AI) on the validation split with
   isotonic regression (monotone, so it never changes a detector's ranking/AUROC).
2. A logistic-regression stacker learns how much to trust each calibrated detector.
   It is fitted with group-wise cross-validation so that its own accuracy estimate is
   out-of-sample.
3. The threshold is the one giving the target false-positive rate (default 5%) on
   human units of the validation split; its TPR/FPR feed the prevalence correction.

Missing scores (e.g. a detector that cannot read C#) are imputed with the detector's
validation median, and a missing-indicator column is added.
"""
import json

import numpy as np
import pandas as pd

from .evaluate import rates, threshold_at_fpr


class Ensemble:
    def __init__(self, detectors, target_fpr=0.05, seed=0):
        self.detectors = list(detectors)
        self.target_fpr = target_fpr
        self.seed = seed

    def _design(self, df, fit=False):
        from sklearn.isotonic import IsotonicRegression
        cols = []
        if fit:
            self.medians, self.iso = {}, {}
        for d in self.detectors:
            s = df[d].astype(float)
            if fit:
                self.medians[d] = float(s.median())
            miss = s.isna()
            s = s.fillna(self.medians[d])
            if fit:
                self.iso[d] = IsotonicRegression(out_of_bounds="clip", y_min=1e-3, y_max=1 - 1e-3)
                self.iso[d].fit(s, self._y)
            p = self.iso[d].predict(s)
            cols += [np.log(p / (1 - p)), miss.astype(float).to_numpy()]
        return np.column_stack(cols)

    def fit(self, df, y, groups=None, n_splits=5):
        from sklearn.linear_model import LogisticRegression
        from sklearn.model_selection import GroupKFold
        self._y = np.asarray(y, int)
        groups = np.arange(len(df)) if groups is None else np.asarray(groups)
        # out-of-fold probabilities: honest accuracy for the stacked model
        oof = np.full(len(df), np.nan)
        for tr, te in GroupKFold(n_splits=min(n_splits, len(np.unique(groups)))).split(df, y, groups):
            sub = Ensemble(self.detectors, self.target_fpr, self.seed)
            sub._y = self._y[tr]
            Xtr = sub._design(df.iloc[tr], fit=True)
            m = LogisticRegression(C=1.0, max_iter=1000).fit(Xtr, self._y[tr])
            oof[te] = m.predict_proba(sub._design(df.iloc[te]))[:, 1]
        self.oof = oof
        X = self._design(df, fit=True)
        self.model = LogisticRegression(C=1.0, max_iter=1000).fit(X, self._y)
        self.threshold = threshold_at_fpr(self._y, oof, self.target_fpr)
        r = rates(self._y, oof, self.threshold)
        self.tpr, self.fpr = r["tpr"], r["fpr"]
        self.n_pos, self.n_neg = int(self._y.sum()), int((1 - self._y).sum())
        return self

    def predict_proba(self, df):
        return self.model.predict_proba(self._design(df))[:, 1]

    def flag(self, df):
        return self.predict_proba(df) >= self.threshold

    def weights(self):
        names = [f"{d}{s}" for d in self.detectors for s in ("", "_missing")]
        return pd.Series(self.model.coef_[0], index=names)

    def save(self, path):
        import pickle
        with open(path, "wb") as f:
            pickle.dump(self, f)
        meta = {"detectors": self.detectors, "threshold": self.threshold, "tpr": self.tpr,
                "fpr": self.fpr, "n_pos": self.n_pos, "n_neg": self.n_neg,
                "target_fpr": self.target_fpr}
        with open(str(path) + ".json", "w") as f:
            json.dump(meta, f, indent=2)

    @staticmethod
    def load(path):
        import pickle
        with open(path, "rb") as f:
            return pickle.load(f)
