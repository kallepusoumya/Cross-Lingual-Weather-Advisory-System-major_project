"""
Interactive chart builders and saved summary plot exporter for model comparison.
"""

import os
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure


THICK_PALETTE = ["#00E5FF", "#FFB300", "#FF7043", "#66BB6A", "#42A5F5", "#F06292"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")


class GraphPlotter:
    """Generates overall and class-specific comparison Figures and PNG files."""

    def __init__(self, metrics_df, class_performance_dfs, target_name=""):
        self.metrics_df = metrics_df
        self.class_performance_dfs = class_performance_dfs
        self.target_name = target_name
        os.makedirs(RESULTS_DIR, exist_ok=True)

    def build_overall_figure(self):
        """Build overall metric comparison figure across evaluated classifiers."""
        df_plot = self.metrics_df.copy()
        df_plot["Algorithm"] = df_plot["Algorithm"].str.replace(r"\s*\[.*?\]", "", regex=True)
        melted_df = pd.melt(
            df_plot,
            id_vars=["Algorithm"],
            value_vars=["Accuracy", "Precision", "Recall", "F1-Score"],
            var_name="Parameters",
            value_name="Value",
        )

        fig = Figure(figsize=(8.6, 4.8), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)
        sns.barplot(
            x="Parameters",
            y="Value",
            hue="Algorithm",
            data=melted_df,
            palette=THICK_PALETTE[: max(1, df_plot["Algorithm"].nunique())],
            ax=ax,
        )
        title_suffix = f" ({self.target_name})" if self.target_name else ""
        ax.set_title(f"Classifier Performance Comparison{title_suffix}", fontsize=12, fontweight="bold", color="black")
        ax.set_ylabel("Score (%)", fontsize=10, fontweight="bold", color="black")
        ax.set_xlabel("Evaluation Metrics", fontsize=10, fontweight="bold", color="black")
        ax.set_ylim(0, 112)
        ax.tick_params(colors="black", labelsize=9)
        ax.legend(title="Classifiers", loc="lower right", fontsize=8)

        for container in ax.containers:
            ax.bar_label(container, fmt="%.1f", padding=2, fontsize=8, color="black", fontweight="bold")

        fig.tight_layout()
        return fig

    def build_class_figure(self, class_name):
        """Build class-specific comparison figure for a selected class label."""
        class_df = self.class_performance_dfs[class_name].copy()
        class_df["Algorithm"] = class_df["Algorithm"].str.replace(r"\s*\[.*?\]", "", regex=True)
        melted_class_df = pd.melt(
            class_df,
            id_vars=["Algorithm"],
            value_vars=["Precision", "Recall", "F1-Score"],
            var_name="Parameters",
            value_name="Value",
        )

        fig = Figure(figsize=(8.6, 4.8), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)
        sns.barplot(
            x="Parameters",
            y="Value",
            hue="Algorithm",
            data=melted_class_df,
            palette=THICK_PALETTE[: max(1, class_df["Algorithm"].nunique())],
            ax=ax,
        )
        ax.set_title(
            f"Class '{class_name}' Performance ({self.target_name})",
            fontsize=12,
            fontweight="bold",
            color="black",
        )
        ax.set_ylabel("Score (%)", fontsize=10, fontweight="bold", color="black")
        ax.set_xlabel("Metrics", fontsize=10, fontweight="bold", color="black")
        ax.set_ylim(0, 112)
        ax.tick_params(colors="black", labelsize=9)
        ax.legend(title="Classifiers", loc="lower right", fontsize=8)

        for container in ax.containers:
            ax.bar_label(container, fmt="%.1f", padding=2, fontsize=8, color="black", fontweight="bold")

        fig.tight_layout()
        return fig

    def save_all(self):
        """Save overall and per-class comparison plots to the results folder."""
        safe_target = self.target_name.replace(" ", "_") if self.target_name else "overall"
        fig_overall = self.build_overall_figure()
        overall_path = os.path.join(RESULTS_DIR, f"{safe_target}_classifier_performance.png")
        fig_overall.savefig(overall_path, dpi=220, bbox_inches="tight")

        saved_paths = [overall_path]
        for class_name in self.class_performance_dfs:
            fig_cls = self.build_class_figure(class_name)
            cls_path = os.path.join(RESULTS_DIR, f"{safe_target}_class_{class_name}_performance.png")
            fig_cls.savefig(cls_path, dpi=220, bbox_inches="tight")
            saved_paths.append(cls_path)
        return saved_paths
