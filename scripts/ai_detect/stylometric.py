"""Stylometric detector: gradient-boosted trees over the features in features.py.

Cheap (no GPU), interpretable (feature importances say *why* a unit looks generated), and
a useful check on the neural detectors because it fails in different ways.
"""
import numpy as np
import pandas as pd

from .features import features


class StylometricDetector:
    def __init__(self, robust=True, seed=0):
        from sklearn.ensemble import HistGradientBoostingClassifier
        self.robust = robust
        self.model = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                                    max_leaf_nodes=15, l2_regularization=1.0,
                                                    random_state=seed)
        self.columns = None

    def matrix(self, texts, languages):
        X = pd.DataFrame([features(t, l, robust=self.robust) for t, l in zip(texts, languages)])
        if self.columns is None:
            self.columns = list(X.columns)
        return X.reindex(columns=self.columns).fillna(0.0)

    def fit(self, texts, languages, labels):
        self.columns = None
        self.model.fit(self.matrix(texts, languages), np.asarray(labels, int))
        return self

    def score(self, texts, languages):
        return self.model.predict_proba(self.matrix(texts, languages))[:, 1]

    def importances(self, texts, languages, labels, n_repeats=5, seed=0):
        """Permutation importance (drop in AUROC) on held-out data."""
        from sklearn.inspection import permutation_importance
        r = permutation_importance(self.model, self.matrix(texts, languages), np.asarray(labels, int),
                                   scoring="roc_auc", n_repeats=n_repeats, random_state=seed)
        return pd.Series(r.importances_mean, index=self.columns).sort_values(ascending=False)
