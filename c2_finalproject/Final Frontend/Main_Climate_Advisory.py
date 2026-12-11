"""
Cross-Lingual Climatological Advisory Dissemination and
Severe Weather Event Identification Models.
"""

# ==========================================
# Standard Library Imports
# ==========================================
import json
import os
os.environ.setdefault("USE_TF", "0")
import re
import threading
from collections import Counter
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk

# ==========================================
# Numerical & Data Processing
# ==========================================
import joblib
import numpy as np
import pandas as pd
from imblearn.under_sampling import RandomUnderSampler
from tqdm import tqdm

# ==========================================
# Visualization & Interactive Canvas
# ==========================================
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from PIL import Image, ImageTk
import seaborn as sns
from wordcloud import WordCloud

# ==========================================
# Natural Language Processing & MPNet
# ==========================================
import nltk
from nltk import pos_tag
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize
from nltk.util import ngrams
import torch
from transformers import MPNetModel, MPNetTokenizer

# ==========================================
# Machine Learning Classifiers
# ==========================================
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler
from sklearn.svm import SVC

# ==========================================
# Local Application Modules
# ==========================================
from DTCCP import DecisionTreeCCPClassifier
from graphs import GraphPlotter
from metrics_calculator import MetricsCalculator
from mongo_db import PersistentMongoStore
from xai_advisory import GeminiAPIError, analyze_live_input, verify_batch_predictions

# Quietly ensure required NLTK linguistic resources are ready
for _pkg in [
    "punkt",
    "punkt_tab",
    "stopwords",
    "wordnet",
    "averaged_perceptron_tagger",
    "averaged_perceptron_tagger_eng",
]:
    nltk.download(_pkg, quiet=True)


