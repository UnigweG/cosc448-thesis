"""BinoDroid: our detector, a regularised logistic regression over Binoculars-derived and DroidDetect-derived inputs.

Honest description. This is not a new algorithm. The existing detectors in this project (Binoculars, the other
zero-shot scores, DroidDetect, a stylometric model) each give one number, and `ensemble.py` stacks those numbers.
BinoDroid keeps the two best-motivated sources but reads *more* from each:

  Binoculars side (Hans et al., ICML 2024; Qwen2.5-Coder-1.5B observer and 1.5B-Instruct performer)
      observer and performer log-perplexity, cross-perplexity, the two ratios (one is the Binoculars statistic),
      mean predictive entropy, standard deviation of the per-token log-probability, share of rank-1 tokens.
  DroidDetect side (Orel et al., EMNLP 2025; DroidDetect-Large-Binary)
      the log-odds of its P(AI), and its mean-pooled encoder state reduced by PCA (fitted on the training rows).
  optional: generic style features (comment, identifier and line-length statistics). They are excluded by
      default and enter only if they beat the model without them by the margin frozen in docs/ai_detection.md.

Inputs come from `10_ai_detect.py score` (the zero-shot suite writes the `bd_*` columns, the DroidDetect scorer writes
`droid_logit` and the embeddings), so nothing here needs a GPU: fitting and scoring BinoDroid from those files takes
seconds. `10c_binodroid.py` is the command-line front end.

Hyperparameters (number of PCA components, regularisation strength, with or without style) are chosen by
cross-validation inside the training rows only, with whole repositories held out in each fold.
"""
import pickle

import numpy as np
import pandas as pd

LM_COLS = ["bd_obs_nll", "bd_perf_nll", "bd_xent", "bd_ratio_perf", "bd_ratio_obs", "bd_entropy", "bd_ll_std",
           "bd_rank1"]
DROID_COLS = ["droid_logit"]
# generic, language-independent, not changeable by a formatter (features.GAMEABLE and the size feature are left out)
STYLE_COLS = ["comment_ratio", "comment_len_mean", "sentence_comment_ratio", "step_comment_ratio", "line_len_mean",
              "line_len_max", "indent_max", "ident_len_mean", "ident_unique_ratio", "ident_entropy",
              "single_char_ident_ratio", "snake_share", "non_ascii_ratio", "todo_count", "print_debug_count"]
PCA_GRID = (0, 8, 16, 32)            # 0 = no embedding
C_GRID = (0.01, 0.1, 1.0, 10.0)
STYLE_MARGIN = 0.03                  # AUROC the style features must add in grouped cross-validation
N_FOLDS = 5
SEED = 0


def style_matrix(texts):
    """Generic style features (see STYLE_COLS) for each text, as a DataFrame."""
    from .features import generic_features
    return pd.DataFrame([{k: generic_features(t)[k] for k in STYLE_COLS} for t in texts])


def _auroc(y, s):
    from .evaluate import roc_auc
    return roc_auc(y, s)


class BinoDroid:
    """Fit on labelled rows, then `predict_proba` gives P(AI) for any rows with the same inputs."""

    def __init__(self, n_pca=16, C=1.0, use_style=False, seed=SEED):
        self.n_pca, self.C, self.use_style, self.seed = n_pca, C, use_style, seed

    # ---- design matrix
    def _tabular(self, df, style=None):
        cols = LM_COLS + DROID_COLS
        X = df[cols].astype(float)
        if self.use_style:
            X = pd.concat([X.reset_index(drop=True), style.reset_index(drop=True)], axis=1)
        return X

    def _design(self, df, emb, style, fit=False):
        X = self._tabular(df, style)
        if fit:
            self.columns = list(X.columns)
            self.medians = X.median()
        miss = X.isna().any(axis=1).to_numpy().astype(float)[:, None]
        X = X.fillna(self.medians).to_numpy(float)
        parts = [X]
        if self.n_pca:
            from sklearn.decomposition import PCA
            if fit:
                self.pca = PCA(self.n_pca, random_state=self.seed).fit(emb)
            parts.append(self.pca.transform(emb))
        parts.append(miss)
        Z = np.hstack(parts)
        if fit:
            self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-8
        return (Z - self.mu) / self.sd

    def fit(self, df, emb, y, style=None):
        from sklearn.linear_model import LogisticRegression
        Z = self._design(df, emb, style, fit=True)
        self.model = LogisticRegression(C=self.C, max_iter=2000, random_state=self.seed).fit(Z, np.asarray(y, int))
        return self

    def predict_proba(self, df, emb, style=None):
        return self.model.predict_proba(self._design(df, emb, style))[:, 1]

    def weights(self):
        names = self.columns + [f"droid_pca{i}" for i in range(self.n_pca)] + ["missing_input"]
        return pd.Series(self.model.coef_[0], index=names)

    def params(self):
        return {"n_pca": self.n_pca, "C": self.C, "use_style": self.use_style}

    def save(self, path):
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path):
        with open(path, "rb") as f:
            return pickle.load(f)


def grouped_cv(df, emb, y, groups, style=None, n_pca=16, C=1.0, use_style=False, n_folds=N_FOLDS, seed=SEED):
    """Mean out-of-fold AUROC when whole groups (repositories) are held out; returns (mean, per-fold list)."""
    from sklearn.model_selection import GroupKFold
    y, groups = np.asarray(y, int), np.asarray(groups)
    folds = GroupKFold(n_splits=min(n_folds, len(np.unique(groups))))
    aucs = []
    for tr, te in folds.split(df, y, groups):
        if len(np.unique(y[te])) < 2:
            continue
        m = BinoDroid(n_pca, C, use_style, seed).fit(
            df.iloc[tr], emb[tr], y[tr], None if style is None else style.iloc[tr])
        p = m.predict_proba(df.iloc[te], emb[te], None if style is None else style.iloc[te])
        aucs.append(_auroc(y[te], p))
    return float(np.mean(aucs)), aucs


def select(df, emb, y, groups, style=None, use_style=False, pca_grid=PCA_GRID, c_grid=C_GRID):
    """Grid search for (n_pca, C) by grouped cross-validation; returns (best params, table of all cells)."""
    rows = []
    for k in pca_grid:
        for c in c_grid:
            auc, folds = grouped_cv(df, emb, y, groups, style, k, c, use_style)
            rows.append({"n_pca": k, "C": c, "use_style": use_style, "cv_auroc": auc, "cv_folds": len(folds)})
    table = pd.DataFrame(rows)
    # ties go to the simpler model: fewer components, then stronger regularisation (smaller C)
    best = table.sort_values(["cv_auroc", "n_pca", "C"], ascending=[False, True, True]).iloc[0]
    return {"n_pca": int(best.n_pca), "C": float(best.C), "use_style": use_style, "cv_auroc": float(best.cv_auroc)}, table


def style_enters(auc_without, auc_with, auroc_wild_without, auroc_wild_with, margin=STYLE_MARGIN):
    """The frozen ablation rule: style features are kept only if grouped-CV AUROC rises by at least `margin` AND
    the AUROC on real agent-written code (AIDev, not a gate input) does not fall."""
    return bool(round(auc_with - auc_without, 9) >= margin and auroc_wild_with >= auroc_wild_without)
