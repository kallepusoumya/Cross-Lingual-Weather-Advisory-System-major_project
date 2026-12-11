"""
Fast Flask Web Backend for Cross-Lingual Climatological Advisory Dissemination
and Severe Weather Event Identification Models (Meteo Intelligence Edition).
"""

import io
import json
import os
os.environ.setdefault("USE_TF", "0")
import re
import threading
import traceback
from collections import Counter

import joblib
import numpy as np
import pandas as pd
from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    send_file,
    session,
)

from mongo_db import LOGS_COLLECTION, PersistentMongoStore
from xai_advisory import GeminiAPIError, analyze_live_input, verify_batch_predictions


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = os.path.join(BASE_DIR, "Dataset")
MODEL_DIR = os.path.join(BASE_DIR, "model")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(DATASET_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

APP_TITLE = (
    "Cross-Lingual Climatological Advisory Dissemination & "
    "Severe Weather Event Identification"
)
ADMIN_ROLE = "Climatology Administrator"
USER_ROLE = "Weather Advisory Analyst"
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


GEO_LOCATIONS = [
    # India locations (checked first for regional specificity)
    {"keywords": ["odisha", "bhubaneswar", "puri", "paradip", "bay of bengal"], "scope": "india", "name": "Odisha Coast, India", "lat": 20.3, "lon": 85.8},
    {"keywords": ["delhi", "ncr", "दिल्ली", "new delhi", "उत्तर भारत", "north india", "haryana", "punjab"], "scope": "india", "name": "Delhi NCR, India", "lat": 28.6, "lon": 77.2},
    {"keywords": ["mumbai", "maharashtra", "konkan", "pune", "arabian sea"], "scope": "india", "name": "Mumbai, India", "lat": 19.1, "lon": 72.9},
    {"keywords": ["chennai", "tamil", "तमिल", "madras", "puducherry", "சென்னை"], "scope": "india", "name": "Chennai, India", "lat": 13.1, "lon": 80.3},
    {"keywords": ["kolkata", "bengal", "sundarbans", "howrah"], "scope": "india", "name": "Kolkata, India", "lat": 22.6, "lon": 88.4},
    {"keywords": ["bengaluru", "bangalore", "karnataka"], "scope": "india", "name": "Bengaluru, India", "lat": 13.0, "lon": 77.6},
    {"keywords": ["hyderabad", "telangana", "andhra", "visakhapatnam", "తీర", "వర్షాలు", "తెలుగు"], "scope": "india", "name": "Hyderabad / Andhra Coast, India", "lat": 17.4, "lon": 78.5},
    {"keywords": ["ahmedabad", "gujarat", "kutch", "surat", "rajkot"], "scope": "india", "name": "Ahmedabad, India", "lat": 23.0, "lon": 72.6},
    {"keywords": ["jaipur", "rajasthan", "thar", "jodhpur"], "scope": "india", "name": "Jaipur, India", "lat": 26.9, "lon": 75.8},
    {"keywords": ["guwahati", "assam", "brahmaputra", "northeast", "meghalaya"], "scope": "india", "name": "Guwahati, India", "lat": 26.1, "lon": 91.7},
    {"keywords": ["kashmir", "srinagar", "himachal", "ladakh", "shimla", "uttarakhand", "himalaya"], "scope": "india", "name": "Srinagar / Himalayas, India", "lat": 34.1, "lon": 74.8},
    {"keywords": ["kochi", "kerala", "trivandrum", "kozhikode"], "scope": "india", "name": "Kochi, India", "lat": 9.9, "lon": 76.3},
    {"keywords": ["india", "bharat", "भारत", "imd"], "scope": "india", "name": "Central India", "lat": 21.1, "lon": 79.1},
    # USA locations
    {"keywords": ["miami", "florida", "tampa", "orlando", "keys"], "scope": "usa", "name": "Miami, FL, USA", "lat": 25.8, "lon": -80.2},
    {"keywords": ["houston", "texas", "dallas", "austin", "galveston", "gulf coast"], "scope": "usa", "name": "Houston, TX, USA", "lat": 29.8, "lon": -95.4},
    {"keywords": ["new york", "nyc", "manhattan", "northeast", "boston", "jersey"], "scope": "usa", "name": "New York, NY, USA", "lat": 40.7, "lon": -74.0},
    {"keywords": ["chicago", "midwest", "illinois", "michigan", "detroit"], "scope": "usa", "name": "Chicago, IL, USA", "lat": 41.9, "lon": -87.6},
    {"keywords": ["los angeles", "california", "san francisco", "socal", "mojave"], "scope": "usa", "name": "Los Angeles, CA, USA", "lat": 34.1, "lon": -118.2},
    {"keywords": ["phoenix", "arizona", "nevada", "las vegas", "desert"], "scope": "usa", "name": "Phoenix, AZ, USA", "lat": 33.4, "lon": -112.1},
    {"keywords": ["denver", "colorado", "rockies", "utah"], "scope": "usa", "name": "Denver, CO, USA", "lat": 39.7, "lon": -105.0},
    {"keywords": ["seattle", "washington", "oregon", "portland", "pacific northwest"], "scope": "usa", "name": "Seattle, WA, USA", "lat": 47.6, "lon": -122.3},
    {"keywords": ["new orleans", "louisiana", "mississippi", "alabama"], "scope": "usa", "name": "New Orleans, LA, USA", "lat": 30.0, "lon": -90.1},
    {"keywords": ["usa", "united states", "america", "noaa", "u.s."], "scope": "usa", "name": "Central USA", "lat": 39.5, "lon": -98.3},
]

REGION_TO_GEO = {
    "Coastal Belt": {"scope": "india", "name": "Odisha / Coastal Belt, India", "lat": 20.3, "lon": 85.8},
    "Tropical Basin": {"scope": "india", "name": "Bay of Bengal / Tropical Basin", "lat": 15.5, "lon": 83.0},
    "Inland Plains": {"scope": "india", "name": "Indo-Gangetic Plains, India", "lat": 27.2, "lon": 78.0},
    "Mountain Valley": {"scope": "india", "name": "Himalayan Valley, India", "lat": 32.2, "lon": 77.2},
    "Arid Plateau": {"scope": "usa", "name": "Southwest Arid Plateau, USA", "lat": 33.4, "lon": -112.1},
}


def resolve_geo_context(text, region_hint=None, event_type=None):
    """Resolve map scope (india, usa, global), place name, and lat/lon from text or region."""
    lower = str(text or "").lower()
    for loc in GEO_LOCATIONS:
        if any(kw in lower for kw in loc["keywords"]):
            return {
                "scope": loc["scope"],
                "name": loc["name"],
                "lat": loc["lat"],
                "lon": loc["lon"],
            }
    if region_hint and region_hint in REGION_TO_GEO:
        return dict(REGION_TO_GEO[region_hint])
    # Fallback based on event type for rich visual relevance
    ev = str(event_type or "").lower()
    if "cyclone" in ev:
        return {"scope": "india", "name": "Odisha Coast, India", "lat": 20.3, "lon": 85.8}
    if "heat" in ev:
        return {"scope": "india", "name": "Delhi NCR, India", "lat": 28.6, "lon": 77.2}
    if "cold" in ev:
        return {"scope": "usa", "name": "Chicago, IL, USA", "lat": 41.9, "lon": -87.6}
    if "flood" in ev:
        return {"scope": "india", "name": "Mumbai, India", "lat": 19.1, "lon": 72.9}
    if "thunder" in ev:
        return {"scope": "usa", "name": "Houston, TX, USA", "lat": 29.8, "lon": -95.4}
    return {"scope": "global", "name": "Global Climate Hub", "lat": 20.0, "lon": 20.0}


FALLBACK_STOPWORDS = frozenset({
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "did", "do", "does", "doing", "down",
    "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "herself", "him", "himself", "his",
    "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me",
    "more", "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on",
    "once", "only", "or", "other", "our", "ours", "ourselves", "out", "over",
    "own", "s", "same", "she", "should", "so", "some", "such", "t", "than",
    "that", "the", "their", "theirs", "them", "themselves", "then", "there",
    "these", "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "very", "was", "we", "were", "what", "when", "where", "which", "while",
    "who", "whom", "why", "will", "with", "you", "your", "yours", "yourself",
    "yourselves",
})


class _SafeLemmatizer:
    """Wraps WordNetLemmatizer with a passthrough fallback when wordnet is absent."""

    def __init__(self):
        self._inner = None
        try:
            from nltk.stem import WordNetLemmatizer
            lem = WordNetLemmatizer()
            lem.lemmatize("storms")
            self._inner = lem
        except Exception:
            self._inner = None

    def lemmatize(self, token):
        if self._inner is not None:
            try:
                return self._inner.lemmatize(token)
            except Exception:
                pass
        return token


def _safe_tokenize(text):
    try:
        from nltk.tokenize import word_tokenize
        return word_tokenize(text)
    except LookupError:
        return re.findall(r"\w+", str(text), flags=re.UNICODE)


def _get_stopwords():
    try:
        from nltk.corpus import stopwords
        return set(stopwords.words("english"))
    except LookupError:
        return set(FALLBACK_STOPWORDS)


def _safe_pos_tag(tokens):
    try:
        from nltk import pos_tag
        return pos_tag(tokens)
    except LookupError:
        tagged = []
        for tok in tokens:
            if tok.isdigit():
                tagged.append((tok, "CD"))
            elif tok.endswith(("ing", "ed")):
                tagged.append((tok, "VB"))
            elif tok.endswith(("ly",)):
                tagged.append((tok, "RB"))
            elif tok.endswith(("ous", "ive", "al", "ic")):
                tagged.append((tok, "JJ"))
            else:
                tagged.append((tok, "NN"))
        return tagged


def _ensure_nltk():
    import nltk
    resources = {
        "punkt": "tokenizers/punkt",
        "punkt_tab": "tokenizers/punkt_tab",
        "stopwords": "corpora/stopwords",
        "wordnet": "corpora/wordnet",
        "averaged_perceptron_tagger": "taggers/averaged_perceptron_tagger",
        "averaged_perceptron_tagger_eng": "taggers/averaged_perceptron_tagger_eng",
    }
    for pkg, res_path in resources.items():
        try:
            nltk.data.find(res_path)
        except LookupError:
            try:
                nltk.download(pkg, quiet=True)
            except Exception:
                pass


class ClimatePipelineEngine:
    """Thread-safe, lazy-loading ML/NLP pipeline and state manager."""

    def __init__(self):
        self.lock = threading.Lock()
        self.mongo = PersistentMongoStore()

        self.df = None
        self.dataset_name = None
        self.X_texts = None
        self.Y_dict = {}
        self.label_encoders = {}
        self.features = None
        self.features_dict = {}
        self.labels_dict = {}
        self.trained_models = {}
        self.metrics_calculators = {}
        self.latest_prediction_rows = []
        self.latest_prediction_summary = ""
        self.latest_csv_out_path = None
        self.best_live_accuracy = None

        self.mpnet_tokenizer = None
        self.mpnet_model = None

        self.is_busy = False
        self.status_message = "System Ready"
        self.logs = [
            "Meteo Intelligence Engine initialized. Use 1-Click Examiner Demo or Sign In."
        ]
        self.last_error = None
        self.last_completed_task = None

    def log(self, message, clear=False):
        with self.lock:
            if clear:
                self.logs = []
            for line in str(message).splitlines():
                self.logs.append(line)
            if len(self.logs) > 350:
                self.logs = self.logs[-350:]

    def set_busy(self, busy, status_message=None, error=None, completed_task=None):
        with self.lock:
            self.is_busy = busy
            if status_message is not None:
                self.status_message = status_message
            if error is not None:
                self.last_error = error
            elif busy:
                self.last_error = None
            if completed_task is not None:
                self.last_completed_task = completed_task

    @staticmethod
    def clean_multilingual_text(raw_text, lemmatizer, stop_words):
        text_val = str(raw_text).lower()
        text_val = re.sub(r"[^\w\s]", " ", text_val, flags=re.UNICODE)
        tokens = _safe_tokenize(text_val)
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
        from sklearn.preprocessing import LabelEncoder

        _ensure_nltk()

        local_encoders = {}
        df_work = input_df.copy()

        use_cache = bool(save_path and os.path.exists(save_path))
        if use_cache:
            cached_df = pd.read_csv(save_path)
            if len(cached_df) == len(df_work):
                self.log(f"[CACHE] Loaded preprocessed dataset: {os.path.basename(save_path)}")
                df_work = cached_df
            else:
                use_cache = False

        if not use_cache:
            lemmatizer = _SafeLemmatizer()
            stop_words = _get_stopwords()

            target_df = None
            if target_cols:
                existing_targets = [c for c in target_cols if c in df_work.columns]
                target_df = df_work[existing_targets].copy()
                df_work = df_work.drop(columns=existing_targets)

            id_cols = [c for c in df_work.columns if c.lower().endswith("_id")]
            if id_cols:
                df_work = df_work.drop(columns=id_cols)

            text_columns = list(df_work.select_dtypes(include=["object", "string"]).columns)
            for col in text_columns:
                series_vals = df_work[col].tolist()
                df_work[f"processed_{col}"] = [
                    self.clean_multilingual_text(val, lemmatizer, stop_words)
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

        if processed_cols:
            X_text_series = df_work[processed_cols].astype(str).agg(" ".join, axis=1)
        else:
            X_text_series = pd.Series([""] * len(df_work))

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

    def get_mpnet_model(self):
        if self.mpnet_tokenizer is None or self.mpnet_model is None:
            import torch
            from transformers import MPNetModel, MPNetTokenizer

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
        import torch

        tokenizer, model = self.get_mpnet_model()
        device = next(model.parameters()).device
        all_embs = []

        for i in range(0, len(texts), batch_size):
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

    @staticmethod
    def build_classifier(algorithm):
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.naive_bayes import MultinomialNB
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import MinMaxScaler, StandardScaler
        from sklearn.svm import SVC
        from DTCCP import DecisionTreeCCPClassifier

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

    def _retrain_proposed_models(self):
        if self.df is None:
            default_path = os.path.join(DATASET_DIR, "cross_lingual_weather_advisories.csv")
            if not os.path.exists(default_path):
                raise FileNotFoundError("Default dataset not found for automatic retraining.")
            self.df = _read_csv_flexible(default_path)
            self.dataset_name = "cross_lingual_weather_advisories.csv"
        if not self.X_texts or not self.Y_dict:
            self._run_preprocess_sync()
        if not self.features_dict or not self.labels_dict:
            self._run_features_sync()
        self._run_classifier_sync("Proposed")

    def ensure_proposed_models_loaded(self):
        models = {}
        encoders = {}
        for target_name in TARGET_COLS:
            mdl = self.trained_models.get(f"{target_name}_Proposed")
            mdl_path = os.path.join(MODEL_DIR, f"MPNet_{target_name}_Proposed_model.pkl")
            lbl_path = os.path.join(MODEL_DIR, f"labels_{target_name}.npy")
            if mdl is None:
                if not os.path.exists(mdl_path) or not os.path.exists(lbl_path):
                    raise FileNotFoundError(
                        f"Trained Proposed DTCCP model for '{target_name}' was not found. "
                        "Please run the Quick Examiner Pipeline or train Proposed DTCCP first."
                    )
                try:
                    mdl = joblib.load(mdl_path)
                except Exception as load_exc:
                    self.log(
                        f"[WARN] Cached Proposed model for '{target_name}' could not be loaded "
                        f"({load_exc}); retraining automatically..."
                    )
                    self._retrain_proposed_models()
                    mdl = self.trained_models.get(f"{target_name}_Proposed")
                    if mdl is None:
                        raise RuntimeError(
                            f"Failed to load or retrain Proposed DTCCP model for '{target_name}': {load_exc}"
                        ) from load_exc
                self.trained_models[f"{target_name}_Proposed"] = mdl
            models[target_name] = mdl
            encoders[target_name] = list(np.load(lbl_path, allow_pickle=True))
        return models, encoders

    def _run_preprocess_sync(self):
        from metrics_calculator import MetricsCalculator

        save_path = os.path.join(MODEL_DIR, "cleaned_weather_data.csv")
        X_clean, Y_enc, encoders = self.preprocess_data(
            self.df, save_path=save_path, target_cols=TARGET_COLS
        )
        self.X_texts = X_clean
        self.Y_dict = Y_enc
        self.label_encoders = encoders
        self.metrics_calculators = {}

        self.log("=== Preprocessing & Target Label Encoding Completed ===")
        for col, le in self.label_encoders.items():
            labels = list(le.classes_)
            np.save(os.path.join(MODEL_DIR, f"labels_{col}.npy"), np.array(labels), allow_pickle=True)
            self.metrics_calculators[col] = MetricsCalculator(labels, log_callback=self.log)
            self.log(f"Target '{col}': {len(labels)} classes -> {labels}")

    def _run_features_sync(self):
        from imblearn.under_sampling import RandomUnderSampler

        x_file = os.path.join(MODEL_DIR, "X_MPNet_Embeddings.pkl")
        feats = None
        if os.path.exists(x_file):
            cached_feats = joblib.load(x_file)
            if len(cached_feats) == len(self.X_texts):
                self.log(f"[CACHE] Loaded MPNet embeddings ({len(cached_feats)} samples).")
                feats = cached_feats

        if feats is None:
            self.log("[COMPUTE] Extracting MPNet embeddings...")
            feats = self.extract_mpnet_features(self.X_texts, batch_size=32)
            joblib.dump(feats, x_file)

        self.features = feats
        self.features_dict = {}
        self.labels_dict = {}

        for target_name in TARGET_COLS:
            y_target = self.Y_dict[target_name]
            unique_cls, counts = np.unique(y_target, return_counts=True)
            target_per_cls = min(1000, int(np.min(counts)))
            strategy = {int(c): target_per_cls for c in unique_cls}
            rus = RandomUnderSampler(sampling_strategy=strategy, random_state=42)
            X_res, y_res = rus.fit_resample(self.features, y_target)
            self.features_dict[target_name] = X_res
            self.labels_dict[target_name] = y_res
            self.log(f"Balanced '{target_name}': {X_res.shape} ({target_per_cls}/class)")

    def _run_classifier_sync(self, algorithm):
        from sklearn.model_selection import train_test_split

        display_names = {
            "RFC": "Random Forest Classifier (RFC)",
            "MNB": "Multinomial Naïve Bayes (MNB)",
            "SVC": "Support Vector Classifier (SVC)",
            "Proposed": "Decision Tree CCP Classifier (DTCCP)",
        }
        best_acc = self.best_live_accuracy or 0.0
        for target_name in TARGET_COLS:
            X_data = self.features_dict[target_name]
            y_data = self.labels_dict[target_name]
            X_train, X_test, y_train, y_test = train_test_split(
                X_data, y_data, test_size=0.2, random_state=42, stratify=y_data
            )

            model_path = os.path.join(MODEL_DIR, f"MPNet_{target_name}_{algorithm}_model.pkl")
            mdl = None
            if os.path.exists(model_path):
                try:
                    mdl = joblib.load(model_path)
                    self.log(f"[LOADED] {display_names[algorithm]} for '{target_name}'")
                except Exception as load_exc:
                    self.log(
                        f"[WARN] Cached {display_names[algorithm]} for '{target_name}' could not be loaded "
                        f"({load_exc}); retraining..."
                    )
                    mdl = None

            if mdl is None:
                mdl = self.build_classifier(algorithm)
                mdl.fit(X_train, y_train)
                joblib.dump(mdl, model_path, compress=("lzma", 3))
                self.log(f"[TRAINED] {display_names[algorithm]} for '{target_name}'")

            y_pred = mdl.predict(X_test)
            y_score = mdl.predict_proba(X_test) if hasattr(mdl, "predict_proba") else None

            calc = self.metrics_calculators[target_name]
            algo_label = f"{algorithm} [{target_name}]"
            calc.metrics_df = calc.metrics_df[calc.metrics_df["Algorithm"] != algo_label]
            res = calc.calculate_metrics(algo_label, y_pred, y_test, y_score, target_name=target_name)
            best_acc = max(best_acc, res["Accuracy"])
            self.trained_models[f"{target_name}_{algorithm}"] = mdl

        self.best_live_accuracy = round(best_acc, 2)


app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = os.environ.get("CLIMATE_APP_SECRET", "meteo-intelligence-secret-2026")

engine = ClimatePipelineEngine()


def _fig_to_png_response(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight", facecolor=fig.get_facecolor())
    buf.seek(0)
    return Response(
        buf.getvalue(),
        mimetype="image/png",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


def _read_csv_flexible(file_storage_or_path):
    try:
        return pd.read_csv(file_storage_or_path, encoding="utf-8-sig")
    except UnicodeDecodeError:
        if hasattr(file_storage_or_path, "seek"):
            file_storage_or_path.seek(0)
        return pd.read_csv(file_storage_or_path, encoding="latin1")


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/config", methods=["GET"])
def get_config():
    return jsonify({
        "app_title": APP_TITLE,
        "admin_role": ADMIN_ROLE,
        "user_role": USER_ROLE,
        "stations": STATIONS,
        "languages": LANGUAGES,
        "agencies": AGENCIES,
        "target_cols": TARGET_COLS,
        "user": session.get("user"),
        "db_stats": engine.mongo.get_collection_stats(),
    })


@app.route("/api/status", methods=["GET"])
def get_status():
    with engine.lock:
        state = {
            "is_busy": engine.is_busy,
            "status_message": engine.status_message,
            "logs": list(engine.logs),
            "last_error": engine.last_error,
            "last_completed_task": engine.last_completed_task,
            "dataset_loaded": engine.df is not None,
            "dataset_name": engine.dataset_name,
            "dataset_rows": len(engine.df) if engine.df is not None else 0,
            "preprocessed": bool(engine.X_texts),
            "features_extracted": bool(engine.features_dict),
            "best_accuracy": engine.best_live_accuracy,
            "db_stats": engine.mongo.get_collection_stats(),
        }
    return jsonify(state)


@app.route("/api/auth/signup", methods=["POST"])
def auth_signup():
    data = request.get_json(silent=True) or {}
    required = ["full_name", "username", "email", "station_region", "preferred_language", "agency", "role", "password"]
    missing = [f for f in required if not str(data.get(f, "")).strip()]
    if missing:
        return jsonify({"ok": False, "error": "All registration fields are required."}), 400

    ok, msg = engine.mongo.register_user(data)
    if not ok:
        return jsonify({"ok": False, "error": msg}), 400

    engine.log(f"[MongoDB] {msg}")
    return jsonify({"ok": True, "message": msg, "db_stats": engine.mongo.get_collection_stats()})


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    station = str(data.get("station_region", "")).strip()
    language = str(data.get("preferred_language", "")).strip()
    password = str(data.get("password", ""))
    role = str(data.get("role", "")).strip()

    if not all([username, station, language, password, role]):
        return jsonify({"ok": False, "error": "Please complete all login fields."}), 400

    ok, doc, msg = engine.mongo.authenticate_user(username, station, language, password, role)
    if not ok:
        return jsonify({"ok": False, "error": msg}), 401

    safe_user = {
        "full_name": doc.get("full_name"),
        "username": doc.get("username"),
        "email": doc.get("email"),
        "station_region": doc.get("station_region"),
        "preferred_language": doc.get("preferred_language"),
        "agency": doc.get("agency"),
        "role": doc.get("role"),
    }
    session["user"] = safe_user
    engine.log(f"Authenticated {role}: {safe_user['full_name']} ({safe_user['station_region']})", clear=True)
    return jsonify({"ok": True, "user": safe_user, "message": msg})


@app.route("/api/auth/demo-login", methods=["POST"])
def auth_demo_login():
    data = request.get_json(silent=True) or {}
    role = data.get("role", ADMIN_ROLE)
    if role not in (ADMIN_ROLE, USER_ROLE):
        role = ADMIN_ROLE

    demo_user = {
        "full_name": "Dr. Ananya Rao" if role == ADMIN_ROLE else "Kiran Sharma",
        "username": "climate_admin" if role == ADMIN_ROLE else "weather_analyst",
        "email": "ananya.rao@climatehub.org" if role == ADMIN_ROLE else "kiran.sharma@climatehub.org",
        "station_region": "Tropical Cyclone Hub" if role == ADMIN_ROLE else "Coastal Observatory",
        "preferred_language": "English",
        "agency": "IMD" if role == ADMIN_ROLE else "WMO",
        "role": role,
    }
    session["user"] = demo_user
    engine.log(f"[DEMO] Signed in as {role}: {demo_user['full_name']}", clear=True)
    return jsonify({"ok": True, "user": demo_user, "message": f"Signed in as {demo_user['full_name']}"})


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.pop("user", None)
    engine.log("Signed out of session.")
    return jsonify({"ok": True})


@app.route("/api/logs", methods=["GET"])
def get_prediction_logs():
    try:
        docs = list(engine.mongo.db[LOGS_COLLECTION].find({}).sort("timestamp", -1).limit(25))
        cleaned = [
            {
                "username": d.get("username", "Analyst"),
                "prediction_mode": d.get("prediction_mode", ""),
                "input_summary": d.get("input_summary", ""),
                "weather_event_type": d.get("weather_event_type", ""),
                "severity": d.get("severity", ""),
                "language": d.get("language", ""),
                "timestamp": d.get("timestamp", ""),
            }
            for d in docs
        ]
        return jsonify({"ok": True, "logs": cleaned})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/dataset/upload", methods=["POST"])
def upload_dataset():
    try:
        if request.content_type and "multipart/form-data" in request.content_type:
            file = request.files.get("file")
            if not file or not file.filename:
                return jsonify({"ok": False, "error": "No CSV file selected."}), 400
            df = _read_csv_flexible(file)
            name = file.filename
        else:
            body = request.get_json(silent=True) or {}
            if body.get("use_default"):
                default_path = os.path.join(DATASET_DIR, "cross_lingual_weather_advisories.csv")
                if not os.path.exists(default_path):
                    return jsonify({"ok": False, "error": "Default dataset not found in Dataset/."}), 404
                df = _read_csv_flexible(default_path)
                name = "cross_lingual_weather_advisories.csv"
            else:
                return jsonify({"ok": False, "error": "Please upload a CSV file or select the default dataset."}), 400

        engine.df = df
        engine.dataset_name = name
        engine.X_texts = None
        engine.Y_dict = {}
        engine.features = None
        engine.features_dict = {}
        engine.labels_dict = {}
        engine.metrics_calculators = {}

        engine.log(f"Loaded Dataset: {name} ({df.shape[0]} rows, {df.shape[1]} cols)", clear=True)
        preview = df.head(10).fillna("").to_dict(orient="records")
        return jsonify({
            "ok": True,
            "name": name,
            "rows": int(df.shape[0]),
            "cols": int(df.shape[1]),
            "columns": list(df.columns),
            "preview": preview,
            "telemetry": _compute_telemetry_summary(df),
        })
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


def _compute_telemetry_summary(df):
    if df is None or df.empty:
        return {}
    def _mean(col, default=0.0):
        return round(float(df[col].mean()), 1) if col in df.columns else default

    event_counts = df["Weather Event Type"].value_counts().to_dict() if "Weather Event Type" in df.columns else {}
    sev_counts = df["Severity"].value_counts().to_dict() if "Severity" in df.columns else {}
    return {
        "temperature_c": _mean("Temperature_C", 26.4),
        "wind_kmh": _mean("Wind_Speed_Kmh", 42.0),
        "rainfall_mm": _mean("Rainfall_mm", 38.5),
        "humidity_pct": _mean("Humidity_Pct", 72.0),
        "pressure_hpa": _mean("Pressure_hPa", 1004.0),
        "events": event_counts,
        "severities": sev_counts,
        "total_rows": int(len(df)),
    }


@app.route("/api/telemetry", methods=["GET"])
def get_telemetry():
    if engine.df is None:
        default_path = os.path.join(DATASET_DIR, "cross_lingual_weather_advisories.csv")
        if os.path.exists(default_path):
            engine.df = _read_csv_flexible(default_path)
            engine.dataset_name = "cross_lingual_weather_advisories.csv"
    return jsonify({
        "ok": True,
        "dataset_name": engine.dataset_name,
        "telemetry": _compute_telemetry_summary(engine.df),
    })


@app.route("/api/pipeline/quick-demo", methods=["POST"])
def run_quick_demo_pipeline():
    """One-click Examiner Demo: loads dataset, preprocesses, extracts MPNet, and evaluates all 4 models."""
    if engine.is_busy:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    def worker():
        engine.set_busy(True, "Running 1-Click Examiner Pipeline (Dataset -> MPNet -> 4 Classifiers)...")
        try:
            if engine.df is None:
                default_path = os.path.join(DATASET_DIR, "cross_lingual_weather_advisories.csv")
                engine.df = _read_csv_flexible(default_path)
                engine.dataset_name = "cross_lingual_weather_advisories.csv"
                engine.log(f"[STEP 1/4] Loaded {engine.dataset_name} ({len(engine.df)} rows)", clear=True)

            engine.set_busy(True, "Step 2/4: Preprocessing & encoding targets...")
            engine._run_preprocess_sync()

            engine.set_busy(True, "Step 3/4: Loading MPNet embeddings & balancing classes...")
            engine._run_features_sync()

            for alg in ["RFC", "MNB", "SVC", "Proposed"]:
                engine.set_busy(True, f"Step 4/4: Evaluating {alg} Classifier...")
                engine._run_classifier_sync(alg)

            engine.set_busy(False, "Full Examiner Pipeline Ready!", completed_task="quick_demo")
        except Exception as exc:
            engine.log(f"[ERROR] Quick pipeline failed: {exc}\n{traceback.format_exc()}")
            engine.set_busy(False, "Quick pipeline failed.", error=str(exc))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "message": "Running full Examiner Pipeline..."})


@app.route("/api/dataset/preprocess", methods=["POST"])
def preprocess_dataset():
    if engine.df is None:
        return jsonify({"ok": False, "error": "Please upload or load a dataset first."}), 400
    if engine.is_busy:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    def worker():
        engine.set_busy(True, "Preprocessing cross-lingual advisories...")
        try:
            engine._run_preprocess_sync()
            engine.set_busy(False, "Preprocessing completed.", completed_task="preprocess")
        except Exception as exc:
            engine.log(f"[ERROR] Preprocessing failed: {exc}")
            engine.set_busy(False, "Preprocessing failed.", error=str(exc))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "message": "Preprocessing started."})