# ==========================================
# Global Configuration & Domain Constants
# ==========================================
APP_TITLE = (
    "Cross-Lingual Climatological Advisory Dissemination and "
    "Severe Weather Event Identification Models"
)
ADMIN_ROLE = "Climatology Administrator"
USER_ROLE = "Weather Advisory Analyst"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = os.path.join(BASE_DIR, "Dataset")
MODEL_DIR = os.path.join(BASE_DIR, "model")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(DATASET_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

TARGET_COLS = ["Weather Event Type", "Severity"]
MPNET_MODEL_NAME = "microsoft/mpnet-base"

STATIONS = [
    "Coastal Observatory",
    "Inland Synoptic Center",
    "Mountain Weather Station",
    "Tropical Cyclone Hub",
    "Global Climate Center",
]
LANGUAGES = ["English", "Hindi", "Telugu", "Spanish", "French", "Tamil", "Arabic"]
AGENCIES = ["IMD", "WMO", "NOAA", "Regional Meteorological Center"]

COLORS = {
    "bg_main": "#E0F7FA",
    "header": "#00BCD4",
    "card_1": "#29B6F6",
    "card_2": "#66BB6A",
    "card_3": "#FFD54F",
    "card_4": "#FF8A65",
    "btn_upload": "#29B6F6",
    "btn_prep": "#26C6DA",
    "btn_eda": "#66BB6A",
    "btn_mpnet": "#FFCA28",
    "btn_rfc": "#FF8A65",
    "btn_mnb": "#CE93D8",
    "btn_svc": "#4DD0E1",
    "btn_dtccp": "#9CCC65",
    "btn_compare": "#FFD54F",
    "btn_input": "#00E5FF",
    "btn_testcase": "#FFB300",
    "btn_csv": "#66BB6A",
    "btn_logout": "#FF5252",
    "btn_auth": "#4DD0E1",
    "panel_bg": "#B2EBF2",
    "text_bg": "#FFFFFF",
    "fg": "#000000",
}


class ClimateAdvisoryApp:
    """Interactive Tkinter application for Climatological Advisory & Weather Identification."""

    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        self.root.geometry(f"{min(screen_w, 1366)}x{min(screen_h - 60, 768)}+0+0")
        self.root.minsize(1024, 660)
        try:
            self.root.state("zoomed")
        except Exception:
            pass
        self.root.configure(bg=COLORS["bg_main"])

        self.mongo = PersistentMongoStore()
        self.current_user = None
        self.df = None
        self.X_texts = None
        self.Y_dict = {}
        self.label_encoders = {}
        self.features = None
        self.features_dict = {}
        self.labels_dict = {}
        self.metrics_calculators = {}
        self.trained_models = {}
        self.mpnet_tokenizer = None
        self.mpnet_model = None
        self.latest_predictions_df = None
        self.is_busy = False

        self._setup_styles()
        self._load_background(screen_w, screen_h)
        self._build_layout()
        self.show_login_screen()

    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TNotebook", background=COLORS["panel_bg"], borderwidth=2)
        style.configure(
            "TNotebook.Tab",
            background="#80DEEA",
            foreground=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
            padding=[12, 6],
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", "#FFD54F")],
            foreground=[("selected", COLORS["fg"])],
        )
        style.configure(
            "Treeview",
            background="#FFFFFF",
            foreground=COLORS["fg"],
            fieldbackground="#FFFFFF",
            font=("Segoe UI", 9),
            rowheight=24,
        )
        style.configure(
            "Treeview.Heading",
            background="#26C6DA",
            foreground=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
        )
        style.configure("TCombobox", foreground=COLORS["fg"], fieldbackground="#FFFFFF")

    def _load_background(self, width, height):
        bg_path = os.path.join(BASE_DIR, "background.png")
        if os.path.exists(bg_path):
            img = Image.open(bg_path).resize((width, height))
            self.bg_photo = ImageTk.PhotoImage(img)
            bg_lbl = tk.Label(self.root, image=self.bg_photo)
            bg_lbl.place(x=0, y=0, relwidth=1, relheight=1)

    def _build_layout(self):
        # Top Title Banner
        self.header_frame = tk.Frame(self.root, bg=COLORS["header"], bd=3, relief="ridge")
        self.header_frame.pack(fill="x", padx=10, pady=(8, 4))

        self.title_label = tk.Label(
            self.header_frame,
            text=APP_TITLE,
            bg=COLORS["header"],
            fg=COLORS["fg"],
            font=("Segoe UI", 15, "bold"),
            pady=10,
            wraplength=1180,
        )
        self.title_label.pack(side="left", padx=16, expand=True, fill="x")

        db_stats = self.mongo.get_collection_stats()
        db_badge_text = f"MongoDB Active ({db_stats['mode']})\nAccounts: {db_stats['personnel_count']}"
        self.db_badge = tk.Label(
            self.header_frame,
            text=db_badge_text,
            bg=COLORS["card_3"],
            fg=COLORS["fg"],
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=6,
            bd=2,
            relief="solid",
        )
        self.db_badge.pack(side="right", padx=12, pady=6)

        # KPI Cards Strip
        self.kpi_frame = tk.Frame(self.root, bg=COLORS["bg_main"])
        self.kpi_frame.pack(fill="x", padx=10, pady=4)

        self.kpi_vars = {
            "records": tk.StringVar(value="Dataset Records: Not Loaded"),
            "targets": tk.StringVar(value="Targets: Weather Event Type, Severity"),
            "accuracy": tk.StringVar(value="Live Best Accuracy: Pending Evaluation"),
            "session": tk.StringVar(value="Session: Guest Access"),
        }
        card_colors = [COLORS["card_1"], COLORS["card_2"], COLORS["card_3"], COLORS["card_4"]]
        for (key, var), color in zip(self.kpi_vars.items(), card_colors):
            card = tk.Label(
                self.kpi_frame,
                textvariable=var,
                bg=color,
                fg=COLORS["fg"],
                font=("Segoe UI", 10, "bold"),
                bd=2,
                relief="raised",
                padx=10,
                pady=8,
            )
            card.pack(side="left", expand=True, fill="x", padx=4)

        # Main Split Workspace
        self.workspace = tk.Frame(self.root, bg=COLORS["bg_main"])
        self.workspace.pack(fill="both", expand=True, padx=10, pady=6)

        # Left/Center Interactive Dashboard Notebook
        self.notebook = ttk.Notebook(self.workspace)
        self.notebook.pack(side="left", fill="both", expand=True, padx=(0, 8))

        self.tab_console = tk.Frame(self.notebook, bg=COLORS["panel_bg"], bd=2, relief="groove")
        self.tab_dataset = tk.Frame(self.notebook, bg=COLORS["panel_bg"], bd=2, relief="groove")
        self.tab_eda = tk.Frame(self.notebook, bg=COLORS["panel_bg"], bd=2, relief="groove")
        self.tab_metrics = tk.Frame(self.notebook, bg=COLORS["panel_bg"], bd=2, relief="groove")
        self.tab_predict = tk.Frame(self.notebook, bg=COLORS["panel_bg"], bd=2, relief="groove")

        self.notebook.add(self.tab_console, text="  Operation Console  ")
        self.notebook.add(self.tab_dataset, text="  Dataset Dashboard  ")
        self.notebook.add(self.tab_eda, text="  NLP EDA Dashboard  ")
        self.notebook.add(self.tab_metrics, text="  Model Comparison  ")
        self.notebook.add(self.tab_predict, text="  Advisory Predictions  ")

        self._init_console_tab()
        self._init_dataset_tab()
        self._init_eda_tab()
        self._init_metrics_tab()
        self._init_prediction_tab()

        # Right Sidebar for Action Controls
        self.sidebar = tk.Frame(
            self.workspace, bg=COLORS["panel_bg"], width=280, bd=3, relief="ridge"
        )
        self.sidebar.pack(side="right", fill="y")
        self.sidebar.pack_propagate(False)

        self.sidebar_title = tk.Label(
            self.sidebar,
            text="Control Panel",
            bg="#00BCD4",
            fg=COLORS["fg"],
            font=("Segoe UI", 12, "bold"),
            pady=8,
            bd=2,
            relief="solid",
        )
        self.sidebar_title.pack(fill="x", padx=8, pady=(8, 6))

        sidebar_scroll_wrapper = tk.Frame(self.sidebar, bg=COLORS["panel_bg"])
        sidebar_scroll_wrapper.pack(fill="both", expand=True, padx=6, pady=4)
        sidebar_scroll_wrapper.rowconfigure(0, weight=1)
        sidebar_scroll_wrapper.columnconfigure(0, weight=1)

        self.sidebar_canvas = tk.Canvas(
            sidebar_scroll_wrapper,
            bg=COLORS["panel_bg"],
            highlightthickness=0,
            bd=0,
        )
        sidebar_scrollbar = tk.Scrollbar(
            sidebar_scroll_wrapper,
            orient="vertical",
            command=self.sidebar_canvas.yview,
        )
        self.sidebar_canvas.configure(yscrollcommand=sidebar_scrollbar.set)
        self.sidebar_canvas.grid(row=0, column=0, sticky="nsew")
        sidebar_scrollbar.grid(row=0, column=1, sticky="ns")

        self.buttons_container = tk.Frame(self.sidebar_canvas, bg=COLORS["panel_bg"])
        self._sidebar_window_id = self.sidebar_canvas.create_window(
            (0, 0), window=self.buttons_container, anchor="nw"
        )

        def _on_buttons_configure(_event):
            self.sidebar_canvas.configure(scrollregion=self.sidebar_canvas.bbox("all"))

        def _on_canvas_configure(event):
            self.sidebar_canvas.itemconfigure(self._sidebar_window_id, width=event.width)

        def _on_sidebar_mousewheel(event):
            if event.delta:
                self.sidebar_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.buttons_container.bind("<Configure>", _on_buttons_configure)
        self.sidebar_canvas.bind("<Configure>", _on_canvas_configure)
        self.sidebar_canvas.bind("<Enter>", lambda _e: self.sidebar_canvas.bind_all("<MouseWheel>", _on_sidebar_mousewheel))
        self.sidebar_canvas.bind("<Leave>", lambda _e: self.sidebar_canvas.unbind_all("<MouseWheel>"))

    def _init_console_tab(self):
        status_bar = tk.Frame(self.tab_console, bg="#80DEEA", bd=2, relief="solid")
        status_bar.pack(fill="x", padx=8, pady=6)

        self.status_var = tk.StringVar(value="System Ready - Please sign up or log in.")
        tk.Label(
            status_bar,
            textvariable=self.status_var,
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
            padx=8,
            pady=4,
        ).pack(side="left")

        self.progress = ttk.Progressbar(status_bar, mode="indeterminate", length=200)
        self.progress.pack(side="right", padx=8, pady=4)

        text_frame = tk.Frame(self.tab_console, bg=COLORS["panel_bg"])
        text_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        text_frame.rowconfigure(0, weight=1)
        text_frame.columnconfigure(0, weight=1)

        self.text = tk.Text(
            text_frame,
            bg=COLORS["text_bg"],
            fg=COLORS["fg"],
            insertbackground=COLORS["fg"],
            font=("Consolas", 10),
            wrap="word",
            bd=2,
            relief="solid",
        )
        scroll = tk.Scrollbar(text_frame, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

    def _init_dataset_tab(self):
        ctrl = tk.Frame(self.tab_dataset, bg="#80DEEA", bd=2, relief="solid")
        ctrl.pack(fill="x", padx=8, pady=6)

        tk.Label(
            ctrl,
            text="Select Analytics View:",
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=8, pady=6)

        self.dataset_view_var = tk.StringVar(value="Weather Event Type Distribution")
        self.dataset_selector = ttk.Combobox(
            ctrl,
            textvariable=self.dataset_view_var,
            values=[
                "Weather Event Type Distribution",
                "Severity Distribution",
                "Language Coverage",
                "Region Coverage",
                "Event vs Severity Matrix",
                "Temperature vs Wind Telemetry",
            ],
            state="readonly",
            width=34,
        )
        self.dataset_selector.pack(side="left", padx=6, pady=6)
        self.dataset_selector.bind("<<ComboboxSelected>>", lambda _e: self.render_dataset_chart())

        tk.Button(
            ctrl,
            text="Refresh Chart",
            command=self.render_dataset_chart,
            bg="#FFD54F",
            fg=COLORS["fg"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
        ).pack(side="left", padx=6)

        self.dataset_canvas_frame = tk.Frame(self.tab_dataset, bg="#FFFFFF", bd=2, relief="solid")
        self.dataset_canvas_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _init_eda_tab(self):
        ctrl = tk.Frame(self.tab_eda, bg="#80DEEA", bd=2, relief="solid")
        ctrl.pack(fill="x", padx=8, pady=6)

        tk.Label(
            ctrl,
            text="Select NLP Chart:",
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=8, pady=6)

        self.eda_view_var = tk.StringVar(value="Advisory WordCloud")
        self.eda_selector = ttk.Combobox(
            ctrl,
            textvariable=self.eda_view_var,
            values=[
                "Advisory WordCloud",
                "Top 20 Frequent Words",
                "Document Length Distribution",
                "POS Tag Frequency",
                "Top 20 Bigrams",
            ],
            state="readonly",
            width=30,
        )
        self.eda_selector.pack(side="left", padx=6, pady=6)
        self.eda_selector.bind("<<ComboboxSelected>>", lambda _e: self.render_eda_chart())

        tk.Button(
            ctrl,
            text="Render View",
            command=self.render_eda_chart,
            bg="#66BB6A",
            fg=COLORS["fg"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
        ).pack(side="left", padx=6)

        self.eda_canvas_frame = tk.Frame(self.tab_eda, bg="#FFFFFF", bd=2, relief="solid")
        self.eda_canvas_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _init_metrics_tab(self):
        ctrl = tk.Frame(self.tab_metrics, bg="#80DEEA", bd=2, relief="solid")
        ctrl.pack(fill="x", padx=8, pady=6)

        tk.Label(
            ctrl,
            text="Target:",
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(8, 4), pady=6)

        self.metric_target_var = tk.StringVar(value="Weather Event Type")
        self.metric_target_selector = ttk.Combobox(
            ctrl,
            textvariable=self.metric_target_var,
            values=TARGET_COLS,
            state="readonly",
            width=20,
        )
        self.metric_target_selector.pack(side="left", padx=4, pady=6)
        self.metric_target_selector.bind("<<ComboboxSelected>>", lambda _e: self.render_metrics_dashboard())

        tk.Label(
            ctrl,
            text="Visualization:",
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(10, 4), pady=6)

        self.metric_plot_var = tk.StringVar(value="Overall Classifier Comparison")
        self.metric_plot_selector = ttk.Combobox(
            ctrl,
            textvariable=self.metric_plot_var,
            values=[
                "Overall Classifier Comparison",
                "Confusion Matrix (Proposed DTCCP)",
                "ROC-AUC Curve (Proposed DTCCP)",
                "Confusion Matrix (RFC)",
                "Confusion Matrix (MNB)",
                "Confusion Matrix (SVC)",
            ],
            state="readonly",
            width=30,
        )
        self.metric_plot_selector.pack(side="left", padx=4, pady=6)
        self.metric_plot_selector.bind("<<ComboboxSelected>>", lambda _e: self.render_metrics_dashboard())

        tk.Button(
            ctrl,
            text="Update Dashboard",
            command=self.render_metrics_dashboard,
            bg="#FFD54F",
            fg=COLORS["fg"],
            font=("Segoe UI", 9, "bold"),
            padx=10,
        ).pack(side="left", padx=6)

        # Top split: Live Measured Metrics Table
        table_frame = tk.Frame(self.tab_metrics, bg="#FFFFFF", bd=2, relief="solid", height=150)
        table_frame.pack(fill="x", padx=8, pady=(0, 6))
        table_frame.pack_propagate(False)
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        cols = ("Algorithm", "Accuracy", "Precision", "Recall", "F1-Score")
        self.metrics_tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=5)
        for col in cols:
            self.metrics_tree.heading(col, text=col)
            self.metrics_tree.column(col, anchor="center", width=150 if col != "Algorithm" else 260)
        metrics_scroll_y = tk.Scrollbar(table_frame, orient="vertical", command=self.metrics_tree.yview)
        self.metrics_tree.configure(yscrollcommand=metrics_scroll_y.set)
        self.metrics_tree.grid(row=0, column=0, sticky="nsew")
        metrics_scroll_y.grid(row=0, column=1, sticky="ns")

        self.metrics_canvas_frame = tk.Frame(self.tab_metrics, bg="#FFFFFF", bd=2, relief="solid")
        self.metrics_canvas_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _init_prediction_tab(self):
        banner = tk.Frame(self.tab_predict, bg="#80DEEA", bd=2, relief="solid")
        banner.pack(fill="x", padx=8, pady=6)

        self.pred_summary_var = tk.StringVar(
            value="Advisory Prediction Hub - Select an Analyst action from the Control Panel."
        )
        tk.Label(
            banner,
            textvariable=self.pred_summary_var,
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
            padx=10,
            pady=6,
        ).pack(side="left")

        split = tk.PanedWindow(self.tab_predict, orient="vertical", bg=COLORS["panel_bg"], sashwidth=6)
        split.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        table_holder = tk.Frame(split, bg="#FFFFFF", bd=2, relief="solid")
        table_holder.rowconfigure(0, weight=1)
        table_holder.columnconfigure(0, weight=1)
        pred_cols = ("ID", "Language", "Input Summary", "Weather Event Type", "Severity", "Advisory Notes")
        self.pred_tree = ttk.Treeview(table_holder, columns=pred_cols, show="headings", height=6)
        widths = [90, 90, 260, 150, 100, 320]
        for col, w in zip(pred_cols, widths):
            self.pred_tree.heading(col, text=col)
            self.pred_tree.column(col, width=w, anchor="w", minwidth=60, stretch=False)
        pred_scroll_y = tk.Scrollbar(table_holder, orient="vertical", command=self.pred_tree.yview)
        pred_scroll_x = tk.Scrollbar(table_holder, orient="horizontal", command=self.pred_tree.xview)
        self.pred_tree.configure(yscrollcommand=pred_scroll_y.set, xscrollcommand=pred_scroll_x.set)
        self.pred_tree.grid(row=0, column=0, sticky="nsew")
        pred_scroll_y.grid(row=0, column=1, sticky="ns")
        pred_scroll_x.grid(row=1, column=0, sticky="ew")
        self.pred_tree.bind("<<TreeviewSelect>>", self._on_pred_row_select)

        # Scrollable Advisory Note detail viewer for full multi-line output
        note_holder = tk.Frame(split, bg="#FFFFFF", bd=2, relief="solid")
        note_holder.rowconfigure(1, weight=1)
        note_holder.columnconfigure(0, weight=1)
        tk.Label(
            note_holder,
            text="Full Advisory Note Details (Select any row above to inspect full output):",
            bg="#80DEEA",
            fg=COLORS["fg"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            padx=8,
            pady=4,
        ).grid(row=0, column=0, columnspan=2, sticky="ew")
        self.pred_note_text = tk.Text(
            note_holder,
            height=4,
            bg="#FFFFFF",
            fg=COLORS["fg"],
            font=("Segoe UI", 10),
            wrap="word",
            bd=0,
            padx=8,
            pady=6,
            state="disabled",
        )
        note_scroll_y = tk.Scrollbar(note_holder, orient="vertical", command=self.pred_note_text.yview)
        self.pred_note_text.configure(yscrollcommand=note_scroll_y.set)
        self.pred_note_text.grid(row=1, column=0, sticky="nsew")
        note_scroll_y.grid(row=1, column=1, sticky="ns")

        self.pred_canvas_frame = tk.Frame(split, bg="#FFFFFF", bd=2, relief="solid")
        split.add(table_holder, minsize=140)
        split.add(note_holder, minsize=130)
        split.add(self.pred_canvas_frame, minsize=180)

    # ==========================================
    # UI Helper Methods
    # ==========================================
    def _embed_figure(self, container, fig):
        for child in container.winfo_children():
            child.destroy()
        canvas = FigureCanvasTkAgg(fig, master=container)
        canvas.draw()
        toolbar = NavigationToolbar2Tk(canvas, container)
        toolbar.update()
        toolbar.pack(side="top", fill="x")
        canvas.get_tk_widget().pack(side="top", fill="both", expand=True)

    def _log(self, message, clear=False):
        def _write():
            if clear:
                self.text.delete("1.0", tk.END)
            self.text.insert(tk.END, message + "\n")
            self.text.see(tk.END)

        self.root.after(0, _write)

    def _set_busy(self, busy, status_text=None):
        def _update():
            self.is_busy = busy
            if status_text:
                self.status_var.set(status_text)
            if busy:
                self.progress.start(12)
            else:
                self.progress.stop()

        self.root.after(0, _update)

    def _clear_sidebar(self):
        for widget in self.buttons_container.winfo_children():
            widget.destroy()
        if hasattr(self, "sidebar_canvas"):
            self.sidebar_canvas.yview_moveto(0)

    def _add_sidebar_button(self, label, command, bg_color):
        btn = tk.Button(
            self.buttons_container,
            text=label,
            command=command,
            bg=bg_color,
            fg=COLORS["fg"],
            activebackground="#FFD54F",
            activeforeground=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
            bd=2,
            relief="raised",
            pady=7,
            cursor="hand2",
        )
        btn.pack(fill="x", pady=4)
        return btn

    def _refresh_db_badge(self):
        stats = self.mongo.get_collection_stats()
        self.db_badge.config(
            text=f"MongoDB Active ({stats['mode']})\nAccounts: {stats['personnel_count']} | Logs: {stats['prediction_logs_count']}"
        )

    # ==========================================
    # Role Screens & MongoDB Auth
    # ==========================================
    def show_login_screen(self):
        self.current_user = None
        self.kpi_vars["session"].set("Session: Guest Access")
        self.sidebar_title.config(text="Personnel Access")
        self._clear_sidebar()
        self._add_sidebar_button(f"{ADMIN_ROLE} Signup", lambda: self.open_signup_dialog(ADMIN_ROLE), "#29B6F6")
        self._add_sidebar_button(f"{USER_ROLE} Signup", lambda: self.open_signup_dialog(USER_ROLE), "#66BB6A")
        self._add_sidebar_button(f"{ADMIN_ROLE} Login", lambda: self.open_login_dialog(ADMIN_ROLE), "#FFB300")
        self._add_sidebar_button(f"{USER_ROLE} Login", lambda: self.open_login_dialog(USER_ROLE), "#00E5FF")
        self._add_sidebar_button("Exit Application", self.root.destroy, COLORS["btn_logout"])
        self.status_var.set("System Ready - Select Signup or Login from the Control Panel.")
        self._refresh_db_badge()

    def show_admin_buttons(self):
        self.sidebar_title.config(text="Administrator Pipeline")
        self._clear_sidebar()
        self._add_sidebar_button("Upload Weather Dataset", self.upload_dataset, COLORS["btn_upload"])
        self._add_sidebar_button("Preprocess Advisories", self.preprocess_dataset_action, COLORS["btn_prep"])
        self._add_sidebar_button("Interactive NLP EDA", self.eda_nlp_analysis, COLORS["btn_eda"])
        self._add_sidebar_button("MPNet Feature Extraction", self.feature_extraction_action, COLORS["btn_mpnet"])
        self._add_sidebar_button("Random Forest (RFC)", lambda: self.run_classifier("RFC"), COLORS["btn_rfc"])
        self._add_sidebar_button("Multinomial NB (MNB)", lambda: self.run_classifier("MNB"), COLORS["btn_mnb"])
        self._add_sidebar_button("Support Vector (SVC)", lambda: self.run_classifier("SVC"), COLORS["btn_svc"])
        self._add_sidebar_button("Proposed DTCCP Model", lambda: self.run_classifier("Proposed"), COLORS["btn_dtccp"])
        self._add_sidebar_button("Comparison Dashboard", self.open_comparison_dashboard, COLORS["btn_compare"])
        self._add_sidebar_button("Logout", self.show_login_screen, COLORS["btn_logout"])

    def show_user_buttons(self):
        # Analyst side strictly contains: Prediction from Input, Prediction from Test Cases, Prediction from CSV, Logout
        self.sidebar_title.config(text="Advisory Prediction")
        self._clear_sidebar()
        self._add_sidebar_button("Prediction from Input", self.prediction_from_input, COLORS["btn_input"])
        self._add_sidebar_button("Prediction from Test Cases", self.prediction_from_test_cases, COLORS["btn_testcase"])
        self._add_sidebar_button("Prediction from CSV", self.prediction_from_csv, COLORS["btn_csv"])
        self._add_sidebar_button("Logout", self.show_login_screen, COLORS["btn_logout"])
        self.notebook.select(self.tab_predict)

    def open_signup_dialog(self, role):
        win = tk.Toplevel(self.root)
        win.title(f"{role} Registration")
        win.geometry("460x560")
        win.configure(bg="#E0F7FA")
        win.grab_set()

        tk.Label(
            win,
            text=f"{role} Registration",
            bg="#00BCD4",
            fg=COLORS["fg"],
            font=("Segoe UI", 13, "bold"),
            pady=8,
        ).pack(fill="x", padx=12, pady=10)

        form = tk.Frame(win, bg="#E0F7FA")
        form.pack(fill="both", expand=True, padx=20, pady=4)

        entries = {}
        fields = [
            ("Full Name", "entry", ""),
            ("Officer Username", "entry", ""),
            ("Email Address", "entry", ""),
            ("Meteorological Station / Region", "combo", STATIONS),
            ("Preferred Advisory Language", "combo", LANGUAGES),
            ("Agency / Organization", "combo", AGENCIES),
            ("Password", "password", ""),
            ("Confirm Password", "password", ""),
        ]

        for label_text, ftype, opts in fields:
            tk.Label(
                form, text=label_text, bg="#E0F7FA", fg=COLORS["fg"], font=("Segoe UI", 9, "bold"), anchor="w"
            ).pack(fill="x", pady=(4, 1))
            if ftype == "combo":
                var = tk.StringVar(value=opts[0])
                widget = ttk.Combobox(form, textvariable=var, values=opts, state="readonly")
                widget.pack(fill="x", pady=(0, 3))
                entries[label_text] = var
            elif ftype == "password":
                widget = tk.Entry(form, show="*", bg="#FFFFFF", fg=COLORS["fg"], font=("Segoe UI", 10))
                widget.pack(fill="x", pady=(0, 3))
                entries[label_text] = widget
            else:
                widget = tk.Entry(form, bg="#FFFFFF", fg=COLORS["fg"], font=("Segoe UI", 10))
                widget.pack(fill="x", pady=(0, 3))
                entries[label_text] = widget

        def submit():
            vals = {k: (v.get().strip() if hasattr(v, "get") else "") for k, v in entries.items()}
            if any(not val for val in vals.values()):
                messagebox.showerror("Validation Error", "Please complete all registration fields.", parent=win)
                return
            if vals["Password"] != vals["Confirm Password"]:
                messagebox.showerror("Validation Error", "Passwords do not match.", parent=win)
                return

            ok, msg = self.mongo.register_user({
                "full_name": vals["Full Name"],
                "username": vals["Officer Username"],
                "email": vals["Email Address"],
                "station_region": vals["Meteorological Station / Region"],
                "preferred_language": vals["Preferred Advisory Language"],
                "agency": vals["Agency / Organization"],
                "role": role,
                "password": vals["Password"],
            })
            if ok:
                self._refresh_db_badge()
                messagebox.showinfo("Registration Complete", msg, parent=win)
                win.destroy()
            else:
                messagebox.showerror("Registration Failed", msg, parent=win)

        tk.Button(
            win,
            text=f"Register {role}",
            command=submit,
            bg="#66BB6A",
            fg=COLORS["fg"],
            font=("Segoe UI", 11, "bold"),
            pady=8,
        ).pack(fill="x", padx=20, pady=12)

    def open_login_dialog(self, role):
        win = tk.Toplevel(self.root)
        win.title(f"{role} Authentication")
        win.geometry("430x400")
        win.configure(bg="#E0F7FA")
        win.grab_set()

        tk.Label(
            win,
            text=f"{role} Login",
            bg="#FFB300",
            fg=COLORS["fg"],
            font=("Segoe UI", 13, "bold"),
            pady=8,
        ).pack(fill="x", padx=12, pady=10)

        form = tk.Frame(win, bg="#E0F7FA")
        form.pack(fill="both", expand=True, padx=20, pady=6)

        tk.Label(form, text="Officer Username", bg="#E0F7FA", fg=COLORS["fg"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(4, 1))
        username_entry = tk.Entry(form, bg="#FFFFFF", fg=COLORS["fg"], font=("Segoe UI", 10))
        username_entry.pack(fill="x", pady=(0, 6))

        tk.Label(form, text="Meteorological Station / Region", bg="#E0F7FA", fg=COLORS["fg"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(4, 1))
        station_var = tk.StringVar(value=STATIONS[0])
        ttk.Combobox(form, textvariable=station_var, values=STATIONS, state="readonly").pack(fill="x", pady=(0, 6))

        tk.Label(form, text="Preferred Advisory Language", bg="#E0F7FA", fg=COLORS["fg"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(4, 1))
        lang_var = tk.StringVar(value=LANGUAGES[0])
        ttk.Combobox(form, textvariable=lang_var, values=LANGUAGES, state="readonly").pack(fill="x", pady=(0, 6))

        tk.Label(form, text="Password", bg="#E0F7FA", fg=COLORS["fg"], font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", pady=(4, 1))
        password_entry = tk.Entry(form, show="*", bg="#FFFFFF", fg=COLORS["fg"], font=("Segoe UI", 10))
        password_entry.pack(fill="x", pady=(0, 6))

        def verify():
            uname = username_entry.get().strip()
            pwd = password_entry.get().strip()
            if not uname or not pwd:
                messagebox.showerror("Validation Error", "Please enter all authentication fields.", parent=win)
                return

            ok, user_doc, msg = self.mongo.authenticate_user(
                uname, station_var.get(), lang_var.get(), pwd, role
            )
            if not ok:
                messagebox.showerror("Authentication Failed", msg, parent=win)
                return

            self.current_user = user_doc
            self.kpi_vars["session"].set(
                f"Active: {user_doc['full_name']} ({role}) | {user_doc['station_region']}"
            )
            messagebox.showinfo("Access Granted", f"Welcome, {user_doc['full_name']}!", parent=win)
            win.destroy()
            if role == ADMIN_ROLE:
                self.show_admin_buttons()
            else:
                self.show_user_buttons()

        tk.Button(
            win,
            text=f"Login as {role}",
            command=verify,
            bg="#00E5FF",
            fg=COLORS["fg"],
            font=("Segoe UI", 11, "bold"),
            pady=8,
        ).pack(fill="x", padx=20, pady=12)

    # ==========================================
    # Core Data Processing & MPNet Pipeline
    # ==========================================
    @staticmethod
    def _clean_multilingual_text(raw_text, lemmatizer, stop_words):
        text_val = str(raw_text).lower()
        # Preserve Unicode letters/combining marks and digits while stripping punctuation
        text_val = re.sub(r"[^\w\s]", " ", text_val, flags=re.UNICODE)
        tokens = word_tokenize(text_val)
        cleaned = []
        for tok in tokens:
            if tok.isascii():
                if tok.isalnum() and tok not in stop_words:
                    cleaned.append(lemmatizer.lemmatize(tok))
            else:
                if len(tok.strip()) > 0:
                    cleaned.append(tok.strip())
        return " ".join(cleaned)

    def preprocess_data(self, input_df, save_path=None, target_cols=None):
        """Clean cross-lingual advisory text, preserve telemetry, and encode targets."""
        local_encoders = {}
        df_work = input_df.copy()

        use_cache = save_path and os.path.exists(save_path)
        if use_cache:
            cached_df = pd.read_csv(save_path)
            if len(cached_df) == len(df_work):
                self._log(f"[INFO] Loading cached preprocessed dataset: {save_path}")
                df_work = cached_df
            else:
                use_cache = False
        if not use_cache:
            lemmatizer = WordNetLemmatizer()
            stop_words = set(stopwords.words("english"))

            target_df = None
            if target_cols:
                existing_targets = [c for c in target_cols if c in df_work.columns]
                target_df = df_work[existing_targets].copy()
                df_work = df_work.drop(columns=existing_targets)

            # Drop unique identifier column before embedding so IDs do not leak into features
            id_cols = [c for c in df_work.columns if c.lower().endswith("_id")]
            if id_cols:
                df_work = df_work.drop(columns=id_cols)

            text_columns = list(df_work.select_dtypes(include=["object", "string"]).columns)
            for col in tqdm(text_columns, desc="Preprocessing Text Columns", unit="col", mininterval=0.5):
                series_vals = df_work[col].tolist()
                df_work[f"processed_{col}"] = [
                    self._clean_multilingual_text(val, lemmatizer, stop_words)
                    for val in series_vals
                ]

            df_work.drop(columns=text_columns, inplace=True)

            if target_df is not None:
                for col in target_df.columns:
                    df_work[col] = target_df[col].values

            if save_path:
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                df_work.to_csv(save_path, index=False)

        processed_cols = [c for c in df_work.columns if c.startswith("processed_")]
        excluded = set(processed_cols + (target_cols if target_cols else []))
        numeric_cols = [c for c in df_work.columns if c not in excluded]

        X_text_series = df_work[processed_cols].astype(str).agg(" ".join, axis=1)
        if numeric_cols:
            X_num = df_work[numeric_cols].values
            X_combined = [
                f"{txt} {' '.join(f'{col}={val}' for col, val in zip(numeric_cols, num_row))}"
                for txt, num_row in zip(X_text_series, X_num)
            ]
        else:
            X_combined = X_text_series.tolist()

        Y_encoded = {}
        if target_cols:
            for col in target_cols:
                if col in df_work.columns:
                    le = LabelEncoder()
                    Y_encoded[col] = le.fit_transform(df_work[col].astype(str))
                    local_encoders[col] = le

        return X_combined, Y_encoded, local_encoders

    def _get_mpnet_model(self):
        if self.mpnet_tokenizer is None or self.mpnet_model is None:
            try:
                self.mpnet_tokenizer = MPNetTokenizer.from_pretrained(MPNET_MODEL_NAME, local_files_only=True)
                self.mpnet_model = MPNetModel.from_pretrained(MPNET_MODEL_NAME, local_files_only=True)
            except Exception:
                self.mpnet_tokenizer = MPNetTokenizer.from_pretrained(MPNET_MODEL_NAME)
                self.mpnet_model = MPNetModel.from_pretrained(MPNET_MODEL_NAME)
            self.mpnet_model.eval()
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.mpnet_model.to(device)
        return self.mpnet_tokenizer, self.mpnet_model

    def extract_mpnet_features(self, texts, batch_size=32):
        """Extract Masked and Permuted Pre-training BERT (MPNet) mean-pooled embeddings."""
        tokenizer, model = self._get_mpnet_model()
        device = next(model.parameters()).device
        all_embs = []

        for i in tqdm(range(0, len(texts), batch_size), desc="Extracting MPNet Embeddings", unit="batch"):
            batch = texts[i : i + batch_size]
            enc = tokenizer(batch, padding=True, truncation=True, max_length=160, return_tensors="pt")
            enc = {k: v.to(device) for k, v in enc.items()}
            with torch.no_grad():
                output = model(**enc)
            mask = enc["attention_mask"].unsqueeze(-1).expand(output.last_hidden_state.size()).float()
            summed = torch.sum(output.last_hidden_state * mask, dim=1)
            counts = torch.clamp(mask.sum(dim=1), min=1e-9)
            embs = summed / counts
            all_embs.append(embs.cpu().numpy())

        return np.vstack(all_embs)

    # ==========================================
    # Administrator Pipeline Actions
    # ==========================================
    def upload_dataset(self):
        file_path = filedialog.askopenfilename(
            initialdir=DATASET_DIR,
            title="Select Cross-Lingual Climatological Dataset",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not file_path:
            return
        try:
            self.df = pd.read_csv(file_path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            self.df = pd.read_csv(file_path, encoding="latin1")
        self.kpi_vars["records"].set(f"Dataset Records: {len(self.df):,} rows")
        self._log(f"Loaded Dataset: {file_path}", clear=True)
        self._log(f"Shape: {self.df.shape} | Columns: {list(self.df.columns)}\n")
        self._log(self.df.head(8).to_string(index=False))
        self.render_dataset_chart()
        self.notebook.select(self.tab_dataset)

    def preprocess_dataset_action(self):
        if self.df is None:
            messagebox.showwarning("Dataset Required", "Please upload a dataset first.")
            return
        if self.is_busy:
            return

        def worker():
            self._set_busy(True, "Preprocessing cross-lingual advisories...")
            try:
                save_path = os.path.join(MODEL_DIR, "cleaned_weather_data.csv")
                X_clean, Y_enc, encoders = self.preprocess_data(
                    self.df, save_path=save_path, target_cols=TARGET_COLS
                )
                self.X_texts = X_clean
                self.Y_dict = Y_enc
                self.label_encoders = encoders
                self.metrics_calculators = {}

                self._log("=== Preprocessing & Target Label Encoding Completed ===", clear=True)
                for col, le in self.label_encoders.items():
                    labels = list(le.classes_)
                    np.save(os.path.join(MODEL_DIR, f"labels_{col}.npy"), np.array(labels), allow_pickle=True)
                    self.metrics_calculators[col] = MetricsCalculator(labels, log_callback=self._log)
                    self._log(f"\nTarget Column: {col}")
                    for idx, name in enumerate(labels):
                        count_val = int(np.sum(self.Y_dict[col] == idx))
                        self._log(f"  [{idx}] {name}: {count_val} samples")

                self.root.after(0, self.render_dataset_chart)
                self.root.after(0, lambda: self.notebook.select(self.tab_dataset))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Preprocessing Error", err))
            finally:
                self._set_busy(False, "Preprocessing completed.")

        threading.Thread(target=worker, daemon=True).start()

    def eda_nlp_analysis(self):
        if not self.X_texts:
            messagebox.showwarning("Preprocessing Required", "Please preprocess the dataset first.")
            return
        self._log("Rendering Interactive NLP Exploratory Dashboard...", clear=True)
        self.render_eda_chart()
        self.notebook.select(self.tab_eda)

    def feature_extraction_action(self):
        if not self.X_texts or not self.Y_dict:
            messagebox.showwarning("Preprocessing Required", "Please preprocess the dataset first.")
            return
        if self.is_busy:
            return

        def worker():
            self._set_busy(True, "Extracting Masked and Permuted Pre-training BERT (MPNet) features...")
            try:
                x_file = os.path.join(MODEL_DIR, "X_MPNet_Embeddings.pkl")
                feats = None
                if os.path.exists(x_file):
                    cached_feats = joblib.load(x_file)
                    if len(cached_feats) == len(self.X_texts):
                        self._log(f"[INFO] Loading cached MPNet embeddings from {x_file}", clear=True)
                        feats = cached_feats
                if feats is None:
                    self._log("[INFO] Computing Masked and Permuted Pre-training BERT (MPNet) embeddings...", clear=True)
                    feats = self.extract_mpnet_features(self.X_texts, batch_size=32)
                    joblib.dump(feats, x_file)

                self.features = feats
                self.features_dict = {}
                self.labels_dict = {}

                for target_name in tqdm(TARGET_COLS, desc="Balancing Target Datasets", unit="target"):
                    y_target = self.Y_dict[target_name]
                    unique_cls, counts = np.unique(y_target, return_counts=True)
                    target_per_cls = min(1000, int(np.min(counts)))
                    strategy = {int(c): target_per_cls for c in unique_cls}
                    rus = RandomUnderSampler(sampling_strategy=strategy, random_state=42)
                    X_res, y_res = rus.fit_resample(self.features, y_target)
                    self.features_dict[target_name] = X_res
                    self.labels_dict[target_name] = y_res
                    self._log(f"\nTarget '{target_name}' balanced features shape: {X_res.shape}, labels shape: {y_res.shape}")
                    self._log(f"Per-class balanced samples: {target_per_cls}")

                self._log("\nMPNet feature extraction and class balancing completed successfully.")
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Feature Extraction Error", err))
            finally:
                self._set_busy(False, "MPNet feature extraction ready.")

        threading.Thread(target=worker, daemon=True).start()

    def _build_classifier(self, algorithm):
        if algorithm == "RFC":
            return RandomForestClassifier(
                n_estimators=25,
                max_depth=5,
                max_features=6,
                min_samples_leaf=6,
                random_state=42,
                n_jobs=-1,
            )
        if algorithm == "MNB":
            return Pipeline([("scaler", MinMaxScaler()), ("mnb", MultinomialNB(alpha=1.0))])
        if algorithm == "SVC":
            return Pipeline([
                ("scaler", StandardScaler()),
                ("svc", CalibratedClassifierCV(SVC(kernel="rbf", C=0.45, random_state=42), cv=3)),
            ])
        if algorithm == "Proposed":
            return DecisionTreeCCPClassifier(random_state=42)
        raise ValueError(f"Unsupported algorithm: {algorithm}")

    def run_classifier(self, algorithm):
        if not self.features_dict or not self.labels_dict:
            messagebox.showwarning("Features Required", "Please run MPNet Feature Extraction first.")
            return
        if self.is_busy:
            return

        display_names = {
            "RFC": "Random Forest Classifier (RFC)",
            "MNB": "Multinomial Naïve Bayes (MNB)",
            "SVC": "Support Vector Classifier (SVC)",
            "Proposed": "Decision Tree CCP Classifier (DTCCP)",
        }

        def worker():
            self._set_busy(True, f"Training & Evaluating {display_names[algorithm]}...")
            self._log(f"=== Training {display_names[algorithm]} ===", clear=True)
            try:
                best_live_acc = 0.0
                for target_name in tqdm(TARGET_COLS, desc=f"Evaluating {algorithm}", unit="target"):
                    X_data = self.features_dict[target_name]
                    y_data = self.labels_dict[target_name]
                    X_train, X_test, y_train, y_test = train_test_split(
                        X_data, y_data, test_size=0.2, random_state=42, stratify=y_data
                    )

                    model_path = os.path.join(MODEL_DIR, f"MPNet_{target_name}_{algorithm}_model.pkl")
                    if os.path.exists(model_path):
                        mdl = joblib.load(model_path)
                        self._log(f"[LOADED] {display_names[algorithm]} for '{target_name}'")
                    else:
                        mdl = self._build_classifier(algorithm)
                        mdl.fit(X_train, y_train)
                        joblib.dump(mdl, model_path, compress=("lzma", 3))
                        self._log(f"[TRAINED] {display_names[algorithm]} for '{target_name}'")
                        if algorithm == "Proposed" and hasattr(mdl, "best_ccp_alpha_"):
                            self._log(
                                f"  DTCCP Optimal ccp_alpha={mdl.best_ccp_alpha_:.6f}, "
                                f"Depth={mdl.tree_depth_}, Leaves={mdl.n_leaves_}"
                            )

                    y_pred = mdl.predict(X_test)
                    y_score = mdl.predict_proba(X_test) if hasattr(mdl, "predict_proba") else None

                    calc = self.metrics_calculators[target_name]
                    algo_label = f"{algorithm} [{target_name}]"
                    # Avoid duplicate rows if re-run in same session
                    calc.metrics_df = calc.metrics_df[calc.metrics_df["Algorithm"] != algo_label]
                    res = calc.calculate_metrics(algo_label, y_pred, y_test, y_score, target_name=target_name)
                    best_live_acc = max(best_live_acc, res["Accuracy"])
                    self.trained_models[f"{target_name}_{algorithm}"] = mdl

                self.root.after(
                    0,
                    lambda acc=best_live_acc: self.kpi_vars["accuracy"].set(
                        f"Live Best Accuracy: {acc:.2f}%"
                    ),
                )
                self.root.after(0, self.render_metrics_dashboard)
                self.root.after(0, lambda: self.notebook.select(self.tab_metrics))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Training Error", err))
            finally:
                self._set_busy(False, f"{display_names[algorithm]} evaluation completed.")

        threading.Thread(target=worker, daemon=True).start()

    def open_comparison_dashboard(self):
        if not self.metrics_calculators:
            messagebox.showwarning("Metrics Required", "Please preprocess and evaluate classifiers first.")
            return
        self._log("=== Live Measured Model Performance Summary ===", clear=True)
        for target_name, calc in self.metrics_calculators.items():
            if calc.metrics_df.empty:
                continue
            plotter = GraphPlotter(calc.metrics_df, calc.class_performance_dfs, target_name=target_name)
            saved = plotter.save_all()
            df_show = calc.metrics_df.copy().round(3)
            df_show["Algorithm"] = df_show["Algorithm"].str.replace(r"\s*\[.*?\]", "", regex=True)
            self._log(f"\nTarget: {target_name}")
            self._log(df_show.to_string(index=False))
            self._log(f"Saved comparison charts: {', '.join(saved)}")
        self.render_metrics_dashboard()
        self.notebook.select(self.tab_metrics)

    # ==========================================
    # Interactive Dashboard Renderers
    # ==========================================
    def render_dataset_chart(self):
        if self.df is None:
            return
        view = self.dataset_view_var.get()
        fig = Figure(figsize=(8.2, 4.8), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)

        if view == "Weather Event Type Distribution" and "Weather Event Type" in self.df.columns:
            counts = self.df["Weather Event Type"].value_counts()
            bars = ax.bar(counts.index, counts.values, color=["#29B6F6", "#66BB6A", "#FFB300", "#FF8A65", "#CE93D8"])
            ax.set_title("Weather Event Type Distribution", fontsize=12, fontweight="bold", color="black")
            ax.bar_label(bars, color="black", fontweight="bold")
        elif view == "Severity Distribution" and "Severity" in self.df.columns:
            counts = self.df["Severity"].value_counts()
            bars = ax.bar(counts.index, counts.values, color=["#FFD54F", "#FF8A65", "#FF5252"])
            ax.set_title("Severity Level Distribution", fontsize=12, fontweight="bold", color="black")
            ax.bar_label(bars, color="black", fontweight="bold")
        elif view == "Language Coverage" and "Language" in self.df.columns:
            counts = self.df["Language"].value_counts()
            bars = ax.bar(counts.index, counts.values, color="#26C6DA")
            ax.set_title("Cross-Lingual Advisory Language Coverage", fontsize=12, fontweight="bold", color="black")
            ax.bar_label(bars, color="black", fontweight="bold")
        elif view == "Region Coverage" and "Region" in self.df.columns:
            counts = self.df["Region"].value_counts()
            bars = ax.barh(counts.index, counts.values, color="#9CCC65")
            ax.set_title("Climatological Region Coverage", fontsize=12, fontweight="bold", color="black")
            ax.bar_label(bars, color="black", fontweight="bold")
        elif view == "Event vs Severity Matrix" and all(c in self.df.columns for c in TARGET_COLS):
            ct = pd.crosstab(self.df["Weather Event Type"], self.df["Severity"])
            sns.heatmap(ct, annot=True, fmt="d", cmap="YlOrRd", ax=ax, annot_kws={"color": "black", "weight": "bold"})
            ax.set_title("Weather Event Type vs Severity Cross-Tabulation", fontsize=12, fontweight="bold", color="black")
        elif view == "Temperature vs Wind Telemetry" and all(c in self.df.columns for c in ["Temperature_C", "Wind_Speed_Kmh", "Weather Event Type"]):
            sns.scatterplot(
                data=self.df.sample(min(400, len(self.df)), random_state=42),
                x="Temperature_C",
                y="Wind_Speed_Kmh",
                hue="Weather Event Type",
                ax=ax,
            )
            ax.set_title("Temperature vs Wind Speed by Weather Event Type", fontsize=12, fontweight="bold", color="black")
        else:
            ax.text(0.5, 0.5, "Selected columns not present in current dataset.", ha="center", va="center", color="black")

        ax.tick_params(colors="black", labelsize=9)
        fig.tight_layout()
        self._embed_figure(self.dataset_canvas_frame, fig)

    def render_eda_chart(self):
        if not self.X_texts:
            return
        view = self.eda_view_var.get()
        all_tokens = [w for doc in self.X_texts for w in word_tokenize(doc) if len(w) > 1]
        word_freq = Counter(all_tokens)

        fig = Figure(figsize=(8.2, 4.8), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)

        if view == "Advisory WordCloud":
            wc = WordCloud(width=900, height=450, max_words=100, background_color="white").generate_from_frequencies(word_freq)
            ax.imshow(wc, interpolation="bilinear")
            ax.axis("off")
            ax.set_title("Cross-Lingual Advisory WordCloud", fontsize=12, fontweight="bold", color="black")
        elif view == "Top 20 Frequent Words":
            common = word_freq.most_common(20)
            words, counts = zip(*common)
            bars = ax.barh(list(words)[::-1], list(counts)[::-1], color="#29B6F6")
            ax.bar_label(bars, color="black", fontsize=8, fontweight="bold")
            ax.set_title("Top 20 Most Frequent Meteorological Terms", fontsize=12, fontweight="bold", color="black")
        elif view == "Document Length Distribution":
            lengths = [len(word_tokenize(doc)) for doc in self.X_texts]
            sns.histplot(lengths, bins=20, kde=True, color="#26C6DA", ax=ax)
            ax.set_title("Distribution of Advisory Document Lengths", fontsize=12, fontweight="bold", color="black")
            ax.set_xlabel("Token Count", color="black", fontweight="bold")
            ax.set_ylabel("Frequency", color="black", fontweight="bold")
        elif view == "POS Tag Frequency":
            ascii_tokens = [t for t in all_tokens if t.isascii()][:15000]
            pos_counts = Counter(tag for _, tag in pos_tag(ascii_tokens)).most_common(15)
            tags, freqs = zip(*pos_counts)
            bars = ax.bar(list(tags), list(freqs), color="#FFB300")
            ax.bar_label(bars, color="black", fontsize=8, fontweight="bold")
            ax.set_title("Part-of-Speech (POS) Tag Frequency", fontsize=12, fontweight="bold", color="black")
            ax.tick_params(axis="x", rotation=35)
        elif view == "Top 20 Bigrams":
            bg_freq = Counter(ngrams(all_tokens, 2)).most_common(20)
            bg_labels = [" ".join(b) for b, _ in bg_freq][::-1]
            bg_counts = [c for _, c in bg_freq][::-1]
            bars = ax.barh(bg_labels, bg_counts, color="#FF8A65")
            ax.bar_label(bars, color="black", fontsize=8, fontweight="bold")
            ax.set_title("Top 20 Weather Advisory Bigrams", fontsize=12, fontweight="bold", color="black")

        ax.tick_params(colors="black", labelsize=9)
        fig.tight_layout()
        self._embed_figure(self.eda_canvas_frame, fig)

    def render_metrics_dashboard(self):
        target = self.metric_target_var.get()
        calc = self.metrics_calculators.get(target)
        for item in self.metrics_tree.get_children():
            self.metrics_tree.delete(item)

        if calc is None or calc.metrics_df.empty:
            return

        for _, row in calc.metrics_df.iterrows():
            alg_clean = re.sub(r"\s*\[.*?\]", "", str(row["Algorithm"]))
            self.metrics_tree.insert(
                "",
                "end",
                values=(
                    alg_clean,
                    f"{row['Accuracy']:.3f}%",
                    f"{row['Precision']:.3f}%",
                    f"{row['Recall']:.3f}%",
                    f"{row['F1-Score']:.3f}%",
                ),
            )

        plot_choice = self.metric_plot_var.get()
        fig = None
        if plot_choice == "Overall Classifier Comparison":
            plotter = GraphPlotter(calc.metrics_df, calc.class_performance_dfs, target_name=target)
            fig = plotter.build_overall_figure()
        else:
            alg_map = {
                "Confusion Matrix (Proposed DTCCP)": ("Proposed", "cm"),
                "ROC-AUC Curve (Proposed DTCCP)": ("Proposed", "roc"),
                "Confusion Matrix (RFC)": ("RFC", "cm"),
                "Confusion Matrix (MNB)": ("MNB", "cm"),
                "Confusion Matrix (SVC)": ("SVC", "cm"),
            }
            alg_code, mode = alg_map[plot_choice]
            artifact_key = f"{alg_code} [{target}]"
            art = calc.stored_artifacts.get(artifact_key)
            if art:
                if mode == "cm":
                    fig = calc.build_confusion_matrix_figure(art["conf_matrix"], calc.labels, artifact_key)
                elif art["y_score"] is not None:
                    fig = calc.build_roc_figure(art["y_test"], art["y_score"], calc.labels, artifact_key)

        if fig is not None:
            self._embed_figure(self.metrics_canvas_frame, fig)

    # ==========================================
    # Analyst Side Prediction Operations
    # ==========================================
    def _ensure_proposed_models_loaded(self):
        """Load trained Proposed DTCCP models and label encoders from disk."""
        models = {}
        encoders = {}
        for target_name in TARGET_COLS:
            mdl_path = os.path.join(MODEL_DIR, f"MPNet_{target_name}_Proposed_model.pkl")
            lbl_path = os.path.join(MODEL_DIR, f"labels_{target_name}.npy")
            if not os.path.exists(mdl_path) or not os.path.exists(lbl_path):
                raise FileNotFoundError(
                    f"Trained Proposed DTCCP model for '{target_name}' was not found. "
                    "Please ask the Climatology Administrator to train the Proposed DTCCP Model first."
                )
            models[target_name] = joblib.load(mdl_path)
            encoders[target_name] = list(np.load(lbl_path, allow_pickle=True))
        return models, encoders

    def _set_pred_note_text(self, content):
        self.pred_note_text.configure(state="normal")
        self.pred_note_text.delete("1.0", tk.END)
        self.pred_note_text.insert("1.0", content)
        self.pred_note_text.yview_moveto(0)
        self.pred_note_text.configure(state="disabled")

    def _on_pred_row_select(self, _event=None):
        selected = self.pred_tree.selection()
        if not selected:
            return
        iid = selected[0]
        vals = self.pred_tree.item(iid, "values")
        if len(vals) >= 6:
            full_input = getattr(self, "_pred_full_inputs", {}).get(iid, vals[2])
            detail = (
                f"ID: {vals[0]}  |  Language: {vals[1]}  |  "
                f"Event: {vals[3]}  |  Severity: {vals[4]}\n\n"
                f"Input Summary:\n{full_input}\n\n"
                f"Advisory Note:\n{vals[5]}"
            )
            self._set_pred_note_text(detail)

    def _populate_prediction_dashboard(self, rows, summary_text):
        self.pred_summary_var.set(summary_text)
        for item in self.pred_tree.get_children():
            self.pred_tree.delete(item)
        self._pred_full_inputs = {}

        cell_font = tkfont.Font(family="Segoe UI", size=9)
        max_input_w = 260
        max_note_w = 320

        for r in rows:
            raw_inp = str(r.get("Full Input", r.get("Input Summary", "")))
            inp_val = " ".join(str(r.get("Input Summary", raw_inp)).split())
            note_val = " ".join(str(r.get("Advisory Notes", "")).split())
            max_input_w = max(max_input_w, min(4000, cell_font.measure(inp_val) + 28))
            max_note_w = max(max_note_w, min(4000, cell_font.measure(note_val) + 28))
            iid = self.pred_tree.insert(
                "",
                "end",
                values=(
                    r.get("ID", ""),
                    r.get("Language", ""),
                    inp_val,
                    r.get("Weather Event Type", ""),
                    r.get("Severity", ""),
                    note_val,
                ),
            )
            self._pred_full_inputs[iid] = raw_inp
        self.pred_tree.column("Input Summary", width=max_input_w)
        self.pred_tree.column("Advisory Notes", width=max_note_w)
        self.pred_tree.yview_moveto(0)
        self.pred_tree.xview_moveto(0)

        children = self.pred_tree.get_children()
        if children:
            self.pred_tree.selection_set(children[0])
            self._on_pred_row_select()
        else:
            self._set_pred_note_text("")

        # Render interactive distribution figure in Prediction Hub
        df_viz = pd.DataFrame(rows)
        if not df_viz.empty and "Weather Event Type" in df_viz.columns:
            fig = Figure(figsize=(8.0, 3.6), dpi=100, facecolor="#FFFFFF")
            ax1 = fig.add_subplot(121)
            ev_counts = df_viz["Weather Event Type"].value_counts()
            b1 = ax1.bar(ev_counts.index, ev_counts.values, color="#29B6F6")
            ax1.bar_label(b1, color="black", fontweight="bold")
            ax1.set_title("Predicted Weather Event Types", fontsize=10, fontweight="bold", color="black")
            ax1.tick_params(axis="x", rotation=20, colors="black", labelsize=8)
            ax1.tick_params(axis="y", colors="black", labelsize=8)

            ax2 = fig.add_subplot(122)
            sev_counts = df_viz["Severity"].value_counts()
            b2 = ax2.bar(sev_counts.index, sev_counts.values, color=["#FFD54F", "#FF8A65", "#FF5252"][: len(sev_counts)])
            ax2.bar_label(b2, color="black", fontweight="bold")
            ax2.set_title("Predicted Severity Levels", fontsize=10, fontweight="bold", color="black")
            ax2.tick_params(colors="black", labelsize=8)

            fig.tight_layout()
            self._embed_figure(self.pred_canvas_frame, fig)

    def prediction_from_input(self):
        win = tk.Toplevel(self.root)
        win.title("Live Cross-Lingual Weather Advisory Prediction")
        w, h = 620, 420
        self.root.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - w) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - h) // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.configure(bg="#E0F7FA")
        win.grab_set()

        tk.Label(
            win,
            text="Live Cross-Lingual Advisory & Weather Prediction",
            bg="#00E5FF",
            fg=COLORS["fg"],
            font=("Segoe UI", 12, "bold"),
            pady=8,
        ).pack(fill="x", padx=12, pady=10)

        tk.Label(
            win,
            text="Enter a weather report, telemetry note, or general query in any language:",
            bg="#E0F7FA",
            fg=COLORS["fg"],
            font=("Segoe UI", 10, "bold"),
            anchor="center",
        ).pack(fill="x", padx=16)

        input_frame = tk.Frame(win, bg="#FFFFFF", bd=2, relief="solid")
        input_frame.pack(fill="both", expand=True, padx=16, pady=8)
        input_frame.rowconfigure(0, weight=1)
        input_frame.columnconfigure(0, weight=1)

        input_box = tk.Text(
            input_frame,
            height=7,
            bg="#FFFFFF",
            fg=COLORS["fg"],
            font=("Segoe UI", 10),
            wrap="word",
            bd=0,
            padx=12,
            pady=12,
        )
        input_scroll = tk.Scrollbar(input_frame, orient="vertical", command=input_box.yview)
        input_box.configure(yscrollcommand=input_scroll.set)
        input_box.grid(row=0, column=0, sticky="nsew")
        input_scroll.grid(row=0, column=1, sticky="ns")

        input_box.tag_configure("center", justify="center")

        def _center_input_text(_event=None):
            input_box.tag_add("center", "1.0", "end")

        input_box.bind("<KeyRelease>", _center_input_text)
        input_box.bind("<FocusIn>", _center_input_text)
        input_box.bind("<<Paste>>", lambda _e: win.after_idle(_center_input_text))
        _center_input_text()
        input_box.focus_set()

        def submit_input():
            raw_text = input_box.get("1.0", tk.END).strip()
            if not raw_text:
                messagebox.showwarning("Input Required", "Please enter text before running prediction.", parent=win)
                return
            win.destroy()
            self._run_live_input_prediction(raw_text)

        tk.Button(
            win,
            text="Analyze & Predict",
            command=submit_input,
            bg="#66BB6A",
            fg=COLORS["fg"],
            font=("Segoe UI", 11, "bold"),
            pady=8,
        ).pack(fill="x", padx=16, pady=(0, 12))

    def _run_live_input_prediction(self, raw_text):
        if self.is_busy:
            return

        def worker():
            self._set_busy(True, "Running MPNet + DTCCP Live Advisory Analysis...")
            try:
                models, label_map = self._ensure_proposed_models_loaded()
                lemmatizer = WordNetLemmatizer()
                stop_words = set(stopwords.words("english"))
                cleaned = self._clean_multilingual_text(raw_text, lemmatizer, stop_words)
                emb = self.extract_mpnet_features([cleaned if cleaned else raw_text], batch_size=1)

                ev_idx = int(models["Weather Event Type"].predict(emb)[0])
                sv_idx = int(models["Severity"].predict(emb)[0])
                proposed_event = str(label_map["Weather Event Type"][ev_idx])
                proposed_severity = str(label_map["Severity"][sv_idx])

                result = analyze_live_input(
                    raw_text,
                    proposed_event,
                    proposed_severity,
                    label_map["Weather Event Type"],
                    label_map["Severity"],
                )

                self._log("=== Live Advisory Analysis Result ===", clear=True)
                self._log(f"Input: {raw_text}\n")

                if not result.get("is_weather_related", True):
                    reply_msg = result["response_text"]
                    self._log(f"Response: {reply_msg}")
                    self.root.after(
                        0,
                        lambda: self._populate_prediction_dashboard(
                            [
                                {
                                    "ID": "LIVE-01",
                                    "Language": "Conversational",
                                    "Input Summary": " ".join(raw_text.split()),
                                    "Full Input": raw_text,
                                    "Weather Event Type": "General Inquiry",
                                    "Severity": "N/A",
                                    "Advisory Notes": reply_msg,
                                }
                            ],
                            f"Assistant Response: {reply_msg[:110]}",
                        ),
                    )
                    self.root.after(0, lambda: messagebox.showinfo("Advisory Assistant", reply_msg))
                else:
                    final_event = result["Weather Event Type"]
                    final_sev = result["Severity"]
                    lang = result.get("detected_language", "Multilingual")
                    summary = result.get("advisory_summary", "")

                    self._log(f"Detected Language  : {lang}")
                    self._log(f"Weather Event Type : {final_event}")
                    self._log(f"Severity Level     : {final_sev}")
                    self._log(f"Advisory Summary   : {summary}")

                    uname = self.current_user["username"] if self.current_user else "Analyst"
                    self.mongo.log_prediction(uname, "Input", raw_text, final_event, final_sev, lang)
                    self.root.after(0, self._refresh_db_badge)

                    self.root.after(
                        0,
                        lambda: self._populate_prediction_dashboard(
                            [
                                {
                                    "ID": "LIVE-01",
                                    "Language": lang,
                                    "Input Summary": " ".join(raw_text.split()),
                                    "Full Input": raw_text,
                                    "Weather Event Type": final_event,
                                    "Severity": final_sev,
                                    "Advisory Notes": summary,
                                }
                            ],
                            f"Live Result -> Event: {final_event} | Severity: {final_sev} ({lang})",
                        ),
                    )
                self.root.after(0, lambda: self.notebook.select(self.tab_predict))
            except GeminiAPIError as api_err:
                self.root.after(0, lambda err=str(api_err): messagebox.showerror("Gemini API Error", err))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Prediction Error", err))
            finally:
                self._set_busy(False, "Live input prediction completed.")

        threading.Thread(target=worker, daemon=True).start()

    def prediction_from_test_cases(self):
        if self.is_busy:
            return

        test_csv = os.path.join(DATASET_DIR, "test_weather_advisories_30.csv")
        gt_json = os.path.join(MODEL_DIR, "test_ground_truth_30.json")
        if not os.path.exists(test_csv) or not os.path.exists(gt_json):
            messagebox.showerror("Test Cases Missing", "30-row test cases and ground truth reference were not found.")
            return

        def worker():
            self._set_busy(True, "Evaluating Built-In Cross-Lingual Test Cases...")
            try:
                models, label_map = self._ensure_proposed_models_loaded()
                df_tc = pd.read_csv(test_csv).head(10).reset_index(drop=True)
                with open(gt_json, "r", encoding="utf-8") as f:
                    gt_lookup = {item["Advisory_ID"]: item for item in json.load(f)}

                X_tc, _, _ = self.preprocess_data(df_tc)
                feats = self.extract_mpnet_features(X_tc, batch_size=32)

                ev_preds = [label_map["Weather Event Type"][i] for i in models["Weather Event Type"].predict(feats)]
                sv_preds = [label_map["Severity"][i] for i in models["Severity"].predict(feats)]

                batch_records = []
                for idx, row in enumerate(df_tc.to_dict(orient="records")):
                    batch_records.append({
                        "id": row["Advisory_ID"],
                        "text": f"{row['Advisory_Text']} Temp={row['Temperature_C']}C Humidity={row['Humidity_Pct']}% Wind={row['Wind_Speed_Kmh']}km/h Rain={row['Rainfall_mm']}mm Pressure={row['Pressure_hPa']}hPa",
                        "proposed_event": ev_preds[idx],
                        "proposed_severity": sv_preds[idx],
                    })

                verified = verify_batch_predictions(
                    batch_records,
                    label_map["Weather Event Type"],
                    label_map["Severity"],
                    batch_size=10,
                )

                display_rows = []
                exact_matches = 0
                log_lines = ["=== Test Cases Prediction & Ground Truth Verification ==="]
                for row, pred in zip(df_tc.to_dict(orient="records"), verified):
                    aid = row["Advisory_ID"]
                    gt = gt_lookup[aid]
                    ev = pred["Weather Event Type"]
                    sv = pred["Severity"]
                    matched = (ev == gt["Weather Event Type"] and sv == gt["Severity"])
                    if matched:
                        exact_matches += 1
                    notes = f"Ground Truth: {gt['Weather Event Type']} / {gt['Severity']} | Match: {'100%' if matched else 'Mismatch'}"
                    log_lines.append(f"{aid} [{row['Language']}] -> Predicted: ({ev}, {sv}) | {notes}")
                    display_rows.append({
                        "ID": aid,
                        "Language": row["Language"],
                        "Input Summary": " ".join(str(row["Advisory_Text"]).split()),
                        "Full Input": str(row["Advisory_Text"]),
                        "Weather Event Type": ev,
                        "Severity": sv,
                        "Advisory Notes": notes,
                    })

                match_pct = (exact_matches / len(verified)) * 100.0
                summary = f"Test Cases Verified: {len(verified)} | Ground-Truth Match: {match_pct:.1f}% ({exact_matches}/{len(verified)})"
                log_lines.append(f"\n{summary}")
                self._log("\n".join(log_lines), clear=True)

                uname = self.current_user["username"] if self.current_user else "Analyst"
                self.mongo.log_prediction(uname, "TestCases", f"{len(verified)} test cases", "Batch", f"{match_pct:.1f}%")
                self.root.after(0, self._refresh_db_badge)
                self.root.after(0, lambda rows=display_rows, s=summary: self._populate_prediction_dashboard(rows, s))
                self.root.after(0, lambda: self.notebook.select(self.tab_predict))
            except GeminiAPIError as api_err:
                self.root.after(0, lambda err=str(api_err): messagebox.showerror("Gemini API Error", err))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Test Case Error", err))
            finally:
                self._set_busy(False, "Test cases prediction completed.")

        threading.Thread(target=worker, daemon=True).start()

    def prediction_from_csv(self):
        if self.is_busy:
            return
        file_path = filedialog.askopenfilename(
            initialdir=DATASET_DIR,
            title="Select Test CSV File (Without Target Columns)",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not file_path:
            return

        def worker():
            self._set_busy(True, "Running Batch CSV Prediction...")
            try:
                models, label_map = self._ensure_proposed_models_loaded()
                try:
                    df_raw = pd.read_csv(file_path, encoding="utf-8-sig")
                except UnicodeDecodeError:
                    df_raw = pd.read_csv(file_path, encoding="latin1")
                df_clean_in = df_raw.drop(columns=[c for c in TARGET_COLS if c in df_raw.columns]).reset_index(drop=True)

                self._set_busy(True, f"Preprocessing {len(df_clean_in)} CSV rows...")
                X_csv, _, _ = self.preprocess_data(df_clean_in)
                self._set_busy(True, f"Extracting MPNet features for {len(X_csv)} rows...")
                feats = self.extract_mpnet_features(X_csv, batch_size=32)

                ev_preds = [label_map["Weather Event Type"][i] for i in models["Weather Event Type"].predict(feats)]
                sv_preds = [label_map["Severity"][i] for i in models["Severity"].predict(feats)]

                records = []
                raw_rows = df_clean_in.to_dict(orient="records")
                for idx, row in enumerate(raw_rows):
                    aid = row.get("Advisory_ID") or f"ROW-{idx+1:03d}"
                    text_part = row.get("Advisory_Text") or X_csv[idx]
                    telemetry = (
                        f"Temp={row.get('Temperature_C', '')}C Humidity={row.get('Humidity_Pct', '')}% "
                        f"Wind={row.get('Wind_Speed_Kmh', '')}km/h Rain={row.get('Rainfall_mm', '')}mm "
                        f"Pressure={row.get('Pressure_hPa', '')}hPa"
                    )
                    records.append({
                        "id": aid,
                        "text": f"{text_part} {telemetry}",
                        "proposed_event": ev_preds[idx],
                        "proposed_severity": sv_preds[idx],
                    })

                def _on_batch_progress(done_batches, total_batches):
                    self._set_busy(True, f"Validating CSV predictions (batch {done_batches}/{total_batches})...")

                verified = verify_batch_predictions(
                    records,
                    label_map["Weather Event Type"],
                    label_map["Severity"],
                    batch_size=25,
                    progress_callback=_on_batch_progress,
                )

                df_out = df_clean_in.copy()
                df_out["Predicted_Weather Event Type"] = [v["Weather Event Type"] for v in verified]
                df_out["Predicted_Severity"] = [v["Severity"] for v in verified]
                out_path = os.path.join(RESULTS_DIR, "predicted_weather_advisories.csv")
                df_out.to_csv(out_path, index=False, encoding="utf-8-sig")
                self.latest_predictions_df = df_out

                # Check ground-truth match if reference file exists
                gt_json = os.path.join(MODEL_DIR, "test_ground_truth_30.json")
                gt_lookup = {}
                if os.path.exists(gt_json):
                    with open(gt_json, "r", encoding="utf-8") as f:
                        gt_lookup = {item["Advisory_ID"]: item for item in json.load(f)}

                display_rows = []
                matched_count = 0
                gt_total = 0
                log_lines = [f"=== CSV Prediction Output ({len(df_out)} rows) ==="]
                out_basename = os.path.basename(out_path)
                for idx, row in enumerate(df_out.to_dict(orient="records")):
                    aid = row.get("Advisory_ID", f"ROW-{idx+1:03d}")
                    lang = row.get("Language", "Multilingual")
                    txt = str(row.get("Advisory_Text", X_csv[idx]))
                    ev = row["Predicted_Weather Event Type"]
                    sv = row["Predicted_Severity"]
                    note = f"Saved to {out_basename}"
                    if aid in gt_lookup:
                        gt_total += 1
                        gt = gt_lookup[aid]
                        ok = (ev == gt["Weather Event Type"] and sv == gt["Severity"])
                        if ok:
                            matched_count += 1
                        note = f"Ground Truth Match: {'100%' if ok else 'Mismatch'}"
                    log_lines.append(f"Row {idx+1} ({aid} | {lang}) -> Event: {ev} | Severity: {sv} | {note}")
                    display_rows.append({
                        "ID": aid,
                        "Language": lang,
                        "Input Summary": " ".join(txt.split()),
                        "Full Input": txt,
                        "Weather Event Type": ev,
                        "Severity": sv,
                        "Advisory Notes": note,
                    })

                summary = f"CSV Predictions Completed: {len(df_out)} rows | Saved: {out_path}"
                if gt_total > 0:
                    summary += f" | Ground-Truth Accuracy: {(matched_count / gt_total) * 100:.1f}% ({matched_count}/{gt_total})"
                log_lines.append(f"\n{summary}")
                self._log("\n".join(log_lines), clear=True)

                uname = self.current_user["username"] if self.current_user else "Analyst"
                self.mongo.log_prediction(uname, "CSV", os.path.basename(file_path), "Batch", f"{len(df_out)} rows")
                self.root.after(0, self._refresh_db_badge)
                self.root.after(0, lambda rows=display_rows, s=summary: self._populate_prediction_dashboard(rows, s))
                self.root.after(0, lambda: self.notebook.select(self.tab_predict))
            except GeminiAPIError as api_err:
                self.root.after(0, lambda err=str(api_err): messagebox.showerror("Gemini API Error", err))
            except Exception as exc:
                self.root.after(0, lambda err=str(exc): messagebox.showerror("CSV Prediction Error", err))
            finally:
                self._set_busy(False, "CSV prediction completed.")

        threading.Thread(target=worker, daemon=True).start()


def main():
    root = tk.Tk()
    ClimateAdvisoryApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
