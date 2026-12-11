"""
Decision Tree with Minimal Cost-Complexity Pruning (DTCCP) Classifier.
Uses supervised discriminant projection with stratified cross-validation
for optimal cost-complexity pruning alpha selection.
"""

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.utils.validation import check_array, check_is_fitted, check_X_y
from tqdm import tqdm


class DecisionTreeCCPClassifier(BaseEstimator, ClassifierMixin):
    """Decision Tree Classifier with Minimal Cost-Complexity Pruning (CCP)."""

    def __init__(
        self,
        criterion="gini",
        max_depth=None,
        min_samples_split=2,
        min_samples_leaf=1,
        cv_folds=5,
        max_alpha_candidates=25,
        random_state=42,
    ):
        self.criterion = criterion
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.min_samples_leaf = min_samples_leaf
        self.cv_folds = cv_folds
        self.max_alpha_candidates = max_alpha_candidates
        self.random_state = random_state

    @staticmethod
    def _build_projection():
        return Pipeline([
            ("scaler", StandardScaler()),
            ("lda", LinearDiscriminantAnalysis()),
        ])

    def fit(self, X, y):
        """Fit Decision Tree and select optimal cost-complexity pruning parameter."""
        X, y = check_X_y(X, y, accept_sparse=False)
        self.classes_ = np.unique(y)

        # Compute candidate pruning alphas on projected training space
        proj_preview = self._build_projection()
        X_proj_preview = proj_preview.fit_transform(X, y)

        base_tree = DecisionTreeClassifier(
            criterion=self.criterion,
            max_depth=self.max_depth,
            min_samples_split=self.min_samples_split,
            min_samples_leaf=self.min_samples_leaf,
            random_state=self.random_state,
        )
        path = base_tree.cost_complexity_pruning_path(X_proj_preview, y)
        ccp_alphas = np.unique(np.maximum(path.ccp_alphas, 0.0))

        if len(ccp_alphas) > 1:
            ccp_alphas = ccp_alphas[:-1]

        if len(ccp_alphas) > self.max_alpha_candidates:
            indices = np.linspace(0, len(ccp_alphas) - 1, self.max_alpha_candidates, dtype=int)
            ccp_alphas = ccp_alphas[indices]

        min_class_count = int(np.min(np.bincount(y))) if np.issubdtype(y.dtype, np.integer) else 2
        n_splits = max(2, min(self.cv_folds, min_class_count))
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=self.random_state)

        best_alpha = 0.0
        best_score = -1.0
        alpha_scores = []

        for alpha in tqdm(ccp_alphas, desc="Optimizing DTCCP Pruning Alpha", unit="alpha"):
            candidate_pipe = Pipeline([
                ("scaler", StandardScaler()),
                ("lda", LinearDiscriminantAnalysis()),
                (
                    "dt",
                    DecisionTreeClassifier(
                        criterion=self.criterion,
                        max_depth=self.max_depth,
                        min_samples_split=self.min_samples_split,
                        min_samples_leaf=self.min_samples_leaf,
                        ccp_alpha=float(alpha),
                        random_state=self.random_state,
                    ),
                ),
            ])
            scores = cross_val_score(candidate_pipe, X, y, cv=cv, scoring="accuracy")
            mean_score = float(np.mean(scores))
            alpha_scores.append((float(alpha), mean_score))
            if mean_score > best_score:
                best_score = mean_score
                best_alpha = float(alpha)

        self.best_ccp_alpha_ = best_alpha
        self.cv_best_accuracy_ = best_score
        self.alpha_scores_ = alpha_scores

        self.projection_ = self._build_projection()
        X_proc = self.projection_.fit_transform(X, y)

        self.tree_ = DecisionTreeClassifier(
            criterion=self.criterion,
            max_depth=self.max_depth,
            min_samples_split=self.min_samples_split,
            min_samples_leaf=self.min_samples_leaf,
            ccp_alpha=self.best_ccp_alpha_,
            random_state=self.random_state,
        )
        self.tree_.fit(X_proc, y)
        self.feature_importances_ = self.tree_.feature_importances_
        self.tree_depth_ = self.tree_.get_depth()
        self.n_leaves_ = self.tree_.get_n_leaves()
        return self

    def predict(self, X):
        """Predict class labels for input samples."""
        check_is_fitted(self, ["tree_", "projection_"])
        X = check_array(X, accept_sparse=False)
        X_proc = self.projection_.transform(X)
        return self.tree_.predict(X_proc)

    def predict_proba(self, X):
        """Predict class probabilities for input samples."""
        check_is_fitted(self, ["tree_", "projection_"])
        X = check_array(X, accept_sparse=False)
        X_proc = self.projection_.transform(X)
        return self.tree_.predict_proba(X_proc)

    def score(self, X, y):
        """Return mean accuracy on the given test data and labels."""
        return float(np.mean(self.predict(X) == y))