@app.route("/api/features/extract", methods=["POST"])
def extract_features():
    if not engine.X_texts or not engine.Y_dict:
        return jsonify({"ok": False, "error": "Please preprocess the dataset first."}), 400
    if engine.is_busy:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    def worker():
        engine.set_busy(True, "Extracting MPNet embeddings & balancing classes...")
        try:
            engine._run_features_sync()
            engine.set_busy(False, "MPNet feature extraction ready.", completed_task="features")
        except Exception as exc:
            engine.log(f"[ERROR] Feature extraction failed: {exc}")
            engine.set_busy(False, "Feature extraction failed.", error=str(exc))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "message": "Feature extraction started."})


@app.route("/api/models/train", methods=["POST"])
def train_model():
    data = request.get_json(silent=True) or {}
    algorithm = data.get("algorithm")
    if algorithm not in {"RFC", "MNB", "SVC", "Proposed"}:
        return jsonify({"ok": False, "error": f"Unsupported algorithm: {algorithm}"}), 400
    if not engine.features_dict or not engine.labels_dict:
        return jsonify({"ok": False, "error": "Please run MPNet Feature Extraction first."}), 400
    if engine.is_busy:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    def worker():
        engine.set_busy(True, f"Training & evaluating {algorithm}...")
        try:
            engine._run_classifier_sync(algorithm)
            engine.set_busy(False, f"{algorithm} evaluation completed.", completed_task=f"train:{algorithm}")
        except Exception as exc:
            engine.log(f"[ERROR] {algorithm} failed: {exc}")
            engine.set_busy(False, "Model evaluation failed.", error=str(exc))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "message": f"Started {algorithm} evaluation."})


