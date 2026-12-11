"""
Evaluation metrics calculator and figure generator for Cross-Lingual
Climatological Advisory and Severe Weather Event Identification models.
"""

import os
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure
from sklearn.metrics import (
    accuracy_score,
    auc,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_curve,
)
from sklearn.preprocessing import label_binarize


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")


class MetricsCalculator:
    """Computes live classification metrics, confusion matrices, and ROC figures."""

    def __init__(self, labels, text_widget=None, log_callback=None):
        self.labels = list(labels)
        self.text = text_widget
        self.log_callback = log_callback

        self.precision = []
        self.recall = []
        self.fscore = []
        self.accuracy = []

        self.metrics_df = pd.DataFrame(
            columns=["Algorithm", "Accuracy", "Precision", "Recall", "F1-Score"]
        )
        self.class_report_df = pd.DataFrame()
        self.class_performance_dfs = {}
        self.stored_artifacts = {}

        os.makedirs(RESULTS_DIR, exist_ok=True)

    def calculate_metrics(self, algorithm, predict, y_test, y_score=None, target_name=""):
        """Compute live evaluation metrics and save diagnostic plots."""
        categories = self.labels
        label_indices = list(range(len(categories)))

        a = accuracy_score(y_test, predict) * 100.0
        p = precision_score(y_test, predict, average="macro", zero_division=0) * 100.0
        r = recall_score(y_test, predict, average="macro", zero_division=0) * 100.0
        f = f1_score(y_test, predict, average="macro", zero_division=0) * 100.0

        self.accuracy.append(a)
        self.precision.append(p)
        self.recall.append(r)
        self.fscore.append(f)

        metrics_entry = pd.DataFrame(
            {
                "Algorithm": [algorithm],
                "Accuracy": [a],
                "Precision": [p],
                "Recall": [r],
                "F1-Score": [f],
            }
        )
        if self.metrics_df.empty:
            self.metrics_df = metrics_entry
        else:
            self.metrics_df = pd.concat([self.metrics_df, metrics_entry], ignore_index=True)

        report_text = classification_report(
            y_test,
            predict,
            labels=label_indices,
            target_names=[str(c) for c in categories],
            zero_division=0,
        )

        log_block = (
            f"{algorithm} Accuracy  : {a:.4f}%\n"
            f"{algorithm} Precision : {p:.4f}%\n"
            f"{algorithm} Recall    : {r:.4f}%\n"
            f"{algorithm} F1-Score  : {f:.4f}%\n\n"
            f"{algorithm} Classification Report\n{report_text}"
        )
        if self.log_callback is not None:
            self.log_callback(log_block)
        elif self.text is not None:
            self.text.insert("end", log_block + "\n")
            self.text.see("end")

        conf_matrix = confusion_matrix(y_test, predict, labels=label_indices)
        cr_dict = classification_report(
            y_test,
            predict,
            labels=label_indices,
            target_names=[str(c) for c in categories],
            output_dict=True,
            zero_division=0,
        )

        cr_df = pd.DataFrame(cr_dict).transpose()
        cr_df["Algorithm"] = algorithm
        self.class_report_df = pd.concat([self.class_report_df, cr_df], ignore_index=False)

        for category in categories:
            cat_key = str(category)
            class_entry = pd.DataFrame(
                {
                    "Algorithm": [algorithm],
                    "Precision": [cr_dict[cat_key]["precision"] * 100.0],
                    "Recall": [cr_dict[cat_key]["recall"] * 100.0],
                    "F1-Score": [cr_dict[cat_key]["f1-score"] * 100.0],
                    "Support": [cr_dict[cat_key]["support"]],
                }
            )
            if cat_key not in self.class_performance_dfs:
                self.class_performance_dfs[cat_key] = class_entry
            else:
                self.class_performance_dfs[cat_key] = pd.concat(
                    [self.class_performance_dfs[cat_key], class_entry], ignore_index=True
                )

        # Save Confusion Matrix Figure
        safe_alg = algorithm.replace(" ", "_").replace("[", "").replace("]", "").replace("/", "_")
        cm_fig = self.build_confusion_matrix_figure(conf_matrix, categories, algorithm)
        cm_path = os.path.join(RESULTS_DIR, f"{safe_alg}_confusion_matrix.png")
        cm_fig.savefig(cm_path, dpi=220, bbox_inches="tight")

        roc_fig = None
        roc_path = None
        if y_score is not None and len(categories) >= 2:
            roc_fig = self.build_roc_figure(y_test, y_score, categories, algorithm)
            if roc_fig is not None:
                roc_path = os.path.join(RESULTS_DIR, f"{safe_alg}_roc_curve.png")
                roc_fig.savefig(roc_path, dpi=220, bbox_inches="tight")

        self.stored_artifacts[algorithm] = {
            "conf_matrix": conf_matrix,
            "y_test": np.array(y_test),
            "y_score": np.array(y_score) if y_score is not None else None,
            "cm_path": cm_path,
            "roc_path": roc_path,
            "metrics": {"Accuracy": a, "Precision": p, "Recall": r, "F1-Score": f},
        }
        return {"Accuracy": a, "Precision": p, "Recall": r, "F1-Score": f}

    @staticmethod
    def build_confusion_matrix_figure(conf_matrix, categories, algorithm):
        """Create a Matplotlib Figure for the confusion matrix."""
        fig = Figure(figsize=(6.2, 4.6), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)
        sns.heatmap(
            conf_matrix,
            xticklabels=categories,
            yticklabels=categories,
            annot=True,
            cmap="YlGnBu",
            fmt="g",
            cbar=True,
            ax=ax,
            annot_kws={"color": "black", "weight": "bold"},
        )
        ax.set_title(f"{algorithm} - Confusion Matrix", fontsize=11, fontweight="bold", color="black", pad=10)
        ax.set_ylabel("True Class", fontsize=10, color="black", fontweight="bold")
        ax.set_xlabel("Predicted Class", fontsize=10, color="black", fontweight="bold")
        ax.tick_params(colors="black", labelsize=9)
        fig.tight_layout()
        return fig

    @staticmethod
    def build_roc_figure(y_test, y_score, categories, algorithm):
        """Create a Matplotlib Figure for One-vs-Rest ROC curves."""
        n_classes = len(categories)
        y_test_arr = np.array(y_test)
        if y_test_arr.dtype.kind in {"U", "S", "O"}:
            idx_map = {str(c): i for i, c in enumerate(categories)}
            y_test_num = np.array([idx_map[str(val)] for val in y_test_arr])
        else:
            y_test_num = y_test_arr

        if y_score.ndim != 2 or y_score.shape[1] < n_classes:
            return None

        fig = Figure(figsize=(6.2, 4.6), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)

        if n_classes == 2:
            fpr, tpr, _ = roc_curve(y_test_num, y_score[:, 1])
            roc_auc = auc(fpr, tpr)
            ax.plot(fpr, tpr, linewidth=2.2, label=f"{categories[1]} (AUC = {roc_auc:.3f})")
        else:
            y_test_bin = label_binarize(y_test_num, classes=list(range(n_classes)))
            fpr, tpr, roc_auc = {}, {}, {}
            for i in range(n_classes):
                if np.sum(y_test_bin[:, i]) == 0:
                    continue
                fpr[i], tpr[i], _ = roc_curve(y_test_bin[:, i], y_score[:, i])
                roc_auc[i] = auc(fpr[i], tpr[i])
                ax.plot(fpr[i], tpr[i], linewidth=2.0, label=f"{categories[i]} (AUC = {roc_auc[i]:.3f})")

            fpr["micro"], tpr["micro"], _ = roc_curve(y_test_bin.ravel(), y_score.ravel())
            roc_auc["micro"] = auc(fpr["micro"], tpr["micro"])
            ax.plot(
                fpr["micro"],
                tpr["micro"],
                linestyle="--",
                linewidth=2.5,
                color="black",
                label=f"Micro-Average (AUC = {roc_auc['micro']:.3f})",
            )

        ax.plot([0, 1], [0, 1], "k--", linewidth=1.2, label="Baseline")
        ax.set_title(f"{algorithm} - ROC Curves", fontsize=11, fontweight="bold", color="black")
        ax.set_xlabel("False Positive Rate", fontsize=10, color="black", fontweight="bold")
        ax.set_ylabel("True Positive Rate", fontsize=10, color="black", fontweight="bold")
        ax.tick_params(colors="black", labelsize=9)
        ax.legend(loc="lower right", fontsize=8)
        ax.grid(True, alpha=0.35)
        fig.tight_layout()
        return fig