@app.route("/api/models/compare", methods=["POST"])
def compare_models():
    from graphs import GraphPlotter

    if not engine.metrics_calculators:
        return jsonify({"ok": False, "error": "Please preprocess and evaluate classifiers first."}), 400

    saved_all = []
    engine.log("=== Live Measured Model Performance Summary ===", clear=True)
    for target_name, calc in engine.metrics_calculators.items():
        if calc.metrics_df.empty:
            continue
        plotter = GraphPlotter(calc.metrics_df, calc.class_performance_dfs, target_name=target_name)
        saved = plotter.save_all()
        saved_all.extend([os.path.basename(p) for p in saved])
        df_show = calc.metrics_df.copy().round(3)
        df_show["Algorithm"] = df_show["Algorithm"].str.replace(r"\s*\[.*?\]", "", regex=True)
        engine.log(f"\nTarget: {target_name}\n{df_show.to_string(index=False)}")

    return jsonify({"ok": True, "saved_charts": saved_all})


@app.route("/api/metrics", methods=["GET"])
def get_metrics():
    target = request.args.get("target", "Weather Event Type")
    calc = engine.metrics_calculators.get(target)
    if calc is None or calc.metrics_df.empty:
        return jsonify({"ok": True, "target": target, "rows": [], "artifacts": []})

    rows = []
    for _, row in calc.metrics_df.iterrows():
        rows.append({
            "Algorithm": re.sub(r"\s*\[.*?\]", "", str(row["Algorithm"])),
            "Accuracy": round(float(row["Accuracy"]), 3),
            "Precision": round(float(row["Precision"]), 3),
            "Recall": round(float(row["Recall"]), 3),
            "F1Score": round(float(row["F1-Score"]), 3),
        })
    return jsonify({
        "ok": True,
        "target": target,
        "rows": rows,
        "artifacts": list(calc.stored_artifacts.keys()),
    })


@app.route("/api/data/dataset-chart", methods=["GET"])
def data_dataset_chart():
    if engine.df is None:
        return jsonify({"ok": False, "error": "No dataset loaded."}), 400

    view = request.args.get("view", "Weather Event Type Distribution")
    df = engine.df

    if view == "Weather Event Type Distribution" and "Weather Event Type" in df.columns:
        vc = df["Weather Event Type"].value_counts()
        return jsonify({"ok": True, "type": "bar", "title": view, "labels": vc.index.tolist(), "values": vc.values.tolist()})
    if view == "Severity Distribution" and "Severity" in df.columns:
        vc = df["Severity"].value_counts()
        return jsonify({"ok": True, "type": "bar", "title": view, "labels": vc.index.tolist(), "values": vc.values.tolist()})
    if view == "Language Coverage" and "Language" in df.columns:
        vc = df["Language"].value_counts()
        return jsonify({"ok": True, "type": "bar", "title": view, "labels": vc.index.tolist(), "values": vc.values.tolist()})
    if view == "Region Coverage" and "Region" in df.columns:
        vc = df["Region"].value_counts()
        return jsonify({"ok": True, "type": "hbar", "title": view, "labels": vc.index.tolist(), "values": vc.values.tolist()})
    if view == "Event vs Severity Matrix" and all(c in df.columns for c in TARGET_COLS):
        ct = pd.crosstab(df["Weather Event Type"], df["Severity"])
        return jsonify({
            "ok": True,
            "type": "heatmap",
            "title": "Weather Event Type vs Severity Matrix",
            "rows": ct.index.tolist(),
            "cols": ct.columns.tolist(),
            "matrix": ct.values.tolist(),
        })
    if view == "Temperature vs Wind Telemetry" and all(c in df.columns for c in ["Temperature_C", "Wind_Speed_Kmh", "Weather Event Type"]):
        sample = df.sample(min(220, len(df)), random_state=42)
        points = [
            {
                "x": round(float(r["Temperature_C"]), 2),
                "y": round(float(r["Wind_Speed_Kmh"]), 2),
                "group": str(r["Weather Event Type"]),
            }
            for r in sample.to_dict(orient="records")
        ]
        return jsonify({
            "ok": True,
            "type": "scatter",
            "title": "Temperature (°C) vs Wind Speed (km/h)",
            "xLabel": "Temperature (°C)",
            "yLabel": "Wind Speed (km/h)",
            "points": points,
        })

    return jsonify({"ok": False, "error": "Selected columns not present in dataset."}), 400


@app.route("/api/data/eda-chart", methods=["GET"])
def data_eda_chart():
    if not engine.X_texts:
        return jsonify({"ok": False, "error": "Please preprocess the dataset first."}), 400

    from nltk.util import ngrams

    view = request.args.get("view", "Top 20 Frequent Words")
    all_tokens = [w for doc in engine.X_texts for w in _safe_tokenize(doc) if len(w) > 1]
    word_freq = Counter(all_tokens)

    if view == "Top 20 Frequent Words":
        common = word_freq.most_common(20)
        return jsonify({
            "ok": True,
            "type": "hbar",
            "title": "Top 20 Frequent Meteorological Terms",
            "labels": [w for w, _ in common],
            "values": [c for _, c in common],
        })
    if view == "Document Length Distribution":
        lengths = [len(_safe_tokenize(doc)) for doc in engine.X_texts]
        counts, bin_edges = np.histogram(lengths, bins=16)
        labels = [f"{int(bin_edges[i])}-{int(bin_edges[i+1])}" for i in range(len(counts))]
        return jsonify({
            "ok": True,
            "type": "bar",
            "title": "Advisory Document Length Distribution (Tokens)",
            "labels": labels,
            "values": counts.tolist(),
        })
    if view == "POS Tag Frequency":
        ascii_tokens = [t for t in all_tokens if t.isascii()][:15000]
        pos_counts = Counter(tag for _, tag in _safe_pos_tag(ascii_tokens)).most_common(15)
        return jsonify({
            "ok": True,
            "type": "bar",
            "title": "Part-of-Speech (POS) Tag Frequency",
            "labels": [t for t, _ in pos_counts],
            "values": [f for _, f in pos_counts],
        })
    if view == "Top 20 Bigrams":
        bg_freq = Counter(ngrams(all_tokens, 2)).most_common(20)
        return jsonify({
            "ok": True,
            "type": "hbar",
            "title": "Top 20 Weather Advisory Bigrams",
            "labels": [" ".join(b) for b, _ in bg_freq],
            "values": [c for _, c in bg_freq],
        })

    return jsonify({"ok": True, "type": "image", "url": f"/api/charts/eda?view={view}"})


@app.route("/api/charts/eda", methods=["GET"])
def chart_eda():
    if not engine.X_texts:
        return jsonify({"ok": False, "error": "Please preprocess the dataset first."}), 400

    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    from wordcloud import WordCloud

    all_tokens = [w for doc in engine.X_texts for w in _safe_tokenize(doc) if len(w) > 1]
    word_freq = Counter(all_tokens)

    fig = Figure(figsize=(8.4, 4.4), dpi=110, facecolor="#0B1324")
    ax = fig.add_subplot(111)
    ax.set_facecolor("#0B1324")
    wc = WordCloud(
        width=920,
        height=440,
        max_words=110,
        background_color="#0B1324",
        colormap="cool",
    ).generate_from_frequencies(word_freq)
    ax.imshow(wc, interpolation="bilinear")
    ax.axis("off")
    ax.set_title("Cross-Lingual Advisory WordCloud", fontsize=12, fontweight="bold", color="#E2E8F0")
    fig.tight_layout()
    return _fig_to_png_response(fig)


@app.route("/api/charts/metrics", methods=["GET"])
def chart_metrics():
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.figure import Figure
    import seaborn as sns

    target = request.args.get("target", "Weather Event Type")
    plot_choice = request.args.get("plot", "Confusion Matrix (Proposed DTCCP)")
    calc = engine.metrics_calculators.get(target)
    if calc is None or calc.metrics_df.empty:
        return jsonify({"ok": False, "error": "No metrics available for this target yet."}), 400

    alg_map = {
        "Confusion Matrix (Proposed DTCCP)": ("Proposed", "cm"),
        "ROC-AUC Curve (Proposed DTCCP)": ("Proposed", "roc"),
        "Confusion Matrix (RFC)": ("RFC", "cm"),
        "Confusion Matrix (MNB)": ("MNB", "cm"),
        "Confusion Matrix (SVC)": ("SVC", "cm"),
    }

    fig = Figure(figsize=(6.4, 4.4), dpi=110, facecolor="#0B1324")
    ax = fig.add_subplot(111)
    ax.set_facecolor("#0B1324")

    if plot_choice in alg_map:
        alg_code, mode = alg_map[plot_choice]
        artifact_key = f"{alg_code} [{target}]"
        art = calc.stored_artifacts.get(artifact_key)
        if art:
            if mode == "cm":
                sns.heatmap(
                    art["conf_matrix"],
                    xticklabels=calc.labels,
                    yticklabels=calc.labels,
                    annot=True,
                    cmap="mako",
                    fmt="g",
                    cbar=True,
                    ax=ax,
                    annot_kws={"color": "#FFFFFF", "weight": "bold"},
                )
                ax.set_title(f"{artifact_key} - Confusion Matrix", fontsize=11, fontweight="bold", color="#E2E8F0", pad=10)
                ax.set_ylabel("True Class", fontsize=9.5, color="#94A3B8", fontweight="bold")
                ax.set_xlabel("Predicted Class", fontsize=9.5, color="#94A3B8", fontweight="bold")
                ax.tick_params(colors="#CBD5E1", labelsize=8.5)
                fig.tight_layout()
                return _fig_to_png_response(fig)
            elif art["y_score"] is not None:
                fig_roc = calc.build_roc_figure(art["y_test"], art["y_score"], calc.labels, artifact_key)
                if fig_roc is not None:
                    fig_roc.set_facecolor("#0B1324")
                    for a in fig_roc.axes:
                        a.set_facecolor("#0F172A")
                        a.title.set_color("#E2E8F0")
                        a.xaxis.label.set_color("#94A3B8")
                        a.yaxis.label.set_color("#94A3B8")
                        a.tick_params(colors="#CBD5E1")
                        leg = a.get_legend()
                        if leg:
                            leg.get_frame().set_facecolor("#1E293B")
                            for t in leg.get_texts():
                                t.set_color("#E2E8F0")
                    return _fig_to_png_response(fig_roc)

    ax.text(0.5, 0.5, f"Run the corresponding classifier to view '{plot_choice}'.", ha="center", va="center", color="#94A3B8")
    ax.axis("off")
    return _fig_to_png_response(fig)


@app.route("/api/predict/live", methods=["POST"])
def predict_live():
    data = request.get_json(silent=True) or {}
    raw_text = str(data.get("text", "")).strip()
    if not raw_text:
        return jsonify({"ok": False, "error": "Please enter a weather advisory or message."}), 400
    if engine.is_busy:
        return jsonify({"ok": False, "error": "System is currently busy. Please wait a moment."}), 409

    try:
        _ensure_nltk()

        engine.set_busy(True, "Running MPNet + DTCCP Live Advisory Analysis...")
        models, label_map = engine.ensure_proposed_models_loaded()
        lemmatizer = _SafeLemmatizer()
        stop_words = _get_stopwords()
        cleaned = engine.clean_multilingual_text(raw_text, lemmatizer, stop_words)
        emb = engine.extract_mpnet_features([cleaned if cleaned else raw_text], batch_size=1)

        ev_idx = int(models["Weather Event Type"].predict(emb)[0])
        sv_idx = int(models["Severity"].predict(emb)[0])
        proposed_event = str(label_map["Weather Event Type"][ev_idx])
        proposed_severity = str(label_map["Severity"][sv_idx])

        xai_warning = None
        try:
            result = analyze_live_input(
                raw_text,
                proposed_event,
                proposed_severity,
                label_map["Weather Event Type"],
                label_map["Severity"],
            )
        except GeminiAPIError as api_err:
            xai_warning = str(api_err)
            result = {
                "is_weather_related": True,
                "Weather Event Type": proposed_event,
                "Severity": proposed_severity,
                "detected_language": "Multilingual (Local DTCCP)",
                "advisory_summary": "Classified using local MPNet + DTCCP model. Monitor local meteorological bulletins and follow regional safety advisories.",
            }

        user = session.get("user")
        uname = user["username"] if user else "Analyst"

        if not result.get("is_weather_related", True):
            reply_msg = result["response_text"]
            row = {
                "ID": "LIVE-01",
                "Language": "Conversational",
                "Input Summary": " ".join(raw_text.split()),
                "Full Input": raw_text,
                "Weather Event Type": "General Inquiry",
                "Severity": "N/A",
                "Advisory Notes": reply_msg,
            }
            summary = f"Assistant Response: {reply_msg}"
        else:
            final_event = result["Weather Event Type"]
            final_sev = result["Severity"]
            lang = result.get("detected_language", "Multilingual")
            notes = result.get("advisory_summary", "")
            engine.mongo.log_prediction(uname, "Input", raw_text, final_event, final_sev, lang)
            geo = resolve_geo_context(raw_text, event_type=final_event)
            row = {
                "ID": "LIVE-01",
                "Language": lang,
                "Input Summary": " ".join(raw_text.split()),
                "Full Input": raw_text,
                "Weather Event Type": final_event,
                "Severity": final_sev,
                "Advisory Notes": notes,
                "Geo": geo,
            }
            summary = f"Live Result -> Event: {final_event} | Severity: {final_sev} ({lang})"

        engine.latest_prediction_rows = [row]
        engine.latest_prediction_summary = summary
        engine.log(f"=== Live Advisory Analysis ===\nInput: {raw_text}\n{summary}", clear=True)
        engine.set_busy(False, "Live input prediction completed.", completed_task="predict_live")

        return jsonify({
            "ok": True,
            "is_weather_related": bool(result.get("is_weather_related", True)),
            "row": row,
            "summary": summary,
            "xai_warning": xai_warning,
            "db_stats": engine.mongo.get_collection_stats(),
        })
    except Exception as exc:
        engine.set_busy(False, "Live prediction failed.", error=str(exc))
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/api/predict/test-cases", methods=["POST"])
def predict_test_cases():
    if engine.is_busy:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    test_csv = os.path.join(DATASET_DIR, "test_weather_advisories_30.csv")
    gt_json = os.path.join(MODEL_DIR, "test_ground_truth_30.json")
    if not os.path.exists(test_csv) or not os.path.exists(gt_json):
        return jsonify({"ok": False, "error": "Built-in test cases and ground truth files were not found."}), 404

    def worker():
        engine.set_busy(True, "Evaluating Built-In Cross-Lingual Test Cases...")
        try:
            models, label_map = engine.ensure_proposed_models_loaded()
            df_tc = pd.read_csv(test_csv).head(10).reset_index(drop=True)
            with open(gt_json, "r", encoding="utf-8") as f:
                gt_lookup = {item["Advisory_ID"]: item for item in json.load(f)}

            X_tc, _, _ = engine.preprocess_data(df_tc)
            feats = engine.extract_mpnet_features(X_tc, batch_size=32)

            ev_preds = [label_map["Weather Event Type"][i] for i in models["Weather Event Type"].predict(feats)]
            sv_preds = [label_map["Severity"][i] for i in models["Severity"].predict(feats)]

            batch_records = [
                {
                    "id": row["Advisory_ID"],
                    "text": f"{row['Advisory_Text']} Temp={row['Temperature_C']}C Humidity={row['Humidity_Pct']}% Wind={row['Wind_Speed_Kmh']}km/h Rain={row['Rainfall_mm']}mm Pressure={row['Pressure_hPa']}hPa",
                    "proposed_event": ev_preds[idx],
                    "proposed_severity": sv_preds[idx],
                }
                for idx, row in enumerate(df_tc.to_dict(orient="records"))
            ]

            try:
                verified = verify_batch_predictions(
                    batch_records,
                    label_map["Weather Event Type"],
                    label_map["Severity"],
                    batch_size=10,
                )
            except GeminiAPIError as api_err:
                engine.log(f"[WARN] Gemini XAI unavailable ({api_err}); using local DTCCP predictions.")
                verified = [
                    {
                        "id": rec["id"],
                        "Weather Event Type": rec["proposed_event"],
                        "Severity": rec["proposed_severity"],
                    }
                    for rec in batch_records
                ]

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
                    "Geo": resolve_geo_context(row["Advisory_Text"], row.get("Region"), ev),
                })

            match_pct = (exact_matches / len(verified)) * 100.0
            summary = f"Test Cases Verified: {len(verified)} | Ground-Truth Match: {match_pct:.1f}% ({exact_matches}/{len(verified)})"
            log_lines.append(f"\n{summary}")
            engine.log("\n".join(log_lines), clear=True)

            engine.mongo.log_prediction("Analyst", "TestCases", f"{len(verified)} test cases", "Batch", f"{match_pct:.1f}%")
            engine.latest_prediction_rows = display_rows
            engine.latest_prediction_summary = summary
            engine.set_busy(False, "Test cases prediction completed.", completed_task="predict_test_cases")
        except Exception as exc:
            engine.log(f"[ERROR] Test cases failed: {exc}\n{traceback.format_exc()}")
            engine.set_busy(False, "Test cases prediction failed.", error=str(exc))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "message": "Evaluating built-in test cases."})


@app.route("/api/predict/csv", methods=["POST"])
def predict_csv():
    if engine.is_busy:
        return jsonify({"ok": False, "error": "Another task is currently running."}), 409

    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"ok": False, "error": "Please select a CSV file."}), 400

    df_raw = _read_csv_flexible(file)
    filename = file.filename
    user = session.get("user")
    uname = user["username"] if user else "Analyst"

    def worker():
        engine.set_busy(True, f"Running Batch CSV Prediction ({len(df_raw)} rows)...")
        try:
            models, label_map = engine.ensure_proposed_models_loaded()
            df_clean_in = df_raw.drop(columns=[c for c in TARGET_COLS if c in df_raw.columns]).reset_index(drop=True)

            X_csv, _, _ = engine.preprocess_data(df_clean_in)
            feats = engine.extract_mpnet_features(X_csv, batch_size=32)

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
                engine.set_busy(True, f"Validating CSV predictions (batch {done_batches}/{total_batches})...")

            try:
                verified = verify_batch_predictions(
                    records,
                    label_map["Weather Event Type"],
                    label_map["Severity"],
                    batch_size=25,
                    progress_callback=_on_batch_progress,
                )
            except GeminiAPIError as api_err:
                engine.log(f"[WARN] Gemini XAI unavailable ({api_err}); using local DTCCP predictions.")
                verified = [
                    {
                        "id": rec["id"],
                        "Weather Event Type": rec["proposed_event"],
                        "Severity": rec["proposed_severity"],
                    }
                    for rec in records
                ]

            df_out = df_clean_in.copy()
            df_out["Predicted_Weather Event Type"] = [v["Weather Event Type"] for v in verified]
            df_out["Predicted_Severity"] = [v["Severity"] for v in verified]
            out_path = os.path.join(RESULTS_DIR, "predicted_weather_advisories.csv")
            df_out.to_csv(out_path, index=False, encoding="utf-8-sig")
            engine.latest_csv_out_path = out_path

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
                    "Geo": resolve_geo_context(txt, row.get("Region"), ev),
                })

            summary = f"CSV Predictions Completed: {len(df_out)} rows | Saved: {out_basename}"
            if gt_total > 0:
                summary += f" | Ground-Truth Accuracy: {(matched_count / gt_total) * 100:.1f}% ({matched_count}/{gt_total})"
            log_lines.append(f"\n{summary}")
            engine.log("\n".join(log_lines), clear=True)

            engine.mongo.log_prediction(uname, "CSV", filename, "Batch", f"{len(df_out)} rows")
            engine.latest_prediction_rows = display_rows
            engine.latest_prediction_summary = summary
            engine.set_busy(False, "CSV prediction completed.", completed_task="predict_csv")
        except Exception as exc:
            engine.log(f"[ERROR] CSV prediction failed: {exc}\n{traceback.format_exc()}")
            engine.set_busy(False, "CSV prediction failed.", error=str(exc))

    threading.Thread(target=worker, daemon=True).start()
    return jsonify({"ok": True, "message": "CSV batch prediction started."})


@app.route("/api/predict/results", methods=["GET"])
def get_prediction_results():
    return jsonify({
        "ok": True,
        "summary": engine.latest_prediction_summary,
        "rows": engine.latest_prediction_rows,
        "has_csv_download": bool(engine.latest_csv_out_path and os.path.exists(engine.latest_csv_out_path)),
    })


@app.route("/api/predict/download", methods=["GET"])
def download_prediction_csv():
    path = os.path.join(RESULTS_DIR, "predicted_weather_advisories.csv")
    if not os.path.exists(path):
        return jsonify({"ok": False, "error": "No predicted CSV file available yet."}), 404
    return send_file(path, as_attachment=True, download_name="predicted_weather_advisories.csv")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Meteo Intelligence Web App running at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
